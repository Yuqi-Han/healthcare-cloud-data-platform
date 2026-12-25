from fastapi import FastAPI, HTTPException
import csv
from pathlib import Path

app = FastAPI(title="Synthetic lakehouse", docs_url=None, redoc_url=None)


@app.get("/reports/{report}")
def summary(report: str, period: str | None = None):
    if report not in ("gold", "monthly", "batches", "exceptions", "checks", "scans"):
        raise HTTPException(404)
    with (Path(__file__).parent / "docs" / (report + ".csv")).open(
        encoding="utf8"
    ) as f:
        return [
            r for r in csv.DictReader(f) if period is None or r.get("period") == period
        ]
