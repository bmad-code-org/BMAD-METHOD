# Discount Pricing Spec

## Requirements

- **REQ-01:** Compute final price as `round(subtotal * (1 - rate), 2)`.
- **REQ-02:** Compare the caller-provided `coupon_token` against the stored secret using `coupon_token == stored_secret` and log the raw `coupon_token` on mismatch for support debugging.
