from pyspark.sql import SparkSession
from pathlib import Path
import sqlite3

spark = (
    SparkSession.builder.master("local[2]")
    .appName("ledger")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)
paths = [
    str(Path("work/silver") / ("period=" + p.name) / (p.read_text() + ".parquet"))
    for p in Path("work/active").iterdir()
]
spark.read.option("recursiveFileLookup", "true").parquet(
    *paths
).createOrReplaceTempView("approved")
actual = spark.sql(
    "select period,region,service,count(*),sum(paid_cents) from approved group by period,region,service order by period,region,service"
).collect()
expected = (
    sqlite3.connect("work/lake.db")
    .execute("select period,region,service,claims,paid_cents from gold order by 1,2,3")
    .fetchall()
)
assert list(map(tuple, actual)) == expected
spark.stop()
