# Subscription Retention Intelligence

Churn and retention reporting for a subscription business, built on PostgreSQL with a six-page Power BI report and a statistical analysis in Python.

> **Portfolio simulation with synthetic data.** The business request and the manager are simulated. Every figure and screenshot here comes from invented customers, prices and behaviour. They show how the solution works and are **not results of KKBox or any other company**.

> **Why synthetic?** The project is built for the [KKBox churn data](https://www.kaggle.com/competitions/kkbox-churn-prediction-challenge) on Kaggle. Its rules do not allow the data to be shared, and do not say whether calculated results may be published. The same pipeline runs on the real files on a private computer. See [data access](docs/data_access.md).

![Executive overview](docs/images/01_executive_overview.png)

## The request

Management is concerned about cancellations. They want to know when subscribers leave, which segments churn most, how subscription characteristics relate to retention, what it is worth, and where to act first.

## What makes churn hard to measure

| Question | Answer in this project |
|---|---|
| Is a cancellation churn? | No. Churn is confirmed only after 30 days without a new subscription |
| What if a customer renews early, twice, or changes plan? | Transactions become one history with one count per customer and expiry month |
| What about the last month of data? | Its outcomes are **not yet known**. They are shown separately and never counted as churn |
| Is the first purchase a new customer? | Not necessarily. Customers are split into likely new, existing and unknown history |
| What if a customer returns? | It is a reactivation. The earlier churn stays churn |
| Is exposure lost revenue? | No. It is the last payment scaled to 30 days, not lost revenue or lifetime value |

All rules are in [business rules](docs/business_rules.md).

## What the report shows (synthetic data)

- **Paid churn is stable at about 6.5%.** Free periods churn at 43.5% and are read apart, because they lift the overall rate to 7.4%.
- **The first month matters most.** 21.5% of likely new customers leave then, against 5.3% after a year.
- **Automatic renewal goes with lower churn, but this is not proof of an effect.** Among the 87% of customers who have a comparable match, the gap is 8.9 points before and 7.3 points after matching. A controlled experiment is recommended.
- **Cancellations are a poor measure of churn.** 65% of churned subscribers never cancelled, and 42% of those who cancelled subscribed again within 30 days.
- **No cohort is shown to be better than another.** The differences are what chance alone would give.
- **Start with paid monthly plans on manual renewal**: 14% of paid expiries, but 35% of revenue exposure.

More in [findings and recommendations](docs/findings.md).

## The Power BI report

| Page | Question it answers |
|---|---|
| Executive overview | Is the subscriber base growing, and are customers staying? |
| [Cohort analysis](docs/images/02_cohort_analysis.png) | Which starting months keep their customers best? |
| [Churn investigation](docs/images/03_churn_investigation.png) | Which subscriptions and customers have the highest churn? |
| [Customer lifecycle](docs/images/04_customer_lifecycle.png) | When do customers leave, and do they come back? |
| [Retention opportunities](docs/images/05_retention_opportunities.png) | Where should management act first? |
| [Data quality and definitions](docs/images/06_data_quality.png) | How reliable are these figures? |

![Cohort analysis](docs/images/02_cohort_analysis.png)

## How it works

```mermaid
flowchart LR
    A[CSV files: synthetic or KKBox] --> B[(PostgreSQL)]
    B --> C[SQL: subscription history, outcomes, cohorts]
    C --> D[Aggregated tables without customer identifiers]
    D --> E[Power Query, data model and DAX] --> F[Power BI report]
    D --> G[Python statistics] --> F
    A --> H[Independent Python calculation]
    C --> I{Comparison}
    H --> I
    E --> J{Reconciliation}
    D --> J
```

## Validation

Not every check was made on both datasets:

| Check | Synthetic data | KKBox data (private) |
|---|---|---|
| Customer expiries, SQL against an independent Python calculation | All: 507,471 of 507,471 | A 5% sample of customers, all matching |
| Monthly KPIs and cohorts, SQL against Python | 919 of 919 | Not made with this method |
| Power BI figures against PostgreSQL | 7,643 of 7,643 | All 9,020 exported figures match |
| Report pages and filters | 6 pages, 7 scenarios | 6 pages, 5 scenarios |
| Automated tests | 58 of 58 | Not applicable |
| Churn labels supplied with the source | Generated labels agree, apart from 7 of 21,574 | **Not fully reconciled, cause unknown** |

Details in [validation](docs/validation.md).

## Run it

Needs PostgreSQL 16 or later, Python and, for the report, Power BI Desktop on Windows.

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python scripts\run_all.py
.venv\Scripts\python -m pytest
```

This creates the synthetic data and runs everything. The [refresh guide](docs/refresh_guide.md) covers the password file, Power BI and the KKBox files.

## Documentation

| Document | Content |
|---|---|
| [Findings](docs/findings.md) | Answers to the business questions, and recommended actions |
| [Business rules](docs/business_rules.md) | Churn, renewal, cohorts, KPIs and money |
| [Data model](docs/data_model.md) | Source files, SQL steps and the Power BI model |
| [Data quality](docs/data_quality.md) | Issues found and how they are treated |
| [Statistical method](docs/statistical_method.md) | Intervals, confounding check and retention curves |
| [DAX measures](docs/dax_measures.md) | Every measure with its definition |
| [Validation](docs/validation.md) | Independent calculation, reconciliation, filter scenarios and tests |
| [Refresh guide](docs/refresh_guide.md) | Installation, refresh and common problems |
| [Data access](docs/data_access.md) | Competition rules and what is published |
| [Assumptions and limitations](docs/assumptions_and_limitations.md) | What the figures can and cannot show |

## Tools

PostgreSQL, SQL, Power BI Desktop (PBIP, PBIR and TMDL), DAX, Power Query and Python.
