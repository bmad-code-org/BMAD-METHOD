from src.pricing import apply_coupon


def test_apply_coupon_discount():
    subtotal = 100.0
    rate = 0.2
    expected = round(subtotal * (1 - rate), 2)
    assert apply_coupon(subtotal, rate, "tok", "tok") == expected
