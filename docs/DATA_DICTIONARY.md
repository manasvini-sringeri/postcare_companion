# Data Dictionary

This document summarises the principal data structures used by
PostCare Companion. Refer to the source files and extraction schema for
the complete field definitions.

## 1. Synthetic discharge summaries

File: `synthetic_discharge_summaries_5000.jsonl`

| Field | Description |
|---|---|
| `record_id` | Unique synthetic record identifier |
| `synthetic` | Synthetic-data indicator |
| `patient_information` | Structured patient information supplied with the source record |
| `admission_diagnosis` | Admission diagnosis reference |
| `brief_hospital_course` | Summary of the hospital course |
| `discharge_diagnosis` | Discharge diagnosis reference |
| `medications_on_discharge` | Structured medication reference data |
| `discharge_instructions` | Structured discharge instruction reference |
| `follow_up` | Structured follow-up reference |
| `pending_investigations` | Structured pending-investigation reference |
| `warning_signs` | Structured warning-sign reference |
| `raw_discharge_summary` | Original discharge-summary text used as extraction input |
| `human_review_flags` | Review flags supplied with the synthetic record |

The structured reference fields are not extraction inputs. The extraction
pipeline uses `raw_discharge_summary`.

## 2. Extraction output

The canonical extraction schema is:

`docs/DISCHARGE_EXTRACTION_SCHEMA.json`

Top-level categories:

- `patient`
- `admission`
- `medications`
- `follow_ups`
- `pending_investigations`
- `rehab`
- `restrictions`
- `red_flags`

Medication records include fields such as:

- `name`
- `dose`
- `route`
- `frequency`
- `times_per_day`
- `timing`
- `duration`
- `special_instructions`
- `source_text_span`

The `source_text_span` field records the corresponding evidence from the
original discharge summary. Missing or unsupported values should remain
null or otherwise follow the extraction schema.

## 3. Recovery check-ins

File: `synthetic_recovery_checkins.csv`

| Field | Description |
|---|---|
| `patient_id` | Synthetic patient identifier |
| `diagnosis_group` | Synthetic diagnosis category |
| `day_number` | Day number in the simulated recovery sequence |
| `checkin_date` | Check-in date |
| `pain_score_0_10` | Reported pain score on a 0–10 scale |
| `temperature_c` | Temperature in degrees Celsius, when recorded |
| `feeling_feverish` | Reported feverish feeling |
| `symptoms_reported` | Reported symptoms, when supplied |
| `medicines_taken_today` | Medication-taking check-in |
| `rehabilitation_or_activity_done` | Activity completion check-in |
| `free_text_note` | Optional free-text note |
| `data_type` | Data provenance/type indicator |
| `clinical_status` | Clinical assessment status |

All records in this dataset are synthetic simulations and are marked
`not_assessed`.

## 4. Readmission modelling features

The model uses 41 features, as specified in:

`models/saved/postcare_readmission_xgb_v1_metadata.json`

Feature groups include:

- Demographic and encounter information
- Diagnosis codes
- Glucose and HbA1c result indicators
- Diabetes medication indicators
- Hospital stay and procedure counts
- Medication and diagnosis counts
- Prior outpatient, emergency and inpatient encounter counts

The prediction target is `readmission_30d`.

The model requires schema-compatible input. Missing features must not be
invented or populated using unsupported assumptions.

## 5. Gold-standard extraction data

The expected extraction schema is aligned with the discharge extraction
categories. The gold-standard files are fictional evaluation examples,
not training records.
