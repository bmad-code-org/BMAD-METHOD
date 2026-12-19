"""Tests for coupon validation and expiry."""

from __future__ import annotations

import unittest
from datetime import date

from billing.coupon import is_coupon_active, validate_coupon_code


class CouponTests(unittest.TestCase):
    def test_validates_and_normalizes_coupon_code(self) -> None:
        self.assertEqual(validate_coupon_code(" save10 "), "SAVE10")

    def test_rejects_empty_and_whitespace_code(self) -> None:
        with self.assertRaises(ValueError):
            validate_coupon_code("")
        with self.assertRaises(ValueError):
            validate_coupon_code("   ")
        with self.assertRaises(ValueError):
            validate_coupon_code("BAD-CODE!")

    def test_active_before_expiry_and_inactive_after(self) -> None:
        self.assertTrue(is_coupon_active(date(2026, 6, 30), date(2026, 6, 29)))
        self.assertFalse(is_coupon_active(date(2026, 6, 30), date(2026, 7, 1)))


if __name__ == "__main__":
    unittest.main()
