import sys
import types
from datetime import datetime

import pytest

import db
import engine
import ml_features
import reminders

NOW = datetime(2026, 11, 20, 12, 0)

RULES_CSV = """rule_id,condition,rule_type,field,operator,value,days,level,message_to_patient,action_for_clinician,source_link,reviewed_by,review_date
T01,all,vital,temp_c,>=,38.0,,amber,High temperature,Call patient,,test,
T02,all,vital,spo2,<,92,,red,Very low oxygen,Urgent call,,test,
T03,all,checkin_answer,chest_pain,==,yes,,red,Chest pain,Urgent call,,test,
T04,all,trend,pain,rising,,3,amber,Pain rising,Call patient,,test,
T05,all,adherence,medicine,<,60,2,amber,Missed medicines,Call patient,,test,
T06,heart failure,trend,weight_kg,rise_by,2,3,amber,Weight gain,Call patient,,test,
"""

ADHERENCE_PLAN = {
    "patient": {"patient_id": "P300"},
    "admission": {"primary_diagnosis": "Test condition", "discharge_date": "2026-11-15"},
    "medications": [{"name": "Paracetamol", "dose": "500 mg", "frequency_per_day": 3,
                     "as_needed": False, "duration_days": 5, "ongoing": False,
                     "timing": None}],
    "follow_ups": [], "pending_investigations": [], "rehab": [],
    "restrictions": [], "red_flags": [],
}


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    db.init_db()


@pytest.fixture
def rules(tmp_path):
    path = tmp_path / "rules.csv"
    path.write_text(RULES_CSV, encoding="utf-8")
    return engine.load_rules(path)


def ids(fired):
    return [f["rule_id"] for f in fired]


def add_checkins(patient_id, pain_values, first_day=17):
    for i, pain in enumerate(pain_values):
        db.save_checkin(patient_id, f"2026-11-{first_day + i}", {"pain": pain})


def save_plan_for(patient_id, diagnosis="Test condition"):
    db.save_patient(patient_id)
    db.save_plan(patient_id, {"admission": {"primary_diagnosis": diagnosis,
                                            "discharge_date": "2026-11-15"}})


# ---------- Rules file ----------

def test_sample_rules_load():
    assert len(engine.load_rules(engine.SAMPLE_RULES_PATH)) == 13


def test_invalid_rule_file_gives_clear_error(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text(
        "rule_id,condition,rule_type,field,operator,value,days,level,"
        "message_to_patient,action_for_clinician\n"
        "X1,all,banana,temp_c,>=,38,,amber,msg,act\n", encoding="utf-8")
    with pytest.raises(ValueError, match="rule_type"):
        engine.load_rules(path)


# ---------- Rule types ----------

def test_vital_rule(rules):
    db.save_vitals("P300", "2026-11-20 08:00:00", temp_c=38.4)
    db.save_vitals("P301", "2026-11-20 08:00:00", temp_c=36.9)
    fired = engine.evaluate_rules("P300", NOW, rules)
    assert ids(fired) == ["T01"]
    assert fired[0]["level"] == "amber"
    assert "38.4" in fired[0]["reason"]
    assert engine.evaluate_rules("P301", NOW, rules) == []


def test_red_rules_come_first(rules):
    db.save_vitals("P300", "2026-11-20 08:00:00", temp_c=38.4, spo2=90)
    assert ids(engine.evaluate_rules("P300", NOW, rules)) == ["T02", "T01"]


def test_future_readings_are_ignored(rules):
    db.save_vitals("P300", "2026-11-21 08:00:00", temp_c=39.0)
    assert engine.evaluate_rules("P300", NOW, rules) == []


def test_checkin_answer_rule(rules):
    db.save_checkin("P300", "2026-11-20", {"chest_pain": "Yes"})
    db.save_checkin("P301", "2026-11-20", {"chest_pain": "no"})
    assert ids(engine.evaluate_rules("P300", NOW, rules)) == ["T03"]
    assert engine.evaluate_rules("P301", NOW, rules) == []


def test_pain_trend_rule(rules):
    add_checkins("P300", [2, 3, 4, 5])
    add_checkins("P301", [2, 3, 3, 5])
    assert "T04" in ids(engine.evaluate_rules("P300", NOW, rules))
    assert "T04" not in ids(engine.evaluate_rules("P301", NOW, rules))


def test_condition_rule_only_applies_to_matching_condition(rules):
    for patient_id, diagnosis in (("P300", "Heart failure"), ("P301", "Knee replacement")):
        save_plan_for(patient_id, diagnosis)
        for i, kg in enumerate([70.0, 70.5, 71.2, 72.5]):
            db.save_vitals(patient_id, f"2026-11-{17 + i} 08:00:00", weight_kg=kg)
    assert "T06" in ids(engine.evaluate_rules("P300", NOW, rules))
    assert "T06" not in ids(engine.evaluate_rules("P301", NOW, rules))


def test_adherence_rule(rules):
    reminders.activate_plan(ADHERENCE_PLAN)
    assert "T05" in ids(engine.evaluate_rules("P300", NOW, rules))
    for event in db.get_events("P300"):
        if event["type"] == "medicine":
            reminders.mark_done(event["event_id"], NOW)
    assert "T05" not in ids(engine.evaluate_rules("P300", NOW, rules))


def test_no_tasks_means_no_adherence_alert(rules):
    assert "T05" not in ids(engine.evaluate_rules("P300", NOW, rules))


# ---------- Final assessment ----------

def test_assess_saves_score_and_creates_alert_once(rules):
    db.save_vitals("P300", "2026-11-20 08:00:00", temp_c=38.5)
    result = engine.assess("P300", NOW, rules=rules, use_ml=False)
    assert result["final_level"] == "amber"
    assert len(db.get_alerts("P300", only_open=True)) == 1
    assert db.get_latest_risk("P300")["final_level"] == "amber"
    engine.assess("P300", NOW, rules=rules, use_ml=False)
    assert len(db.get_alerts("P300", only_open=True)) == 1      # no duplicate alert
    assert len(db.get_risk_history("P300")) == 2


def test_green_when_nothing_fires(rules):
    db.save_vitals("P300", "2026-11-20 08:00:00", temp_c=36.8, spo2=97)
    result = engine.assess("P300", NOW, rules=rules, use_ml=False)
    assert result["final_level"] == "green"
    assert result["reasons"] == []
    assert db.get_alerts("P300") == []
    assert "No warning signs" in result["message"]


def test_red_message_mentions_emergency(rules):
    db.save_vitals("P300", "2026-11-20 08:00:00", spo2=90)
    result = engine.assess("P300", NOW, rules=rules, use_ml=False)
    assert result["final_level"] == "red"
    assert "emergency" in result["message"].lower()


# ---------- ML part ----------

def test_ml_error_does_not_break_assessment(rules, monkeypatch):
    save_plan_for("P300")
    monkeypatch.setattr(ml_features, "get_ml_result", lambda plan, extras=None: {"error": "model missing"})
    result = engine.assess("P300", NOW, rules=rules)
    assert result["final_level"] == "green"
    assert result["ml"]["error"] == "model missing"


@pytest.mark.parametrize("ml_level, expected", [("low", "green"), ("medium", "green"), ("high", "amber")])
def test_ml_level_mapping(rules, monkeypatch, ml_level, expected):
    save_plan_for("P300")
    monkeypatch.setattr(ml_features, "get_ml_result",
                        lambda plan, extras=None: {"probability": 0.4, "level": ml_level, "top_factors": []})
    assert engine.assess("P300", NOW, rules=rules)["final_level"] == expected


def test_high_ml_risk_gives_amber_alert_never_red(rules, monkeypatch):
    save_plan_for("P300")
    monkeypatch.setattr(ml_features, "get_ml_result", lambda plan, extras=None: {
        "probability": 0.42, "level": "high", "top_factors": ["length_of_stay", "num_medications"]})
    result = engine.assess("P300", NOW, rules=rules)
    assert result["final_level"] == "amber"
    assert any("[ML]" in reason for reason in result["reasons"])
    alerts = db.get_alerts("P300", only_open=True)
    assert len(alerts) == 1 and alerts[0]["reason"].startswith("[ML]")
    assert db.get_latest_risk("P300")["ml_probability"] == 0.42


def test_build_and_align_features():
    plan = {"patient": {"age_group": "60-70", "sex": "F"},
            "admission": {"primary_diagnosis": "X", "admission_date": "2026-11-10",
                          "discharge_date": "2026-11-15"},
            "medications": [{}, {}, {}], "follow_ups": []}
    features = ml_features.build_features(plan)
    assert features["length_of_stay"] == 5 and features["num_medications"] == 3
    aligned, missing = ml_features.align_features(
        features, ["time_in_hospital", "num_medications", "num_lab_procedures"],
        aliases={"time_in_hospital": "length_of_stay"})
    assert aligned == {"time_in_hospital": 5, "num_medications": 3, "num_lab_procedures": None}
    assert missing == ["num_lab_procedures"]


def test_load_feature_names_accepts_list_or_dict(tmp_path):
    (tmp_path / "a.json").write_text('["x", "y"]', encoding="utf-8")
    (tmp_path / "b.json").write_text('{"features": ["x", "y"]}', encoding="utf-8")
    assert ml_features.load_feature_names(tmp_path / "a.json") == ["x", "y"]
    assert ml_features.load_feature_names(tmp_path / "b.json") == ["x", "y"]
    assert ml_features.load_feature_names(tmp_path / "none.json") is None


def test_model_skipped_when_too_many_inputs_missing(monkeypatch):
    fake = types.ModuleType("ml_score")
    fake.predict_risk = lambda features: {"probability": 0.1, "level": "low", "top_factors": []}
    monkeypatch.setitem(sys.modules, "ml_score", fake)
    plan = {"patient": {}, "admission": {}, "medications": [{}]}

    monkeypatch.setattr(ml_features, "load_feature_names", lambda path=None: ["a", "b", "c"])
    assert "error" in ml_features.get_ml_result(plan)

    monkeypatch.setattr(ml_features, "load_feature_names", lambda path=None: ["num_medications", "b"])
    result = ml_features.get_ml_result(plan)
    assert result["missing_inputs"] == ["b"] and "error" not in result