# Healthcare Cloud Data Platform & Lakehouse Architecture

[Open the read-only dashboard](https://yuqi-han.github.io/healthcare-cloud-data-platform/) · [Three case studies](BRIEF.md) · [Run the lab](RUNBOOK.md) · [AWS design](aws/README.md) · [BI downloads](BI.md) · [Build evidence](https://github.com/Yuqi-Han/healthcare-cloud-data-platform/actions)

**Can a claims team keep a trustworthy balance when a delivery contains duplicate rows, unexpected text and a failed partition update?** This independent lab uses deterministic synthetic records. It runs locally and in CI. The AWS architecture is supplied as Terraform for review. Only the static dashboard runs on GitHub Pages.

![Release dashboard with monthly approved spending and reconciliation](overview.png)

## A three-minute review

1. **Overview** shows 28,986 arrivals, 27,749 approved claims and 1,237 holds. The approved total is $30,580,329.80. The signed input balance reconciles to the cent.
2. **Exceptions** separates 188 unexpected text rows from 186 duplicate copies. Reviewers see counts, ownership and next steps without receiving the note contents.
3. **Recovery** shows a March contract failure, a July residual-text test and an October interruption. Only one October version is active. Replays leave the approved balance unchanged.
4. **Scan lab** compares reading a single active month against a full-year scan. December needs 2,310 of 27,749 rows. This measures local row selection. No AWS bill or latency benchmark was measured.

## Data path

~~~mermaid
flowchart LR
  A[Synthetic JSONL] --> B{Contract and row checks}
  B -->|Review| C[Local quarantine]
  B -->|Approved| D[Versioned Parquet]
  D --> E[Active references]
  E --> F[SQLite and Spark]
  F --> G[Gold aggregates]
  G --> H[dbt and reporting]
~~~

| Review question | Evidence |
|---|---|
| Which fields cross a boundary? | [Field registry](docs/registry.csv) and [routing logic](lake.py) |
| Which versions are active? | [Partition ledger](docs/partitions.csv) and [recovery events](docs/events.csv) |
| Do all layers balance? | [Monthly bridge](docs/batches.csv), [SQL](sql/marts.sql), [R](audit.R), [Spark](spark_check.py) and [dbt](tests/reconcile.sql) |
| What is tested before release? | [Controls](docs/controls.csv), [negative tests](test_lake.py), [workflow](.github/workflows/checks.yml) and [manifest](docs/release_manifest.json) |

All regions, claims, providers, amounts and defects are simulated. No employer assets, patient records or production credentials are used. The demo does not establish clinical, privacy or regulatory compliance.
