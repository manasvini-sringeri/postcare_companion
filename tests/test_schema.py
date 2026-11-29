import copy
import json
from pathlib import Path

import pytest

import validate
import db

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample_plan.json"


@pytest.fixture
def plan():
    with open(SAMPLE, encoding="utf-8") as f:
        return json.load(f)


def test_sample_plan_is_valid(plan):
    assert validate.validate_plan(plan) == []


def test_missing_section_is_invalid(plan):
    del plan["medications"]
    assert not validate.is_valid(plan)


def test_bad_date_is_invalid(plan):
    plan["admission"]["discharge_date"] = "15/11/2026"
    assert not validate.is_valid(plan)


def test_misspelled_field_is_invalid(plan):
    plan["medications"][0]["frequncy_per_day"] = 3
    assert not validate.is_valid(plan)


def test_missing_values_can_be_null(plan):
    plan["medications"][0]["duration_days"] = None
    plan["medications"][0]["dose"] = None
    assert validate.is_valid(plan)


def test_wrong_urgency_is_invalid(plan):
    plan["red_flags"][0]["urgency"] = "panic"
    assert not validate.is_valid(plan)


def test_sample_plan_saves_in_database(plan, tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    db.init_db()
    plan_id = db.save_plan(plan["patient"]["patient_id"], plan)
    loaded = db.get_plan(plan_id)
    assert loaded["diagnosis"] == "Osteoarthritis right knee"
    assert loaded["discharge_date"] == "2026-11-15"