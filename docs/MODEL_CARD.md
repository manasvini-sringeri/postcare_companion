# Model Card – PostCare Companion Readmission Prediction

## 1. Model Overview

**Project:** BioForge 2026 – PostCare Companion  
**Model:** XGBoost Classifier with Sigmoid Probability Calibration  
**Status:** Experimental prototype  
**Prediction task:** Predict whether a hospital encounter will be followed by readmission within 30 days.

This model is an experimental component of PostCare Companion. It explores the use of historical hospital encounter data to identify encounters associated with a higher likelihood of 30-day readmission.

It has not been clinically validated and must not be used as an autonomous clinical decision-making system.

## 2. Intended Use

### Intended experimental use

- Demonstrate machine-learning-based readmission risk estimation.
- Support prototype-level exploration of post-discharge follow-up prioritisation.
- Compare predictive modelling approaches using a public, de-identified dataset.
- Demonstrate model evaluation, probability calibration and threshold selection.

### Out-of-scope uses

The model must not be used to:

- Diagnose medical conditions.
- Prescribe or modify medication.
- Determine whether a patient is safe for discharge.
- Replace clinician judgement.
- Make autonomous treatment or care decisions.
- Deny or restrict healthcare services.
- Claim clinically validated risk estimates for the general post-discharge population.

Any future patient-facing use would require appropriate clinical validation, governance, monitoring and approval.

## 3. Dataset

**Source:** UCI Diabetes 130-US Hospitals dataset  
**Population:** Hospital encounters involving patients with diabetes.  
**Original dataset size:** 101,766 encounters.  
**Original variables:** 50.

### Cohort preparation

- Encounters with discharge disposition codes 11, 13, 14, 19, 20 and 21 were excluded.
- Eligible cohort: 99,343 encounters.
- Unique patients in eligible cohort: 69,990.
- Target variable: `readmission_30d`.
- Target value 1: Readmitted within 30 days.
- Target value 0: No readmission within 30 days.

### Target distribution

| Target | Encounters | Percentage |
|---|---:|---:|
| No readmission within 30 days | 88,029 | 88.61% |
| Readmission within 30 days | 11,314 | 11.39% |
| Total | 99,343 | 100% |

The dataset is imbalanced, with substantially fewer positive readmission encounters.

### Important population limitation

The source dataset concerns diabetes-related hospital encounters. It does not represent all patients discharged from hospitals.

Performance on this dataset cannot be assumed to generalise to patients with other conditions, hospitals, healthcare systems or populations.

## 4. Data Splitting Strategy

Patient-level grouping was used to prevent encounters belonging to the same patient from appearing across different data splits.

| Dataset | Encounters | Unique patients |
|---|---:|---:|
| Original training pool | 69,519 | 48,993 |
| Model-fitting subset | 55,644 | 39,194 |
| Calibration subset | 13,875 | 9,799 |
| Validation | 14,911 | 10,498 |
| Test | 14,913 | 10,499 |

The model-fitting and calibration subsets were separated using patient-grouped splitting.

No patient overlap was present between the original training, validation and test partitions.

The final test set was not used for model fitting, preprocessing fitting, calibration or threshold selection.

## 5. Features

The original model used 41 predictors:

- 31 categorical features.
- 10 numerical features.

Features included:

- Demographic information.
- Admission type and admission source.
- Length of hospital stay.
- Laboratory and procedure counts.
- Diagnosis codes.
- Historical outpatient, emergency and inpatient encounter counts.
- Diabetes medication-related variables.
- Recorded glucose and HbA1c result categories.

### Important feature-handling decisions

- `encounter_id` was excluded as an identifier.
- `patient_nbr` was retained for grouping and audit purposes, not as a predictor.
- The original `readmitted` outcome was excluded from predictors.
- `readmission_30d` was the target.
- `weight` was excluded because of extensive missingness.
- `race` was excluded from the primary model and retained for separate consideration in fairness analysis.
- `discharge_disposition_id`, `payer_code` and `medical_specialty` were excluded from the primary feature set for separate investigation.
- Constant features `examide`, `citoglipton` and `glimepiride-pioglitazone` were excluded.
- Missing laboratory results were represented explicitly rather than interpreted as normal results.

## 6. Data Preprocessing

The preprocessing pipeline included:

- Categorical encoding using OneHotEncoder.
- Rare-category grouping using `min_frequency=10`.
- Unknown-category handling using `handle_unknown="ignore"`.
- Numerical scaling using StandardScaler.
- ColumnTransformer to apply transformations by feature type.

The preprocessing pipeline was fitted only on the model-fitting subset.

The fitted pipeline was subsequently used to transform calibration, validation and test data.

The final original preprocessing pipeline produced 1,044 encoded features.

## 7. Model Development

Three algorithms were investigated:

1. Logistic Regression.
2. Random Forest.
3. XGBoost.

Initial experiments used class weighting or positive-class weighting to address class imbalance.

The initial weighted models produced poorly calibrated probabilities. Separate probability calibration was therefore investigated.

### Selected provisional model

**Algorithm:** XGBoost Classifier  
**Calibration:** Sigmoid calibration  
**Calibration implementation:** CalibratedClassifierCV with FrozenEstimator  
**Number of estimators:** 400  
**Learning rate:** 0.05  
**Maximum depth:** 5  
**Minimum child weight:** 5  
**Subsample:** 0.8  
**Column subsample:** 0.8  
**Positive-class weight:** 7.7821  
**Regularisation parameter:** 1.0  
**Random seed:** 42  
**Tree method:** hist

The base model was fitted on the model-fitting subset and calibrated using the separate calibration subset.

## 8. Probability Calibration

The initial class-weighted models showed poor probability calibration.

A separate calibration split was introduced to avoid fitting the calibrator on the same observations used to train the base model.

Sigmoid calibration improved probability scores substantially.

### Calibrated XGBoost validation results

| Metric | Validation result |
|---|---:|
| ROC-AUC | 0.642652 |
| PR-AUC | 0.205304 |
| Brier score | 0.099677 |
| Log loss | 0.345940 |
| Mean predicted probability | 0.114716 |
| Actual prevalence | 0.116692 |

The calibrated probability scores were better than the constant-prevalence baseline used in the calibration assessment.

Calibration quality does not establish clinical validity or transportability to other populations.

## 9. Threshold Selection

The default threshold of 0.5 resulted in almost no positive predictions.

Threshold exploration was therefore performed on validation data.

A threshold of **0.122749** was selected for the exploratory operating point, corresponding to approximately 50% validation recall.

This threshold was fixed before the final test evaluation.

It is an experimental threshold, not a clinically established threshold or recommended clinical alert boundary.

## 10. Final Independent Test Evaluation

The final calibrated XGBoost model was evaluated on the untouched test dataset.

**Test encounters:** 14,913  
**Actual readmission prevalence:** 11.12%  
**Number of predictors:** 41  
**Evaluation threshold:** 0.122749

### Test metrics

| Metric | Test result |
|---|---:|
| Accuracy | 0.665996 |
| Precision | 0.167766 |
| Recall | 0.506031 |
| F1-score | 0.251990 |
| Specificity | 0.686005 |
| ROC-AUC | 0.642998 |
| PR-AUC | 0.198555 |
| Brier score | 0.095668 |
| Log loss | 0.334986 |
| Mean predicted probability | 0.114515 |
| Actual prevalence | 0.111178 |

### Test confusion matrix

| | Predicted: No readmission | Predicted: Readmission |
|---|---:|---:|
| Actual: No readmission | 9,093 | 4,162 |
| Actual: Readmission | 819 | 839 |

The model identified 839 of the 1,658 actual readmissions in the test set.

It also produced 4,162 false-positive predictions.

This represents a substantial false-positive alert burden.

### Validation versus test comparison

| Metric | Validation | Test |
|---|---:|---:|
| ROC-AUC | 0.642652 | 0.642998 |
| PR-AUC | 0.205304 | 0.198555 |
| Brier score | 0.099677 | 0.095668 |
| Log loss | 0.345940 | 0.334986 |
| Precision | 0.176209 | 0.167766 |
| Recall | 0.500575 | 0.506031 |
| Specificity | 0.690836 | 0.686005 |

The results show broadly similar ranking and recall performance across validation and test datasets.

This is internal evaluation on different patient-grouped partitions of the same source dataset, not external validation.

## 11. Feature Importance and Interpretation

### Built-in XGBoost importance

The three diagnosis fields dominated the aggregated built-in importance:

| Feature | Aggregated importance |
|---|---:|
| diag_1 | 0.309425 |
| diag_3 | 0.279783 |
| diag_2 | 0.249942 |
| age | 0.021573 |
| number_inpatient | 0.014900 |
| admission_source_id | 0.014566 |
| admission_type_id | 0.011465 |

These values represent model-specific split-based importance aggregated across encoded categories. They do not establish causation or clinical importance.

### Permutation importance

The grouped permutation experiment showed the following mean PR-AUC decreases:

| Feature | PR-AUC decrease |
|---|---:|
| number_inpatient | 0.061889 |
| diag_1 | 0.006802 |
| diag_2 | 0.002858 |
| diag_3 | 0.002164 |
| admission_source_id | 0.000772 |
| number_emergency | 0.000605 |
| age | 0.000202 |
| number_outpatient | -0.000114 |

The number of previous inpatient encounters was the most influential feature in this permutation experiment.

### Historical inpatient admissions

Readmission rates increased with the number of previous inpatient admissions.

| Previous inpatient admissions | Training readmission rate | Validation readmission rate |
|---|---:|---:|
| 0 | 8.53% | 8.87% |
| 1 | 13.31% | 13.45% |
| 2 | 18.56% | 17.05% |
| 3 | 20.76% | 22.52% |
| 4 | 23.87% | 26.27% |
| 5 or more | 36.84% | 37.66% |

This is a dataset-specific association, not evidence of causation.

## 12. Feature Ablation Experiment

A separate XGBoost model was trained without `number_inpatient`.

The reduced model used 40 original features instead of 41.

Both models were trained and calibrated using the same respective model-fitting and calibration partitions.

### Validation comparison

| Metric | Original model | Reduced model |
|---|---:|---:|
| ROC-AUC | 0.642652 | 0.613555 |
| PR-AUC | 0.205304 | 0.171490 |
| Brier score | 0.099677 | 0.101251 |
| Log loss | 0.345940 | 0.351760 |

Removing `number_inpatient` reduced predictive performance.

At approximately 50% recall:

| Metric | Original model | Reduced model |
|---|---:|---:|
| Precision | 17.62% | 16.30% |
| Recall | 50.06% | 50.00% |
| Specificity | 69.08% | 66.07% |
| False positives | 4,072 | 4,469 |

The findings support retaining this feature in the provisional model.

## 13. Preliminary Subgroup Performance Audit

Subgroup analysis was performed on validation data at the common threshold of 0.122749.

These analyses are exploratory and do not constitute a formal fairness certification.

### Age-wise analysis

Recall and specificity varied across age groups.

Among adult groups, recall was approximately 45.9% to 51.4% for the 30–40 through 90–100 categories.

Specificity was lower in some older groups, including:

- 70–80: 65.89%
- 80–90: 58.84%
- 90–100: 61.33%

Small groups, particularly 0–10 and 10–20, have limited observations and should not be used to draw strong conclusions.

### Gender-wise analysis

| Metric | Female | Male |
|---|---:|---:|
| Encounters | 8,075 | 6,836 |
| Readmission rate | 12.06% | 11.21% |
| Recall | 51.54% | 48.17% |
| Precision | 17.81% | 17.36% |
| Specificity | 67.37% | 71.07% |
| Predicted-positive rate | 34.91% | 31.09% |

Gender-wise precision and recall were relatively close, with some differences in specificity and predicted-positive rates.

These observations do not establish that the model is fair or free from bias.

## 14. Limitations

1. The source dataset is historical and concerns diabetes-related hospital encounters.
2. The dataset does not represent all post-discharge patients.
3. The source data may not reflect current clinical practice or present-day hospital populations.
4. The model has not undergone external validation.
5. The test evaluation is an internal holdout evaluation, not prospective clinical validation.
6. Positive readmission encounters are relatively uncommon.
7. Precision is low at the selected threshold, resulting in a substantial false-positive burden.
8. Threshold selection is exploratory and not clinically established.
9. Feature importance is model-dependent and does not demonstrate causality.
10. Subgroup analyses are preliminary and require more comprehensive fairness evaluation.
11. The availability and timing of every predictor must be verified for the intended prediction point.
12. Performance may change substantially across hospitals, patient populations and healthcare systems.

## 15. Safety and Ethical Considerations

- The model is experimental and not clinically validated.
- Predictions must not independently determine patient care.
- A clinician must remain responsible for clinical decisions.
- No patient should be denied care based on a model prediction.
- Any future deployment requires clinical validation, privacy safeguards, security controls and appropriate governance.
- Human review is required before translating model output into patient-facing action.
- Synthetic check-in data and synthetic discharge summaries are not clinical evidence and must not be treated as validated clinical training labels.

## 16. Future Work

Recommended future work includes:

- External validation using an independent hospital dataset.
- Prospective evaluation before any clinical use.
- Calibration assessment across patient subgroups.
- More comprehensive fairness analysis.
- Investigation of alternative operating thresholds based on workflow requirements.
- Evaluation of alert burden and clinician workload.
- Feature availability and temporal leakage review.
- Monitoring for data drift and model performance deterioration.
- Clinical review of intended-use requirements.

## 17. Final Model Status

**Status: Experimental prototype – internal evaluation completed.**

The calibrated XGBoost model achieved a test ROC-AUC of 0.6430 and PR-AUC of 0.1986 at the reported evaluation stage.

The model demonstrates modest discrimination on the selected UCI cohort, with a substantial false-positive burden at the exploratory threshold.

It is suitable for demonstration and further research within the BioForge prototype, but it is not ready for clinical deployment.

---
*Prepared for the BioForge 2026 PostCare Companion project.*
