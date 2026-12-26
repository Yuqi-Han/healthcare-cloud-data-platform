# Rebuild and audit

Run commands from the repository root in a clean Python 3.12 environment. The default run uses only generated data. Leave Python assertions enabled. Work in a disposable copy because pipeline.py replaces generated outputs under work and docs.

~~~sh
python -m pip install -r requirements.txt
python -m unittest -v
python pipeline.py
python verify.py
python -m pip install playwright
python -m playwright install chromium
python smoke.py
Rscript audit.R
~~~

Open docs/index.html offline. The report embeds its own data. python online.py compares each public file with an unmodified checkout. Regenerated Excel files may have different ZIP timestamps, so use the released copy for online checks. The release manifest covers CSV, HTML and the desktop packages. Excel is compared cell by cell during rebuild and byte by byte after deployment.

## Additional checks

- Docker Compose requires a temporary alphanumeric CATALOG_DEMO_PASSWORD environment variable. Run docker compose up --build --exit-code-from verify. The PostgreSQL service has no published port. Remove the disposable lab containers with docker compose down.
- For Spark and dbt use the versions and commands in the analytics job. Spark uses only active Parquet files. dbt independently rolls up the gold Parquet file and checks for missing periods or amount mismatches against the delivery ledger.
- Install fastapi and uvicorn to run python -m uvicorn api:app --host 127.0.0.1 locally. GET /reports/gold?period=2025-12 returns 24 groups. No HTTP write operation is provided.
- The workflow uploads only docs after validation. Check the deployed evidence artifact for commit and run ID. To roll back, revert the offending commit and rerun release checks.

## Operating rules

Bronze contains fictional member tokens. Quarantine stays local. Silver retains a claim key and provider key but drops member and note. Gold groups by month, region and service, with a demo minimum of 11 rows. Spending uses integer cents. Paid per claim divides total paid by total volume. Blank first-month change has no prior month.

The gate blocks schema drift, conflicting duplicates, unsafe projections and batches at or above a 6% hold rate. These thresholds are illustrative. A batch failure stops the staged build. The simulated queues are read-only. The assigned role investigates the cause, records a decision separately, rebuilds a clean candidate and checks the active hash, count, cents and replay before closure. Review output files for new fields before approving a schema change. Use disposable local snapshots and remove them after testing.

The 75 control names cover 572 executions including partition drills and pruning checks. The privacy checks exercise known synthetic markers and a field allowlist. They are not a general-purpose sensitive-text classifier. The local partition pattern does not implement a full distributed table format.

## V2 release and experiments

Run python pipeline.py first. work/CURRENT identifies the sealed local version under work/releases. The writer lock prevents concurrent rebuilds. If a process terminates unexpectedly, inspect the writer PID, the work/before backup and staged directory before clearing the lock. Local readers resolve CURRENT and use active/<period> to read a single Silver version. Do not glob historical files. Older flat work directories are ignored.

To restore a known local run, run python release.py VERSION with the prior directory name. The inventory check must pass. The active pointer is changed by local file replacement. The docs export has a backup and exception recovery, but a machine crash during directory swaps still needs inspection. No distributed transaction is implied. Never roll back public data without reviewing source compatibility and rerunning the release workflow.

Run python cohort.py demo, standard or benchmark (10,000, 250,000 or 1,000,000 original claims) for independent SQLite experiments. The 24-month standard cohort is always used for the published reports. Run python benchmark.py separately to record ten warm measurements after one warmup. benchmark.json is a frozen Linux observation used by the site. p95 is nearest rank. File bytes refer to selected input files. Python memory excludes native allocations. Scan lab uses hypothetical USD per million rows and never quotes AWS prices.

Use the CI dependency versions. Set LAKE_RUN to work/releases followed by the current version directory before dbt build --profiles-dir . Run the build twice to exercise incremental replacement. Spark derives a separate ledger from the synthetic JSON source. CI also exercises a disposable PyIceberg table. This example covers appends, historical reads and adding a nullable column. Local release rollback is separate.

The privacy lab masks a small independent synthetic fixture with stable demo tokens. These are not production pseudonyms. The full release removes member and note. Archive scanning checks known markers recursively in the release packages. Do not supply real data. The 6% threshold and 11-record floor are illustrative. Latency is simulated. Keep previous evidence only for the duration of the exercise.
