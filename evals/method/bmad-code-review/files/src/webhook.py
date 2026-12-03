def deliver_webhook(url: str, payload: dict, status_code: int, attempt: int, metrics: dict, dlq: list) -> str:
    if status_code >= 500:
        if attempt >= 3:
            dlq.append(payload)
            return "dlq"
        metrics["webhook_retry_total"] = metrics.get("webhook_retry_total", 0) + 1
        return "retry"
    return "ok"
