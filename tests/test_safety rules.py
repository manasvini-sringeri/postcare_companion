"""Run from repo root: python tests/test_safety_rules.py   (or pytest)"""
import csv, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.risk.rules_engine import load_rules, evaluate, OPERATORS, LEVEL_ORDER

RULES = load_rules()
PLAN = {"red_flags": [{"symptom": "leg_swelling", "urgency": "emergency"},
                      {"symptom": "dizziness", "urgency": "call_doctor"}]}
BASE = {"checkin": {"pain_score_series": [2, 2, 2], "temperature": 36.8, "symptoms": {}},
        "events": {"missed_critical_medicines": 0, "follow_up_missed": False,
                   "adherence_pct_daily_series": [90, 90]},
        "ma7": {"pain_score_series": [2, 2], "symptom_count_series": [1, 1], "adherence_pct_series": [90, 90]},
        "risk_scores": {"ml_score": 0.05}}

def make(**over):
    import copy
    c = copy.deepcopy(BASE)
    for path, v in over.items():
        cur = c
        keys = path.split("__")
        for k in keys[:-1]:
            cur = cur.setdefault(k, {})
        cur[keys[-1]] = v
    return c

# rule_id -> (context that must fire it, profile)
POSITIVE = {
 "R01": make(checkin__symptoms={"leg_swelling": "yes"}),
 "R02": make(checkin__symptoms={"breathlessness": "severe"}),
 "R03": make(checkin__symptoms={"chest_pain": "yes"} ) ,
 "R04": make(checkin__symptoms={"bleeding": "heavy"}),
 "R05": make(checkin__symptoms={"fainting": "true"}),
 "R06": make(checkin__temperature=38.5, checkin__symptoms={"wound_discharge": "true"}),
 "R07": make(checkin__symptoms={"dizziness": "yes"}),
 "R08": make(checkin__pain_score_series=[3, 4, 6]),
 "R09": make(checkin__temperature=38.2),
 "R10": make(checkin__temperature=None, checkin__symptoms={"feeling_feverish": "true"}),
 "R11": make(events__missed_critical_medicines=2),
 "R12": make(events__follow_up_missed=True),
 "R13": make(events__adherence_pct_daily_series=[80, 50, 40]),
 "R14": make(ma7__pain_score_series=[2, 3, 4]),
 "R15": make(ma7__symptom_count_series=[1, 2, 3]),
 "R16": make(ma7__adherence_pct_series=[90, 70]),
 "R17": make(risk_scores__ml_score=0.2),
 "R18": make(risk_scores__ml_score=0.5),
}
POSITIVE.update({
 "R19": make(vitals__spo2=88), "R20": make(vitals__spo2=92),
 "R21": make(vitals__systolic=85), "R22": make(vitals__systolic=95),
 "R23": make(vitals__heart_rate=135), "R24": make(vitals__heart_rate=110),
 "R25": make(vitals__heart_rate=45), "R26": make(vitals__resp_rate=26),
 "R27": make(vitals__resp_rate=22), "R28": make(vitals__weight_change_3d_kg=2.3),
 "R29": make(vitals__missed_reading_streak_days=2),
})
PROFILES = {"R28": ("heart_failure",)}
POSITIVE["R03"]["checkin"]["symptoms"]["chest_pain"] = "true"
PROFILE = ("surgical",)

def test_rules_load_and_valid():
    ids = [r["rule_id"] for r in RULES]
    assert len(ids) == len(set(ids))
    for r in RULES:
        assert r["level"] in LEVEL_ORDER and r["operator"] in OPERATORS
        assert r["clinician_review_status"] == "not_clinically_reviewed"

def test_every_rule_fires():
    for rid in sorted(POSITIVE):
        level, fired = evaluate(RULES, POSITIVE[rid], PLAN, PROFILES.get(rid, PROFILE))
        assert rid in fired, f"{rid} did not fire (fired: {fired})"
        expected = next(r["level"] for r in RULES if r["rule_id"] == rid)
        assert LEVEL_ORDER[level] >= LEVEL_ORDER[expected]

def test_every_non_default_rule_is_tested():
    assert {r["rule_id"] for r in RULES if r["operator"] != "default"} == set(POSITIVE)

def test_green_baseline():
    assert evaluate(RULES, BASE, PLAN, PROFILE) == ("green", [])

def test_pain_not_strictly_increasing_does_not_fire():
    assert "R08" not in evaluate(RULES, make(checkin__pain_score_series=[3, 3, 4]), PLAN, PROFILE)[1]

def test_r09_suppressed_when_r06_fires():
    _, fired = evaluate(RULES, POSITIVE["R06"], PLAN, PROFILE)
    assert "R06" in fired and "R09" not in fired

def test_wound_rule_skipped_for_non_surgical_profile():
    assert "R06" not in evaluate(RULES, POSITIVE["R06"], PLAN, ("heart_failure",))[1]

def test_vitals_amber_suppressed_when_red_fires():
    _, fired = evaluate(RULES, make(vitals__spo2=85), PLAN, PROFILE)
    assert "R19" in fired and "R20" not in fired

def test_weight_rule_only_for_heart_failure():
    ctx = make(vitals__weight_change_3d_kg=3.0)
    assert "R28" not in evaluate(RULES, ctx, PLAN, PROFILE)[1]

def test_final_level_is_highest():
    ctx = make(risk_scores__ml_score=0.5, checkin__symptoms={"chest_pain": "true"})
    assert evaluate(RULES, ctx, PLAN, PROFILE)[0] == "red"

def test_question_ids_match_between_files():
    qs = list(csv.DictReader(open("docs/checkin_questions.csv", encoding="utf-8")))
    qids = {q["question_id"] for q in qs}
    from_rules = {}
    for r in RULES:
        for q in filter(None, r["question_ids"].split(";")):
            assert q in qids, f"{r['rule_id']} references unknown {q}"
            from_rules.setdefault(q, set()).add(r["rule_id"])
    rule_ids = {r["rule_id"] for r in RULES}
    for q in qs:
        linked = set(filter(None, q["linked_rule_ids"].split(";")))
        assert linked <= rule_ids
        assert linked == from_rules.get(q["question_id"], set()), q["question_id"]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"{len(tests)} tests passed; {len(POSITIVE)} rules fired on test input")