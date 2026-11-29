# FINAL MODEL EVALUATION REPORT
## BioForge 2026 – PostCare Companion

**Model:** Calibrated XGBoost Classifier  
**Evaluation status:** Internal holdout evaluation completed  
**Model status:** Experimental prototype – not clinically validated

---

## 1. Executive Summary

This report documents the development and evaluation of a machine-learning model intended to estimate the likelihood of 30-day hospital readmission.

The modelling experiments used the UCI Diabetes 130-US Hospitals dataset. Logistic Regression, Random Forest and XGBoost were investigated. Class-weighted models initially demonstrated poor probability calibration. A separate calibration dataset was subsequently introduced, and sigmoid calibration was applied.

The calibrated XGBoost model was retained as the provisional model following comparative evaluation, threshold exploration, feature importance analysis and feature ablation.

The final model was evaluated on an untouched, patient-grouped test set containing 14,913 encounters.

### Final test performance

| Metric | Result |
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
| Actual readmission prevalence | 0.111178 |

The model detected 839 of the 1,658 actual readmissions in the test set. It generated 4,162 false-positive predictions.

The results indicate modest discrimination and a substantial false-positive burden. The model is suitable for experimental demonstration and further research, not clinical deployment.

---

## 2. Project Context and Objective

PostCare Companion is a post-hospitalisation recovery support prototype.

Its broader objectives include:

- Structuring information from discharge summaries.
- Organising medicines, follow-ups, pending investigations and recovery instructions.
- Supporting patient and caregiver check-ins.
- Demonstrating adherence tracking and recovery monitoring.
- Exploring readmission-risk estimation.

The machine-learning component investigated in this report addresses one specific task:

**Predict whether a hospital encounter will be followed by readmission within 30 days.**

This prediction task is separate from the discharge-summary extraction and recovery-instruction workflows.

The readmission model does not determine medication instructions, rehabilitation prescriptions or clinical urgency.

---

## 3. Dataset Description

### 3.1 Source

UCI Diabetes 130-US Hospitals dataset.

- Original encounters: 101,766
- Original variables: 50
- Unique patients in the original dataset: 71,518

### 3.2 Cohort selection

Encounters with discharge disposition codes 11, 13, 14, 19, 20 and 21 were excluded.

The resulting eligible cohort contained:

- 99,343 encounters
- 69,990 unique patients

The resulting target was:

- `1`: Readmitted within 30 days.
- `0`: No readmission within 30 days.

### 3.3 Target distribution

| Outcome | Encounters | Percentage |
|---|---:|---:|
| No readmission within 30 days | 88,029 | 88.61% |
| Readmission within 30 days | 11,314 | 11.39% |
| Total | 99,343 | 100% |

The positive outcome represents a minority of encounters. This class imbalance influenced the model-development strategy.

### 3.4 Dataset limitations

The dataset concerns hospital encounters involving patients with diabetes. It is not representative of all patients discharged from hospitals.

Its historical records may not reflect current clinical practice, hospital workflows or contemporary patient populations.

Performance on this dataset cannot be assumed to generalise to other diseases, hospitals or healthcare systems.

---

## 4. Data Preparation and Splitting

Patient-level grouping was used to reduce the risk of patient overlap between data partitions.

### 4.1 Data partitions

| Partition | Encounters | Unique patients |
|---|---:|---:|
| Original training pool | 69,519 | 48,993 |
| Model-fitting subset | 55,644 | 39,194 |
| Calibration subset | 13,875 | 9,799 |
| Validation | 14,911 | 10,498 |
| Test | 14,913 | 10,499 |

The original training pool was divided into model-fitting and calibration subsets using patient-grouped splitting.

The validation and test sets were kept separate from model fitting and calibration.

### 4.2 Preprocessing decisions

The preprocessing workflow included:

- Conversion of question-mark values to explicit unknown categories where appropriate.
- Treatment of missing weight values as missing.
- Explicit representation of unrecorded laboratory results.
- Creation of missingness indicators for glucose and HbA1c result fields.
- One-hot encoding of categorical variables.
- Grouping of rare categories using a minimum frequency of 10.
- Standard scaling of numerical features.

The preprocessing pipeline was fitted only on model-fitting data.

### 4.3 Feature exclusions

The primary model excluded:

- `encounter_id`: identifier.
- `patient_nbr`: grouping and audit identifier, not a predictor.
- `readmitted`: original outcome field.
- `readmission_30d`: target.
- `weight`: extensive missingness.
- `race`: retained for separate fairness consideration.
- `examide` and `citoglipton`: constant features.
- `glimepiride-pioglitazone`: constant feature.

`discharge_disposition_id`, `payer_code` and `medical_specialty` were investigated separately and excluded from the primary feature set.

---

## 5. Model Development

Three modelling approaches were evaluated:

1. Logistic Regression.
2. Random Forest.
3. XGBoost.

### 5.1 Initial model comparison

The initial models were trained on the complete original training pool using class-weighting approaches.

Validation results at the default threshold of 0.5:

| Metric | Logistic Regression | Random Forest | XGBoost |
|---|---:|---:|---:|
| Accuracy | 0.645765 | 0.695057 | 0.663470 |
| Precision | 0.175165 | 0.183254 | 0.176726 |
| Recall | 0.548851 | 0.466667 | 0.514943 |
| F1-score | 0.265573 | 0.263166 | 0.263142 |
| ROC-AUC | 0.641580 | 0.648914 | 0.643669 |
| PR-AUC | 0.208279 | 0.196094 | 0.209376 |

No model demonstrated a decisive advantage across all metrics.

### 5.2 Initial calibration problem

The initial class-weighted models produced mean predicted probabilities substantially higher than the actual validation prevalence.

| Model | Mean predicted probability | Brier score | Log loss |
|---|---:|---:|---:|
| XGBoost | 0.454019 | 0.219618 | 0.630389 |
| Random Forest | 0.464638 | 0.221311 | 0.634719 |
| Logistic Regression | 0.462667 | 0.227681 | 0.651102 |

The validation prevalence was 0.116692.

The constant-prevalence baseline had a Brier score of 0.103083 and log loss of 0.360322.

The initial weighted models therefore performed poorly as probability estimators, despite demonstrating some ranking ability.

---

## 6. Probability Calibration

A separate calibration split was created within the original training pool.

The base models were fitted on 55,644 encounters. The calibration subset contained 13,875 encounters.

The base models were frozen and calibrated using sigmoid calibration through `CalibratedClassifierCV` and `FrozenEstimator`.

### 6.1 Calibrated validation comparison

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | Brier | Log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| XGBoost | 0.883308 | 0 | 0 | 0 | 0.642652 | 0.205304 | 0.099677 | 0.345940 |
| Logistic Regression | 0.882905 | 0.428571 | 0.010345 | 0.020202 | 0.634001 | 0.205615 | 0.099822 | 0.347033 |
| Random Forest | 0.883308 | 0 | 0 | 0 | 0.647844 | 0.196995 | 0.099886 | 0.345688 |

The calibrated models had mean predicted probabilities close to the validation prevalence.

At a threshold of 0.5, almost no positive cases were predicted. This demonstrated that calibration and threshold selection are separate considerations.

XGBoost had a marginally better Brier score, while Random Forest had a marginally better log loss. Differences were small.

XGBoost was retained as the provisional candidate for subsequent experiments.

---

## 7. Threshold Analysis

Threshold exploration was performed using validation predictions.

The objective was to understand the trade-off between recall, precision, specificity and the number of predicted-positive encounters.

### 7.1 Exploratory threshold analysis

The best F1 operating points in the tested range were:

| Model | Threshold | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| XGBoost | 0.14 | 0.196535 | 0.417241 | 0.267206 |
| Random Forest | 0.12 | 0.172304 | 0.562069 | 0.263754 |
| Logistic Regression | 0.14 | 0.199573 | 0.375862 | 0.260714 |

These thresholds were selected on validation data and were exploratory.

### 7.2 Recall-target comparison

| Target recall | Model | Selected threshold | Precision | Actual recall | Specificity |
|---:|---|---:|---:|---:|---:|
| 40% | XGBoost | 0.14 | 0.196535 | 41.72% | 77.47% |
| 40% | Random Forest | 0.14 | 0.187801 | 42.64% | 75.64% |
| 40% | Logistic Regression | 0.13 | 0.184076 | 43.45% | 74.56% |
| 50% | XGBoost | 0.12 | 0.173586 | 51.67% | 67.50% |
| 50% | Logistic Regression | 0.12 | 0.173535 | 51.55% | 67.57% |
| 50% | Random Forest | 0.12 | 0.172304 | 56.21% | 64.33% |
| 60% | Random Forest | 0.11 | 0.165802 | 64.25% | 57.29% |
| 60% | XGBoost | 0.10 | 0.158181 | 66.95% | 52.93% |
| 60% | Logistic Regression | 0.10 | 0.150044 | 68.56% | 48.69% |

The results demonstrate the trade-off between finding more readmissions and generating more false-positive alerts.

The threshold ultimately used for the final test evaluation was 0.122749, selected using validation data to achieve approximately 50% recall.

This is an experimental threshold, not a clinically established operating threshold.

---

## 8. Feature Importance and Interpretation

### 8.1 Built-in XGBoost importance

The highest aggregated importance values were:

| Feature | Importance |
|---|---:|
| diag_1 | 0.309425 |
| diag_3 | 0.279783 |
| diag_2 | 0.249942 |
| age | 0.021573 |
| number_inpatient | 0.014900 |
| admission_source_id | 0.014566 |
| admission_type_id | 0.011465 |

The three diagnosis variables accounted for approximately 83.91% of aggregated built-in importance.

However, built-in importance does not directly measure the performance contribution of an individual original feature.

### 8.2 Diagnosis distribution

The diagnosis fields contained hundreds of unique categories.

| Feature | Unique categories | Top 10 categories' share |
|---|---:|---:|
| diag_1 | 664 | 35.60% |
| diag_2 | 674 | 42.65% |
| diag_3 | 705 | 45.57% |

The top ten diagnosis categories did not account for the entire distribution.

### 8.3 Grouped permutation importance

Permutation importance was evaluated on the validation dataset.

| Feature | Mean PR-AUC decrease |
|---|---:|
| number_inpatient | 0.061889 |
| diag_1 | 0.006802 |
| diag_2 | 0.002858 |
| diag_3 | 0.002164 |
| admission_source_id | 0.000772 |
| number_emergency | 0.000605 |
| age | 0.000202 |
| number_outpatient | -0.000114 |

The historical inpatient encounter count had the largest observed contribution in this experiment.

The permutation experiment used three repetitions per feature. The results are exploratory and may be affected by feature interactions, correlations and sampling variation.

---

## 9. Historical Inpatient Utilisation Analysis

The number of inpatient encounters during the preceding year was examined separately.

### 9.1 Training and validation readmission rates

| Previous inpatient admissions | Training rate | Validation rate |
|---:|---:|---:|
| 0 | 8.53% | 8.87% |
| 1 | 13.31% | 13.45% |
| 2 | 18.56% | 17.05% |
| 3 | 20.76% | 22.52% |
| 4 | 23.87% | 26.27% |
| 5 or more | 36.84% | 37.66% |

Both partitions showed a consistent increase in readmission rates with increasing previous inpatient admissions.

This is an association within the UCI dataset and does not demonstrate causation.

### 9.2 Feature ablation

A separate XGBoost model was trained without `number_inpatient`.

| Metric | Original 41-feature model | Reduced 40-feature model |
|---|---:|---:|
| ROC-AUC | 0.642652 | 0.613555 |
| PR-AUC | 0.205304 | 0.171490 |
| Brier score | 0.099677 | 0.101251 |
| Log loss | 0.345940 | 0.351760 |

Removing the feature reduced validation performance.

At approximately 50% recall:

| Metric | Original | Reduced |
|---|---:|---:|
| Precision | 17.62% | 16.30% |
| Recall | 50.06% | 50.00% |
| Specificity | 69.08% | 66.07% |
| False positives | 4,072 | 4,469 |

The results supported retaining `number_inpatient` in the provisional model.

The ablation model was an exploratory experiment. It was not evaluated on the final test set.

---

## 10. Preliminary Subgroup Performance Audit

The subgroup analysis was performed on validation data at a common threshold of 0.122749.

### 10.1 Age-wise performance

| Age group | Encounters | Actual readmissions | Recall | Precision | Specificity |
|---|---:|---:|---:|---:|---:|
| 0–10 | 16 | 0 | N/A | N/A | 100.00% |
| 10–20 | 120 | 8 | 12.50% | 14.29% | 94.64% |
| 20–30 | 260 | 33 | 81.82% | 27.84% | 69.16% |
| 30–40 | 570 | 74 | 51.35% | 22.89% | 74.19% |
| 40–50 | 1,464 | 159 | 45.91% | 18.20% | 74.87% |
| 50–60 | 2,668 | 302 | 47.68% | 21.40% | 77.64% |
| 60–70 | 3,243 | 343 | 50.15% | 16.27% | 69.48% |
| 70–80 | 3,731 | 465 | 50.97% | 17.54% | 65.89% |
| 80–90 | 2,420 | 299 | 50.84% | 14.83% | 58.84% |
| 90–100 | 419 | 57 | 47.37% | 16.17% | 61.33% |

The analysis showed variation across age groups, particularly in specificity.

Small age groups require cautious interpretation.

### 10.2 Gender-wise performance

| Metric | Female | Male |
|---|---:|---:|
| Encounters | 8,075 | 6,836 |
| Readmission rate | 12.06% | 11.21% |
| Recall | 51.54% | 48.17% |
| Precision | 17.81% | 17.36% |
| Specificity | 67.37% | 71.07% |
| Predicted-positive rate | 34.91% | 31.09% |

Gender-wise precision and recall were relatively close, while specificity differed modestly.

These analyses are preliminary. They do not constitute a formal fairness assessment or establish that the model is free from bias.

---

## 11. Final Independent Test Evaluation

The selected calibrated XGBoost model was evaluated on the untouched test dataset.

The original 41-feature preprocessing pipeline was used. The model was not retrained or recalibrated using test data.

The threshold remained fixed at 0.122749.

### 11.1 Test metrics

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

### 11.2 Test confusion matrix

| | Predicted 0 | Predicted 1 |
|---|---:|---:|
| Actual 0 | 9,093 | 4,162 |
| Actual 1 | 819 | 839 |

The model detected approximately 50.60% of actual readmissions.

It produced 4,162 false-positive predictions, demonstrating a substantial potential alert workload.

### 11.3 Validation and test comparison

| Metric | Validation | Test |
|---|---:|---:|
| ROC-AUC | 0.642652 | 0.642998 |
| PR-AUC | 0.205304 | 0.198555 |
| Brier score | 0.099677 | 0.095668 |
| Log loss | 0.345940 | 0.334986 |
| Precision | 0.176209 | 0.167766 |
| Recall | 0.500575 | 0.506031 |
| Specificity | 0.690836 | 0.686005 |

The similar ROC-AUC and recall results indicate broadly consistent performance across the validation and test partitions.

The test PR-AUC is slightly lower than the validation PR-AUC.

This is an internal holdout evaluation, not independent external validation.

---

## 12. Interpretation and Model Selection

Calibrated XGBoost was retained as the provisional model because:

- Its probability scores improved after separate sigmoid calibration.
- Its validation ranking performance was competitive with the other models.
- Its recall-target performance was competitive.
- Its feature ablation experiment demonstrated the contribution of historical inpatient utilisation.
- Its validation and test ROC-AUC values were similar.

The model nevertheless has important limitations:

- Modest discrimination.
- Low precision at the selected threshold.
- Substantial false-positive burden.
- No external clinical validation.
- Limited generalisability beyond the source population.

The selected model should be considered an experimental candidate, not a clinically validated readmission prediction system.

---

## 13. Data Leakage and Prediction-Time Considerations

The model is intended to estimate readmission risk at discharge.

Before any deployment, each predictor must be verified as available at the intended prediction time.

Historical utilisation variables refer to prior encounters and may be available at discharge.

Other variables, including laboratory, medication, procedure and discharge-related fields, require explicit confirmation of their availability and timing.

The model must not use information generated after the intended prediction time.

The patient-level split reduces patient overlap but does not establish temporal or external validity.

---

## 14. Safety, Ethics and Intended Use

The model is an experimental prototype.

It must not independently determine patient care, discharge decisions, treatment, medication or rehabilitation instructions.

Any future clinical use would require:

- External validation.
- Prospective evaluation.
- Clinical review and governance.
- Privacy and security safeguards.
- Fairness and subgroup evaluation.
- Assessment of false-positive workload.
- Monitoring for drift and performance deterioration.

A clinician must remain responsible for clinical decisions.

No patient should be denied care based on a model prediction.

---

## 15. Recommendations for Future Work

1. Validate on a separate, independent hospital dataset.
2. Assess temporal validity of every predictor.
3. Conduct a more comprehensive calibration assessment.
4. Evaluate subgroup performance with uncertainty intervals.
5. Investigate the high false-positive burden.
6. Explore workflow-based threshold selection.
7. Assess alert workload and clinical review requirements.
8. Document model versioning and reproducibility.
9. Monitor performance and data drift in any future pilot.
10. Obtain clinical and governance approval before considering patient-facing use.

---

## 16. Conclusion

The BioForge 2026 PostCare Companion readmission modelling experiments produced a calibrated XGBoost prototype using the UCI Diabetes 130-US Hospitals dataset.

The final model achieved:

- Test ROC-AUC: 0.6430.
- Test PR-AUC: 0.1986.
- Test recall: 50.60%.
- Test precision: 16.78%.

The investigation also identified historical inpatient utilisation as an important predictive feature.

The results demonstrate a functioning machine-learning workflow involving patient-grouped data splitting, preprocessing, model comparison, probability calibration, threshold exploration, feature interpretation, ablation testing and independent holdout evaluation.

The model remains experimental and requires external and clinical validation before any real-world healthcare use.

---

**Report prepared for:** BioForge 2026 – PostCare Companion  
**Evaluation dataset:** UCI Diabetes 130-US Hospitals  
**Final model:** Calibrated XGBoost, 41 features  
**Final evaluation:** Patient-grouped internal test set
