# PostCare Companion - ML Inference API Contract

## 1. Model Information

- Model: PostCare Companion Readmission Predictor
- Version: 1.0.0
- Algorithm: XGBoost Classifier
- Calibration: Sigmoid
- Prediction target: readmission_30d
- Prediction horizon: 30 days
- Exploratory threshold: 0.122749
- Status: Experimental prototype - not clinically validated

## 2. Input Contract

The model requires all 41 features listed below.
All required fields must be present and non-null.

### Numerical Features

- `time_in_hospital`
- `num_lab_procedures`
- `num_procedures`
- `num_medications`
- `number_outpatient`
- `number_emergency`
- `number_inpatient`
- `number_diagnoses`
- `max_glu_serum_not_recorded`
- `A1Cresult_not_recorded`

### Categorical Features

- `gender`
- `age`
- `admission_type_id`
- `admission_source_id`
- `diag_1`
- `diag_2`
- `diag_3`
- `max_glu_serum`
- `A1Cresult`
- `metformin`
- `repaglinide`
- `nateglinide`
- `chlorpropamide`
- `glimepiride`
- `acetohexamide`
- `glipizide`
- `glyburide`
- `tolbutamide`
- `pioglitazone`
- `rosiglitazone`
- `acarbose`
- `miglitol`
- `troglitazone`
- `tolazamide`
- `insulin`
- `glyburide-metformin`
- `glipizide-metformin`
- `metformin-rosiglitazone`
- `metformin-pioglitazone`
- `change`
- `diabetesMed`

Values must follow the definitions and encoding of the
UCI Diabetes 130-US Hospitals dataset.

Additional fields are ignored by the current inference module.

## 3. Output Contract

The prediction response contains:

- model_name
- model_version
- prediction_target
- prediction_horizon
- predicted_readmission_probability
- above_exploratory_threshold
- exploratory_threshold
- status
- disclaimer

The probability is a model estimate, not a clinical assessment.

## 4. Error Handling

The inference module rejects:

- Inputs that are not dictionaries.
- Missing required features.
- Null or missing values.
- Invalid numerical values.
- Lists, dictionaries, tuples or sets used as feature values.

The backend must handle these errors and return an appropriate
validation response. It must not invent missing values.

## 5. Integration Example

Import the prediction function:

    from src.models.predict_readmission_risk import predict_readmission

Call it using a dictionary containing the 41 required features:

    result = predict_readmission(patient_features)

The backend can serialize the returned dictionary as JSON.

## 6. Important Limitations

- The model was trained on diabetes-related hospital encounters.
- It has not been clinically validated.
- It must not be used for diagnosis or clinical triage.
- The threshold is exploratory, not clinically approved.
- It is not a general-purpose predictor for all
  post-hospitalisation patients.
- Input values must preserve the training dataset's
  feature meanings and encoding.
