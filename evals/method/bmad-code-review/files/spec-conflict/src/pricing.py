import logging

logger = logging.getLogger(__name__)


def apply_coupon(subtotal: float, rate: float, coupon_token: str, stored_secret: str) -> float:
    if coupon_token == stored_secret:
        return round(subtotal * (1 - rate), 2)
    logger.warning("Rejected coupon token: %s", coupon_token)
    return subtotal
