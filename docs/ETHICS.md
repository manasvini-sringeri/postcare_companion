# Ethics, Safety and Responsible Use

## 1. Project status

PostCare Companion is an experimental hackathon/research prototype.
It is not a clinically validated medical device or clinical decision
support system.

## 2. Data privacy

- Use synthetic or appropriately open-access de-identified data only.
- Do not upload identifiable patient records, names, addresses, medical
  record numbers or other personal health information.
- Do not place confidential hospital documents or credentials in the
  repository.
- Review dataset licences and redistribution conditions before sharing.

## 3. Discharge extraction safety

Discharge instructions are patient-specific. The extraction component
must preserve what the source document actually says.

- Use the original discharge-summary text as extraction evidence.
- Retain source-text spans for extracted items.
- Do not invent missing medication doses, durations, appointments or tests.
- Do not infer exercises or restrictions without source support.
- Preserve ambiguity and flag it for review.
- Require patient/caregiver confirmation before activating a recovery plan.
- Ensure appropriate clinical review of ambiguous or safety-critical items.

## 4. Medication safety

Medicine-name matching against a reference list is not clinical
equivalence verification.

Salt forms, combinations, synonyms and formulations may differ.
Candidate matches must not be treated as prescribing instructions or
substitutions.

## 5. Readmission prediction limitations

The experimental model:

- Was developed using diabetes-related hospital encounter data.
- Has not been externally or prospectively validated.
- Has not been validated across other hospital populations.
- Has a substantial false-positive burden.
- Uses an exploratory threshold, not a clinically established threshold.

Predictions must not independently determine discharge, treatment,
follow-up priority or access to care.

## 6. Rehabilitation safety

Explicit discharge instructions take priority over reference mappings.
A diagnosis-specific mapping must not be applied to a different diagnosis
without evidence. Provider-delivered rehabilitation session durations
must not be interpreted as patient home-exercise prescriptions.

## 7. Synthetic check-in data

Synthetic recovery check-ins are demonstration data. They are not
observations from real patients, clinical labels or evidence of treatment
effectiveness.

## 8. Human oversight

The prototype is intended to support, not replace, patients, caregivers
and qualified healthcare professionals. Safety-critical decisions require
appropriate professional judgement and approved clinical protocols.

## 9. Validation still required

Before any real-world clinical use, the system would require appropriate
clinical governance, privacy and security review, external validation,
prospective evaluation, usability testing, bias/fairness assessment and
regulatory review where applicable.
