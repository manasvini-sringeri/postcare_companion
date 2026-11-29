"""Generates data/simulated_vitals.csv: six synthetic patients, 14 days. Fixed seed.
Run from repo root: python src/risk/simulate_vitals.py
Stories: P01 stable | P02 slow worsening (heart failure) | P03 sudden drop |
         P04 missed readings (days 6-9) | P05 stable with one benign blip | P06 scattered single misses.
"""
import csv, datetime, random

START = datetime.date(2026, 11, 16)   # synthetic dates
DAYS = 14
VITALS = ["temp_c", "heart_rate", "spo2", "systolic", "diastolic", "resp_rate", "weight_kg"]


def clip(x, lo, hi):
    return max(lo, min(hi, x))


def stable_day(rng, hr=74, sys_=118, dia=76, temp=36.7, rr=15, wt=68.0):
    return {"temp_c": temp + rng.gauss(0, 0.15), "heart_rate": hr + rng.gauss(0, 3),
            "spo2": clip(98 + rng.gauss(0, 0.5), 96, 100), "systolic": sys_ + rng.gauss(0, 4),
            "diastolic": dia + rng.gauss(0, 3), "resp_rate": rr + rng.gauss(0, 0.8),
            "weight_kg": wt + rng.gauss(0, 0.2)}


def fmt(d):
    if d is None:
        return {k: "" for k in VITALS}
    return {"temp_c": f"{d['temp_c']:.1f}", "heart_rate": str(round(d["heart_rate"])),
            "spo2": str(round(d["spo2"])), "systolic": str(round(d["systolic"])),
            "diastolic": str(round(d["diastolic"])), "resp_rate": str(round(d["resp_rate"])),
            "weight_kg": f"{d['weight_kg']:.1f}"}


def patient(pid):
    rng = random.Random({"P01": 1, "P02": 2, "P03": 3, "P04": 4, "P05": 5, "P06": 6}[pid])
    out = []
    P02_WT = [82.0, 82.1, 81.9, 82.0, 82.4, 82.9, 83.5, 84.2, 84.9, 85.6, 86.2, 86.7, 87.1, 87.5]
    P03_DROP = {10: (38.6, 128, 91, 84, 52, 24), 11: (38.9, 134, 89, 82, 50, 27),
                12: (38.1, 108, 93, 96, 60, 22), 13: (37.4, 94, 95, 108, 66, 18),
                14: (37.0, 86, 96, 114, 70, 16)}
    for d in range(1, DAYS + 1):
        if pid == "P01":
            v = stable_day(rng)
        elif pid == "P02":
            v = {"temp_c": 36.8 + rng.gauss(0, 0.12), "heart_rate": 78 + 1.9 * (d - 1) + rng.gauss(0, 1),
                 "spo2": 97.5 - 0.35 * (d - 1) + rng.gauss(0, 0.2), "systolic": 128 + 0.4 * (d - 1) + rng.gauss(0, 3),
                 "diastolic": 80 + rng.gauss(0, 2), "resp_rate": 16 + 0.5 * (d - 1) + rng.gauss(0, 0.3),
                 "weight_kg": P02_WT[d - 1]}
        elif pid == "P03":
            v = stable_day(rng, hr=76, sys_=122, dia=78, wt=70.0)
            if d in P03_DROP:
                t, hr, sp, sy, di, rr = P03_DROP[d]
                v.update(temp_c=t, heart_rate=hr, spo2=sp, systolic=sy, diastolic=di, resp_rate=rr)
        elif pid == "P04":
            v = None if 6 <= d <= 9 else stable_day(rng, hr=82, sys_=126, dia=80, temp=36.8, rr=17, wt=61.0)
        elif pid == "P05":
            v = stable_day(rng, hr=70, sys_=120, dia=74, wt=75.0)
            if d == 5:
                v["temp_c"] = 37.8   # benign blip, below the 38.0 threshold
        else:  # P06
            v = None if d in (4, 9, 12) else stable_day(rng, hr=80, sys_=124, dia=78, wt=58.0)
        out.append((pid, d, (START + datetime.timedelta(days=d - 1)).isoformat(), fmt(v)))
    return out


def main(path="data/simulated_vitals.csv"):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["patient_id", "day", "date"] + VITALS)
        for pid in ["P01", "P02", "P03", "P04", "P05", "P06"]:
            for p, d, date, vals in patient(pid):
                w.writerow([p, d, date] + [vals[c] for c in VITALS])


if __name__ == "__main__":
    main()