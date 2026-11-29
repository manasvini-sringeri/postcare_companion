"""Replays data/processed/simulated_vitals.csv through the safety rules and checks the intended stories.
Run from repo root: python tests/test_demo_stories.py"""
import csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.risk.rules_engine import load_rules, evaluate

RULES = load_rules()
VITALS = ["temp_c", "heart_rate", "spo2", "systolic", "diastolic", "resp_rate", "weight_kg"]
PROFILE = {"P01": "surgical", "P02": "heart_failure", "P03": "surgical",
           "P04": "pneumonia", "P05": "orthopaedic", "P06": "diabetic_foot"}


def load():
    pts = {}
    for r in csv.DictReader(open("data/processed/simulated_vitals.csv", newline="")):
        pts.setdefault(r["patient_id"], []).append(r)
    return pts


def replay(pid, rows):
    """Return {day: (level, fired_rule_ids)}."""
    res, streak = {}, 0
    for i, r in enumerate(rows):
        missed = all(r[c] == "" for c in VITALS)
        streak = streak + 1 if missed else 0
        v = {c: (float(r[c]) if r[c] != "" else None) for c in VITALS}
        wc = None
        if i >= 3 and v["weight_kg"] is not None and rows[i - 3]["weight_kg"] != "":
            wc = round(v["weight_kg"] - float(rows[i - 3]["weight_kg"]), 2)
        ctx = {"checkin": {"temperature": v["temp_c"]},
               "vitals": {**{k: v[k] for k in VITALS}, "weight_change_3d_kg": wc,
                          "missed_reading_streak_days": streak}}
        res[int(r["day"])] = evaluate(RULES, ctx, {}, (PROFILE[pid],))
    return res


def test_format_and_columns():
    with open("data/processed/simulated_vitals.csv", newline="") as f:
        header = next(csv.reader(f))
    assert header == ["patient_id", "day", "date"] + VITALS
    pts = load()
    assert len(pts) == 6 and all(len(v) == 14 for v in pts.values())
    ref = {r["column_name"]: r for r in csv.DictReader(open("docs/vitals_reference.csv"))}
    for rows in pts.values():
        for r in rows:
            for c in VITALS:
                if r[c] != "":
                    assert float(ref[c]["plausible_min"]) <= float(r[c]) <= float(ref[c]["plausible_max"]), (r, c)


def test_stories():
    out = {p: replay(p, rows) for p, rows in load().items()}
    lv = lambda p: [out[p][d][0] for d in range(1, 15)]
    for p in ("P01", "P05", "P06"):                      # stable / benign blip / scattered misses
        assert lv(p) == ["green"] * 14, (p, lv(p), out[p])
    p2 = lv("P02")                                        # slow worsening: amber, never red
    assert "red" not in p2 and p2[0] == "green" and p2[-1] == "amber"
    first_amber = p2.index("amber") + 1
    assert 7 <= first_amber <= 12, first_amber
    assert all(x == "amber" for x in p2[first_amber - 1:])
    assert any("R28" in out["P02"][d][1] for d in range(1, 15))
    p3 = lv("P03")                                        # sudden drop
    assert p3[:9] == ["green"] * 9 and p3[9] == "red" and p3[10] == "red"
    assert p3[11] == "amber" and p3[12:] == ["green", "green"]
    p4 = lv("P04")                                        # missed readings days 6-9
    assert p4[:6] == ["green"] * 6 and p4[6:9] == ["amber"] * 3 and p4[9:] == ["green"] * 5
    assert all(out["P04"][d][1] == ["R29"] for d in (7, 8, 9))
    return out


if __name__ == "__main__":
    test_format_and_columns(); print("PASS format/columns/plausible ranges")
    out = test_stories(); print("PASS demo stories")
    for p in sorted(out):
        print(p, "".join({"green": "G", "amber": "A", "red": "R"}[out[p][d][0]] for d in range(1, 15)))
