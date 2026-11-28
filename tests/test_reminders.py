import json
from datetime import datetime
from pathlib import Path

import pytest

import db
import reminders

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample_plan.json"


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    """Every test gets its own empty database."""
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    db.init_db()


TDS_1_DAY = {"name": "Paracetamol", "dose": "500 mg", "frequency_per_day": 3,
             "as_needed": False, "duration_days": 1, "ongoing": False, "timing": None}
BD_5_DAYS = {"name": "Ibuprofen", "dose": "400 mg", "frequency_per_day": 2,
             "as_needed": False, "duration_days": 5, "ongoing": False,
             "timing": "after food"}


def make_plan(meds=None, follow_ups=None, pending=None, rehab=None):
    return {
        "patient": {"patient_id": "P200"},
        "admission": {"primary_diagnosis": "Test", "discharge_date": "2026-11-15"},
        "medications": meds or [],
        "follow_ups": follow_ups or [],
        "pending_investigations": pending or [],
        "rehab": rehab or [],
        "restrictions": [],
        "red_flags": [],
    }


def of_type(events, event_type):
    return [e for e in events if e["type"] == event_type]


def follow_up(after_days):
    return {"type": "clinic_visit", "description": "Orthopaedic review",
            "department": None, "date": None, "after_days": after_days,
            "needs_review": False}


def test_spread_times():
    assert reminders.spread_times(1) == [480]
    assert reminders.spread_times(2) == [480, 1200]
    assert reminders.spread_times(3) == [480, 840, 1200]
    assert reminders.spread_times(4) == [480, 720, 960, 1200]


def test_twice_daily_for_five_days_makes_ten_events():
    meds = of_type(reminders.generate_events(make_plan(meds=[BD_5_DAYS])), "medicine")
    assert len(meds) == 10
    assert meds[0]["due_time"] == "2026-11-15 08:00:00"
    assert meds[0]["title"] == "Ibuprofen 400 mg (after food)"
    assert meds[-1]["due_time"] == "2026-11-19 20:00:00"


def test_as_needed_medicine_has_no_scheduled_events():
    med = dict(BD_5_DAYS, as_needed=True)
    events = reminders.generate_events(make_plan(meds=[med]))
    assert of_type(events, "medicine") == []


def test_follow_up_gets_early_reminder():
    events = reminders.generate_events(make_plan(follow_ups=[follow_up(14)]))
    visits = of_type(events, "follow_up")
    assert [e["due_time"] for e in visits] == ["2026-11-27 09:00:00", "2026-11-29 09:00:00"]
    assert visits[0]["title"].startswith("Reminder:")


def test_early_reminder_skipped_if_before_discharge():
    events = reminders.generate_events(make_plan(follow_ups=[follow_up(1)]))
    assert len(of_type(events, "follow_up")) == 1


def test_rehab_is_capped_at_four_per_day():
    rehab = [{"activity": "Ankle pumps", "frequency_per_day": 12,
              "duration_minutes": None, "instructions": "10 repetitions every hour",
              "needs_review": False}]
    events = reminders.generate_events(make_plan(rehab=rehab))
    assert len(of_type(events, "rehab")) == 4 * reminders.HORIZON_DAYS


def test_one_checkin_per_day():
    events = reminders.generate_events(make_plan())
    assert len(of_type(events, "checkin")) == reminders.HORIZON_DAYS


def test_sample_plan_event_counts():
    with open(SAMPLE, encoding="utf-8") as f:
        plan = json.load(f)
    events = reminders.generate_events(plan)
    assert len(of_type(events, "medicine")) == 63
    assert len(of_type(events, "rehab")) == 126
    assert len(of_type(events, "follow_up")) == 7
    assert len(of_type(events, "checkin")) == 14


def test_activate_plan_saves_everything():
    plan_id, count = reminders.activate_plan(make_plan(meds=[TDS_1_DAY]))
    assert count == 3 + reminders.HORIZON_DAYS
    assert len(db.get_events("P200")) == count
    assert db.get_plan(plan_id)["patient_id"] == "P200"


def test_missed_and_due_now():
    reminders.activate_plan(make_plan(meds=[TDS_1_DAY]))
    # 10:30 - the 08:00 dose is more than 2 hours late
    assert reminders.mark_missed("P200", datetime(2026, 11, 15, 10, 30)) == 1
    assert len(db.get_events("P200", status="missed")) == 1
    # 13:45 - the 14:00 dose is due within 30 minutes
    due = reminders.get_due_now("P200", datetime(2026, 11, 15, 13, 45))
    assert len(due) == 1
    assert due[0]["title"] == "Paracetamol 500 mg"


def test_mark_done_and_adherence():
    reminders.activate_plan(make_plan(meds=[TDS_1_DAY]))
    now = datetime(2026, 11, 15, 21, 0)
    first_dose = of_type(db.get_events("P200"), "medicine")[0]
    reminders.mark_done(first_dose["event_id"], now)
    done = db.get_events("P200", status="done")
    assert len(done) == 1
    assert done[0]["completed_time"] == "2026-11-15 21:00:00"

    result = reminders.adherence("P200", now)
    assert result["medicine"] == {"due": 3, "done": 1, "percent": 33.3}
    assert result["checkin"]["due"] == 1
    assert result["rehab"]["percent"] is None
    assert result["overall"]["percent"] == 25.0