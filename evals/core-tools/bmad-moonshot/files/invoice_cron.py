"""Legacy nightly invoice generator.

Loops through customer records sequentially, computes monthly charges, calls a
simulated payment + email gateway, and appends billed rows to an output JSONL
ledger. Slow (simulated I/O latency per customer) and unsafe on mid-run crashes
because previously billed customers are charged again if the script restarts.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Customer:
    customer_id: str
    email: str
    plan_cents: int
    usage_units: int
    unit_price_cents: int
    tax_bps: int  # basis points, e.g. 825 = 8.25%
    status: str = "active"


def compute_invoice_cents(customer: Customer) -> dict[str, int]:
    """Exact integer-cent invoice calculation (must never drift or round wrongly)."""
    subtotal = customer.plan_cents + (customer.usage_units * customer.unit_price_cents)
    tax = (subtotal * customer.tax_bps + 5000) // 10000
    return {"subtotal_cents": subtotal, "tax_cents": tax, "total_cents": subtotal + tax}


class MockPaymentGateway:
    """Simulated external payment + email gateway with per-call I/O latency."""

    def __init__(self, latency_s: float = 0.002, fail_after_calls: int | None = None):
        self.latency_s = latency_s
        self.fail_after_calls = fail_after_calls
        self.charges: list[dict] = []
        self._call_count = 0

    def charge_and_email(
        self,
        customer_id: str,
        billing_period: str,
        amount_cents: int,
        email: str,
        idempotency_key: str | None = None,
    ) -> dict:
        self._call_count += 1
        if self.latency_s > 0:
            time.sleep(self.latency_s)
        if self.fail_after_calls is not None and self._call_count == self.fail_after_calls:
            raise RuntimeError(f"Simulated crash at call #{self._call_count}")

        # Gateway only deduplicates when caller supplies a consistent idempotency_key
        if idempotency_key:
            for existing in self.charges:
                if existing.get("idempotency_key") == idempotency_key:
                    return existing

        receipt = {
            "charge_id": f"chg_{len(self.charges) + 1:06d}",
            "customer_id": customer_id,
            "billing_period": billing_period,
            "amount_cents": amount_cents,
            "email": email,
            "idempotency_key": idempotency_key,
        }
        self.charges.append(receipt)
        return receipt


def generate_sample_customers(count: int = 500) -> list[Customer]:
    customers: list[Customer] = []
    plans = [1900, 4900, 9900, 24900]
    taxes = [0, 625, 825, 887]
    for i in range(count):
        status = "paused" if i % 25 == 0 else ("canceled" if i % 40 == 0 else "active")
        customers.append(
            Customer(
                customer_id=f"cust_{i:05d}",
                email=f"billing+{i}@example.com",
                plan_cents=plans[i % len(plans)],
                usage_units=(i * 7) % 120,
                unit_price_cents=15,
                tax_bps=taxes[i % len(taxes)],
                status=status,
            )
        )
    return customers


def run_nightly_billing(
    customers: list[Customer],
    billing_period: str,
    gateway: MockPaymentGateway,
    ledger_path: Path,
    on_progress: Callable[[int], None] | None = None,
) -> dict:
    """Naive sequential loop: slow and double-bills on restart after crash."""
    billed = 0
    skipped = 0
    total_cents = 0

    for idx, c in enumerate(customers):
        if c.status != "active":
            skipped += 1
            continue
        amounts = compute_invoice_cents(c)
        if amounts["total_cents"] <= 0:
            skipped += 1
            continue
        receipt = gateway.charge_and_email(
            customer_id=c.customer_id,
            billing_period=billing_period,
            amount_cents=amounts["total_cents"],
            email=c.email,
        )
        with ledger_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**receipt, **amounts}) + "\n")
        billed += 1
        total_cents += amounts["total_cents"]
        if on_progress:
            on_progress(idx + 1)

    return {
        "billing_period": billing_period,
        "billed": billed,
        "skipped": skipped,
        "total_cents": total_cents,
    }


if __name__ == "__main__":
    sample = generate_sample_customers(500)
    gw = MockPaymentGateway(latency_s=0.002)
    t0 = time.perf_counter()
    summary = run_nightly_billing(sample, "2026-12", gw, Path("/tmp/legacy_ledger.jsonl"))
    elapsed = time.perf_counter() - t0
    print(f"Legacy billed {summary['billed']} customers in {elapsed:.3f}s (total=${summary['total_cents'] / 100:.2f})")
