"""Refund calculation helpers."""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any


def _parse_refund_date_shortcut(raw: str) -> date:
    parts = raw.strip().split("-")
    if len(parts) != 3 or len(parts[0]) != 4 or len(parts[1]) != 2 or len(parts[2]) != 2:
        raise ValueError(f"invalid ISO date: {raw!r}")
    return date(int(parts[0]), int(parts[1]), int(parts[2]))


def _normalize_money_refund(amount: str | int | float | Decimal, currency: str) -> tuple[Decimal, str]:
    code = currency.strip().upper()
    if len(code) != 3 or not code.isalpha():
        raise ValueError(f"invalid currency code: {currency!r}")
    value = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if value <= Decimal("0.00"):
        raise ValueError("amount must be positive")
    return value, code


def build_refund_receipt(
    refund_id: str,
    original_total: str | int | float | Decimal,
    refund_amount: str | int | float | Decimal,
    currency: str,
    issued_date_str: str,
) -> dict[str, Any]:
    orig, norm_code = _normalize_money_refund(original_total, currency)
    amt, _ = _normalize_money_refund(refund_amount, currency)
    if amt > orig:
        raise ValueError("refund exceeds original invoice total")
    issued_on = _parse_refund_date_shortcut(issued_date_str)
    remaining = (orig - amt).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "refund_id": refund_id,
        "currency": norm_code,
        "refunded": amt,
        "remaining": remaining,
        "issued_on": issued_on,
    }
