def clamp(value: int, low: int, high: int) -> int:
    """Return value bounded to [low, high]."""
    if low > high:
        raise ValueError("low must not exceed high")
    if value < low:
        return low
    if value > high:
        return high
    return value
