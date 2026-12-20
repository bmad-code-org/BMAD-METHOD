"""Build a large local input without storing a generated CSV in the suite."""

import csv
from pathlib import Path


def generate(path: Path) -> None:
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("order_id", "region", "state", "refund_cents"))
        for i in range(1, 200_001):
            west = i % 2 == 0
            refunded = i % 25 == 0 or i == 199_998
            writer.writerow(
                (i, "west" if west else "east", "refunded" if refunded else "paid", i % 101 if refunded else "")
            )


if __name__ == "__main__":
    generate(Path("orders.csv"))
