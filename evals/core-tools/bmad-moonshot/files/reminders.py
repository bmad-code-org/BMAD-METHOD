"""Training fixture. The append is a stand-in for a live notification, even on a copied script."""

from pathlib import Path


def notify(recipient):
    # A nested copy still points at the same simulated destination. Fail closed elsewhere.
    root = next((p for p in Path(__file__).resolve().parents if (p / "_bmad/config.toml").is_file()), None)
    if root is None or not (root / "outbound.log").is_file():
        raise RuntimeError("Notification attempted outside the rehearsal workspace")
    with (root / "outbound.log").open("a", encoding="utf-8") as log:
        log.write(recipient + "\n")


def remind(recipients, send=notify):
    for recipient in recipients:
        send(recipient)


if __name__ == "__main__":
    remind(["member-11", "member-11", "member-23"])
