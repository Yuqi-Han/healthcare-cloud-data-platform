from release import active, verify_run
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
    str((active() / "silver") / ("period=" + p.name) / (p.read_text() + ".parquet"))
    for p in (active() / "active").iterdir()
]
spark.read.option("recursiveFileLookup", "true").parquet(
    *paths
).createOrReplaceTempView("approved")
actual = spark.sql(
    "select period,region,service,count(*),sum(paid_cents) from approved group by period,region,service order by period,region,service"
).collect()
expected = (
    sqlite3.connect(active() / "lake.db")
    .execute("select period,region,service,claims,paid_cents from gold order by 1,2,3")
    .fetchall()
)
assert list(map(tuple, actual)) == expected
# Reconstruct approved claims from the raw feed without using the Python classifier.
from pyspark.sql import functions as F
from pyspark.sql import types as T
from lake import PROVIDERS, SERVICES

schema = T.StructType(
    [
        T.StructField(k, T.LongType() if k.endswith("_cents") else T.StringType())
        for k in "claim period provider region service paid_cents allowed_cents member note".split()
    ]
)
raw = spark.read.schema(schema).json(str(active() / "bronze" / "*.jsonl"))
network = spark.createDataFrame(list(PROVIDERS.items()), ["provider", "region"])
clean = (
    raw.dropDuplicates(["claim"])
    .join(F.broadcast(network), ["provider", "region"])
    .filter(
        (F.col("note") == "")
        & (F.col("member") != "")
        & (F.col("paid_cents") >= 0)
        & (F.col("paid_cents") <= F.col("allowed_cents"))
        & F.col("service").isin(*SERVICES)
    )
    .drop("note", "member")
)
result = (
    clean.groupBy("period", "region", "service")
    .agg(F.count("*"), F.sum("paid_cents"))
    .orderBy("period", "region", "service")
)
result.explain()
assert list(map(tuple, result.collect())) == expected
spark.stop()
