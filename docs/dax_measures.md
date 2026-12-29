# DAX measures

Every measure in the report. All are in the `_Measures` table. Amounts are in NTD.

## Subscribers

| Measure | Definition |
|---|---|
| Active Subscribers | Subscribers covered on the last day of the last selected month. |
| New Observed Subscribers | First purchase seen in the data. Not proof of acquisition. |
| Likely New Subscribers | First observed purchase at most 30 days after registration. |
| Reactivated Subscribers | Bought again after confirmed churn. Counted in the month of return. |

## Retention

| Measure | Definition |
|---|---|
| Expiring Subscribers | Subscribers whose subscription expired, counted once per month. Only months with a complete 30-day window. |
| Churned Subscribers | Expired without a new subscription within 30 days. Counted in the month of expiry. Across months, a customer who returns and leaves again counts once for each departure. |
| Renewed Subscribers | Bought a new subscription before, or at most 30 days after, the expiry. |
| Churn Rate | Confirmed churners divided by eligible expiring subscribers. |
| Churn Rate of Larger Groups | Churn rate, shown only for groups with at least 100 expiring subscribers, because very small groups give unreliable rates. |
| Renewal Rate | Renewed subscribers divided by eligible expiring subscribers. Always 100% minus the churn rate. |
| Opening Subscribers | Subscribers active on the last day of the month before. Added up over the selected months. |
| Churned Opening Subscribers | Churned subscribers who were active on the last day of the month before. |
| Subscriber Retention Rate | Average monthly share of all subscribers, including those with nothing due, who did not churn. |
| Not Yet Known Subscribers | Expired without a renewal so far, but the 30-day window is not complete. Not counted as churn. |
| Churn Rate Without Prepaid | Sensitivity check: leaves out subscriptions already renewed before the expiry month began. |
| Churn Rate Same Month Last Year | Churn rate of the same months one year earlier. |
| Churn Rate Change | Change from the same months one year earlier, in percentage points. Uses only months that are complete in both years. |

## Lifecycle

| Measure | Definition |
|---|---|
| Cancelled Expiries | Expiring subscribers who had actively cancelled. |
| Churn Rate After Cancellation | Share of cancelled subscriptions that became confirmed churn. The others came back within 30 days. |
| Churn Without Cancellation % | Share of churned subscribers who never actively cancelled and simply did not renew. |
| Average Observed Tenure | Average observed length of the current subscription at expiry, in 30-day months. Too short for customers who joined before the data starts. |
| Free To Paid Rate | Share of expiring free periods followed by a paid subscription within 30 days. |
| Returned Within Period | Share of churned subscribers who returned within the given number of days after expiry. Only expiry months with enough time to observe it. |
| Returned Within 180 Days | Share of churned subscribers who returned within 180 days after expiry. Only expiry months with 180 observed days. |

## Cohorts

| Measure | Definition |
|---|---|
| Cohort Size | Customers by month of first observed purchase. |
| Cohort Retention | Share of the cohort without confirmed churn, 30n + 15 days after the first purchase. Blank until the whole cohort can be observed. |
| Month 1 Retention | Cohort retention at month 1. Over several cohorts, only those observed for that long. |
| Month 3 Retention | Cohort retention at month 3. Over several cohorts, only those observed for that long. |
| Month 6 Retention | Cohort retention at month 6. Over several cohorts, only those observed for that long. |
| Month 12 Retention | Cohort retention at month 12. Over several cohorts, only those observed for that long. |

## Commercial

| Measure | Definition |
|---|---|
| Payments Received | Payments in New Taiwan Dollars (NTD). Not recognised revenue. |
| Average Payment per Subscriber | Payments divided by paying subscribers, counted per month (NTD). |
| Customer Revenue to Date | All observed payments up to the last selected month (NTD). Historical spending, not lifetime value. |
| Revenue Exposure | Last valid payment of churned subscribers, scaled to 30 days (NTD). Not guaranteed lost revenue, recurring revenue or lifetime value. |
| Exposure per Churned Subscriber | Average 30-day exposure of churned subscribers with a paid plan of known length (NTD). |
| Past Payments of Churned | Payments made during the subscriptions that ended in churn (NTD). Money already received. |
| Share of Exposure | Part of the exposure in the current selection. |
| Reference Churn Rate | Churn rate of the whole selection, used as a reference for each segment. |
| Churn Above Average | Churned subscribers above what the average churn rate of the selection would give. Shows concentration, not what can be saved. |
| Selected Reduction | Illustrative reduction in churn. 10% unless one other value is chosen. |
| Illustrative Exposure Retained | Exposure multiplied by the chosen reduction (NTD). An illustration, not a forecast. |

## Labels and colours

Measures that end in "(card)" show the same value as short text. "Data Notice" states whether the data is synthetic or real, and two measures set the colours of the cohort table.

## Examples

```dax
Churn Rate = DIVIDE ( [Churned Subscribers], [Expiring Subscribers] )
```

```dax
Subscriber Retention Rate =
VAR Opening = [Opening Subscribers]
RETURN
    IF ( Opening > 0, 1 - DIVIDE ( [Churned Opening Subscribers], Opening ) )
```

```dax
Churn Rate Same Month Last Year =
VAR Months = CALCULATETABLE ( VALUES ( DimMonth[month_start] ), KEEPFILTERS ( DimMonth[is_measurable] = TRUE () ) )
VAR LastYearStarts = SELECTCOLUMNS ( Months, "Start", EDATE ( DimMonth[month_start], -12 ) )
RETURN
    CALCULATE ( [Churn Rate], REMOVEFILTERS ( DimMonth ), TREATAS ( LastYearStarts, DimMonth[month_start] ) )
```

```dax
Returned Within Period =
VAR Days = MAX ( DimReturnStep[Days since expiry] )
VAR Cutoff = CALCULATE ( MAX ( DimMonth[month_end] ), REMOVEFILTERS () )
VAR CompleteMonths = CALCULATETABLE ( FILTER ( VALUES ( DimMonth[month_key] ), CALCULATE ( MAX ( DimMonth[month_end] ) ) + Days <= Cutoff ), KEEPFILTERS ( DimMonth[is_measurable] = TRUE () ) )
VAR Churned = CALCULATE ( [Churned Subscribers], CompleteMonths, REMOVEFILTERS ( DimReturnStep ), REMOVEFILTERS ( DimTenure ) )
VAR Returned = CALCULATE ( SUM ( FactReturn[returned] ), CompleteMonths, REMOVEFILTERS ( DimReturnStep ), DimReturnStep[Days since expiry] <= Days )
RETURN
    IF ( Churned > 0, DIVIDE ( Returned + 0, Churned ) )
```
