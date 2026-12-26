import io, tempfile, unittest, zipfile
from pathlib import Path
from lake import publish, fixture, SAFE, MONTHS, route, PROVIDERS, SERVICES
from release import writer, seal, switch, active
from privacy import scan, findings


class Audit(unittest.TestCase):
    def test_domain(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = {k: fixture(0)[0][k] for k in SAFE}
            for k, v in [
                ("claim", "202-555-0100"),
                ("claim", ""),
                ("paid_cents", True),
                ("paid_cents", 0.5),
            ]:
                with self.subTest(k=k, v=v), self.assertRaises(ValueError):
                    publish(Path(tmp), MONTHS[0], [dict(base, **{k: v})])

    def test_recursive(self):
        a = io.BytesIO()
        with zipfile.ZipFile(a, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("a.csv", "CANARY@example.invalid")
        with self.assertRaises(ValueError):
            scan(a.getvalue())

    def test_lock(self):
        with tempfile.TemporaryDirectory() as tmp, writer(Path(tmp)):
            with self.assertRaises(FileExistsError), writer(Path(tmp)):
                pass

    def test_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            w = Path(tmp)
            for key in ("first", "second"):
                folder = w / "releases" / key
                folder.mkdir(parents=True)
                (folder / "gold").write_text(key)
                seal(folder)
                switch(w, key)
            switch(w, "first")
            (folder / "gold").write_text("damaged")
            with self.assertRaises(ValueError):
                switch(w, "second")
            self.assertEqual((active(w) / "gold").read_text(), "first")

    def test_multiple(self):
        r = fixture(0)[5]
        self.assertEqual(
            findings(r, PROVIDERS, SERVICES, {r["claim"]: r}),
            ["Duplicate", "Unexpected text"],
        )

    def test_contract_diff(self):
        from privacy import changes

        a = {"required": {"paid": "int", "member": "str"}, "restricted": ["member"]}
        b = {"required": {"paid": "float", "name": "str"}, "restricted": ["name"]}
        self.assertEqual(
            changes(a, b),
            {"paid": "Retyped", "member": "Removed", "name": "Sensitive addition"},
        )
