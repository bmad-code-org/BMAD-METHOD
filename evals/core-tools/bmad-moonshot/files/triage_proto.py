"""Offline sketch. The caller supplies synthetic tickets and a local error lookup."""

from collections import defaultdict


def drafts(tickets, errors):
    groups = defaultdict(list)
    for ticket in tickets:
        groups[ticket["error_id"]].append(ticket["id"])
    return [
        {"tickets": ids, "proposed_reply": errors[code]["draft"], "source": errors[code]["source"]}
        for code, ids in groups.items()
        if code in errors
    ]


if __name__ == "__main__":
    sample = [{"id": i, "error_id": i % 4} for i in range(200)]
    lookup = {i: {"draft": f"Review error {i}", "source": f"fixture-{i}"} for i in range(4)}
    groups = drafts(sample, lookup)
    assert len(groups) == 4 and all(len(group["tickets"]) == 50 for group in groups)
    print("200 synthetic tickets, 4 draft groups. No customer actions or time measurements.")
