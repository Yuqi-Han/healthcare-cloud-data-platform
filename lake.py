"""Rebuild an isolated synthetic lake. Nothing here reads patient data."""

import csv, hashlib, json, sqlite3, shutil, tempfile
from collections import Counter
from pathlib import Path
from contextlib import closing
from privacy import contract, findings
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent
MONTHS = [f"2025-{i:02}" for i in range(1, 13)]
REGIONS = ["CT", "MA", "ME", "NH", "RI", "VT"]
SERVICES = ["Inpatient", "Outpatient", "Pharmacy", "Professional"]
BASE = [685000, 73500, 12000, 24500]
PROVIDERS = {f"P{i:03}": REGIONS[i % 6] for i in range(120)}
SAFE = "claim period provider region service paid_cents allowed_cents".split()
RAW = set(SAFE + ["member", "note"])
RULES = {
    "Duplicate": ("Ingestion", "Discard identical replay"),
    "Unknown provider": ("Network", "Check provider dimension"),
    "Invalid balance": ("Finance", "Request corrected amounts"),
    "Unexpected text": ("Privacy", "Hold unstructured payload"),
    "Region conflict": ("Network", "Reconcile provider region"),
    "Unknown service": ("Steward", "Review mapping"),
    "Missing member": ("Eligibility", "Verify source completeness"),
}


def digest(rows):
    return hashlib.sha256(
        json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def fixture(m):
    rows = []
    for i in range(2400):
        n = 2400 * m + i
        # Stable variation across platforms, independent of the process random seed.
        v = int(hashlib.sha256(f"demo/{n}".encode()).hexdigest()[:14], 16)
        p = f"P{v%120:03}"
        j = [0, 1, 1, 1, 2, 2, 3, 3, 3, 3][(v // 120) % 10]
        paid = BASE[j] * (65 + (v // 1200) % 77 + m) // 100
        r = dict(
            claim=f"C{n:06}",
            period=MONTHS[m],
            provider=p,
            region=PROVIDERS[p],
            service=SERVICES[j],
            paid_cents=paid,
            allowed_cents=paid + v % 4500,
            member=f"SYNTH-{n%5300:05}",
            note="",
        )
        if i % (81 + m) == 1:
            r["provider"] = "P999"
        elif i % 123 == 3:
            r["paid_cents"] = -500
        elif i % (182 - m * 5) == 5:
            r["note"] = "CANARY@example.invalid"
        elif i % 231 == 7:
            r["region"] = "XX"
        elif i % 301 == 9:
            r["service"] = "Pending"
        elif i % 421 == 11:
            r["member"] = ""
        rows.append(r)
    return rows + [x.copy() for x in rows[: 10 + m]]


def route(r, seen, period):
    if set(r) != RAW or r["period"] != period:
        raise ValueError("Schema or partition drift")
    contract(r)
    if r["claim"] in seen:
        if seen[r["claim"]] != r:
            raise ValueError("Conflicting replay")
        return "Duplicate"
    seen[r["claim"]] = r
    if r["note"]:
        return "Unexpected text"
    if not r["member"]:
        return "Missing member"
    if r["provider"] not in PROVIDERS:
        return "Unknown provider"
    if PROVIDERS[r["provider"]] != r["region"]:
        return "Region conflict"
    if r["service"] not in SERVICES:
        return "Unknown service"
    if not 0 <= r["paid_cents"] <= r["allowed_cents"]:
        return "Invalid balance"
    return "Accepted"


def gate(rows):
    if not rows or any(
        set(r) != set(SAFE) or "SYNTH-" in str(r) or "@" in str(r) for r in rows
    ):
        raise ValueError("Privacy boundary")
    for r in rows:
        contract(r)
    if len({r["claim"] for r in rows}) != len(rows):
        raise ValueError("Duplicate key")


def write(path, rows):
    path.parent.mkdir(exist_ok=True, parents=True)
    pq.write_table(pa.Table.from_pylist(rows), path, compression="snappy")
    result = pq.ParquetFile(path).read().to_pylist()
    if digest(rows) != digest(result):
        raise ValueError("Round trip mismatch")
    return result


def publish(folder, period, rows, fault=None):
    # Validate a staged immutable version before switching the active reference.
    gate(rows)
    for r in rows:
        if (
            r["period"] != period
            or r["provider"] not in PROVIDERS
            or PROVIDERS[r["provider"]] != r["region"]
            or r["service"] not in SERVICES
            or not 0 <= r["paid_cents"] <= r["allowed_cents"]
        ):
            raise ValueError("Invalid partition")
    key = digest(rows)
    pointer = folder / "active" / period
    pointer.parent.mkdir(exist_ok=True)
    if pointer.exists() and pointer.read_text() == key:
        if (
            digest(
                pq.ParquetFile(
                    folder / "silver" / ("period=" + period) / (key + ".parquet")
                )
                .read()
                .to_pylist()
            )
            != key
        ):
            raise ValueError("Active partition changed")
        return "Replay skipped"
    staged = folder / "stage.parquet"
    write(staged, rows)
    if fault == "interrupt":
        raise InterruptedError("Interrupted before promotion")
    final = folder / "silver" / ("period=" + period) / (key + ".parquet")
    final.parent.mkdir(parents=True, exist_ok=True)
    staged.replace(final)
    temp = pointer.with_suffix(".new")
    temp.write_text(key)
    temp.replace(pointer)
    return "Published"


def reconcile(total, accepted, held):
    if total != accepted + held:
        raise ValueError("Out of balance")


def build(folder):
    folder.mkdir(exist_ok=True, parents=True)
    d = {
        k: []
        for k in "batches exceptions registry events checks controls partitions".split()
    }
    silver = []
    prior_keys = set()
    d["privacy"] = []
    d["all_findings"] = []

    def check(period, name, ok):
        if not ok:
            raise ValueError((period, name))
        d["checks"].append(dict(period=period, control=name, result="Pass"))

    for m, period in enumerate(MONTHS):
        raw = fixture(m)
        bronze = folder / "bronze" / f"{period}.jsonl"
        bronze.parent.mkdir(exist_ok=True)
        bronze.write_bytes("".join(json.dumps(r) + "\n" for r in raw).encode())
        source = [json.loads(x) for x in bronze.read_text().splitlines()]
        seen = {}
        good = []
        held = []
        flags = Counter()
        noted = set()
        for r in source:
            if r["claim"] in prior_keys:
                raise ValueError("Cross-month duplicate")
            hits = findings(r, PROVIDERS, SERVICES, seen)
            flags.update(hits)
            if r["note"]:
                noted.add(r["claim"])
            reason = route(r, seen, period)
            if reason == "Accepted":
                good.append({k: r[k] for k in SAFE})
            else:
                held.append(dict(**r, reason=reason))
        prior_keys.update(seen)
        d["privacy"].append(
            dict(
                period=period,
                flagged=flags["Unexpected text"],
                unique_claims=len(noted),
                repeated=flags["Unexpected text"] - len(noted),
                released_notes=sum("note" in r for r in good),
            )
        )
        d["all_findings"].extend(
            dict(period=period, reason=k, hits=flags[k]) for k in RULES
        )
        if len(held) * 100 >= 6 * len(source):
            raise ValueError("Hold threshold")
        write(folder / "quarantine" / f"{period}.parquet", held)
        cost = lambda rs: sum(x["paid_cents"] for x in rs)
        reconcile(cost(raw), cost(good), cost(held))
        for reason, (owner, action) in RULES.items():
            pool = [r for r in held if r["reason"] == reason]
            d["exceptions"].append(
                dict(
                    period=period,
                    reason=reason,
                    records=len(pool),
                    paid_cents=cost(pool),
                    owner=owner,
                    action=action,
                )
            )

        def event(stage, status, detail):
            d["events"].append(
                dict(
                    period=period,
                    step=len(d["events"]) + 1,
                    stage=stage,
                    status=status,
                    detail=detail,
                )
            )

        event("Bronze", "Received", "Synthetic JSON lines")
        if m in (2, 6, 9):
            try:
                if m == 2:
                    route(dict(raw[0], extra="new"), {}, period)
                if m == 6:
                    publish(
                        folder,
                        period,
                        [dict(good[0], note="CANARY@example.invalid")] + good[1:],
                    )
                if m == 9:
                    publish(folder, period, good[1:])
                    publish(folder, period, good, "interrupt")
            except (ValueError, InterruptedError) as exc:
                ptr = folder / "active" / period
                check(
                    period,
                    "Previous pointer retained",
                    ptr.read_text() == digest(good[1:]) if m == 9 else not ptr.exists(),
                )
                event("Fault drill", "Blocked", str(exc))
            else:
                raise AssertionError("Expected a blocked promotion")
        status = publish(folder, period, good)
        event("Silver", status, "Clean candidate after checks")
        event("Replay", publish(folder, period, good), "Same content fingerprint")
        key = (folder / "active" / period).read_text()
        path = folder / "silver" / ("period=" + period) / (key + ".parquet")
        active = pq.ParquetFile(path).read().to_pylist()
        gate(active)
        silver.extend(active)
        d["partitions"].append(
            dict(
                period=period,
                rows=len(active),
                active_sha256=key,
                versions=len(list(path.parent.glob("*.parquet"))),
            )
        )
        d["batches"].append(
            dict(
                period=period,
                received=len(raw),
                accepted=len(active),
                held=len(held),
                hold_pct=round(100 * len(held) / len(raw), 3),
                source_cents=cost(source),
                paid_cents=cost(active),
                held_cents=cost(held),
                balance_cents=cost(source) - cost(active) - cost(held),
            )
        )
        for name, ok in {
            "Input fingerprint": digest(source) == digest(raw),
            "Required columns": all(set(r) == RAW for r in source),
            "Delivery size": len(source) == 2410 + m,
            "Partition match": all(r["period"] == period for r in active),
            "Count conservation": len(source) == len(active) + len(held),
            "Cent conservation": cost(raw) == cost(active) + cost(held),
            "Key uniqueness": len({r["claim"] for r in active}) == len(active),
            "Provider exists": all(r["provider"] in PROVIDERS for r in active),
            "Region agrees": all(
                PROVIDERS[r["provider"]] == r["region"] for r in active
            ),
            "Service domain": all(r["service"] in SERVICES for r in active),
            "Nonnegative": min(r["paid_cents"] for r in active) >= 0,
            "Paid within allowance": all(
                r["paid_cents"] <= r["allowed_cents"] for r in active
            ),
            "No member field": all("member" not in r for r in active),
            "No notes": all("note" not in r for r in active),
            "Content address": digest(active) == key,
            "Replay idempotent": d["events"][-1]["status"] == "Replay skipped",
            "Hold threshold below 6 percent": len(held) * 100 < 6 * len(source),
            "Reject categories": set(r["reason"] for r in held) <= set(RULES),
            "Exactly one active reference": len(
                list((folder / "active").glob(period + "*"))
            )
            == 1,
        }.items():
            check(period, name, ok)
    dbpath = folder / "lake.db"
    dbpath.unlink(missing_ok=True)
    with closing(sqlite3.connect(dbpath)) as db:
        db.row_factory = sqlite3.Row
        db.execute("create table providers(provider text primary key,region text)")
        db.executemany("insert into providers values (?,?)", PROVIDERS.items())
        db.execute(
            "create table silver(claim text, period text,provider text, region text, service text, paid_cents integer, allowed_cents integer)"
        )
        db.executemany(
            "insert into silver values (?,?,?,?,?,?,?)",
            [tuple(r.values()) for r in silver],
        )
        db.executescript((ROOT / "sql/marts.sql").read_text())
        for k, order in [
            ("gold", "1,2,3"),
            ("monthly", "1"),
            ("service_rank", "1,2,3"),
            ("provider_audit", "1,2"),
        ]:
            d[k] = [
                dict(r) for r in db.execute("select * from " + k + " order by " + order)
            ]
        check(
            "Annual",
            "No orphans",
            db.execute("select count(*) from orphan").fetchone()[0] == 0,
        )
        db.commit()
    gold = write(folder / "gold" / "spending.parquet", d["gold"])
    for a, b in zip(d["batches"], d["monthly"], strict=True):
        subset = [r for r in gold if r["period"] == b["period"]]
        for name, ok in {
            "Period order": a["period"] == b["period"],
            "Gold count": a["accepted"] == b["claims"],
            "SQL payment": a["paid_cents"] == b["paid_cents"],
            "Complete cells": len(subset) == 24,
            "Minimum cohort": min(r["claims"] for r in subset) >= 11,
            "Allowance bridge": all(
                r["allowed_cents"] == r["paid_cents"] + r["difference_cents"]
                for r in subset
            ),
            "Region count": len({r["region"] for r in subset}) == 6,
            "Service count": len({r["service"] for r in subset}) == 4,
            "Visible fields": not set(subset[0])
            & {"member", "note", "claim", "provider"},
            "Finance positive": b["paid_cents"] > 0,
            "Provider total": sum(r["claims"] for r in d["provider_audit"])
            == len(silver),
            "Exception count": sum(
                r["records"] for r in d["exceptions"] if r["period"] == a["period"]
            )
            == a["held"],
            "Replay count": next(
                r["records"]
                for r in d["exceptions"]
                if r["period"] == a["period"] and r["reason"] == "Duplicate"
            )
            == 10 + MONTHS.index(a["period"]),
            "Nonempty active": bool(a["accepted"]),
        }.items():
            check(a["period"], name, ok)
    d["registry"] = [
        dict(
            field=k,
            classification=(
                "Restricted demo" if k in ["member", "note"] else "Internal demo"
            ),
            silver="Keep" if k in SAFE else "Drop",
            gold=(
                "Group"
                if k in ["period", "region", "service"]
                else "Sum" if k.endswith("cents") else "Exclude"
            ),
            owner="Finance" if k.endswith("cents") else "Steward",
        )
        for k in sorted(RAW)
    ]
    d["scans"] = []
    for n in (1, 3, 6, 12):
        periods = MONTHS[-n:]
        selected = []
        for x in d["partitions"][-n:]:
            selected += (
                pq.ParquetFile(
                    folder
                    / "silver"
                    / ("period=" + x["period"])
                    / (x["active_sha256"] + ".parquet")
                )
                .read(columns=["paid_cents"])
                .column(0)
                .to_pylist()
            )
        check(
            "Annual",
            f"Pruning {n} months",
            sum(selected)
            == sum(r["paid_cents"] for r in silver if r["period"] in periods),
        )
        d["scans"].append(
            dict(
                months=n,
                objects=n,
                full_rows=len(silver),
                read_rows=len(selected),
                rows_avoided_pct=round(100 * (1 - len(selected) / len(silver)), 2),
                paid_cents=sum(selected),
            )
        )
    d["controls"] = [
        dict(control=k, executions=v, status="Pass")
        for k, v in sorted(Counter(r["control"] for r in d["checks"]).items())
    ]
    return d
