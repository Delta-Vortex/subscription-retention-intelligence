# Refresh guide

## 1. Install

1. Install PostgreSQL 16 or later with the default port 5432.
2. Create the Python environment:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

3. Save your PostgreSQL password in the password file of the PostgreSQL client library, `%APPDATA%\postgresql\pgpass.conf`, with this line:

```
localhost:5432:*:postgres:<your password>
```

The project never asks for or stores the password. Set `PGHOST`, `PGPORT` or `PGUSER` to use other connection details.

## 2. Synthetic data

```
.venv\Scripts\python scripts\run_all.py
.venv\Scripts\python -m pytest
```

This creates the data, fills the database `retention_demo` and runs every check.

## 3. KKBox data

Only for people who have accepted the competition rules. Read [data access](data_access.md) first.

1. Download `transactions`, `transactions_v2`, `members_v3`, `train` and `train_v2` from Kaggle.
2. On Windows, `scripts\setup_windows.ps1` unpacks them from the Downloads folder, asks for the password and installs the packages. Otherwise, unpack them into `data/raw`.
3. Run `.venv\Scripts\python scripts\run_all.py --profile real`.

This fills the database `retention_real`. Results go to `local/`, which Git ignores.

## 4. Power BI

1. Open `powerbi\SubscriptionRetention.pbip`. It opens without data.
2. Choose **Refresh now**. Sign in with **Database** and your PostgreSQL user.
3. To change between synthetic and real data, choose **Transform data > Edit parameters** and set `PostgresDatabase` to `retention_demo` or `retention_real`. The notice at the top of each page shows which one is loaded.
4. Set it back to `retention_demo` before saving anything that will be published.

To check the report with the KKBox data, run `scripts\make_private_report.py`. It makes a copy in `local/`, which Git ignores, so the public project never points to the real data.

## 5. Reconciliation

1. In Power BI, open **DAX query view**, run **Reconciliation export** and choose **Copy > Entire table**.
2. Save the clipboard as text:

```
Get-Clipboard -Raw | Set-Content -Encoding utf8 -NoNewline validation\demo_results\powerbi_export.tsv
```

3. Run `.venv\Scripts\python scripts\reconcile.py`. It ends with **ALL FIGURES MATCH**.

For real data, save the file in `local\real_results` and add `--profile real`.

## Common problems

| Problem | Solution |
|---|---|
| "An Application Control policy has blocked this file" | Do not install `psycopg-binary`. The project uses the client library installed with PostgreSQL |
| "password authentication failed" | Correct the password in `pgpass.conf` |
| A message about an encrypted connection | Choose **OK**. A local server has no certificate |
| The computer or PostgreSQL stopped unexpectedly | Run `run_all.py` again. To save time, the working tables are not protected against a crash, and PostgreSQL empties them. The reporting tables used by Power BI are kept |
| A run was interrupted | Start it again. It stops leftover work and rebuilds everything |
