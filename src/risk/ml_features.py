"""Feature building for the risk engine.

Two jobs:
1. discharge_features(plan): static features for the readmission ML model (known at discharge).
2. build_context(...): turns plan + check-ins + vitals + events into the flat context that
   the safety rules in docs/safety_rules.csv read (vitals.*, checkin.*, events.*, ma7.*).
"""
import datetime as dt

# PLACEHOLDER: replace with the exact feature list saved with the trained model (Day 4).
MODEL_FEATURES = ["age_group", "admission_type", "length_of_stay", "num_medications",
                  "num_lab_procedures", "num_diagnoses", "prior_visits",
                  "discharge_disposition", "primary_diagnosis_group", "medication_change"]
VITAL_COLS = ["temp_c", "heart_rate", "spo2", "systolic", "diastolic", "resp_rate", "weight_kg"]
NEGATIVE = {"", "none", "no", "false", "0", "null", "not_measured"}

DIAGNOSIS_KEYWORDS = [  # first match wins; coarse grouping, placeholder
    ("diabetes", ["diabet"]),
    ("circulatory", ["heart", "cardiac", "hypertens", "angina", "myocard"]),
    ("respiratory", ["pneumonia", "copd", "asthma", "bronch", "respiratory"]),
    ("digestive", ["appendic", "bowel", "gastro", "hernia", "cholecyst", "liver"]),
    ("musculoskeletal", ["knee", "hip", "arthroplasty", "replacement", "fracture", "spine"]),
]


def _date(s):
    return dt.date.fromisoformat(str(s)[:10])


def _num(v):
    try:
        return None if v in (None, "") else float(v)
    except (TypeError, ValueError):
        return None


def is_positive(v):
    """True when a check-in answer means 'present' (yes / true / mild / severe ...)."""
    return v is not None and str(v).strip().lower() not in NEGATIVE


def norm_answer(v):
    """Check-in yes/no answers -> 'true'/'false' (the safety rules compare against 'true')."""
    t = str(v).strip().lower() if v is not None else None
    return {"yes": "true", "y": "true", "true": "true", "1": "true",
            "no": "false", "n": "false", "false": "false", "0": "false"}.get(t, v)


def age_group(age):
    if age is None:
        return None
    lo = int(age) // 10 * 10
    return f"[{lo}-{lo + 10})"


def diagnosis_group(text):
    t = (text or "").lower()
    for group, words in DIAGNOSIS_KEYWORDS:
        if any(w in t for w in words):
            return group
    return "other" if t else None


def normalize_plan(plan):
    """Normalise red flags to {'symptom': snake_case, 'urgency': 'emergency'|'call_doctor'}."""
    out = []
    for f in (plan or {}).get("red_flags", []) or []:
        u = str(f.get("urgency", "")).lower().replace(" ", "_").replace("-", "_")
        u = "emergency" if "emergency" in u else ("call_doctor" if "call" in u else u)
        s = str(f.get("symptom", f.get("warning_symptom", ""))).strip().lower().replace(" ", "_")
        out.append({"symptom": s, "urgency": u})
    return {**(plan or {}), "red_flags": out}


def discharge_features(plan):
    """Static ML features from the structured plan. Unknown values stay None (the model pipeline imputes)."""
    plan = plan or {}
    adm, pat, meds = plan.get("admission", {}), plan.get("patient", {}), plan.get("medications", []) or []
    los = None
    if adm.get("admission_date") and adm.get("discharge_date"):
        los = (_date(adm["discharge_date"]) - _date(adm["admission_date"])).days
    dx = adm.get("diagnoses")
    return {
        "age_group": pat.get("age_group"),
        "admission_type": adm.get("admission_type"),
        "length_of_stay": los,
        "num_medications": len(meds) if meds else None,
        "num_lab_procedures": adm.get("num_lab_procedures"),
        "num_diagnoses": len(dx) if dx else None,
        "prior_visits": pat.get("prior_visits_12m"),
        "discharge_disposition": adm.get("discharge_disposition", "home"),
        "primary_diagnosis_group": diagnosis_group(adm.get("primary_diagnosis")),
        "medication_change": any(m.get("changed") for m in meds) if meds else None,
    }


def missing_features(features):
    return [k for k in MODEL_FEATURES if features.get(k) is None]


def predict_ml_score(model, features):
    """Probability of 30-day readmission from a fitted model/pipeline, or None if no model."""
    if model is None:
        return None
    row = {k: features.get(k) for k in MODEL_FEATURES}
    try:
        import pandas as pd
        X = pd.DataFrame([row])[MODEL_FEATURES]
    except ImportError:
        X = [[row[k] for k in MODEL_FEATURES]]
    return float(model.predict_proba(X)[0][1])


def moving_average(values, window=7):
    """Full-window rolling means only (no trend before `window` days exist)."""
    v = [x for x in values if x is not None]
    return [sum(v[i - window + 1:i + 1]) / window for i in range(window - 1, len(v))]


def _vital_rows(vitals, today):
    by_date = {}
    for r in vitals or []:
        d = _date(r["date"])
        if d <= today:
            vals = {c: _num(r.get(c)) for c in VITAL_COLS}
            by_date[d] = vals if any(x is not None for x in vals.values()) else None
    return by_date


def _vitals_context(vitals, today):
    by_date = _vital_rows(vitals, today)
    cur = by_date.get(today) or {c: None for c in VITAL_COLS}
    wc = None
    past = by_date.get(today - dt.timedelta(days=3))
    if cur["weight_kg"] is not None and past and past["weight_kg"] is not None:
        wc = round(cur["weight_kg"] - past["weight_kg"], 2)
    streak = 0
    if by_date:
        first, d = min(by_date), today
        while d >= first and by_date.get(d) is None:
            streak += 1
            d -= dt.timedelta(days=1)
    return {**cur, "weight_change_3d_kg": wc, "missed_reading_streak_days": streak}


def _events_context(events, today):
    ev = [e for e in events or [] if _date(e["due_time"]) <= today]
    by_day = {}
    for e in ev:
        if e.get("status") in ("done", "missed"):
            by_day.setdefault(_date(e["due_time"]), []).append(e["status"] == "done")
    daily = [100.0 * sum(v) / len(v) for _, v in sorted(by_day.items())]
    since = today - dt.timedelta(days=1)
    missed_crit = sum(1 for e in ev if e.get("type") == "medication" and e.get("critical")
                      and e.get("status") == "missed" and _date(e["due_time"]) >= since)
    return {"missed_critical_medicines": missed_crit,
            "follow_up_missed": any(e.get("type") == "follow_up" and e.get("status") == "missed" for e in ev),
            "adherence_pct_daily_series": daily[-7:]}, daily


def build_context(checkins=(), vitals=(), events=(), today=None, ml_score=None):
    """Flat context for the rules engine. `today` is an ISO date string."""
    today = _date(today)
    cis = sorted((c for c in checkins or [] if _date(c["date"]) <= today), key=lambda c: c["date"])
    cur = next((c for c in reversed(cis) if _date(c["date"]) == today), {})
    pain = [_num(c.get("pain_score")) for c in cis]
    pain = [p for p in pain if p is not None]
    sym_counts = [sum(is_positive(v) for v in (c.get("symptoms") or {}).values()) for c in cis]
    v = _vitals_context(vitals, today)
    ev, daily_adh = _events_context(events, today)
    temp = _num(cur.get("temperature"))
    return {
        "checkin": {"temperature": temp if temp is not None else v["temp_c"],
                    "pain_score_series": pain[-7:],
                    "symptoms": {k: norm_answer(x) for k, x in (cur.get("symptoms") or {}).items()}},
        "vitals": v,
        "events": ev,
        "ma7": {"pain_score_series": moving_average(pain)[-7:],
                "symptom_count_series": moving_average(sym_counts)[-7:],
                "adherence_pct_series": moving_average(daily_adh)[-7:]},
        "risk_scores": {"ml_score": ml_score},
    }