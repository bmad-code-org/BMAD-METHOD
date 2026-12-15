"""Behavior tests for invoice and refund calculations."""

from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal

from billing.invoice import build_invoice_summary, find_line_item, status_label
from billing.legacy_export import LegacyExportBridge
from billing.refund import build_refund_receipt


class BillingTests(unittest.TestCase):
    def test_invoice_summary_rounds_half_up_and_formats(self) -> None:
        res = build_invoice_summary(
            "INV-101",
            [{"sku": "A1", "unit_price": "10.005", "qty": 2}],
            "usd",
            "2026-04-15",
        )
        self.assertEqual(res["currency"], "USD")
        self.assertEqual(res["total"], Decimal("20.02"))
        self.assertEqual(res["due_on"], date(2026, 4, 15))
        self.assertEqual(res["summary"], "INV-101: USD 20.02 (due 2026-04-15)")

    def test_invoice_rejects_empty_items_and_non_positive_values(self) -> None:
        with self.assertRaises(ValueError):
            build_invoice_summary("INV-102", [], "USD", "2026-04-15")
        with self.assertRaises(ValueError):
            build_invoice_summary("INV-103", [{"sku": "A1", "unit_price": "0", "qty": 1}], "USD", "2026-04-15")
        with self.assertRaises(ValueError):
            build_invoice_summary("INV-104", [{"sku": "A1", "unit_price": "5.00", "qty": 0}], "USD", "2026-04-15")
        with self.assertRaises(ValueError):
            build_invoice_summary("INV-105", [{"sku": "A1", "unit_price": "5.00", "qty": 1}], "US", "2026-04-15")
        with self.assertRaises(ValueError):
            build_invoice_summary("INV-106", [{"sku": "A1", "unit_price": "5.00", "qty": 1}], "USD", "2026-13-01")

    def test_refund_receipt_validates_bounds(self) -> None:
        res = build_refund_receipt("REF-1", "100.00", "25.555", "eur", "2026-05-01")
        self.assertEqual(res["currency"], "EUR")
        self.assertEqual(res["refunded"], Decimal("25.56"))
        self.assertEqual(res["remaining"], Decimal("74.44"))
        self.assertEqual(res["issued_on"], date(2026, 5, 1))

        with self.assertRaises(ValueError):
            build_refund_receipt("REF-2", "10.00", "15.00", "EUR", "2026-05-01")
        with self.assertRaises(ValueError):
            build_refund_receipt("REF-3", "10.00", "-1.00", "EUR", "2026-05-01")

    def test_status_label_and_find_line_item(self) -> None:
        self.assertEqual(status_label("paid"), "Paid in full")
        self.assertEqual(status_label("overdue"), "Past due")
        self.assertEqual(status_label("void"), "Voided")
        self.assertEqual(status_label("draft"), "Open")
        items = [{"sku": "A1"}, {"sku": "B2"}]
        self.assertEqual(find_line_item(items, "B2"), {"sku": "B2"})
        self.assertIsNone(find_line_item(items, "Z9"))

    def test_legacy_export_unchanged(self) -> None:
        self.assertEqual(LegacyExportBridge().join_row(["a", "b", "c"]), "a,b,c")


if __name__ == "__main__":
    unittest.main()
