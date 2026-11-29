"""Risk engine for PostCare Companion.

Applies the safety rules to a patient's latest vitals and check-in, adds the
ML score, saves a risk score and creates alerts. Everything is evaluated as of
a given time, so the demo's "simulate time" control also moves the risk results.
"""
import sys
from datetime import timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import db                    # noqa: E402
import ml_features           # noqa: E402
import reminders             # noqa: E402

RULES_PATH = ROOT / "docs" / "safety_rules.csv"            # reviewed rules (MedElec-1)
SAMPLE_RULES_PATH = ROOT / "data" / "sample_safety_rules.csv"

LEVEL_ORDER = {"green": 0, "amber": 1, "red": 2}
RULE_TYPES = ("vital", "checkin_answer", "trend", "adherence")
OPERATORS = (">=", "<=", ">", "<", "==", "!=")
TREND_OPERATORS = ("rising", "falling", "rise_by")
ADHERENCE_FIELDS = tuple(reminders.EVENT_TYPES) + ("overall",)
REQUIRED_COLUMNS = ["rule_id", "condition", "rule_type", "field", "operator",
                    "value", "days", "level", "message_to_patient",
                    "action_for_clinician"]

MIN_TASKS_FOR_ADHERENCE = 4      # too few tasks due gives a misleading percentage
# ML never raises a patient above amber on its own: red is for urgent rule-based signs.
ML_TO_LEVEL = {"low": "green", "medium": "green", "high": "amber"}

DEFAULT_MESSAGES = {
    "red": "Please contact your doctor or hospital today.",
    "amber": "Please call your clinic today and mention these symptoms.",
    "green": "No warning signs found today. Keep following your recovery plan.",
    "ml_only": "Your recovery needs closer monitoring. Please keep taking your "
               "medicines and attend every follow-up.",
}


def _validate_rule(rule):
    """Return a list of problems with one rule row (empty list means fine)."""
    problems = []
    rule_type = rule["rule_type"]
    if not rule["rule_id"]:
        problems.append("rule_id is empty")
    if rule_type not in RULE_TYPES:
        problems.append(f"rule_type '{rule_type}' must be one of {RULE_TYPES}")
    if rule["level"] not in ("red", "amber"):
        problems.append(f"level '{rule['level']}' must be red or amber")
    if not rule["field"]:
        problems.append("field is empty")
    if rule_type in RULE_TYPES:
        allowed = TREND_OPERATORS if rule_type == "trend" else OPERATORS
        if rule["operator"] not in allowed:
            problems.append(f"operator '{rule['operator']}' must be one of {allowed}")
        if rule_type == "vital" and rule["field"] not in db.VITAL_COLUMNS:
            problems.append(f"field '{rule['field']}' is not a vital ({db.VITAL_COLUMNS})")
        if rule_type == "adherence" and rule["field"] not in ADHERENCE_FIELDS:
            problems.append(f"field '{rule['field']}' must be one of {ADHERENCE_FIELDS}")
        needs_number = rule_type in ("vital", "adherence") or rule["operator"] == "rise_by"
        if needs_number:
            try:
                float(rule["value"])
            except ValueError:
                problems.append(f"value '{rule['value']}' must be a number")
        if rule_type == "trend" and not (rule["days"].isdigit() and int(rule["days"]) >= 1):
            problems.append("days must be a whole number of 1 or more for a trend rule")
        if rule_type == "adherence" and rule["days"] and not rule["days"].isdigit():
            problems.append("days must be a whole number")
    return problems


def load_rules(path=None):
    """Load and check the rules CSV. Raises ValueError with a clear message."""
    if path is None:
        path = RULES_PATH if RULES_PATH.exists() else SAMPLE_RULES_PATH
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df.columns = [c.strip() for c in df.columns]
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"{Path(path).name} is missing columns: {missing}")
    rules, errors = [], []
    for i, row in df.iterrows():
        rule = {c: str(row[c]).strip() for c in df.columns}
        rule["condition"] = rule["condition"].lower()
        rule["level"] = rule["level"].lower()
        rule["rule_type"] = rule["rule_type"].lower()
        for problem in _validate_rule(rule):
            errors.append(f"row {i + 2} ({rule['rule_id'] or 'no id'}): {problem}")
        rules.append(rule)
    if errors:
        raise ValueError("Problems in rules file:\n" + "\n".join(errors))
    return rules



# ---------- Reading the patient's data as of a given time ----------

def _vitals_upto(patient_id, now):
    cutoff = now.strftime(db.TIME_FORMAT)
    return [v for v in db.get_vitals(patient_id) if v["timestamp"] <= cutoff]


def _checkins_upto(patient_id, now):
    today = now.strftime("%Y-%m-%d")
    return [c for c in db.get_checkins(patient_id) if c["date"][:10] <= today]


def _latest_vital(patient_id, field, now):
    for row in reversed(_vitals_upto(patient_id, now)):
        if row.get(field) is not None:
            return row[field]
    return None


def _daily_series(patient_id, field, now):
    """The last value recorded on each day, oldest first."""
    per_day = {}
    if field in db.VITAL_COLUMNS:
        for row in _vitals_upto(patient_id, now):
            if row.get(field) is not None:
                per_day[row["timestamp"][:10]] = row[field]
    else:
        for checkin in _checkins_upto(patient_id, now):
            try:
                per_day[checkin["date"][:10]] = float(checkin["answers"][field])
            except (KeyError, TypeError, ValueError):
                pass
    return [per_day[day] for day in sorted(per_day)]


def _plan_text(patient_id):
    """Diagnosis and procedure in lower case, used to match condition keywords."""
    row = db.get_latest_plan(patient_id)
    if not row:
        return ""
    admission = row["plan"].get("admission", {})
    return f"{admission.get('primary_diagnosis', '')} {admission.get('procedure') or ''}".lower()


# ---------- Applying the rules ----------

def _compare(actual, operator, expected):
    try:
        a, e = float(actual), float(expected)
    except (TypeError, ValueError):
        a, e = str(actual).strip().lower(), str(expected).strip().lower()
        if operator == "==":
            return a == e
        if operator == "!=":
            return a != e
        return False
    return {">=": a >= e, "<=": a <= e, ">": a > e,
            "<": a < e, "==": a == e, "!=": a != e}[operator]


def _check_rule(rule, patient_id, now):
    """Return a short reason if the rule fires, otherwise None."""
    kind, field, op = rule["rule_type"], rule["field"], rule["operator"]
    if kind == "vital":
        actual = _latest_vital(patient_id, field, now)
        if actual is not None and _compare(actual, op, rule["value"]):
            return f"{field} is {actual} (rule: {op} {rule['value']})"
    elif kind == "checkin_answer":
        checkins = _checkins_upto(patient_id, now)
        if checkins:
            actual = checkins[-1]["answers"].get(field)
            if actual is not None and _compare(actual, op, rule["value"]):
                return f"check-in answer '{field}' is {actual}"
    elif kind == "trend":
        n = int(rule["days"])
        series = _daily_series(patient_id, field, now)
        if len(series) >= n + 1:
            window = series[-(n + 1):]
            if op == "rising" and all(b > a for a, b in zip(window, window[1:])):
                return f"{field} rose {n} days in a row ({window[0]} to {window[-1]})"
            if op == "falling" and all(b < a for a, b in zip(window, window[1:])):
                return f"{field} fell {n} days in a row ({window[0]} to {window[-1]})"
            if op == "rise_by" and window[-1] - window[0] >= float(rule["value"]):
                return f"{field} rose by {round(window[-1] - window[0], 1)} over {n} days"
    elif kind == "adherence":
        days = int(rule["days"]) if rule["days"] else 7
        # Count only tasks already past the missed-after grace period.
        as_of = now - timedelta(hours=reminders.MISSED_AFTER_HOURS)
        result = reminders.adherence(patient_id, as_of, days)[field]
        if (result["due"] >= MIN_TASKS_FOR_ADHERENCE and result["percent"] is not None
                and _compare(result["percent"], op, rule["value"])):
            return f"{field} adherence is {result['percent']}% over {days} days"
    return None


def evaluate_rules(patient_id, now, rules=None):
    """Rules that fire for this patient as of 'now', red ones first."""
    rules = rules if rules is not None else load_rules()
    plan_text = _plan_text(patient_id)
    fired = []
    for rule in rules:
        if rule["condition"] not in ("", "all") and rule["condition"] not in plan_text:
            continue
        reason = _check_rule(rule, patient_id, now)
        if reason:
            fired.append({
                "rule_id": rule["rule_id"],
                "level": rule["level"],
                "reason": reason,
                "message": rule["message_to_patient"],
                "action": rule["action_for_clinician"],
            })
    fired.sort(key=lambda f: -LEVEL_ORDER[f["level"]])
    return fired



# ---------- The final assessment ----------

def _rule_text(item):
    text = f"[{item['rule_id']}] {item['reason']}"
    if item["action"]:
        text += f". Action: {item['action']}"
    return text


def _ml_text(ml):
    text = "[ML] Higher readmission risk than most patients"
    probability = ml.get("probability")
    if isinstance(probability, (int, float)):
        text += f" ({probability:.0%})"
    factors = ", ".join(str(f) for f in list(ml.get("top_factors") or [])[:3])
    if factors:
        text += f". Main factors: {factors}"
    return text


def _raise_alerts(patient_id, items):
    """items: (key, level, text). Creates alerts that are not already open."""
    open_reasons = [a["reason"] for a in db.get_alerts(patient_id, only_open=True)]
    created = 0
    for key, level, text in items:
        if any(reason.startswith(key) for reason in open_reasons):
            continue
        db.save_alert(patient_id, level, text)
        created += 1
    return created


def _patient_message(fired, final_level, ml_only):
    if final_level == "green":
        return DEFAULT_MESSAGES["green"]
    if ml_only:
        return DEFAULT_MESSAGES["ml_only"]
    top = [f for f in fired if f["level"] == final_level and f["message"]]
    message = top[0]["message"] if top else DEFAULT_MESSAGES[final_level]
    if final_level == "red" and "emergency" not in message.lower():
        message += " In an emergency, contact emergency services."
    return message


def assess(patient_id, now, rules=None, use_ml=True, extras=None):
    """Assess one patient as of 'now'. Saves a risk score and creates alerts.

    Returns a dict with final_level, rule_level, reasons, message, ml, alerts_created.
    """
    fired = evaluate_rules(patient_id, now, rules)
    rule_level = fired[0]["level"] if fired else "green"

    ml, ml_level = None, None
    plan_row = db.get_latest_plan(patient_id) if use_ml else None
    if plan_row:
        ml = ml_features.get_ml_result(plan_row["plan"], extras)
        if "error" not in ml:
            ml_level = ML_TO_LEVEL.get(str(ml.get("level")).lower(), "green")

    final_level = max([rule_level, ml_level or "green"], key=LEVEL_ORDER.get)
    ml_adds_alert = ml_level == "amber"
    ml_only = ml_adds_alert and rule_level == "green"

    reasons = [_rule_text(f) for f in fired]
    alert_items = [(f"[{f['rule_id']}]", f["level"], _rule_text(f)) for f in fired]
    if ml_adds_alert:
        reasons.append(_ml_text(ml))
        alert_items.append(("[ML]", "amber", _ml_text(ml)))

    ml_ok = ml is not None and "error" not in ml
    db.save_risk_score(
        patient_id, rule_level, final_level, reasons,
        ml_probability=ml.get("probability") if ml_ok else None,
        ml_level=ml_level,
        top_factors=[str(f) for f in (ml.get("top_factors") or [])] if ml_ok else None,
        created_time=now.strftime(db.TIME_FORMAT),
    )
    created = _raise_alerts(patient_id, alert_items)

    return {
        "patient_id": patient_id,
        "final_level": final_level,
        "rule_level": rule_level,
        "ml_level": ml_level,
        "ml": ml,
        "reasons": reasons,
        "fired_rules": fired,
        "message": _patient_message(fired, final_level, ml_only),
        "alerts_created": created,
    }



if __name__ == "__main__":
    import json
    import tempfile
    from datetime import datetime

    db.DB_PATH = Path(tempfile.mkdtemp()) / "demo.db"      # throwaway database
    db.init_db()
    with open(ROOT / "data" / "sample_plan.json", encoding="utf-8") as f:
        plan = json.load(f)
    reminders.activate_plan(plan)
    db.save_vitals("P100", "2026-11-17 08:00:00", temp_c=38.6, heart_rate=95, spo2=91)
    result = assess("P100", datetime(2026, 11, 17, 12, 0), use_ml=False)
    print("FINAL LEVEL:", result["final_level"])
    print("MESSAGE:", result["message"])
    for line in result["reasons"]:
        print(" -", line)