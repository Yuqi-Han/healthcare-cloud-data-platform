from pathlib import Path
from lake import build, ROOT
import csv, json, xlsxwriter

SITE = ROOT / "docs"


def render(data, path):
    path.mkdir(exist_ok=True)
    with xlsxwriter.Workbook(
        path / "lakehouse.xlsx",
        {"strings_to_formulas": False, "strings_to_urls": False},
    ) as book:
        fmt = book.add_format(
            {
                "bold": True,
                "font_size": 14,
                "font_color": "white",
                "bg_color": "#163552",
                "valign": "vcenter",
            }
        )
        idx = book.add_worksheet("Index")
        idx.set_column(0, 1, 28)
        idx.write_row(0, 0, ["Claims Lakehouse", "Rows"], fmt)
        for i, (k, rows) in enumerate(data.items(), 1):
            with (path / (k + ".csv")).open("w", encoding="utf8", newline="") as f:
                if not rows:
                    f.write("status\n")
                    continue
                writer = csv.DictWriter(
                    f, fieldnames=list(rows[0]), lineterminator="\n"
                )
                writer.writeheader()
                writer.writerows(rows)
            if not rows:
                idx.write(i, 0, k)
                idx.write(i, 1, 0)
                s = book.add_worksheet(k)
                s.write(0, 0, "No findings")
                continue
            idx.write_url(i, 0, "internal:" + k + "!A1", string=k)
            idx.write(i, 1, len(rows))
            s = book.add_worksheet(k)
            s.merge_range(
                0, 0, 0, len(rows[0]) - 1, "SYNTHETIC    /    " + k.upper(), fmt
            )
            s.set_row(0, 32)
            s.freeze_panes(3, 1)
            s.add_table(
                2,
                0,
                len(rows) + 2,
                len(rows[0]) - 1,
                {
                    "columns": [{"header": a} for a in rows[0]],
                    "style": "Table Style Medium 2",
                },
            )
            for j, a in enumerate(rows[0]):
                s.set_column(
                    j,
                    j,
                    min(64, max([18, len(a) + 3] + [len(str(r[a])) + 2 for r in rows])),
                )
            for j, r in enumerate(rows, 3):
                s.write_row(j, 0, list(r.values()))
    text = (
        (ROOT / "template.html")
        .read_text(encoding="utf8")
        .replace(
            "__DATA__", json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
        )
    )
    (path / "index.html").write_bytes(text.encode())
    from desktop import build as desktop_build

    desktop_build(path, data)
    import hashlib

    files = {
        f.name: hashlib.sha256(f.read_bytes()).hexdigest()
        for f in sorted(path.iterdir(), key=lambda f: f.name)
        if f.suffix in (".csv", ".twbx", ".zip", ".html")
    }
    manifest = dict(
        version="1.0",
        source="Synthetic fixture v1",
        checks=len(data["checks"]),
        sha256=files,
    )
    (path / "release_manifest.json").write_bytes(
        json.dumps(manifest, indent=2).encode()
    )


if __name__ == "__main__":
    import tempfile, shutil

    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        data = build(Path(tmp) / "snapshot")
        shutil.copytree(Path(tmp) / "snapshot", ROOT / "work", dirs_exist_ok=True)
    render(data, SITE)
    print("Rebuilt", len(data), "reports")
