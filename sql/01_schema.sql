-- Staging tables in the layout of the source files, and the settings used by every later step.
DROP SCHEMA IF EXISTS rpt CASCADE;
DROP SCHEMA IF EXISTS core CASCADE;
DROP SCHEMA IF EXISTS staging CASCADE;
CREATE SCHEMA staging;
CREATE SCHEMA core;
CREATE SCHEMA rpt;

CREATE UNLOGGED TABLE staging.transactions (
    msno                   text COLLATE "C" NOT NULL,
    payment_method_id      int  NOT NULL,
    payment_plan_days      int  NOT NULL,
    plan_list_price        int  NOT NULL,
    actual_amount_paid     int  NOT NULL,
    is_auto_renew          int  NOT NULL,
    transaction_date       int  NOT NULL,
    membership_expire_date int  NOT NULL,
    is_cancel              int  NOT NULL
);
CREATE UNLOGGED TABLE staging.transactions_v2 (LIKE staging.transactions);

CREATE UNLOGGED TABLE staging.members (
    msno                   text COLLATE "C" NOT NULL,
    city                   int,
    bd                     int,
    gender                 text,
    registered_via         int,
    registration_init_time int
);
CREATE UNLOGGED TABLE staging.train    (msno text COLLATE "C" NOT NULL, is_churn int NOT NULL);
CREATE UNLOGGED TABLE staging.train_v2 (msno text COLLATE "C" NOT NULL, is_churn int NOT NULL);

CREATE TABLE core.config (
    history_start         date NOT NULL,  -- first day covered by the source
    cutoff                date NOT NULL,  -- last day covered by the source
    churn_days            int  NOT NULL,  -- days without a new subscription before churn is confirmed
    last_measurable_month date NOT NULL   -- last expiry month in which every outcome can be observed
);
INSERT INTO core.config
SELECT history_start, cutoff, churn_days,
       -- the last month whose final day plus the churn window is not after the cutoff
       (SELECT max(m)::date
        FROM generate_series(date_trunc('month', history_start), cutoff, interval '1 month') AS m
        WHERE (m + interval '1 month' - interval '1 day')::date + churn_days <= cutoff)
FROM (VALUES (DATE '2015-01-01', DATE '2017-03-31', 30)) AS v (history_start, cutoff, churn_days);
