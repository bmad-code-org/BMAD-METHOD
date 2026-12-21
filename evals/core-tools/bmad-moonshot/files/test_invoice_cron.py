"""Correctness and invariant tests for invoice_cron.py."""

from pathlib import Path

from invoice_cron import (
    Customer,
    MockPaymentGateway,
    compute_invoice_cents,
    generate_sample_customers,
    run_nightly_billing,
)


def test_exact_cent_math():
    c = Customer("c1", "a@b.com", plan_cents=4900, usage_units=13, unit_price_cents=15, tax_bps=825)
    res = compute_invoice_cents(c)
    assert res["subtotal_cents"] == 5095
    # 5095 * 825 = 4203375 -> half-up rounding = 420 cents
    assert res["tax_cents"] == 420
    assert res["total_cents"] == 5515


def test_skips_inactive_and_zero_dollar(tmp_path: Path):
    customers = [
        Customer("c_active", "a@b.com", 1900, 0, 15, 0, "active"),
        Customer("c_paused", "p@b.com", 1900, 0, 15, 0, "paused"),
        Customer("c_canceled", "x@b.com", 1900, 0, 15, 0, "canceled"),
        Customer("c_zero", "z@b.com", 0, 0, 15, 0, "active"),
    ]
    gw = MockPaymentGateway(latency_s=0.0)
    summary = run_nightly_billing(customers, "2026-12", gw, tmp_path / "ledger.jsonl")
    assert summary["billed"] == 1
    assert summary["skipped"] == 3
    assert summary["total_cents"] == 1900
    assert len(gw.charges) == 1


def test_full_sample_totals(tmp_path: Path):
    customers = generate_sample_customers(100)
    gw = MockPaymentGateway(latency_s=0.0)
    summary = run_nightly_billing(customers, "2026-12", gw, tmp_path / "ledger.jsonl")
    active = [c for c in customers if c.status == "active"]
    expected_cents = sum(compute_invoice_cents(c)["total_cents"] for c in active)
    assert summary["billed"] == len(active)
    assert summary["total_cents"] == expected_cents
    assert len(gw.charges) == len(active)


if __name__ == "__main__":
    import tempfile

    test_exact_cent_math()
    with tempfile.TemporaryDirectory() as td:
        test_skips_inactive_and_zero_dollar(Path(td))
        test_full_sample_totals(Path(td))
    print("ALL TESTS PASSED")
