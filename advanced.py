from release import active, verify_run
import os, duckdb, psycopg, sqlite3
from pathlib import Path
from fastapi.testclient import TestClient
from api import app

client = TestClient(app)
assert len(client.get("/reports/gold?period=2025-01").json()) == 24
assert client.post("/reports/gold").status_code == 405
assert client.get("/reports/silver").status_code == 404
db = sqlite3.connect(active() / "lake.db")
expected = db.execute(
    "select period,region,service,claims,paid_cents from gold order by 1,2,3"
).fetchall()
paths = [
    str((active() / "silver") / ("period=" + p.name) / (p.read_text() + ".parquet"))
    for p in (active() / "active").iterdir()
]
sql = "select period,region,service,count(*),sum(paid_cents) from active group by 1,2,3 order by 1,2,3"
con = duckdb.connect(config={"threads": 2})
con.read_parquet(paths, hive_partitioning=False).create_view("active")
assert con.execute(sql).fetchall() == expected
with psycopg.connect(os.environ["CATALOG_DSN"]) as pg:
    pg.execute(
        "create temporary table active(period text,region text,service text,paid_cents bigint)"
    )
    with pg.cursor().copy("copy active from stdin") as c:
        for row in db.execute("select period,region,service,paid_cents from silver"):
            c.write_row(row)
    assert pg.execute(sql).fetchall() == expected
print("Matched every aggregate across SQLite, PostgreSQL and DuckDB")
