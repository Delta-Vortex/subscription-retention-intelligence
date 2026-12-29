# Validation

All figures below are for the synthetic data. The same checks run on the KKBox files locally.

## Three independent comparisons

| Comparison | Figures | Matching |
|---|---:|---:|
| Customer expiries, all attributes: SQL against Python | 507,471 | 507,471 |
| Monthly KPIs: SQL against Python | 265 | 265 |
| Cohort sizes and retention: SQL against Python | 654 | 654 |
| Power BI against PostgreSQL | 7,643 | 7,643 |

**SQL against Python** (`scripts/validate.py`). A plain Python program reads the CSV files and follows each customer's transactions one by one. It shares no code with the SQL, which works with window functions on whole tables. Cohorts are compared both as customer counts and as retained customers.

**Power BI against PostgreSQL** (`scripts/reconcile.py`). The DAX query "Reconciliation export" calculates 36 measures by month, year, segment, tenure and combinations of these, plus every cohort cell and the return curve. The measure logic is written again in Python from the reporting tables, so an error in a DAX measure or a relationship shows up as a difference.

**Churn labels** (`scripts/check_labels.py`). The source supplies churn labels for February 2017. In the synthetic data, 21,567 of 21,574 labelled customers get the same outcome. The labels are made from the histories before defects are planted, so a few differences are expected.

On the KKBox files the labels need care. They give one outcome per customer, while this project gives one per expiry month, and a label can disagree with a purchase that is visible in the transactions. Differences are therefore investigated customer group by customer group, and the results stay with the local analysis.

## Filter scenarios

Tested in the live report. The expected values were calculated separately from PostgreSQL.

| # | Scenario | Result |
|---|---|---|
| 1 | Year 2016 | 29,920 active, 17,525 churned, churn rate 7.4%, exposure 1.78M |
| 2 | Year 2016, manual renewal | Churn rate 19.7%, exposure 976K. The filters carry over to the other pages |
| 3 | The same, 25% illustrative reduction | 244K |
| 4 | Free periods only | Churn rate 43.5%, free to paid 56.5%, exposure 0 |
| 5 | Existing customers | 16,465 customers, only in the January and February 2015 cohorts. Churn rate 5.2% |
| 6 | Year 2017 | March shows active subscribers but no churn rate, because its outcomes are not yet known |
| 7 | Select the "Month 1" tenure bar | Tenure 0.8 months. The return rate stays at 14.9%, because returns are not recorded by tenure |

## Automated tests

57 tests.

| Area | Covers |
|---|---|
| Lifecycle rules | 29 hand-written histories with results worked out by hand: the examples from the KKBox documentation, the 30-day boundary, the observation window, cancellations, plan changes, overlaps, reactivation, invalid rows and acquisition classes |
| Reporting tables | Every source row accounted for, one expiry per customer and month, no churn after the last measurable month, no customer identifiers |
| Statistics | A published example (Newcombe, 1998), hand-calculated values, and a case where the adjustment must remove the whole difference |

To check that the tests can fail, five errors were planted in the SQL: a 29-day limit, cancelled expiries kept, late cancellations counted, unknown outcomes counted as churn, and same-day reversals ignored. The tests caught all five.

## Problems found and fixed

| Problem | Fix |
|---|---|
| Free periods and paid subscriptions were mixed in the main churn finding | They are now reported apart |
| January 2015 showed a churn peak of about 30% | Only subscriptions bought that month are visible. The month is left out of rates |
| The change from last year compared 12 months with 11 | Found by the reconciliation. Both years now use the same months |
| Selecting a tenure band distorted the return rate | Measures that combine tables ignore the tenure filter |
| Cleaning the full data took over 11 minutes | Customer identifiers are compared byte by byte instead of by language rules |
| The last SQL step did not finish on the full data | Segments are joined on one code instead of seven text columns |
