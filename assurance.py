from lake import *
from cohort import cohort
from privacy import evaluation, mask, contract
import statistics


def enhance(folder, d):
    d.update(cohort(folder))
    schema = json.loads((ROOT / "contracts/claims.json").read_text())
    assert set(schema["required"]) == RAW and set(schema["restricted"]) == RAW - set(
        SAFE
    )
    assert all(
        type(v).__name__ == schema["required"][k] for k, v in fixture(0)[0].items()
    )
    d["benchmark"] = json.loads((ROOT / "benchmark.json").read_text())
    d["snapshot_compare"] = []
    d["health"] = []
    d["incidents"] = []
    d["validation"] = evaluation()
    d["masking"] = [
        dict(field=k, method=v, output=t)
        for k, v, t in [
            ("Member", "Demo token", "24 hex characters"),
            ("Age", "Decade", "40s"),
            ("Area", "State only", "CT"),
            ("Note", "Drop", "Excluded"),
            ("Phone", "Drop", "Excluded"),
            ("Email", "Drop", "Excluded"),
            ("Record ID", "Drop", "Excluded"),
        ]
    ]

    def check(k, passed, p="Annual"):
        if not passed:
            raise ValueError(k)
        d["checks"].append(dict(period=p, control=k, result="Pass"))

    prior = []
    for m, (b, t) in enumerate(zip(d["batches"], d["privacy"], strict=True)):
        p = b["period"]
        archive = list((folder / "silver" / ("period=" + p)).glob("*.parquet"))
        full = [
            row
            for f in archive
            for row in pq.ParquetFile(f)
            .read(columns=["paid_cents"])
            .column(0)
            .to_pylist()
        ]
        d["snapshot_compare"].append(
            dict(
                period=p,
                active=b["accepted"],
                wildcard=len(full),
                active_cents=b["paid_cents"],
                wildcard_cents=sum(full),
                overstatement_cents=sum(full) - b["paid_cents"],
            )
        )
        lag = 26 if m == 6 else 2 + m % 4
        ratio = round(b["hold_pct"] - statistics.mean(prior[-3:]), 3) if prior else 0
        prior.append(b["hold_pct"])
        d["health"].append(
            dict(
                period=p,
                lag_simulated_hours=lag,
                hold_pct=b["hold_pct"],
                shift_pp=ratio,
                volume=b["received"],
                sla="Review" if lag > 24 else "On time",
                text_hits=t["flagged"],
            )
        )
        for k, ok in {
            "Archive includes active": len(full) >= b["accepted"],
            "Exact version delta": len(full) - b["accepted"] == (2310 if m == 9 else 0),
            "Text attribution": t["unique_claims"] + t["repeated"] == t["flagged"],
            "No note promoted": t["released_notes"] == 0,
            "All hits cover holds": sum(
                r["hits"] for r in d["all_findings"] if r["period"] == p
            )
            >= b["held"],
            "Two-digit state domains": all(
                len(r["region"]) == 2 for r in d["gold"] if r["period"] == p
            ),
            "Controlled provider keys": len(PROVIDERS) == 120,
            "Drift bound": abs(ratio) < 1,
            "Monthly grain": len([r for r in d["monthly"] if r["period"] == p]) == 1,
            "Volume within 10 percent": abs(b["received"] - 2410) < 241,
            "Hold rate recomputed": round(100 * b["held"] / b["received"], 3)
            == b["hold_pct"],
            "Text queue reconciles": t["unique_claims"]
            == next(
                x["records"]
                for x in d["exceptions"]
                if x["period"] == p and x["reason"] == "Unexpected text"
            ),
        }.items():
            check(k, ok, p)
    for i, (period, problem, owner, action, proof) in enumerate(
        [
            (
                "2025-03",
                "Unexpected field",
                "Steward",
                "Restore field contract",
                "Schema or partition drift",
            ),
            (
                "2025-07",
                "Residual marker",
                "Privacy",
                "Reapply projection",
                "Privacy boundary",
            ),
            (
                "2025-10",
                "Interrupted write",
                "Platform",
                "Retry exact candidate",
                "Interrupted before promotion",
            ),
            (
                "2025-07",
                "Simulated late delivery",
                "Ingestion",
                "Review upstream clock",
                "Health ledger",
            ),
        ]
    ):
        passed = (
            i < 3
            and any(x["period"] == period and x["detail"] == proof for x in d["events"])
            and any(
                x["period"] == period and x["status"] == "Published"
                for x in d["events"]
            )
        )
        d["incidents"].append(
            dict(
                case_id=f"DQ-{i+1:02}",
                period=period,
                issue=problem,
                owner=owner,
                severity="P1" if i < 3 else "P2",
                target_hours=4 if i < 3 else 24,
                action=action,
                evidence=proof,
                status="Retested" if passed else "Open",
            )
        )
    d["lineage"] = []
    for r in d["registry"]:
        k = r["field"]
        usage = (
            "Restricted review only"
            if r["silver"] == "Drop"
            else "Validation only" if r["gold"] == "Exclude" else "Spending and BI"
        )
        d["lineage"].append(
            dict(
                source="Bronze." + k,
                owner=r["owner"],
                boundary=r["silver"],
                silver_field=k if r["silver"] == "Keep" else "Excluded",
                aggregation=r["gold"],
                impact=usage,
                retention="Disposable lab",
                contract="v2",
            )
        )
    d["thresholds"] = [
        dict(
            limit_pct=x,
            blocked=sum(b["held"] * 100 >= x * b["received"] for b in d["batches"]),
            pending=sum(
                b["accepted"]
                for b in d["batches"]
                if b["held"] * 100 >= x * b["received"]
            ),
        )
        for x in [4, 4.25, 4.5, 5, 6]
    ]
    d["drills"] = []
    for k, v in [
        ("claim", ""),
        ("claim", "202-555-0100"),
        ("paid_cents", True),
        ("paid_cents", 0.5),
        ("member", "invalid"),
        ("region", None),
        ("allowed_cents", "100"),
        ("provider", 7),
        ("note", False),
        ("service", 1),
    ]:
        try:
            contract(dict(fixture(0)[0], **{k: v}))
        except ValueError as err:
            d["drills"].append(
                dict(
                    drill=len(d["drills"]) + 1,
                    field=k,
                    type_supplied=type(v).__name__,
                    status="Blocked",
                    cause=str(err),
                )
            )
        else:
            raise AssertionError(k)
    d["architecture"] = [
        dict(stage=k, local=v, aws=w, scope=s)
        for k, v, w, s in [
            ("Landing", "JSONL", "S3 and KMS", "Private objects"),
            ("Transform", "Spark and Python", "Glue", "Local processing"),
            (
                "Review",
                "Rules and evidence",
                "Lambda and Step Functions",
                "Summary only",
            ),
            ("Catalog", "Contracts and dbt", "Glue Catalog", "Approved aggregates"),
            ("Consumption", "SQL and static reports", "Athena", "Review queries"),
            ("Alert", "Incident ledger", "CloudWatch and SNS", "No subscriptions"),
        ]
    ]
    counts = {r["entity"]: r["rows"] for r in d["entities"]}
    raw = [
        dict(
            member=f"SYNTH-{n:05}",
            age=40 + n % 10,
            area="CT-00",
            note="CANARY@example.invalid",
        )
        for n in range(100)
    ]
    masked = [mask(r) for r in raw]
    write(folder / "restricted" / "masked.parquet", masked)
    for k, ok in {
        "Distinct tokens": len(set(r["token"] for r in masked)) == 100,
        "Repeat token stable": mask(raw[0]) == masked[0],
        "Age grouped": all(r["age_band"] == "40s" for r in masked),
        "Area minimized": all(r["area"] == "CT" for r in masked),
        "Token output contract": all(
            set(r) == {"token", "age_band", "area"} for r in masked
        ),
        "Canary hits": sum(r["flagged"] for r in d["privacy"]) == 200,
        "Repeated markers": sum(r["repeated"] for r in d["privacy"]) == 12,
        "Classifier errors disclosed": {r["outcome"] for r in d["validation"]}
        == {"TP", "TN", "FP", "FN"},
        "Physical rows excess": sum(
            r["wildcard"] - r["active"] for r in d["snapshot_compare"]
        )
        == 2310,
        "Historical payment delta": sum(
            r["overstatement_cents"] for r in d["snapshot_compare"]
        )
        == 257663585,
        "All candidate faults rejected": len(d["drills"]) == 10,
        "Recovery cases": sum(x["status"] == "Retested" for x in d["incidents"]) == 3,
        "Period coverage": len(d["cohort"]) == 24,
        "States plus DC": len(d["geography"]) == 51,
        "Lines per claim": counts["lines"] == 2 * counts["claims"],
        "Current claim grain": counts["payments"] == 250000,
        "Enrollment coverage": counts["members"]
        == counts["eligibility"]
        == counts["coverage"]
        == 50000,
        "CDC count": counts["adjustments"] == 30000,
        "Provider history": counts["provider_history"] == 2200,
        "Zero paid reversals": d["changes"][-1]["gross_cents"] == 0,
        "Reversal count": sum(x["reversed"] for x in d["cohort"]) == 5000,
        "Latest corrections": sum(x["corrected"] for x in d["cohort"]) == 20000,
        "Threshold response": [r["blocked"] for r in d["thresholds"]][1:]
        == [6, 1, 0, 0],
        "Output lineage": len(d["lineage"]) == len(RAW),
    }.items():
        check(k, ok)
    d["controls"] = [
        dict(control=k, executions=v, status="Pass")
        for k, v in sorted(Counter(r["control"] for r in d["checks"]).items())
    ]
