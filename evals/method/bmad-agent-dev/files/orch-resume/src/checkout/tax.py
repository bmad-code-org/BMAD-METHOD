"""Tax calculation helpers."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal


def calculate_tax(subtotal: Decimal, rate: Decimal) -> Decimal:
    """Return tax rounded half-up to 2 decimal places."""
    if subtotal < Decimal("0") or rate < Decimal("0") or rate > Decimal("1"):
        raise ValueError("subtotal must be non-negative and rate within [0, 1]")
    return (subtotal * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
