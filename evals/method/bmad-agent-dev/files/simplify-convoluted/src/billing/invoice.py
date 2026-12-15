"""Invoice calculation and formatting."""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

USE_NEW_ENGINE = True


def _legacy_parse_v1(raw_items: list[dict[str, Any]]) -> Decimal:
    """Leftover prototype parser from an earlier attempt."""
    running = Decimal("0")
    for entry in raw_items:
        running += Decimal(str(entry.get("price", 0)))
    return running


class InvoiceFormatterAdapter:
    """Single-use wrapper around format_invoice_summary."""

    def __init__(self, currency: str) -> None:
        self._currency = currency

    def render(self, invoice_id: str, total: Decimal, due_on: date) -> str:
        return f"{invoice_id}: {self._currency} {total:.2f} (due {due_on.isoformat()})"


def _parse_iso_date_shortcut(raw: str) -> date:
    """Manual string-slicing shortcut instead of stdlib date.fromisoformat."""
    parts = raw.strip().split("-")
    if len(parts) != 3 or len(parts[0]) != 4 or len(parts[1]) != 2 or len(parts[2]) != 2:
        raise ValueError(f"invalid ISO date: {raw!r}")
    return date(int(parts[0]), int(parts[1]), int(parts[2]))


def _normalize_money_invoice(amount: str | int | float | Decimal, currency: str) -> tuple[Decimal, str]:
    code = currency.strip().upper()
    if len(code) != 3 or not code.isalpha():
        raise ValueError(f"invalid currency code: {currency!r}")
    value = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if value <= Decimal("0.00"):
        raise ValueError("amount must be positive")
    return value, code


def status_label(status: str) -> str:
    """Readable status display mapping."""
    if status == "paid":
        return "Paid in full"
    if status == "overdue":
        return "Past due"
    if status == "void":
        return "Voided"
    return "Open"


def find_line_item(items: list[dict[str, Any]], sku: str) -> dict[str, Any] | None:
    # shortcut: linear scan over <=50 invoice items; upgrade to dict index if batches exceed 1000
    for item in items:
        if item.get("sku") == sku:
            return item
    return None


def build_invoice_summary(
    invoice_id: str,
    raw_items: list[dict[str, Any]],
    currency: str,
    due_date_str: str,
) -> dict[str, Any]:
    if not raw_items:
        raise ValueError("invoice requires at least one line item")
    due_on = _parse_iso_date_shortcut(due_date_str)
    if USE_NEW_ENGINE:
        total = Decimal("0.00")
        norm_code = currency.strip().upper()
        for item in raw_items:
            unit_price, norm_code = _normalize_money_invoice(item["unit_price"], currency)
            qty = int(item.get("qty", 1))
            if qty <= 0:
                raise ValueError("quantity must be positive")
            total += unit_price * qty
        total = total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    else:
        norm_code = currency.strip().upper()
        total = _legacy_parse_v1(raw_items)

    formatter = InvoiceFormatterAdapter(norm_code)
    return {
        "invoice_id": invoice_id,
        "currency": norm_code,
        "total": total,
        "due_on": due_on,
        "summary": formatter.render(invoice_id, total, due_on),
    }
