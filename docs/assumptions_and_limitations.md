# Assumptions and limitations

## What this project is

A portfolio simulation. The business request and the manager are simulated. **All published figures come from synthetic data** made by `scripts/make_demo_data.py`. They show how the solution works and are not results of KKBox or any other company. See [data access](data_access.md).

## Limits of the source

| Limit | Effect |
|---|---|
| History starts on 1 January 2015 | Longer plans bought earlier are not visible until they renew. Early subscriber counts are too low, and part of the growth in 2015 is not real |
| History ends on 31 March 2017 | Later outcomes are unknown and are never counted as churn |
| Customers were selected for a competition | The customers may not represent the whole business |
| KKBox's own churn labels differ from the calculated outcomes for a group of customers | The cause is not known. KKBox's view of churn may be higher than this KPI. See [validation](validation.md) |
| No reason for leaving | The data can show who leaves and when, not why |
| Payment methods, channels and cities are codes | No names are available, so none are guessed |
| Ages contain impossible values | Ages outside 10 to 80 are Unknown |
| Exact copies may be real double payments | They cannot be told apart from repeated records. One is kept |
| No refunds, costs or marketing activity | No net revenue, lifetime value or campaign effect |

## Limits of the analysis

- **Differences between groups are associations.** Customers choose their plan, payment method and renewal type, so those who choose automatic renewal may differ in ways the data does not show.
- The adjusted comparison describes only customers with a comparable match, not all customers. It removes differences in plan length, payment status, tenure, payment method and acquisition class. It cannot remove unrecorded differences.
- Intervals describe random variation in one month. They do not cover errors in the source or the way customers were selected.
- "Churn above average" shows where churn is concentrated, not how much could be saved.
- The churn reduction on the opportunities page is chosen by the user. It is not a forecast.
