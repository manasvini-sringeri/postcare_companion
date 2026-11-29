"""Reminder engine for PostCare Companion.

Turns a confirmed recovery plan into dated tasks (events), then tracks them:
what is due now, what was missed, and how well the patient follows the plan.
In code, times are datetime objects. In the database they are text
(YYYY-MM-DD HH:MM:SS).
"""
from datetime import datetime, timedelta

import db

TIME_FORMAT = db.TIME_FORMAT
DATE_FORMAT = "%Y-%m-%d"

HORIZON_DAYS = 14               # days planned for ongoing items
DAY_START_MINUTES = 8 * 60      # first dose or session of the day: 08:00
DAY_END_MINUTES = 20 * 60       # last dose or session of the day: 20:00
APPOINTMENT_HOUR = 9
CHECKIN_HOUR = 20
EARLY_REMINDER_DAYS = 2
MAX_REHAB_PER_DAY = 4
DUE_WINDOW_MINUTES = 30
MISSED_AFTER_HOURS = 2
EVENT_TYPES = ("medicine", "follow_up", "rehab", "checkin")


def _fmt(when):
    """datetime to database text."""
    return when.strftime(TIME_FORMAT)


def _event(event_type, title, when):
    return {"type": event_type, "title": title, "due_time": _fmt(when)}


def spread_times(n):
    """Minutes after midnight for n evenly spaced times between 08:00 and 20:00."""
    if n <= 1:
        return [DAY_START_MINUTES]
    step = (DAY_END_MINUTES - DAY_START_MINUTES) / (n - 1)
    return [round(DAY_START_MINUTES + i * step) for i in range(n)]


def _target_date(item, discharge, date_key, days_key):
    """A fixed date if given, otherwise discharge date plus the number of days."""
    if item.get(date_key):
        return datetime.strptime(item[date_key], DATE_FORMAT)
    if item.get(days_key) is not None:
        return discharge + timedelta(days=item[days_key])
    return None


def _medicine_label(med):
    label = med["name"]
    if med.get("dose"):
        label += f" {med['dose']}"
    if med.get("timing"):
        label += f" ({med['timing']})"
    return label


def _medicine_events(plan, discharge):
    events = []
    for med in plan.get("medications", []):
        times_per_day = med.get("frequency_per_day")
        if med.get("as_needed") or not times_per_day:
            continue
        days = med.get("duration_days") or HORIZON_DAYS
        label = _medicine_label(med)
        for d in range(days):
            day = discharge + timedelta(days=d)
            for minutes in spread_times(times_per_day):
                events.append(_event("medicine", label, day + timedelta(minutes=minutes)))
    return events


def _follow_up_events(plan, discharge):
    events = []
    for item in plan.get("follow_ups", []):
        target = _target_date(item, discharge, "date", "after_days")
        if target is None:
            continue
        description = item["description"]
        events.append(_event("follow_up", description,
                             target + timedelta(hours=APPOINTMENT_HOUR)))
        early = target - timedelta(days=EARLY_REMINDER_DAYS)
        if early >= discharge:
            events.append(_event(
                "follow_up",
                f"Reminder: {description} in {EARLY_REMINDER_DAYS} days",
                early + timedelta(hours=APPOINTMENT_HOUR)))
    for item in plan.get("pending_investigations", []):
        target = _target_date(item, discharge, "expected_date", "after_days")
        if target is None:
            continue
        events.append(_event("follow_up", f"Collect report: {item['test']}",
                             target + timedelta(hours=APPOINTMENT_HOUR)))
    return events


def _rehab_events(plan, discharge):
    events = []
    for item in plan.get("rehab", []):
        times_per_day = item.get("frequency_per_day")
        if not times_per_day:
            continue
        times_per_day = min(times_per_day, MAX_REHAB_PER_DAY)
        label = item["activity"]
        if item.get("instructions"):
            label += f" ({item['instructions']})"
        for d in range(HORIZON_DAYS):
            day = discharge + timedelta(days=d)
            for minutes in spread_times(times_per_day):
                events.append(_event("rehab", label, day + timedelta(minutes=minutes)))
    return events


def _checkin_events(discharge):
    return [
        _event("checkin", "Daily check-in",
               discharge + timedelta(days=d, hours=CHECKIN_HOUR))
        for d in range(HORIZON_DAYS)
    ]


def generate_events(plan):
    """Turn a recovery plan (a dict) into a sorted list of event dicts."""
    discharge = datetime.strptime(plan["admission"]["discharge_date"], DATE_FORMAT)
    events = (
        _medicine_events(plan, discharge)
        + _follow_up_events(plan, discharge)
        + _rehab_events(plan, discharge)
        + _checkin_events(discharge)
    )
    events.sort(key=lambda e: e["due_time"])
    return events



def activate_plan(plan):
    """Save a confirmed plan and all its events. Returns (plan_id, number_of_events).

    Validate the plan (src/plan/validate.py) before calling this.
    """
    patient = plan["patient"]
    db.save_patient(patient["patient_id"], patient.get("age_group"), patient.get("sex"))
    plan_id = db.save_plan(patient["patient_id"], plan)
    events = generate_events(plan)
    db.save_events(plan_id, patient["patient_id"], events)
    return plan_id, len(events)


def mark_missed(patient_id, current_time):
    """Pending tasks more than MISSED_AFTER_HOURS late become 'missed'. Returns how many."""
    cutoff = _fmt(current_time - timedelta(hours=MISSED_AFTER_HOURS))
    overdue = db.get_events(patient_id, status="pending", end=cutoff)
    for event in overdue:
        db.update_event_status(event["event_id"], "missed")
    return len(overdue)


def get_due_now(patient_id, current_time, window_minutes=DUE_WINDOW_MINUTES):
    """Pending tasks that are due now or within the next window_minutes."""
    mark_missed(patient_id, current_time)
    end = _fmt(current_time + timedelta(minutes=window_minutes))
    return db.get_events(patient_id, status="pending", end=end)


def mark_done(event_id, current_time=None):
    """Mark a task as done (also works for a task that was already marked missed)."""
    completed = _fmt(current_time) if current_time else None
    db.update_event_status(event_id, "done", completed)


def adherence(patient_id, current_time, days=7):
    """Percent of due tasks that were done, per type and overall.

    Only tasks due between (current_time - days) and current_time are counted.
    percent is None when nothing was due.
    """
    start = _fmt(current_time - timedelta(days=days))
    end = _fmt(current_time)
    events = db.get_events(patient_id, start=start, end=end)

    def summary(rows):
        due = len(rows)
        done = sum(1 for r in rows if r["status"] == "done")
        percent = round(100 * done / due, 1) if due else None
        return {"due": due, "done": done, "percent": percent}

    result = {t: summary([e for e in events if e["type"] == t]) for t in EVENT_TYPES}
    result["overall"] = summary(events)
    return result



if __name__ == "__main__":
    import json
    from pathlib import Path

    sample = Path(__file__).resolve().parents[2] / "data" / "sample_plan.json"
    with open(sample, encoding="utf-8") as f:
        demo_plan = json.load(f)
    demo_events = generate_events(demo_plan)
    print(len(demo_events), "events generated. First 8:")
    for e in demo_events[:8]:
        print(e["due_time"], e["type"], "-", e["title"])