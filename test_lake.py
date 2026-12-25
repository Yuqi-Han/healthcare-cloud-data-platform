import unittest, tempfile
from lake import *


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = build(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_counts(self):
        self.assertEqual(
            [
                sum(r[k] for r in self.d["batches"])
                for k in ["received", "accepted", "held", "paid_cents"]
            ],
            [28986, 27749, 1237, 3058032980],
        )

    def test_replay(self):
        self.assertEqual(
            sum(r["status"] == "Replay skipped" for r in self.d["events"]), 12
        )

    def test_restore(self):
        self.assertEqual(
            [r["period"] for r in self.d["partitions"] if r["versions"] == 2],
            ["2025-10"],
        )

    def test_conflict(self):
        r = fixture(0)[0]
        with self.assertRaises(ValueError):
            route(dict(r, paid_cents=0), {r["claim"]: r}, MONTHS[0])

    def test_schema(self):
        with self.assertRaises(ValueError):
            route(dict(fixture(0)[0], address="x"), {}, MONTHS[0])

    def test_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = {k: v for k, v in fixture(0)[0].items() if k in SAFE}
            publish(Path(tmp), MONTHS[0], [r])
            f = next(Path(tmp).rglob("*.parquet"))
            write(f, [dict(r, paid_cents=1)])
            with self.assertRaises(ValueError):
                publish(Path(tmp), MONTHS[0], [r])

    def test_empty(self):
        with self.assertRaises(ValueError):
            gate([])

    def test_cents(self):
        with self.assertRaises(ValueError):
            reconcile(101, 80, 20)

    def test_controls(self):
        self.assertEqual(sum(r["executions"] for r in self.d["controls"]), 404)

    def test_aggregate(self):
        for r in self.d["gold"]:
            self.assertGreaterEqual(r["claims"], 11)
            self.assertFalse(set(r) & {"note", "claim", "provider", "member"})

    def test_leak(self):
        r = {k: v for k, v in fixture(0)[0].items() if k in SAFE}
        with self.assertRaises(ValueError):
            gate([dict(r, claim="CANARY@example.invalid")])

    def test_blocked(self):
        self.assertEqual(sum(r["status"] == "Blocked" for r in self.d["events"]), 3)

    def test_pruning(self):
        self.assertEqual(
            [r["rows_avoided_pct"] for r in self.d["scans"]][::3], [91.68, 0]
        )


class CloudGate(unittest.TestCase):
    def test_summary(self):
        from aws.gate import handler

        sample = dict(
            received=100,
            accepted=97,
            held=3,
            source_cents=90,
            paid_cents=100,
            held_cents=-10,
            privacy_pass=True,
        )
        self.assertTrue(handler(sample, None)["approved"])
        for change in [
            dict(received=0),
            dict(privacy_pass=False),
            dict(held=6, accepted=94),
            dict(paid_cents=99),
            dict(accepted="97"),
        ]:
            self.assertFalse(handler({**sample, **change}, None)["approved"])
