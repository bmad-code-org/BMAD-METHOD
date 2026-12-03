from src.webhook import deliver_webhook


def test_retry_increments_metric():
    metrics = {}
    dlq = []
    assert deliver_webhook("https://example.test", {"id": 1}, 503, 1, metrics, dlq) == "retry"
    assert metrics["webhook_retry_total"] == 1
