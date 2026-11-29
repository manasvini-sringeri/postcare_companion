
import json
import math
from pathlib import Path

import joblib
import pandas as pd


# --------------------------------------------------
# MODEL PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MODEL_PATH = (
    PROJECT_ROOT
    / "models"
    / "saved"
    / "postcare_readmission_xgb_v1.joblib"
)

METADATA_PATH = (
    PROJECT_ROOT
    / "models"
    / "saved"
    / "postcare_readmission_xgb_v1_metadata.json"
)


# --------------------------------------------------
# LOAD MODEL AND METADATA
# --------------------------------------------------

if not MODEL_PATH.exists():
    raise FileNotFoundError(f"Model artifact not found: {MODEL_PATH}")

if not METADATA_PATH.exists():
    raise FileNotFoundError(f"Model metadata not found: {METADATA_PATH}")

model_pipeline = joblib.load(MODEL_PATH)

with open(METADATA_PATH, "r", encoding="utf-8") as file:
    metadata = json.load(file)


FEATURES = metadata["features"]
THRESHOLD = float(metadata["threshold"])
MODEL_VERSION = metadata["model_version"]


# --------------------------------------------------
# IDENTIFY NUMERICAL FEATURES FROM THE PIPELINE
# --------------------------------------------------

preprocessor = model_pipeline.named_steps["preprocessor"]

NUMERICAL_FEATURES = []

for transformer_name, transformer, columns in preprocessor.transformers_:
    if transformer_name == "numerical":
        NUMERICAL_FEATURES = list(columns)
        break


# --------------------------------------------------
# INPUT VALIDATION
# --------------------------------------------------

def validate_input(input_features):
    """
    Validate and prepare one patient's 41 model features.

    Extra fields are ignored.
    Missing or null required features are rejected.
    """

    if not isinstance(input_features, dict):
        raise TypeError("Input must be a dictionary of patient features.")

    missing_features = [
        feature for feature in FEATURES
        if feature not in input_features
    ]

    if missing_features:
        raise ValueError(
            f"Missing required features: {missing_features}"
        )

    cleaned_data = {}

    for feature in FEATURES:

        value = input_features[feature]

        if value is None:
            raise ValueError(
                f"Feature '{feature}' cannot be null."
            )

        # Reject lists, dictionaries and other complex values.
        if isinstance(value, (list, dict, tuple, set)):
            raise TypeError(
                f"Feature '{feature}' must contain a single value."
            )

        # Convert NumPy scalar values to native Python values.
        if hasattr(value, "item"):
            value = value.item()

        if pd.isna(value):
            raise ValueError(
                f"Feature '{feature}' cannot be missing."
            )

        # Validate numerical features.
        if feature in NUMERICAL_FEATURES:
            try:
                value = float(value)
            except (TypeError, ValueError):
                raise ValueError(
                    f"Feature '{feature}' must be numeric."
                )

            if not math.isfinite(value):
                raise ValueError(
                    f"Feature '{feature}' must be finite."
                )

        cleaned_data[feature] = value

    return pd.DataFrame([cleaned_data], columns=FEATURES)


# --------------------------------------------------
# PREDICTION FUNCTION
# --------------------------------------------------

def predict_readmission(input_features):
    """
    Estimate the probability of 30-day readmission.

    This is an experimental model output, not a
    clinical assessment or decision.
    """

    input_df = validate_input(input_features)

    probability = float(
        model_pipeline.predict_proba(input_df)[0][1]
    )

    return {
        "model_name": metadata["model_name"],
        "model_version": MODEL_VERSION,
        "prediction_target": metadata["prediction_target"],
        "prediction_horizon": metadata["prediction_horizon"],
        "predicted_readmission_probability": probability,
        "above_exploratory_threshold": probability >= THRESHOLD,
        "exploratory_threshold": THRESHOLD,
        "status": metadata["status"],
        "disclaimer": (
            "Experimental model estimate only. "
            "This model is not clinically validated and "
            "must not be used for diagnosis, clinical triage, "
            "or autonomous treatment decisions."
        )
    }
