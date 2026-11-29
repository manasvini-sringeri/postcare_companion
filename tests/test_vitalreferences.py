"""Checks docs/vitals_reference.csv matches docs/safety_rules.csv. Run: python tests/test_vitals_reference.py"""
import csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.risk.rules_engine import load_rules

SLOTS = {"amber_low_lt": ("amber_low_rule", "lt", "amber"), "red_low_lt": ("red_low_rule", "lt", "red"),
         "amber_high_gte": ("amber_high_rule", "gte", "amber"), "red_high_gte": ("red_high_rule", "gte", "red")}
EXPECTED_COLS = ["temp_c", "heart_rate", "spo2", "systolic", "diastolic", "resp_rate", "weight_kg"]


def test_reference_matches_rules():
    rules = {r["rule_id"]: r for r in load_rules()}
    ref = list(csv.DictReader(open("docs/vitals_reference.csv", newline="")))
    assert [r["column_name"] for r in ref if r["kind"] == "measured"] == EXPECTED_COLS
    used = set()
    for r in ref:
        for thr_col, (rule_col, op, level) in SLOTS.items():
            if r[thr_col]:
                rule = rules[r[rule_col]]
                assert (rule["operator"], float(rule["threshold"]), rule["level"]) == (op, float(r[thr_col]), level), (r["column_name"], thr_col)
                assert rule["metric"].endswith(r["column_name"]) or r["column_name"] == "temp_c", r["column_name"]
                used.add(r[rule_col])
            else:
                assert not r[rule_col], (r["column_name"], rule_col)
        for rid in filter(None, r["combination_rule_ids"].split(";")):
            assert rid in rules; used.add(rid)
        assert r["review_status"] == "not_clinically_reviewed"
    vitals_rules = {i for i, x in rules.items() if x["category"] in ("vital", "vital_trend") or i == "R29"}
    assert vitals_rules - used == set(), f"rules missing from vitals_reference: {vitals_rules - used}"


if __name__ == "__main__":
    test_reference_matches_rules(); print("PASS vitals_reference matches safety_rules")