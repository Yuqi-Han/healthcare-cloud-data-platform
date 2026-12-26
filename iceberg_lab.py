"""Local Iceberg catalog and temporary warehouse. No external object store."""

import tempfile
from pathlib import Path
from pyiceberg.catalog import load_catalog
import pyarrow.parquet as pq
from release import active

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    catalog = load_catalog(
        "lab",
        type="sql",
        uri="sqlite:///" + str(root / "local.db"),
        warehouse=root.as_uri(),
    )
    catalog.create_namespace("finance")
    data = pq.read_table(active() / "scale.parquet")
    table = catalog.create_table("finance.current_payments", schema=data.schema)
    table.append(data.slice(0, 12))
    first = table.current_snapshot().snapshot_id
    table.append(data.slice(12))
    assert table.scan(snapshot_id=first).to_arrow().num_rows == 12
    assert table.scan().to_arrow().num_rows == 24
    with table.update_schema() as change:
        from pyiceberg.types import StringType

        change.add_column("audit_label", StringType())
    assert "audit_label" in table.scan().to_arrow().column_names
    print(
        "Verified Iceberg time travel, incremental appends and optional field evolution"
    )
