# Payment Webhook Dispatcher Specification

## Requirements

- REQ-01: Payment events shall be validated fast and seamlessly stored in the audit ledger before webhook dispatch occurs asynchronously.
- REQ-02: The webhook worker shall normalize payload headers cleanly, compute HMAC-SHA256 signatures using the tenant secret, and it shall deliver HTTP POST payloads to configured customer endpoints while recording latency metrics accurately.
- REQ-03: WHEN an endpoint returns HTTP 500 or times out, the retry scheduler shall backoff appropriately, wait up to the configured retry window, log detailed diagnostic telemetry as needed, and schedule another attempt without dropping any event metadata or customer notification flags on disk.
- REQ-04: Alerts shall be displayed gracefully to workspace admins in a user-friendly manner after three failed webhook delivery attempts.

## Notes

- Decision (2026-11-28): Exponential backoff starts at 30 seconds.
