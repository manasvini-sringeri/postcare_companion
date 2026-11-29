"""Unit tests for ml_features.py and engine.py. Run from repo root: python tests/test_engine.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.risk import ml_features as mf
from src.risk.engine import RiskEngine, combine_levels, replay_simulated, EXPECTED_DEMO

T = "2026-11-29"
PLAN = {"admission": {"primary_diagnosis": "Knee replacement", "admission_date": "2026-11-20",
                      "discharge_date": "2026-11-25"},
        "patient": {"age_group": "[60-70)"}, "medications": [{"name": "A", "changed": True}, {"name": "B"}],
        "red_flags": [{"symptom": "wound discharge", "urgency": "go to emergency"},
                      {"symptom": "dizziness", "urgency": "call doctor"}]}


def day(n):
    return f"2026-11-{n:02d}"


def vit(n, **kw):
    r = {"date": day(n), "temp_c": "36.8", "heart_rate": "75", "spo2": "98", "systolic": "120",
         "diastolic": "78", "resp_rate": "15", "weight_kg": "70.0"}
    r.update({k: ("" if v is None else str(v)) for k, v in kw.items()})
    return r


def blank(n):
    return {"date": day(n), **{c: "" for c in mf.VITAL_COLS}}


class StubModel:
    def __init__(self, p): self.p = p
    def predict_proba(self, X): return [[1 - self.p, self.p]]


def run(vitals=(), checkins=(), events=(), plan=PLAN, profile="surgical", **kw):
    eng = kw.pop("eng", None) or RiskEngine()
    return eng, eng.assess("PX", kw.pop("today", T), plan, checkins, vitals, events, profile, **kw)


def ids(res): return [f["rule_id"] for f in res["fired"]]


# ---------- features ----------
def test_features():
    f = mf.discharge_features(PLAN)
    assert f["length_of_stay"] == 5 and f["num_medications"] == 2 and f["medication_change"] is True
    assert f["primary_diagnosis_group"] == "musculoskeletal" and f["age_group"] == "[60-70)"
    assert "prior_visits" in mf.missing_features(f)
    assert mf.diagnosis_group("Diabetic foot infection") == "diabetes"
    assert mf.diagnosis_group("Heart failure") == "circulatory"
    assert mf.normalize_plan(PLAN)["red_flags"][0] == {"symptom": "wound_discharge", "urgency": "emergency"}
    assert mf.moving_average([1] * 6) == [] and mf.moving_average(list(range(1, 9))) == [4.0, 5.0]


def test_context_derived_fields():
    vit_rows = [vit(26, weight_kg=70.0), vit(27), vit(28, weight_kg=71.0), vit(29, weight_kg=72.4)]
    ctx = mf.build_context(vitals=vit_rows, today=T)
    assert ctx["vitals"]["weight_change_3d_kg"] == 2.4 and ctx["vitals"]["missed_reading_streak_days"] == 0
    ctx = mf.build_context(vitals=[vit(26), blank(27), blank(28), blank(29)], today=T)
    assert ctx["vitals"]["missed_reading_streak_days"] == 3 and ctx["vitals"]["spo2"] is None
    assert mf.build_context(today=T)["vitals"]["missed_reading_streak_days"] == 0   # no vitals tracked
    ctx = mf.build_context(checkins=[{"date": T, "temperature": None}], vitals=[vit(29, temp_c=37.9)], today=T)
    assert ctx["checkin"]["temperature"] == 37.9


# ---------- rule types through the engine ----------
def test_vital_rules():
    _, r = run([vit(29, spo2=88)])
    assert r["final_level"] == "red" and "R19" in ids(r) and "R20" not in ids(r)
    _, r = run([vit(29, heart_rate=110)])
    assert r["final_level"] == "amber" and ids(r) == ["R24"]


def test_checkin_symptom_rules():
    _, r = run(checkins=[{"date": T, "symptoms": {"breathlessness": "severe"}}])
    assert r["final_level"] == "red" and "R02" in ids(r)
    _, r = run(checkins=[{"date": T, "symptoms": {"feeling_feverish": "yes"}}])
    assert ids(r) == ["R10"] and r["final_level"] == "amber"


def test_discharge_red_flag_rules_with_reason():
    _, r = run(checkins=[{"date": T, "symptoms": {"wound_discharge": "yes"}}])
    assert "R01" in ids(r) and r["final_level"] == "red"
    assert "wound_discharge" in next(f for f in r["fired"] if f["rule_id"] == "R01")["reason"]
    _, r = run(checkins=[{"date": T, "symptoms": {"dizziness": "yes"}}])
    assert ids(r) == ["R07"] and r["final_level"] == "amber"


def test_combination_rule():
    _, r = run([vit(29, temp_c=38.6)], [{"date": T, "symptoms": {"wound_discharge": "yes"}}])
    assert "R06" in ids(r) and "R09" not in ids(r) and r["final_level"] == "red"
    _, r = run([vit(29, temp_c=38.6)], [{"date": T, "symptoms": {"wound_discharge": "yes"}}], profile="heart_failure")
    assert "R06" not in ids(r) and "R09" in ids(r)


def test_trend_rules():
    cis = [{"date": day(n), "pain_score": p, "symptoms": {}} for n, p in zip((27, 28, 29), (3, 5, 7))]
    _, r = run(checkins=cis)
    assert "R08" in ids(r)
    cis = [{"date": day(n), "pain_score": p, "symptoms": {}} for n, p in zip(range(16, 30), [2,2,2,3,3,3,4,4,4,5,5,5,6,6])]
    _, r = run(checkins=cis)
    assert "R14" in ids(r)
    cis = [{"date": day(n), "pain_score": 2, "symptoms": {}} for n in range(16, 22)]   # <7 days: no MA trend
    assert "R14" not in ids(run(checkins=cis)[1])


def test_adherence_rules():
    ev = [{"type": "medication", "status": "missed", "critical": True, "due_time": f"{T}T08:00"},
          {"type": "medication", "status": "missed", "critical": True, "due_time": f"{T}T20:00"}]
    _, r = run(events=ev)
    assert "R11" in ids(r) and r["final_level"] == "amber"
    ev = [{"type": "medication", "status": s, "due_time": f"{day(n)}T08:00"}
          for n in (28, 29) for s in ("done", "missed", "missed")]
    _, r = run(events=ev)
    assert "R13" in ids(r)
    _, r = run(events=[{"type": "follow_up", "status": "missed", "due_time": f"{day(28)}T10:00"}])
    assert "R12" in ids(r)


def test_missed_readings_rule():
    _, r = run([vit(27), blank(28), blank(29)])
    assert ids(r) == ["R29"]
    _, r = run([vit(27), vit(28), blank(29)])
    assert ids(r) == []


def test_weight_rule_heart_failure_only():
    rows = [vit(26, weight_kg=80), vit(29, weight_kg=82.5)]
    assert "R28" in ids(run(rows, profile="heart_failure")[1])
    assert "R28" not in ids(run(rows, profile="surgical")[1])


# ---------- ML integration ----------
def test_combine_levels_caps_ml():
    assert combine_levels("green", "red") == "amber"
    assert combine_levels("green", "amber") == "amber"
    assert combine_levels("red", "amber") == "red" and combine_levels("green", "green") == "green"


def test_ml_alone_never_red():
    for s in (0.05, 0.2, 0.5, 0.99):
        _, r = run(ml_score=s)
        assert r["final_level"] != "red", s
    _, r = run(ml_score=0.2)
    assert r["final_level"] == "amber" and r["explanation"]["ml_only"] and r["alerts_created"] == []
    _, r = run(ml_score=0.5)
    assert r["final_level"] == "amber" and r["alerts_created"] == ["R18"]
    _, r = run(ml_score=0.05)
    assert r["final_level"] == "green"


def test_ml_does_not_hide_red_rule():
    _, r = run([vit(29, spo2=85)], ml_score=0.01)
    assert r["final_level"] == "red"
    _, r = run([vit(29, spo2=85)], ml_score=0.9)
    assert r["final_level"] == "red" and not r["explanation"]["ml_only"]


def test_model_object_used_and_factors_saved():
    eng = RiskEngine(model=StubModel(0.4))
    _, r = run(eng=eng, ml_top_factors=["length_of_stay", "num_medications", "age_group"])
    assert r["ml_score"] == 0.4 and r["final_level"] == "amber"
    row = eng.latest_score("PX")
    assert row["ml_score"] == 0.4 and "length_of_stay" in row["explanation"]
    _, r = run()                       # no model -> rules only
    assert r["ml_score"] is None and r["final_level"] == "green"


# ---------- saving and alerts ----------
def test_alert_dedup_and_ack():
    eng = RiskEngine()
    bad = [vit(29, spo2=85)]
    _, a = run(bad, eng=eng)
    assert a["alerts_created"] and not a["alerts_updated"]
    _, b = run(bad, eng=eng)                                  # same day again
    assert not b["alerts_created"] and b["alerts_updated"]
    assert len(eng.open_alerts("PX")) == len(a["alerts_created"])
    nxt = {**vit(29, spo2=85), "date": "2026-11-30"}
    _, c = run([vit(29, spo2=85), nxt], eng=eng, today="2026-11-30")   # next day, still low
    assert "R19" in ids(c) and not c["alerts_created"] and "R19" in c["alerts_updated"]
    alert = next(a for a in eng.open_alerts("PX") if a["rule_id"] == "R19")
    assert alert["times_seen"] == 3 and alert["first_date"] == T
    eng.acknowledge(alert["alert_id"])
    dec = {**vit(29, spo2=85), "date": "2026-12-01"}
    _, d = run([dec], eng=eng, today="2026-12-01")
    assert "R19" in d["alerts_created"]                       # fires again after acknowledgement


def test_risk_score_saved_once_per_day():
    eng = RiskEngine()
    run([vit(29)], eng=eng); run([vit(29, spo2=85)], eng=eng)
    n = eng.db.execute("SELECT COUNT(*) FROM risk_scores WHERE patient_id='PX' AND date=?", (T,)).fetchone()[0]
    assert n == 1 and eng.latest_score("PX")["final_level"] == "red"


def test_alert_only_for_alerting_rules():
    _, r = run(ml_score=0.2)          # R17 has no create_alert action
    assert r["alerts_created"] == []


# ---------- simulated patients ----------
def test_simulated_patients_levels():
    eng = RiskEngine()
    res = replay_simulated(eng)
    for pid, expected in EXPECTED_DEMO.items():
        assert res[pid]["pattern"] == expected, (pid, res[pid]["pattern"])
    assert res["P01"]["open_alerts"] == res["P05"]["open_alerts"] == res["P06"]["open_alerts"] == 0
    p3 = {a["rule_id"] for a in eng.open_alerts("P03")}
    assert {"R19", "R21", "R23", "R26"} <= p3
    assert all(a["reason"] for a in eng.open_alerts())


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t(); print("PASS", t.__name__)
    print(f"{len(tests)} tests passed")