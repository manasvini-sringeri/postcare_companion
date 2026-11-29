"""Risk engine: rules (vitals, check-in, trend, adherence) + ML score -> final level, saved score, alerts.

Run the demo check from the repo root:  python -m src.risk.engine
"""
import csv, json, sqlite3, datetime as dt, sys
from src.risk.rules_engine import load_rules, evaluate, get, LEVEL_ORDER
from src.risk import ml_features as mf

ML_MAX_LEVEL = "amber"          # ML alone never gives red
EXPECTED_DEMO = {"P01": "G" * 14, "P02": "GGGGGGGGAAAAAA", "P03": "GGGGGGGGGRRAGG",
                 "P04": "GGGGGGAAAGGGGG", "P05": "G" * 14, "P06": "G" * 14}
DEMO_PROFILE = {"P01": "surgical", "P02": "heart_failure", "P03": "surgical",
                "P04": "pneumonia", "P05": "orthopaedic", "P06": "diabetic_foot"}
LETTER = {"green": "G", "amber": "A", "red": "R"}


def combine_levels(rule_level, ml_level):
    """Highest of the two, but the ML level is capped at ML_MAX_LEVEL."""
    if LEVEL_ORDER[ml_level] > LEVEL_ORDER[ML_MAX_LEVEL]:
        ml_level = ML_MAX_LEVEL
    return max(rule_level, ml_level, key=LEVEL_ORDER.get)


class RiskEngine:
    def __init__(self, db_path=":memory:", rules_path="docs/safety_rules.csv", model=None):
        self.rules = load_rules(rules_path)
        self.by_id = {r["rule_id"]: r for r in self.rules}
        ml = [float(r["threshold"]) for r in self.rules if r["category"] == "ml"]
        self.t_medium, self.t_high = min(ml), max(ml)     # read from R17/R18, single source of truth
        self.model = model
        self.db = sqlite3.connect(db_path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS risk_scores(patient_id TEXT, date TEXT, rule_flags TEXT, ml_score REAL,
            final_level TEXT, explanation TEXT, PRIMARY KEY(patient_id, date));
        CREATE TABLE IF NOT EXISTS alerts(alert_id INTEGER PRIMARY KEY AUTOINCREMENT, patient_id TEXT,
            rule_id TEXT, level TEXT, reason TEXT, created_time TEXT, acknowledged INTEGER DEFAULT 0,
            first_date TEXT, last_seen_date TEXT, times_seen INTEGER DEFAULT 1);
        CREATE UNIQUE INDEX IF NOT EXISTS ux_open_alert ON alerts(patient_id, rule_id) WHERE acknowledged = 0;
        """)

    # ---- levels -------------------------------------------------------------------------
    def ml_level(self, score):
        if score is None or score < self.t_medium:
            return "green"
        return "amber"            # medium and high both map to amber; never red

    def ml_band(self, score):
        if score is None:
            return None
        return "low" if score < self.t_medium else ("medium" if score < self.t_high else "high")

    # ---- reasons ------------------------------------------------------------------------
    def _reason(self, rule, ctx, plan):
        text = rule["dashboard_alert_reason"]
        if rule["operator"] == "in_plan_red_flags":
            syms = ctx["checkin"]["symptoms"]
            hit = [f["symptom"] for f in plan["red_flags"]
                   if f["urgency"] == rule["threshold"] and mf.is_positive(syms.get(f["symptom"]))]
            text = text.replace("{symptom}", ", ".join(hit))
        val = get(ctx, rule["metric"]) if rule["metric"] else None
        if isinstance(val, list):
            val = val[-7:]
        if val is not None and not isinstance(val, dict):
            text += f" [{rule['metric']}={val}]"
        return text

    # ---- main entry ---------------------------------------------------------------------
    def assess(self, patient_id, today, plan=None, checkins=(), vitals=(), events=(),
               profile="all", ml_score=None, ml_top_factors=None, now=None):
        plan = mf.normalize_plan(plan or {})
        if ml_score is None and self.model is not None:
            ml_score = mf.predict_ml_score(self.model, mf.discharge_features(plan))
        ctx = mf.build_context(checkins, vitals, events, today, ml_score)
        tags = (profile,) if isinstance(profile, str) else tuple(profile)
        _, fired_ids = evaluate(self.rules, ctx, plan, tags)

        fired = [{"rule_id": i, "level": self.by_id[i]["level"],
                  "reason": self._reason(self.by_id[i], ctx, plan)} for i in fired_ids]
        non_ml = [f for f in fired if self.by_id[f["rule_id"]]["category"] != "ml"]
        rule_level = max((f["level"] for f in non_ml), key=LEVEL_ORDER.get, default="green")
        ml_lvl = self.ml_level(ml_score)
        final = combine_levels(rule_level, ml_lvl)

        explanation = {"rule_level": rule_level, "ml_level": ml_lvl, "ml_band": self.ml_band(ml_score),
                       "ml_only": final != "green" and rule_level == "green",
                       "ml_top_factors": ml_top_factors or [], "fired": fired}
        self.db.execute("INSERT OR REPLACE INTO risk_scores VALUES(?,?,?,?,?,?)",
                        (patient_id, str(today), ",".join(f["rule_id"] for f in fired),
                         ml_score, final, json.dumps(explanation)))
        created, updated = self._alerts(patient_id, str(today), fired, now)
        self.db.commit()
        return {"final_level": final, "rule_level": rule_level, "ml_level": ml_lvl, "ml_score": ml_score,
                "fired": fired, "alerts_created": created, "alerts_updated": updated,
                "explanation": explanation}

    # ---- alerts (one open alert per patient + rule) -----------------------------------------
    def _alerts(self, pid, today, fired, now):
        now = now or dt.datetime.now().isoformat(timespec="seconds")
        created, updated = [], []
        for f in fired:
            action = self.by_id[f["rule_id"]]["system_action"]
            if "create_alert" not in action and "create_urgent_alert" not in action:
                continue
            try:
                self.db.execute("INSERT INTO alerts(patient_id,rule_id,level,reason,created_time,first_date,last_seen_date)"
                                " VALUES(?,?,?,?,?,?,?)", (pid, f["rule_id"], f["level"], f["reason"], now, today, today))
                created.append(f["rule_id"])
            except sqlite3.IntegrityError:
                self.db.execute("UPDATE alerts SET reason=?, last_seen_date=?, times_seen=times_seen+1"
                                " WHERE patient_id=? AND rule_id=? AND acknowledged=0",
                                (f["reason"], today, pid, f["rule_id"]))
                updated.append(f["rule_id"])
        return created, updated

    def open_alerts(self, patient_id=None):
        q, a = "SELECT * FROM alerts WHERE acknowledged=0", ()
        if patient_id:
            q, a = q + " AND patient_id=?", (patient_id,)
        return [dict(r) for r in self.db.execute(q + " ORDER BY alert_id", a)]

    def acknowledge(self, alert_id):
        self.db.execute("UPDATE alerts SET acknowledged=1 WHERE alert_id=?", (alert_id,))
        self.db.commit()

    def latest_score(self, patient_id):
        r = self.db.execute("SELECT * FROM risk_scores WHERE patient_id=? ORDER BY date DESC LIMIT 1", (patient_id,)).fetchone()
        return dict(r) if r else None


# ---- demo replay ------------------------------------------------------------------------------
def replay_simulated(engine, path="data/processed/simulated_vitals.csv", profiles=DEMO_PROFILE):
    pts = {}
    for r in csv.DictReader(open(path, newline="")):
        pts.setdefault(r["patient_id"], []).append(r)
    out = {}
    for pid, rows in pts.items():
        letters = ""
        for i, r in enumerate(rows):
            res = engine.assess(pid, r["date"], vitals=rows[:i + 1], profile=profiles.get(pid, "all"))
            letters += LETTER[res["final_level"]]
        out[pid] = {"pattern": letters, "open_alerts": len(engine.open_alerts(pid))}
    return out


def main():
    res = replay_simulated(RiskEngine())
    ok = True
    print(f"{'patient':8}{'levels (day 1-14)':18}{'expected':18}{'alerts':8}result")
    for pid in sorted(res):
        match = res[pid]["pattern"] == EXPECTED_DEMO.get(pid)
        ok &= match
        print(f"{pid:8}{res[pid]['pattern']:18}{EXPECTED_DEMO.get(pid, '?'):18}{res[pid]['open_alerts']:<8}{'OK' if match else 'MISMATCH'}")
    print("ALL DEMO STORIES MATCH" if ok else "MISMATCH - check rules or data")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()