# Business rules

## Cancellation, expiry, renewal, churn and reactivation

| Event | Rule |
|---|---|
| Cancellation | A source row with `is_cancel = 1`. It can move the expiry date to an earlier day. It is **not churn** |
| Expiry | The last day covered after all transactions known by then |
| Renewal | A new purchase before the expiry, or at most 30 days after it |
| Confirmed churn | No new purchase within 30 days after the expiry |
| Reactivation | A purchase more than 30 days after the expiry. It starts a new observed subscription, and the earlier churn stays churn |
| Outcome not yet known | No renewal so far, but the expiry month does not have a complete 30-day window |

The 30-day definition comes from the KKBox data description. The KPI is calculated from the supplied transactions and is not the same as the churn labels of the competition. See [validation](validation.md).

## Churn rate

> Confirmed churners ÷ eligible expiring subscribers × 100, by expiry month

- **One count per customer and expiry month.** If several expiries fall in one month, the last one counts. Early renewals, repeated rows and several short plans therefore cannot inflate the denominator.
- **Only complete months.** The source ends on 31 March 2017, so February 2017 is the last expiry month in which all outcomes are known. March expiries without a renewal are "outcome not yet known". Some expiries on 1 March have a full window too, but they are kept with the rest of their month.
- **The first month is left out.** In January 2015 only subscriptions bought in that month are visible, mostly short ones, which would show a misleading peak.
- **Sensitivity.** "Churn Rate Without Prepaid" leaves out customers who had already renewed before the expiry month began.

## Overlaps and repeated transactions

| Situation | Treatment |
|---|---|
| Exact copies of a row, within or across files | One copy is kept |
| Several transactions on one day | One event. A cancellation of the same plan and payment method follows its purchase. A cancellation of another plan is a plan change, so the purchase counts |
| Purchase during current coverage | Early renewal. Coverage ends on the later of the two dates |
| Shorter plan bought during a longer one | The longer coverage stays |
| Cancellation during coverage | Resets the expiry date |
| Cancellation after the subscription ended | Ignored |

## First observed subscription and acquisition

The first purchase in the data is an **observation**, not proof of acquisition. Customers get one of three classes:

| Class | Rule |
|---|---|
| Likely new | Registered inside the observed period, and first purchase at most 30 days after registration |
| Existing | Signs of an earlier subscription: the history opens with a cancellation, the first purchase adds to earlier coverage, or the customer registered before 2015 and buys in the first 45 days |
| Unknown history | Everyone else, including customers without a member record |

Cohorts use the month of the first observed purchase. The cohort page opens with likely new customers only.

## Cohort retention

Month *n* is the share of a cohort without confirmed churn 30*n* + 15 days after the first purchase. The extra 15 days place the measurement in the middle of a monthly cycle, so a payment one day late has no effect. A cell stays blank until every customer in the cohort can be observed for that long plus 30 days. Customers who left and returned are not counted as retained.

## KPIs

| KPI | Definition |
|---|---|
| Active subscribers | Covered on the last day of the last selected month |
| New observed subscribers | First purchase in the data falls in the month |
| Churned subscribers | Confirmed churn, by expiry month |
| Churn rate | Churned ÷ expiring subscribers |
| Renewal rate | Renewed ÷ expiring subscribers. Always 100% minus the churn rate |
| Subscriber retention rate | 1 minus churned ÷ active on the last day of the month before. Includes subscribers with nothing due, so it is higher than the renewal rate |
| Reactivated subscribers | Bought again after confirmed churn, by month of return |
| Average observed tenure | Days from the start of the current subscription to its expiry, ÷ 30 |
| Average payment per subscriber | Payments ÷ paying subscribers, per month |
| Customer revenue to date | All observed payments up to the selected month |
| Revenue exposure | Last valid subscription payment ÷ plan days × 30, for churned subscribers |
| Past payments of churned | Payments during the subscriptions that ended |

Over several months, churned and expiring subscribers are added up. A customer who leaves twice counts twice.

## Money

- Amounts are in New Taiwan Dollars (NTD), as in the source.
- **Payments are not recognised revenue.** A yearly payment counts in the month it was made.
- **Cancellation rows are not payments.** They often repeat the plan price.
- **Refunds:** the source has no refund field, so refunds cannot be identified or deducted.
- **Exposure** needs a paid plan with a known length. Free periods and plans of 0 days are left out. It is past spending scaled to 30 days: not guaranteed lost revenue, recurring revenue or lifetime value.
- **Recurring revenue and lifetime value are not calculated.** The source has no contract terms, revenue recognition, costs or margins, and history is cut off at both ends.

## Free periods

A subscription with a payment of 0 counts as a subscriber and in retention. The "Paid or free" filter uses the payment of the relevant subscription period. Free periods are left out of exposure and kept in "Free to paid", the share of expiring free periods followed by a paid subscription within 30 days.
