# Data model

## Source files

| File | One row is | Used for |
|---|---|---|
| `transactions.csv` | A transaction up to 28 February 2017 | Subscription history |
| `transactions_v2.csv` | A transaction in the refreshed file, up to 31 March 2017 | Subscription history |
| `members_v3.csv` | A member | Registration date, channel, age |
| `train.csv` | A customer whose subscription expired in February 2017, with a churn label | Comparison with the calculated outcomes. Not used in any KPI |
| `train_v2.csv` | The same for March 2017 | Loaded, not used: these outcomes need April transactions, which are not supplied |

All files are linked by `msno`, the customer identifier. Not every customer has a member record.

## From transactions to history

```mermaid
flowchart LR
    A[CSV files] --> B[staging: unchanged copy]
    B --> C[core.txn: typed, one copy of each row, issues marked]
    C --> D[core.day_event: one event per customer and day]
    D --> E[core.event: coverage, renewals, breaks]
    E --> F[core.expiry: outcome per customer and expiry month]
    E --> G[core.customer: first purchase and acquisition class]
    F --> H[rpt: aggregated tables]
    G --> H
    H --> I[Power BI]
```

| Script | Main techniques |
|---|---|
| `01_schema.sql` | Staging layout, observation settings, last measurable month calculated with `generate_series` |
| `02_clean.sql` | CTEs, type conversion, marking of invalid rows |
| `03_history.sql` | `DISTINCT ON`, `lag`, `lead`, running `max` and `count` to find coverage and breaks |
| `04_customers.sql` | Customer-level aggregation, acquisition class |
| `05_outcomes.sql` | Renewal gaps, forward fill with `first_value`, outcome per expiry month |
| `06_reporting.sql` | Cohorts, monthly snapshots, aggregated facts and dimensions |
| `07_statistics_input.sql` | One-month cross-section and survival times |

## Power BI model

```mermaid
erDiagram
    DimMonth ||--o{ FactExpiry : "expiry month"
    DimMonth ||--o{ FactActive : "month end"
    DimMonth ||--o{ FactStart : "start month"
    DimMonth ||--o{ FactPayment : "payment month"
    DimMonth ||--o{ FactCohort : "cohort month"
    DimMonth ||--o{ FactReturn : "expiry month"
    DimSegment ||--o{ FactExpiry : segment
    DimSegment ||--o{ FactActive : segment
    DimSegment ||--o{ FactStart : segment
    DimSegment ||--o{ FactPayment : segment
    DimSegment ||--o{ FactCohort : segment
    DimSegment ||--o{ FactReturn : segment
    DimTenure ||--o{ FactExpiry : tenure
    DimCohortAge ||--o{ FactCohort : "months since start"
    DimReturnStep ||--o{ FactReturn : "days since expiry"
```

- Every relationship is one-to-many and filters in one direction.
- `DimSegment` holds each combination of acquisition class, paid or free, plan length, payment method, renewal type, registration channel and age band. One table filters all facts, so a filter means the same everywhere.
- Segments describe the subscription at the time of the event: the expiring plan, the plan active at month end, the first plan for cohorts.
- Month has a different meaning for each fact. In particular, a year filter on the cohort page selects cohorts, not months of observation.
- The model holds counts and totals only. No customer identifier leaves the `core` schema.
- `Stat...`, `Finding`, `DataQuality` and `DataSource` are separate tables that filters do not change.
