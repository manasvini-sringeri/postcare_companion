# AI and Machine Learning Usage

## 1. Purpose

This document describes the use of machine learning and automated
information processing in the BioForge 2026 PostCare Companion prototype.

## 2. Discharge information extraction

The discharge extraction component processes the original
`raw_discharge_summary` text from synthetic discharge summaries.

It extracts structured information in the following categories:

- Patient and admission details
- Medications
- Follow-up appointments
- Pending investigations
- Rehabilitation instructions
- Restrictions
- Activity guidance
- Warning signs and red flags

Extraction must be traceable to the original source text. Extracted list
items retain a `source_text_span`. Missing or unsupported information must
not be fabricated.

Existing structured fields in the synthetic dataset are used for reference
and quality assessment, not as the extraction input.

Medication Version 2 adds more explicit duration classification and
human-review flags for ambiguous or duplicate-source cases.

## 3. Readmission prediction

The readmission component uses a calibrated XGBoost classifier trained on
the UCI Diabetes 130-US Hospitals dataset.

The model estimates the target `readmission_30d` using 41 input features.
It is an experimental prediction component and has not been clinically
validated.

## 4. Automated and human review

Automated extraction and prediction outputs are not substitutes for
clinical judgement.

- Discharge information requires patient/caregiver confirmation before
  activation.
- Ambiguous medication instructions require review.
- The readmission score must not independently determine clinical action.
- Source evidence should be retained for extracted information.

## 5. Evaluation

The discharge extraction pipeline was checked against eight fictional
gold-standard cases. Gold-standard examples are reserved for evaluation,
not training.

The readmission model was evaluated using a patient-level data split and
a held-out test set.

Synthetic recovery check-ins are demonstration data. They are not clinical
labels and were not used to train the readmission model.

## 6. Limitations

This prototype has not undergone clinical validation, prospective
evaluation or production safety review. Its outputs must not be presented
as established medical recommendations or autonomous clinical decisions.
