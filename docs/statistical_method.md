# Statistical method

Script: `scripts/retention_statistics.py`. Descriptive statistics only, no predictive models.

## Choice of customers

Group comparisons use **one expiry month**, the last complete one. Each customer then appears once. Over several months the same customers would repeat, and the intervals would look more certain than they are. Groups with fewer than 100 customers are not reported.

## Methods

| Question | Method |
|---|---|
| How certain is a churn rate? | Wilson 95% interval |
| How large is a difference in points? | Difference between a group and all other customers, with a Newcombe 95% interval |
| How large is it in relative terms? | Relative risk with a log 95% interval |
| Is a difference caused by the mix of customers? | Mantel-Haenszel comparison within groups of similar customers |
| When do customers leave? | Kaplan-Meier retention curve with a log-log 95% interval |

Many groups are compared at once, so a few intervals will miss the true value by chance. Large, consistent differences deserve attention. Small ones do not.

## Confounding check

Automatic renewal is much more common with some plans and payment methods, and among customers who have stayed longer. Those customers may stay longer anyway. The check compares automatic and manual renewal only between customers with the same plan length and payment status, then also the same tenure band, payment method and acquisition class.

**The result describes only the customers who have a match with the other renewal type.** The report therefore shows three numbers together: the share of customers compared, their gap before matching, and their gap after matching. Only the last two may be compared with each other. The gap over all customers describes a different, larger group.

If the gap shrinks after matching, part of it came from who uses automatic renewal. What remains is still an association, because customers choose their own renewal type. Only a controlled, randomised experiment can show the effect of offering it.

## Retention curve

Includes likely new customers only, because others have an unknown start. Customers without confirmed churn are counted up to the last day on which churn can be confirmed, and then leave the calculation. They are not treated as retained or lost.

## Check of the calculations

The formulas were compared with the statsmodels library on the synthetic data. The Wilson, Newcombe, relative risk and Kaplan-Meier results agree. The standard errors of the adjusted comparison were compared with 300 bootstrap samples: 0.0075 against 0.0072 for the difference, and 0.053 against 0.055 for the log relative risk.
