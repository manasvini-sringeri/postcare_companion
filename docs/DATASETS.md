# Dataset Documentation

## 1. Overview

The project uses synthetic discharge and recovery data, a public
hospital-encounter dataset for readmission modelling, rehabilitation
reference documents and a medicine reference workbook.

No real patient records should be added to this prototype repository.

## 2. Synthetic discharge summaries

Location:

`data/raw/discharge_summaries/`

Files include:

- `synthetic_discharge_summaries_5000.jsonl`
- `synthetic_discharge_summaries_5000.csv`
- `synthetic_discharge_me_style_100.csv`
- `synthetic_discharge_summaries_1000.xlsx`

The main JSONL dataset contains 5,000 synthetic discharge summaries.
The raw summary text is stored in `raw_discharge_summary`.

Structured fields supplied with the dataset are reference material for
quality assessment. The extraction workflow uses the raw summary text
rather than those pre-populated structured fields.

## 3. Gold-standard extraction data

Location:

`data/gold_standard/discharge_extraction/`

Files:

- `gold_summaries.jsonl`
- `expected_extractions.jsonl`
- `annotation_notes.md`

The gold-standard set contains eight fictional annotated cases. It is
reserved for evaluation and must not be used as training data.

## 4. Readmission dataset

Location:

`data/raw/readmission_dataset/`

Files:

- `diabetic_data.csv`
- `IDS_mapping.csv`

Source: UCI Diabetes 130-US Hospitals dataset.

The original dataset contains 101,766 encounters and 50 columns. The
eligible cohort used in this project contains 99,343 encounters after
excluding the specified discharge disposition codes.

The target is `readmission_30d`. Data splitting was performed by patient
to avoid patient overlap between training, calibration, validation and
test partitions.

## 5. Recovery check-ins

Location:

`data/raw/recovery_checkins/`

File:

- `synthetic_recovery_checkins.csv`

This dataset contains 140 synthetic check-ins from 10 synthetic patients
over 14 days. It includes pain scores, temperature where recorded,
symptoms, medication-taking status, activity completion and notes.

All records are marked as synthetic simulation and not clinically assessed.
This dataset is intended for demonstration and data-quality checks, not
clinical outcome modelling.

## 6. Rehabilitation references

Location:

`data/raw/rehabilitation_guidelines/`

The repository includes WHO rehabilitation package PDFs for:

- Cardiopulmonary conditions
- Musculoskeletal conditions
- Neurological conditions

Processed COPD reference mapping files are available under:

`data/processed/rehabilitation/`

The COPD mapping is diagnosis-specific. It must not be generalised to
other diagnoses without appropriate evidence. Provider session durations
in reference materials must not be interpreted as home exercise schedules.

Discharge instructions take priority. Exercises must not be inferred
when they are not specified.

## 7. Medicine reference

Location:

`data/raw/medicines/Essential_Medicines_List.xlsx`

The workbook was used for medicine-name reference matching. Candidate
synonyms, salt forms, combinations and formulation matches require
appropriate review. A name match is not proof of clinical equivalence.

## 8. Data handling

- Preserve source data and document transformations.
- Keep intermediate files separate from raw and final processed data.
- Do not treat synthetic check-ins as clinical labels.
- Do not use the gold-standard examples for training.
- Follow the applicable dataset and document licences and attribution
  requirements before redistribution or reuse.
