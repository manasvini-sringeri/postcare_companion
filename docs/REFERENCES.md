# References and Data Sources

This document records the principal datasets and reference materials used
in the PostCare Companion prototype. Check the original publisher's
licensing and attribution requirements before redistribution.

## 1. Readmission dataset

**UCI Machine Learning Repository — Diabetes 130-US Hospitals for Years
1999–2008**

Dataset used for the experimental 30-day readmission model.

Repository:
https://archive.ics.uci.edu/dataset/296/diabetes+130-us+hospitals+for+years+1999-2008

Associated publication:

Strack, B., DeShazo, J. P., Gennings, C., Olmo, J. L., Ventura, S.,
Cios, K. J., & Clore, J. N. (2014). Impact of HbA1c measurement on
hospital readmission rates: Analysis of 70,000 clinical database patient
records. *BioMed Research International*, 2014, 781670.

https://doi.org/10.1155/2014/781670

## 2. Rehabilitation reference

**World Health Organization. (2023). Package of interventions for
rehabilitation: Module 4 — Cardiopulmonary conditions.**

ISBN: 978-92-4-007116-2.

https://www.who.int/publications/i/item/9789240071162

The project also includes WHO rehabilitation package reference PDFs for
musculoskeletal and neurological conditions. Refer to the original
documents for their publication details and licensing.

## 3. Synthetic discharge and recovery datasets

The discharge-summary and recovery-check-in datasets used in the
prototype are synthetic project datasets.

They should not be represented as real patient records or as clinical
outcome evidence.

## 4. Essential Medicines List workbook

The project includes an `Essential_Medicines_List.xlsx` reference workbook
used for exploratory medicine-name matching.

The original publisher, edition, date and redistribution licence should
be confirmed from the workbook's source before formal citation or
redistribution. Candidate matches in this project are not clinical
equivalence approvals.

## 5. Software and modelling methods

The readmission modelling workflow uses Python, pandas, scikit-learn,
XGBoost and joblib. Exact environment versions are recorded in
`requirements.txt` and the model metadata.

Refer to the respective software projects and documentation for their
licences and citation guidance.
