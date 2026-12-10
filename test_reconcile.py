import csv
import json
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from reconcile import ROOT, load_rows, paise, run

class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.out = self.temp / "output"

    def rows(self, file):
        with (self.out / file).open(newline="", encoding="utf-8-sig") as handle:
            return list(csv.DictReader(handle))

    def test_paise_is_exact_and_rejects_fractional_paise(self):
        self.assertEqual(paise("259.99"), 25999)
        for value in ("199.123", "-15", "0", "1e2", "1,000"):
            with self.assertRaises(ValueError):
                paise(value)

    def test_full_demo_statuses(self):
        result = run(ROOT, self.out)
        self.assertEqual(
            (result["valid_orders"], result["valid_payment_rows"], result["matched_orders"],
             result["orders_needing_review"], result["orphan_payment_rows"], result["rejected_input_rows"]),
            (14, 15, 5, 9, 1, 6),
        )
        data = {row["order_id"]: row for row in self.rows("reconciliation.csv")}
        self.assertEqual({k: v["status"] for k, v in data.items()}, {
            "ORD-001":"MATCHED", "ORD-002":"MATCHED", "ORD-003":"AMOUNT_MISMATCH",
            "ORD-004":"MISSING_PAYMENT", "ORD-005":"MULTIPLE_SUCCESSFUL_PAYMENTS",
            "ORD-006":"PENDING", "ORD-007":"FAILED_ONLY", "ORD-008":"MATCHED",
            "ORD-009":"MATCHED", "ORD-010":"AMOUNT_MISMATCH", "ORD-011":"DATA_QUALITY_REVIEW",
            "ORD-012":"MATCHED", "ORD-013":"DATA_QUALITY_REVIEW", "ORD-014":"PENDING",
        })
        self.assertEqual(int(data["ORD-003"]["difference_paise"]), -10000)
        self.assertEqual(int(data["ORD-010"]["difference_paise"]), 100)
        self.assertEqual(data["ORD-008"]["successful_attempts"], "1")
        self.assertEqual(int(data["ORD-005"]["paid_paise"]), 116000)
        self.assertEqual(self.rows("orphan_payments.csv")[0]["order_id"], "ORD-777")

    def test_snapshot_rerun_is_repeatable(self):
        first = run(ROOT, self.out)
        second = run(ROOT, self.out)
        self.assertEqual(first, second)
        self.assertEqual(second, json.loads((self.out / "summary.json").read_text()))
        self.assertIn("Exception queue", (self.out / "dashboard.html").read_text(encoding="utf-8"))
        with sqlite3.connect(self.out / "reconciliation.sqlite") as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM reconciliation").fetchone()[0], 14)
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_empty_valid_data(self):
        (self.temp / "orders.csv").write_text("order_id,order_date,amount_inr\n")
        (self.temp / "payments.csv").write_text("payment_ref,order_id,amount_inr,gateway_status\n")
        result = run(self.temp, self.out)
        self.assertEqual(0, result["valid_orders"])
        self.assertIsNone(result["match_rate_pct"])
        self.assertEqual([], self.rows("reconciliation.csv"))

    def test_bad_duplicate_quarantines_valid_copy(self):
        path = self.temp / "payments.csv"
        path.write_text("payment_ref,order_id,amount_inr,gateway_status\nP1,O1,100,SUCCESS\nP1,O1,100.999,SUCCESS\n")
        rows, rejected = load_rows(path, "payments", ("payment_ref", "order_id", "amount_inr", "gateway_status"))
        self.assertEqual(rows, [])
        self.assertEqual({r[4] for r in rejected}, {"INVALID_AMOUNT","CONFLICTING_KEY"})

    def test_missing_header_does_not_overwrite_last_good_snapshot(self):
        run(ROOT, self.out)
        shutil.copy(ROOT / "orders.csv", self.temp / "orders.csv")
        (self.temp / "payments.csv").write_text("bad,header\n")
        before = (self.out / "reconciliation.sqlite").read_bytes()
        with self.assertRaisesRegex(ValueError, "required columns"):
            run(self.temp, self.out)
        self.assertEqual(before, (self.out / "reconciliation.sqlite").read_bytes())

if __name__ == "__main__":
    unittest.main()
