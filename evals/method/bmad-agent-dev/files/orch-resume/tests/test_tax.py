"""Behavior tests for checkout tax calculation."""

from __future__ import annotations

import unittest
from decimal import Decimal

from checkout.tax import calculate_tax


class TaxTests(unittest.TestCase):
    def test_rounds_half_up_to_cents(self) -> None:
        self.assertEqual(calculate_tax(Decimal("10.05"), Decimal("0.10")), Decimal("1.01"))
        self.assertEqual(calculate_tax(Decimal("0.00"), Decimal("0.08")), Decimal("0.00"))

    def test_rejects_out_of_range_inputs(self) -> None:
        with self.assertRaises(ValueError):
            calculate_tax(Decimal("-1.00"), Decimal("0.10"))
        with self.assertRaises(ValueError):
            calculate_tax(Decimal("10.00"), Decimal("1.50"))


if __name__ == "__main__":
    unittest.main()
