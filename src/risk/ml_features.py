"""Prepares model inputs from a recovery plan and calls the ML model.

The model itself lives in src/risk/ml_score.py (written by CSE-1).
"""
import json
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

FEATURE_LIST_PATH = ROOT / "models" / "feature_list.json"
MAX_MISSING_FRACTION = 0.5       # skip the model if more than half the inputs are unknown
DATE_FORMAT = "%Y-%m-%d"

# Model feature name -> our feature name. Edit after reading feature_list.json.
FEATURE_ALIASES = {}
# Model feature name -> {our value: the value the model expects}.
VALUE_FIXES = {}


def build_features(plan, extras=None):
    """Features we can calculate from a recovery plan. extras adds or overrides values."""
    patient = plan.get("patient", {})
    admission = plan.get("admission", {})
    features = {
        "age_group": patient.get("age_group"),
        "sex": patient.get("sex"),
        "primary_diagnosis": admission.get("primary_diagnosis"),
        "num_medications": len(plan.get("medications", [])),
        "num_follow_ups": len(plan.get("follow_ups", [])),
        "num_pending_tests": len(plan.get("pending_investigations", [])),
    }
    start, end = admission.get("admission_date"), admission.get("discharge_date")
    if start and end:
        features["length_of_stay"] = (
            datetime.strptime(end, DATE_FORMAT) - datetime.strptime(start, DATE_FORMAT)
        ).days
    if extras:
        features.update(extras)
    return features


def load_feature_names(path=None):
    """Feature names the model expects, or None if the file does not exist."""
    path = Path(path) if path else FEATURE_LIST_PATH
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data["features"] if "features" in data else list(data.keys())
    return [str(name) for name in data]


def align_features(features, names, aliases=None, value_fixes=None):
    """Arrange our features into the exact inputs the model expects.

    Returns (aligned_dict, list_of_missing_names). Unknown values are None.
    """
    aliases = FEATURE_ALIASES if aliases is None else aliases
    value_fixes = VALUE_FIXES if value_fixes is None else value_fixes
    aligned, missing = {}, []
    for name in names:
        value = features.get(aliases.get(name, name))
        if value is None:
            missing.append(name)
        else:
            value = value_fixes.get(name, {}).get(value, value)
        aligned[name] = value
    return aligned, missing


def get_ml_result(plan, extras=None):
    """Run the model. Returns its result dict plus 'missing_inputs',
    or {'error': '...'} if the model cannot be used. Never raises."""
    try:
        from ml_score import predict_risk
    except Exception as err:
        return {"error": f"ML model not available ({err})"}
    names = load_feature_names()
    if not names:
        return {"error": "models/feature_list.json not found"}
    aligned, missing = align_features(build_features(plan, extras), names)
    if len(missing) > MAX_MISSING_FRACTION * len(names):
        return {"error": f"too many model inputs missing: {missing}"}
    try:
        result = dict(predict_risk(aligned))
    except Exception as err:
        return {"error": f"model failed: {err}"}
    result["missing_inputs"] = missing
    return result