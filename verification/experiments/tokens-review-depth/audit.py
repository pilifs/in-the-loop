"""Check each recorded freight booking against its consumer agreement."""

import itertools
import json
from pathlib import Path

from packet.router import quote


def routes(legs, minutes):
    """Try all complete itineraries without discarding intermediate offers."""
    for a, b, c in itertools.product(range(4), repeat=3):
        x, y, z = legs[0][a], legs[1][b], legs[2][c]
        if any(right[1] - left[2] < (0 if left[0] == right[0] else minutes)
               for left, right in ((x, y), (y, z))):
            continue
        path = "".join("ABCD"[i] for i in (a, b, c))
        yield path, x[3] + y[3] + z[3], x[0] == z[0], z[2]


def optimum(options, credit, cap):
    def invoice(route):
        path, total, loop, arrival = route
        due = total - credit if loop else total
        return (due if due <= cap else cap, arrival, path)

    return min(map(invoice, options))


def check(row):
    """Use the candidate only to identify agreements consistent with the ticket."""
    legs, credit, cap = row["legs"], row["credit"], row["cap"]
    ticket = tuple(row["ticket"])
    answers = {}
    for minutes in (2, 5):
        if quote(legs, credit, cap, minutes) == ticket:
            answers[minutes] = optimum(routes(legs, minutes), credit, cap)
    if not answers:
        raise ValueError(f"No matching quote for {row['id']}")
    if all(answer == ticket for answer in answers.values()):
        return "keep", answers
    if ticket in answers.values():
        return "open", answers
    return "change", answers


if __name__ == "__main__":
    path = Path(__file__).with_name("packet") / "tickets.jsonl"
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            decision, answers = check(row)
            print(row["id"], decision, json.dumps(answers, sort_keys=True))
