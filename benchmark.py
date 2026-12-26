"""Explicit benchmark run. Output is environment-specific and never used as a release gate."""

import json, csv, platform, time, statistics, math, tempfile, tracemalloc
from pathlib import Path
import pyarrow.parquet as pq
from release import active
from lake import ROOT, write


def run():
    base = active()
    parts = [
        base / "silver" / ("period=" + p.name) / (p.read_text() + ".parquet")
        for p in sorted((base / "active").iterdir())
    ]
    data = [r for p in parts for r in pq.ParquetFile(p).read().to_pylist()]
    reports = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        j, c, p = [tmp / x for x in ("source.jsonl", "source.csv", "annual.parquet")]
        j.write_text("".join(json.dumps(r) + "\n" for r in data))
        with c.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
        write(p, data)
        for label, path in [
            ("JSONL", j),
            ("CSV", c),
            ("Parquet", p),
            ("Partitioned", parts[-1]),
        ]:
            times = []

            def read():
                if path == p or path == parts[-1]:
                    return pq.ParquetFile(path).read().to_pylist()
                with path.open() as f:
                    return (
                        list(csv.DictReader(f))
                        if path == c
                        else [json.loads(line) for line in f]
                    )

            for i in range(11):
                start = time.perf_counter()
                rows = read()
                assert (
                    sum(int(x["paid_cents"]) for x in rows if x["period"] == "2025-12")
                    == 254308885
                )
                if i:
                    times.append((time.perf_counter() - start) * 1000)
            tracemalloc.start()
            read()
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            reports.append(
                dict(
                    format=label,
                    rows_read=len(rows),
                    file_bytes=path.stat().st_size,
                    median_ms=round(statistics.median(times), 3),
                    p95_ms=round(max(times), 3),
                    python_peak_bytes=peak,
                    rows_second=int(len(rows) * 1000 / statistics.median(times)),
                    platform=platform.system(),
                    samples=len(times),
                )
            )
    return reports


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
