# AWS reference deployment boundary

No AWS resources are created by the application or CI. CI runs Terraform initialization without a remote backend and validates the configuration. No cloud credentials are required. The Python handler is tested with synthetic summaries.

| Component | Scope |
|---|---|
| S3 | Versioned bucket with encryption and public access blocked |
| Glue Data Catalog | External table for the single approved Parquet snapshot under gold/ |
| Athena | Workgroup with encrypted results and a per-query scan limit. See athena.sql. |
| Lambda | Evaluate row conservation, cents, hold limit and explicit privacy decision on a supplied summary |
| Step Functions | Invoke the checker and route failure to a failed execution |
| CloudWatch | Failed execution alarm without an outbound notification target |

For a local configuration check run terraform -chdir=aws init -backend=false followed by terraform -chdir=aws validate. Use a disposable directory. No apply step is included. The gate accepts a trusted summary only. Its role cannot read the bucket. An authorized operator would need to provide the prepared gold object and submit a reviewed summary. The system does not claim automated cloud ingestion or deployed orchestration.

Before any real deployment review account permissions, access logging, retention, cost controls, publisher isolation, conditional promotion, notification targets and teardown of versioned objects. Never upload the raw or quarantine directories. The local active-reference mechanism is independent of this infrastructure example.
