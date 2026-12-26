"""Build five portable aggregate views. Desktop opening remains a manual release check."""

import json, csv, io, zipfile, uuid, xml.etree.ElementTree as ET
from xml.sax.saxutils import escape


def pack(dest, entries):
    with zipfile.ZipFile(dest, "w") as z:
        for name, value in entries.items():
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            z.writestr(info, value, compress_type=zipfile.ZIP_STORED)
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        for name in z.namelist():
            if name.endswith(".twb"):
                ET.fromstring(z.read(name))
            elif not name.endswith(".csv"):
                json.loads(z.read(name))


def build(folder, d):
    views = [
        (
            "Monthly paid USD",
            [(r["period"], r["paid_cents"] / 100) for r in d["monthly"]],
        ),
        ("Hold rate percent", [(r["period"], r["hold_pct"]) for r in d["batches"]]),
        (
            "Held rows by reason",
            [
                (k, sum(r["records"] for r in d["exceptions"] if r["reason"] == k))
                for k in sorted({x["reason"] for x in d["exceptions"]})
            ],
        ),
        (
            "Annual service USD",
            [
                (k, sum(r["paid_cents"] for r in d["gold"] if r["service"] == k) / 100)
                for k in sorted({x["service"] for x in d["gold"]})
            ],
        ),
        (
            "Rows avoided percent",
            [(str(r["months"]) + " months", r["rows_avoided_pct"]) for r in d["scans"]],
        ),
    ]
    views.extend(
        [
            (
                "Text alerts by month",
                [(r["period"], r["flagged"]) for r in d["privacy"]],
            ),
            (
                "Historical excess USD",
                [
                    (r["period"], r["overstatement_cents"] / 100)
                    for r in d["snapshot_compare"]
                ],
            ),
            (
                "Latest payments USD",
                [(r["period"], r["net_cents"] / 100) for r in d["cohort"]],
            ),
            (
                "Blocked batches by limit",
                [(str(r["limit_pct"]), r["blocked"]) for r in d["thresholds"]],
            ),
            ("Median read ms", [(r["format"], r["median_ms"]) for r in d["benchmark"]]),
        ]
    )
    entries = {}
    sources = []
    sheets = []
    tables = []
    sections = []
    for i, (title, rows) in enumerate(views):
        key = "View" + str(i + 1)
        assert len(rows) == len(set(x[0] for x in rows)) and all(
            x[1] is not None for x in rows
        )
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerows([["Category", "Metric"], *rows])
        entries["Data/" + key + ".csv"] = buf.getvalue()
        columns = """<column datatype='string' name='[Category]' role='dimension' type='nominal'/>
        <column datatype='real' name='[Metric]' role='measure' type='quantitative'/>"""
        sources.append(
            f"""<datasource caption='{title}' inline='true' name='{key}' version='18.1'>
        <connection class='textscan' directory='Data' filename='{key}.csv' separator=',' header='yes' charset='UTF-8'>
        <relation name='{key}' table='[{key}#csv]' type='table'><columns header='yes' separator=','>
        <column datatype='string' name='Category' ordinal='0'/><column datatype='real' name='Metric' ordinal='1'/>
        </columns></relation></connection>{columns}</datasource>"""
        )
        sheets.append(
            f"""<worksheet name='{title}'><table><view><datasources><datasource caption='{title}' name='{key}'/></datasources>
        <datasource-dependencies datasource='{key}'>{columns}
        <column-instance column='[Category]' derivation='None' name='[none:Category:nk]' pivot='key' type='nominal'/>
        <column-instance column='[Metric]' derivation='Sum' name='[sum:Metric:qk]' pivot='key' type='quantitative'/>
        </datasource-dependencies><aggregation value='true'/></view><style/><panes><pane><view><breakdown value='auto'/></view><mark class='Bar'/></pane></panes>
        <rows>[{key}].[none:Category:nk]</rows><cols>[{key}].[sum:Metric:qk]</cols></table></worksheet>"""
        )
        m = (
            "#table(type table [Category=text, Metric=number], {"
            + ",".join(
                "{" + json.dumps(a, ensure_ascii=False) + "," + str(b) + "}"
                for a, b in rows
            )
            + "})"
        )
        tables.append(
            dict(
                name=key,
                columns=[
                    dict(name=k, dataType=t, sourceColumn=k, summarizeBy="none")
                    for k, t in [("Category", "string"), ("Metric", "double")]
                ],
                partitions=[
                    dict(name=key, mode="import", source=dict(type="m", expression=m))
                ],
            )
        )
        refs = [key + ".Category", key + ".Metric"]
        selects = [
            {
                "Column": {"Expression": {"SourceRef": {"Source": "v"}}, "Property": k},
                "Name": ref,
            }
            for k, ref in zip(["Category", "Metric"], refs)
        ]
        visual = dict(
            visualType="tableEx",
            projections={"Values": [dict(queryRef=x) for x in refs]},
            prototypeQuery={
                "Version": 2,
                "From": [dict(Name="v", Entity=key, Type=0)],
                "Select": selects,
            },
            drillFilterOtherVisuals=True,
        )
        pos = dict(x=40, y=34, z=0, width=800, height=620, tabOrder=0)
        conf = dict(
            name=f"{i+1:020x}", layouts=[dict(id=0, position=pos)], singleVisual=visual
        )
        sections.append(
            dict(
                name="ReportSection" + str(i),
                displayName=title,
                ordinal=i,
                filters="[]",
                width=900,
                height=700,
                displayOption=1,
                visualContainers=[dict(**pos, config=json.dumps(conf), filters="[]")],
            )
        )
    entries["Lakehouse.twb"] = (
        """<?xml version="1.0" encoding="utf-8"?>
<workbook original-version="18.1" source-build="2022.4.0 (20224.22.1202.2325)" source-platform="win" version="18.1"><preferences/><datasources>"""
        + "".join(sources)
        + "</datasources><worksheets>"
        + "".join(sheets)
        + "</worksheets></workbook>"
    )
    pack(folder / "Lakehouse.twbx", entries)
    power = {
        "Lakehouse.pbip": dict(
            version="1.0",
            artifacts=[dict(report=dict(path="Lakehouse.Report"))],
            settings=dict(enableAutoRecovery=True),
        ),
        "Lakehouse.Report/definition.pbir": dict(
            version="1.0",
            datasetReference=dict(byPath=dict(path="../Lakehouse.SemanticModel")),
        ),
        "Lakehouse.Report/report.json": dict(
            config=json.dumps(dict(version="5.55", activeSectionIndex=0)),
            filters="[]",
            sections=sections,
            resourcePackages=[],
            layoutOptimization=0,
        ),
        "Lakehouse.SemanticModel/definition.pbism": dict(version="1.0", settings={}),
        "Lakehouse.SemanticModel/model.bim": dict(
            name="Lakehouse",
            compatibilityLevel=1550,
            model=dict(culture="en-US", tables=tables),
        ),
    }
    pack(
        folder / "Lakehouse-PowerBI.zip",
        {k: json.dumps(v, indent=2) for k, v in power.items()},
    )
