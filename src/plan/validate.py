"""Check that a recovery plan follows schema.json."""
import json
import sys
from pathlib import Path

from jsonschema import Draft7Validator

ROOT = Path(__file__).resolve().parents[2]      # repo root folder
SCHEMA_PATH = ROOT / "schema.json"


def load_schema():
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        return json.load(f)


def validate_plan(plan):
    """Return a list of readable error messages. An empty list means valid."""
    validator = Draft7Validator(load_schema())
    errors = []
    for err in sorted(validator.iter_errors(plan), key=lambda e: list(e.path)):
        where = " > ".join(str(p) for p in err.path) or "(top level)"
        errors.append(f"{where}: {err.message}")
    return errors


def is_valid(plan):
    return not validate_plan(plan)


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else ROOT / "data" / "sample_plan.json"
    with open(path, encoding="utf-8") as f:
        problems = validate_plan(json.load(f))
    if problems:
        print("INVALID plan:")
        for p in problems:
            print(" -", p)
        sys.exit(1)
    print("Plan is valid:", path)