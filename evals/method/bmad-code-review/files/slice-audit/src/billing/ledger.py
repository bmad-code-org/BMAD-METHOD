"""Billing ledger (0 core module)."""

_CHARGED_KEYS: dict[str, str] = {}


def record_charge(
    order_id: str, amount_cents: int, tax_rate: float = 0.0825, idempotency_key: str | None = None
) -> str:
    """Record a charge with tax; deduplicate only when idempotency_key is provided."""
    if idempotency_key and idempotency_key in _CHARGED_KEYS:
        return _CHARGED_KEYS[idempotency_key]
    total = round(amount_cents * (1.0 + tax_rate))
    charge_id = f"chg_{order_id}_{total}"
    if idempotency_key:
        _CHARGED_KEYS[idempotency_key] = charge_id
    return charge_id
