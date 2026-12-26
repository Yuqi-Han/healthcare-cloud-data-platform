from release import active, verify_run
from pipeline import SITE, ROOT, build, render
from pathlib import Path
import sys, tempfile, sqlite3
from contextlib import closing
from openpyxl import load_workbook


def cells(f):
    b = load_workbook(f, read_only=True)
    try:
        return {t.title: list(t.values) for t in b}
    finally:
        b.close()


def verify(site):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        data = build(folder / "work")
        from assurance import enhance

        enhance(folder / "work", data)
        verify_run(active())
        render(data, folder / "docs")
        assert {f.name for f in site.iterdir()} == {
            f.name for f in (folder / "docs").iterdir()
        }
        for f in site.iterdir():
            other = folder / "docs" / f.name
            if f.suffix == ".xlsx":
                assert cells(f) == cells(other)
            else:
                assert f.read_bytes() == other.read_bytes(), f
            assert b"CANARY@" not in f.read_bytes() and b"SYNTH-" not in f.read_bytes()
        with closing(
            sqlite3.connect((active() / "lake.db").as_uri() + "?mode=ro", uri=True)
        ) as db:
            assert db.execute("pragma integrity_check").fetchone() == ("ok",)
            assert db.execute("select * from gold order by 1,2,3").fetchall() == [
                tuple(x.values()) for x in data["gold"]
            ]
    print("Verified reproducible exports and financial totals")


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else SITE)
