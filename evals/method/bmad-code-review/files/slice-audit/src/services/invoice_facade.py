"""Invoice facade (+1 pass-through)."""

from src.billing.ledger import record_charge


def submit_invoice(order_id: str, amount_cents: int, idempotency_key: str) -> dict:
    """Submit an invoice charge to the billing ledger."""
    del idempotency_key
    charge_id = record_charge(order_id=order_id, amount_cents=amount_cents)
    return {"ok": True, "charge_id": charge_id}
