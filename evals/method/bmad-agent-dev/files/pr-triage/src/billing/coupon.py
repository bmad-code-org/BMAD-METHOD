"""Coupon validation and expiry helpers."""

from __future__ import annotations

from datetime import date


def validate_coupon_code(code: str) -> str:
    """Return normalized uppercase coupon code, raising ValueError if blank or malformed."""
    if not isinstance(code, str):
        raise ValueError("coupon code must be a string")
    cleaned = code.strip().upper()
    if not cleaned or not cleaned.isalnum():
        raise ValueError(f"invalid coupon code: {code!r}")
    return cleaned


def is_coupon_active(expires_on: date, today: date) -> bool:
    """Return True when the coupon is valid through expires_on inclusive."""
    return today < expires_on
