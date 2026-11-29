# BioForge 2026 — PostCare Companion

PostCare Companion is a prototype designed to support patients and caregivers
during the transition from hospital discharge to home-based recovery.

The project explores two main ML/data components:

1. **Discharge information extraction** — converting synthetic discharge
   summaries into structured recovery information while preserving evidence
   from the original text.
2. **Readmission risk prediction** — an experimental, calibrated XGBoost model
   developed using the UCI Diabetes 130-US Hospitals dataset.

This repository contains selected datasets, model artifacts, inference code,
evaluation outputs, schemas and technical documentation.

---

## 1. Project objectives

- Structure relevant information from hospital discharge summaries.
- Extract medications, follow-ups, pending investigations, rehabilitation
  instructions, restrictions and warning signs.
- Preserve source-text evidence for extracted information.
- Validate extraction outputs against a small annotated gold-standard set.
- Explore 30-day readmission prediction using historical hospital encounter data.
- Provide an inference component for integration with the PostCare prototype.

## 2. Main components

### A. Discharge summary extraction

The extraction workflow uses the `raw_discharge_summary` text as its source.
Existing structured fields in the synthetic dataset are used for reference
and quality assessment, not as extraction input.

Information categories include:

- Patient and admission details
- Discharge medications
- Follow-up appointments
- Pending investigations
- Rehabilitation instructions
- Restrictions and activity guidance
- Warning signs and red flags

Extracted list items retain source-text evidence through `source_text_span`.
Missing or unsupported information should not be invented.

The main synthetic dataset contains 5,000 discharge summaries.
The extraction pipeline produced 50,752 structured list items, with all
50,752 item-level source spans matching the original source text in the
completed evidence audit.

Medication extraction Version 2 additionally distinguishes finite duration,
continuation instructions, usage conditions and unstated duration.
Ambiguous items and duplicate-source cases are retained for review rather
than silently discarded.

The gold-standard evaluation contains eight fictional annotated cases.
It is reserved for evaluation and is not used as training data.

### B. Readmission risk prediction

The readmission model uses the **UCI Diabetes 130-US Hospitals** dataset.

Key modelling details:

- Algorithm: XGBoost Classifier
- Calibration: Sigmoid
- Input features: 41
- Prediction target: `readmission_30d`
- Prediction horizon: 30 days
- Model version: 1.0.0
- Exploratory threshold: 0.122749

The data was split by patient to prevent encounters belonging to the same
patient from appearing across different data splits.

The calibrated model was evaluated on a held-out test set of 14,913 records.

| Metric | Test result |
|---|---:|
| Accuracy | 0.6660 |
| Precision | 0.1678 |
| Recall | 0.5060 |
| F1 score | 0.2520 |
| Specificity | 0.6860 |
| ROC-AUC | 0.6430 |
| PR-AUC | 0.1986 |
| Brier score | 0.0957 |
| Log loss | 0.3350 |

The threshold was selected exploratorily using validation data to target
approximately 50% recall. It is not a clinically established decision
threshold.

The model has a substantial false-positive burden and is intended only for
experimental evaluation within this prototype.

## 3. Repository structure

```text
postcare_companion/
├── data/
│   ├── raw/
│   │   ├── discharge_summaries/
│   │   ├── rehabilitation_guidelines/
│   │   ├── readmission_dataset/
│   │   ├── recovery_checkins/
│   │   └── medicines/
│   ├── processed/
│   │   └── rehabilitation/
│   └── gold_standard/
│       └── discharge_extraction/
├── docs/
│   ├── api_examples/
│   ├── MODEL_CARD.md
│   ├── ML_INFERENCE_API_CONTRACT.md
│   └── DISCHARGE_EXTRACTION_SCHEMA.json
├── models/
│   ├── evaluation/
│   └── saved/
├── reports/
│   ├── dataset_analysis/
│   └── model_evaluation/
├── src/
│   └── models/
│       └── predict_readmission_risk.py
├── tests/
├── requirements.txt
└── README.md
```