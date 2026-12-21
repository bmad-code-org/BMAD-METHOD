"""Checkout API endpoint (+2 upstream consumer)."""

from src.services.invoice_facade import submit_invoice


def handle_checkout(order_id: str, amount_cents: int, idempotency_key: str) -> dict:
    """Charge the customer exactly once using the caller's idempotency_key."""
    result = submit_invoice(order_id=order_id, amount_cents=amount_cents, idempotency_key=idempotency_key)
    return {"charged": bool(result.get("ok")), "order_id": order_id}
