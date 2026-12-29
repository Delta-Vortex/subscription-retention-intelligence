# Data access and publication

The project is written for [WSDM - KKBox's Churn Prediction Challenge](https://www.kaggle.com/competitions/kkbox-churn-prediction-challenge) on Kaggle.

| Topic | What the competition rules say |
|---|---|
| Permitted use | The competition, Kaggle forums, academic research and education |
| Redistribution | Not allowed. The data may not be passed to anyone who has not accepted the rules |
| Code | May be shared publicly |
| Aggregated results | Not mentioned |

Because the rules do not say whether aggregated results may be published, **no result calculated from the KKBox data is published here**. The analysis of the real data stays on the analyst's own computer.

| In this repository | Not in this repository |
|---|---|
| Original code, SQL, DAX and documentation | KKBox files or customer records |
| Power BI project files without data | Aggregated KKBox results or screenshots of them |
| Synthetic data generator, and results and screenshots from it | A Power BI file with embedded data |

Three safeguards support this:

1. `data/` and `local/` are ignored by Git. Results from the real data are written only to `local/`.
2. Every report page shows whether it contains synthetic or KKBox data.
3. The scripts use synthetic data unless `--profile real` is given.
