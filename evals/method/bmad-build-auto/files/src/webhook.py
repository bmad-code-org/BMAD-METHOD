def deliver_webhook(url: str, payload: dict) -> bool:
    """Stub delivery entrypoint."""
    return bool(url and payload)
