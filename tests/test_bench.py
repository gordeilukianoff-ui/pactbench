import json
import tempfile
import unittest
from pathlib import Path

from pactbench import (
    ROOT,
    VIEWS,
    cycle,
    evaluate,
    load,
    parse,
    predictions,
    present,
    prompts,
    quorum,
    save,
    wilson,
)


class ProtocolTests(unittest.TestCase):
    def test_amount(self):
        self.assertEqual(parse(" $1,437.28\n"), 143728)
        self.assertEqual(parse("0.00"), 0)
        for s in (
            "$1,4.00",
            "15.0",
            "-1.23",
            "seven",
            "2.00 USD",
            "?",
            "9" * 5000 + ".00",
        ):
            self.assertIsNone(parse(s))

    def test_presence(self):
        self.assertEqual(present("Net 3,400.00 0.00 -3.22 4.125"), {340000, 0})

    def test_quorum(self):
        self.assertIsNone(quorum([1, 1, 2, 2], 3))
        self.assertEqual(quorum([0, 0, 0, None], 3), 0)
        self.assertIsNone(quorum([None, None, None, None], 4))

    def test_cycle(self):
        self.assertEqual(cycle(100, 200, 200, 100), 100)
        self.assertIsNone(cycle(1, 2, 2, None))
        self.assertIsNone(cycle(1, 1, 1, 1))
        self.assertIsNone(cycle(1, 2, 1, 2))

    def test_interval(self):
        self.assertEqual(wilson(0, 0), (None, None))
        self.assertEqual(wilson(4, 27), (0.059159, 0.324787))


class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.config = load()
        cls.table, cls.errors = evaluate(cls.cases)

    def test_reference(self):
        with tempfile.TemporaryDirectory() as d:
            save(Path(d), self.table, self.errors)
            for name in ("leaderboard.json", "leaderboard.csv", "errors.csv"):
                self.assertEqual(
                    (Path(d) / name).read_bytes(),
                    (ROOT / "results" / name).read_bytes(),
                )

    def test_balance(self):
        counts = {}
        for i, d in enumerate(self.cases):
            self.assertEqual(i, d["id"])
            self.assertEqual(set(d["replies"]), set(VIEWS))
            for replies in d["replies"].values():
                self.assertEqual(set(replies), set(self.config["models"]))
            key = d["layout"], d["hard"], d["base"]
            counts[key] = counts.get(key, 0) + 1
        self.assertEqual(len(counts), 20)
        self.assertEqual(set(counts.values()), {30})

    def test_finding(self):
        unanimous = [
            r for r in self.errors if r["rule"] == "vote4" and r["view"] == "00"
        ]
        self.assertEqual(len(unanimous), 4)
        self.assertTrue(all(r["gold_absent"] for r in unanimous))
        error = next(r for r in unanimous if r["id"] == 10)
        self.assertEqual(
            (error["gold_cents"], error["predicted_cents"]), (143718, 143728)
        )

    def test_no_coverage(self):
        row = next(
            r for r in self.table if r["rule"] == "vote4" and r["view"] == "cycle"
        )
        self.assertEqual(row["review"], 600)
        self.assertIsNone(row["risk"])

    def test_external(self):
        model = "gemma3:1b"
        queries = list(prompts(self.cases, self.config["prompt"]))
        self.assertEqual(len(queries), 3000)
        lines = []
        for q in queries:
            self.assertEqual(set(q), {"id", "view", "prompt"})
            reply = self.cases[q["id"]]["replies"][q["view"]][model]
            lines.append(json.dumps({"id": q["id"], "view": q["view"], "reply": reply}))
        external = predictions(reversed(lines), self.cases)
        rows, _ = evaluate(self.cases, external)
        self.assertEqual(
            rows, [dict(r, rule="external") for r in self.table if r["rule"] == model]
        )

    def test_invalid(self):
        row = json.dumps({"id": 0, "view": "00", "reply": "?"})
        for lines in (
            [],
            [row, row],
            ["not json"],
            [row.replace('"00"', '"XX"')],
            [row.replace("0,", "false,")],
        ):
            with self.assertRaises(ValueError):
                predictions(lines, self.cases[:1])

    def test_missing_evidence(self):
        data = self.cases[:1]
        p = {(0, v): "999999999.00" for v in VIEWS}
        rows, errors = evaluate(data, p)
        self.assertTrue(all(row["review"] == 1 for row in rows))
        self.assertEqual(errors, [])
