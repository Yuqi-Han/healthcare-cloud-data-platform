# Healthcare Cloud Data Platform & Lakehouse Governance

[Yuqi Han](https://github.com/Yuqi-Han) · **10 / Platform governance** · Synthetic study · [Read-only demo](https://yuqi-han.github.io/healthcare-cloud-data-platform/)

**Claims Lakehouse V2** · [Read-only dashboard](https://yuqi-han.github.io/healthcare-cloud-data-platform/) · [Four case studies](BRIEF.md) · [Run locally](RUNBOOK.md) · [Infrastructure](aws/README.md) · [BI previews](BI.md) · [CI](https://github.com/Yuqi-Han/healthcare-cloud-data-platform/actions)

A zero financial residual can coexist with privacy findings. In a synthetic year of payer deliveries, 200 inputs contain unexpected text. A first-failure queue reports 188 because 12 copies were already assigned to duplicates. This lab preserves both counts without double-counting dollars.

## Dashboard walkthrough

Follow **Lake layers** to **Exceptions** and **Controls**. Reconcile 28,986 arrivals against 27,749 approvals and 1,237 holds before reporting payments.

[![Lakehouse walkthrough, with numbered steps and captions](https://raw.githubusercontent.com/Yuqi-Han/Yuqi-Han/main/assets/p10.gif)](https://yuqi-han.github.io/healthcare-cloud-data-platform/)

<details>
<summary>Static preview</summary>

![Monthly spending and ledger evidence](overview.png)

</details>

### Decision flow

```mermaid
flowchart TD
    A["Arrival ledger"] --> C["Reconcile inputs"]
    B["Manifest and contracts"] --> C
    C --> D{"Quality and privacy checks"}
    D -->|Review| E["Held rows"]
    D -->|Pass| F["Approved partition"]
```


## Review in three minutes

1. **Privacy** separates all rule hits from unique affected claims. Review a deliberately imperfect detector against eight labeled examples.
2. **Snapshots** compares active references with a wildcard scan. Including an old October version overstates payments by $2,576,635.85.
3. **Operations** lets reviewers vary the release threshold. A separate simulation of a late July delivery remains open.
4. **Claims model** follows 250,000 claims through correction and reversal events. It is a separate 24-month simulation. Never combine its payments with the release ledger.

| Population | Coverage | Financial result |
|---|---|---|
| Release lab | 28,986 arrivals, 27,749 approved and 1,237 held across six states in 2025 | $30,580,329.80 approved |
| Scale lab | 50,000 fictional members, 2,000 providers, 500,000 lines and 250,000 claims across 50 states and DC in 2024–25 | $614,785,000 latest payment balance |

~~~mermaid
flowchart LR
 A[Generated deliveries] --> B[Contract and privacy checks]
 B --> C[Restricted exceptions]
 B --> D[Versioned Parquet]
 D --> E[Active snapshots]
 E --> F[SQLite and Spark]
 F --> G[Gold reports]
 G --> H[dbt and R audits]
 H --> I[Static Pages site]
~~~

## Evidence

- [Release code](release.py) and [field contract](contracts/claims.json) define local boundaries. [75 control names](docs/controls.csv) cover [572 executions](docs/checks.csv) with separate [failure drills](docs/drills.csv).
- [Lineage](docs/lineage.csv), [review responsibility](docs/incidents.csv) and [all findings](docs/all_findings.csv) support decisions. [Analytical SQL](sql/cohort.sql) selects the latest payment event and checks effective-dated provider history.
- [Benchmark](docs/benchmark.csv) records one local experiment. [Apache Iceberg](iceberg_lab.py) uses a temporary SQL catalog. [Spark](spark_check.py) independently derives the release ledger. [dbt](models) tests both populations.

Independent synthetic portfolio study. No patient, client or employer records. GitHub Pages hosts only static outputs. Terraform describes a reference environment with no AWS resources provisioned. The controls do not certify production privacy or regulatory compliance.

---

**Related studies** · [Claims ETL](https://github.com/Yuqi-Han/healthcare-data-engineering-etl-pipeline) · [Data catalog](https://github.com/Yuqi-Han/healthcare-data-governance-catalog) · [Quality & masking](https://github.com/Yuqi-Han/healthcare-data-quality-framework)

[Back to Yuqi Han’s portfolio](https://github.com/Yuqi-Han)
