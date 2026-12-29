# Validation

Two datasets are used. The synthetic data is public and every check was made on it. The KKBox data is private, and only some checks were made on it. No figure calculated from it is published here.

## What was checked on which data

| Check | Synthetic data | KKBox data (private) |
|---|---|---|
| 1. SQL against Python: customer expiries | All customers | A 5% sample of customers |
| 1. SQL against Python: monthly KPIs and cohorts | All | Not made: the Python calculation needs all customers in memory |
| 2. Power BI against PostgreSQL | All 7,643 exported figures | All 9,020 exported figures, in a private copy of the report |
| 3. Report pages load | All six | All six |
| 4. Filter scenarios | Seven | Five |
| 5. Source churn labels | Generated labels | **Compared, not fully reconciled** |
| 6. Automated tests | 58, on synthetic data and hand-written cases | Not applicable |

## 1. SQL against Python

`scripts/validate.py` reads the CSV files and follows each customer's transactions one by one. It shares no code with the SQL, which works with window functions on whole tables.

| Synthetic data | Figures | Matching |
|---|---:|---:|
| Customer expiries, all attributes | 507,471 | 507,471 |
| Monthly KPIs | 265 | 265 |
| Cohort sizes and retention | 654 | 654 |

On the KKBox data, every expiry of a 5% sample of customers was compared, and all match. The sample is chosen by a hash of the customer identifier.

This shows that both programs apply the same rules correctly. It does not show that the rules match KKBox's own view of churn. See section 5.

## 2. Power BI against PostgreSQL

The DAX query "Reconciliation export" calculates 36 measures by month, year, segment, tenure and combinations of these, plus every cohort cell and the return curve. `scripts/reconcile.py` writes the measure logic again in Python from the reporting tables, so an error in a DAX measure or a relationship shows up as a difference.

- **Synthetic data:** 7,643 of 7,643 figures match.
- **KKBox data:** 9,020 of 9,020 figures match. There are more figures because this data has more payment methods and channels. The comparison was made in a private copy of the report, created by `scripts/make_private_report.py`.

## 3. Report pages

All six pages were opened with each dataset, without visual errors. The KKBox data then led to two display changes, listed in the last section. They change what some charts show, not any calculated KPI. The changed pages were checked again with both datasets.

## 4. Filter scenarios

Tested in the live report with synthetic data. The expected values were calculated separately from PostgreSQL.

| # | Scenario | Result |
|---|---|---|
| 1 | Year 2016 | 29,920 active, 17,525 churned, churn rate 7.4%, exposure 1.78M |
| 2 | Year 2016, manual renewal | Churn rate 19.7%, exposure 976K. The filters carry over to the other pages |
| 3 | The same, 25% illustrative reduction | 244K |
| 4 | Free periods only | Churn rate 43.5%, free to paid 56.5%, exposure 0 |
| 5 | Existing customers | 16,465 customers, only in the January and February 2015 cohorts. Churn rate 5.2% |
| 6 | Year 2017 | March shows active subscribers but no churn rate, because its outcomes are not yet known |
| 7 | Select the "Month 1" tenure bar | Tenure 0.8 months. The return rate stays at 14.9%, because returns are not recorded by tenure |

With the KKBox data, five scenarios were tested in the private copy: paid subscriptions, year 2016, year 2016 with monthly plans, manual renewal, and year 2017. The cards and tables changed as expected, the filters carried over between pages, and the values shown agree with the reconciled figures. The values are not published.

## 5. Churn labels: an unresolved difference

KKBox supplied churn labels for its competition. They are **not the same thing as the churn KPI in this project**:

| | Churn KPI in this project | KKBox competition label |
|---|---|---|
| Unit | Customer and expiry month | Customer |
| Rule | No new purchase within 30 days after the expiry, seen in the supplied transactions | Produced by KKBox. The published code covers the test period, not these labels |
| Purpose | Management reporting | Target for a prediction competition |

On the KKBox data, most customers get the same outcome, but the churn rate from the labels is higher by a commercially relevant amount.

- Customers without a new purchase in the period agree almost completely.
- Nearly all of the remaining difference is one group: churned according to the label, although a new purchase is visible in the transactions.
- An approximation of KKBox's published method shows the same kind of conflict.
- Two explanations were tested. A different treatment of overlapping plans does not explain it. Departures at the next expiry explain only part of it.

**The cause is not known.** The calculation was not changed to force agreement, because it follows the approved business rule and the visible transactions. Anyone who uses the KPI should know that KKBox's own view of churn may be higher. The figures are in the private analysis.

In the synthetic data, 21,567 of 21,574 generated labels agree. They are made before defects are planted, so a few differences are expected. This says nothing about the KKBox labels.

## 6. Automated tests

58 tests.

| Area | Covers |
|---|---|
| Lifecycle rules | 29 hand-written histories with results worked out by hand: the examples from the KKBox documentation, the 30-day boundary, the observation window, cancellations, plan changes, overlaps, reactivation, invalid rows and acquisition classes |
| Reporting tables | Every source row accounted for, one expiry per customer and month, no churn after the last measurable month, no customer identifiers |
| Statistics | A published example (Newcombe, 1998), hand-calculated values, a case where the adjustment must remove the whole difference, and one where only part of the customers can be compared |

To check that the tests can fail, five errors were planted in the SQL: a 29-day limit, cancelled expiries kept, late cancellations counted, unknown outcomes counted as churn, and same-day reversals ignored. The tests caught all five.

## Problems found and fixed

| Problem | Fix |
|---|---|
| The full data showed unreliable values that the synthetic data had not: 100% churn in tiny groups, and jumps at the end of the return curve | The bars leave out groups below 100 expiring subscribers, and the curve stops after one year |
| The automatic renewal gap was described as falling from 16.8 to 7.3 points | Those numbers describe different customers. The gap before matching is now shown for the matched group, and the share of customers it covers is always stated |
| Free periods and paid subscriptions were mixed in the main churn finding | They are now reported apart |
| January 2015 showed a churn peak of about 30% | Only subscriptions bought that month are visible. The month is left out of rates |
| The change from last year compared 12 months with 11 | Found by the reconciliation. Both years now use the same months |
| Selecting a tenure band distorted the return rate | Measures that combine tables ignore the tenure filter |
| Cleaning the full data took over 11 minutes | Customer identifiers are compared byte by byte instead of by language rules |
| The last SQL step did not finish on the full data | Segments are joined on one code instead of seven text columns |
