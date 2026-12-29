# Findings and recommendations

> **Synthetic data.** These findings describe invented customers. They show the kind of answers the solution gives, and are not results of KKBox or any other company. The report calculates the same text from whatever data is loaded.

Each finding states its evidence: **established** in this data, an **association** that is not shown to be a cause, or a **hypothesis** to test.

## Answers to the business questions

**1. How often do customers churn, and is it changing?** 6.6% of paid subscriptions and 43.5% of free periods end in churn, 7.4% together. The paid rate was 6.5% from February to December in both 2015 and 2016, so it is stable. Free periods are 2.2% of expiries but 13% of churn. A campaign with many free periods would raise the overall rate without any change among paying customers, so the two are read apart. *Established.*

**2. When do they leave?** Early. Among likely new customers, free periods included, 21.5% churn at the end of the first month, against 5.3% after a year. The first month holds 37% of their churn. *Established.*

**3. Which cohorts retain best?** Six-month retention of likely new customers ranges from 53.4% (November 2015) to 59.5% (September 2015). With about 1,000 customers per cohort, differences of this size are expected by chance (chi-square test, p = 0.66). **No cohort is shown to be better than another.**

**4. How does automatic renewal relate to churn?** In February 2017, churn was 20.6% with manual and 3.7% with automatic renewal, a gap of 16.8 points over all customers. Only 87% of them can be compared with similar customers of the other renewal type: same plan length, payment status, tenure, payment method and acquisition class. **In that group the gap is 8.9 points before and 7.3 points after matching** (95% interval 5.7 to 8.8). The result describes the matched group only. The two overall numbers, 16.8 and 7.3, should not be compared directly, because most of the drop comes from leaving out customers without a match. *Association.*

**5. Which plans and payment methods churn more?** Free trials under 28 days churn most (43.5%), then plans over 6 months (33.7%). Monthly plans churn least per expiry (5.5%), but they expire far more often, so rates per expiry should not be compared between plan lengths as if they covered the same time. Among paid subscriptions, payment methods 6 (33.2%) and 5 (22.9%) stand out. Method 5 has 5% of expiries and 17% of churn. *Association.*

**6. Do they come back?** 15% return within 180 days, and about 30% within a year. *Established.*

**7. Which segments have the largest commercial value?** Exposure is NTD 3.4M over all complete months. Paid monthly plans with automatic renewal hold 44%, because there are many of them: their churn is only 3.6%. Paid monthly plans with manual renewal hold 35% with only 14% of paid expiries. *Established.*

**8. Where should management start?** With paid monthly plans on manual renewal, where high churn and high exposure come together.

## Another pattern worth knowing

65% of churned subscribers never cancelled. They simply did not renew. Of those who did cancel, 42% subscribed again within 30 days, so counting cancellations as churn would be wrong in both directions. *Established.*

## Recommendations

| # | Action | Basis |
|---|---|---|
| 1 | Start with paid monthly plans on manual renewal | Priority based on established figures |
| 2 | Contact new customers before their first renewal, on a random half | Timing established. The effect is a hypothesis |
| 3 | Offer automatic renewal to manual payers in a controlled, randomised experiment. The observed gaps do not show what the offer would achieve | Hypothesis |
| 4 | Send a reminder and a simple way to pay at expiry | Pattern established. The effect is a hypothesis |
| 5 | Review payment method 5 for failed payments or expired vouchers. The data does not contain the reason | Hypothesis |
| 6 | Measure win-back offers against a control group, because 15% return without a known campaign | Return rate established. The effect is a hypothesis |

## What exposure means

Exposure is the last valid payment of churned subscribers, scaled to 30 days. It is not guaranteed lost revenue, recurring revenue or lifetime value. Some of these customers return, and some would have left whatever was done.
