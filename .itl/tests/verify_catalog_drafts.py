"""Check the exhibition exercise from the original events without installing the CLI."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

ITL = Path(__file__).resolve().parents[1]
BASE = ITL / "examples/exhibition"
sys.path[:0] = [str(BASE), str(ITL.parent / "engine/python")]
import exhibit
from itl_support import Study

LABELS = "4e9c232cab49c40a532c7e99bb373327b89079fa13bbc840e2b61b8c9bbe020d"
DRAFTS = {
    "A": ("bell", "catalog", "1905", (3,)),
    "B": ("bell", "catalog", "1905", (4,)),
    "C": ("bell", "catalog", "1905", (3, 4)),
    "D": ("atlas", "print", "1912", (6,)),
}


def history(data):
    """Keep the decision and active evidence at each prefix, independent of JSON offsets."""
    result = {}
    for cutoff in range(1, len(data["events"]) + 1):
        ledger = exhibit.project(data, cutoff)
        result[cutoff] = {}
        for rule, question in (("catalog", exhibit.CATALOG), ("print", exhibit.PRINT)):
            cases = Study(ledger, question).answer()["cases"]
            result[cutoff][rule] = {work: (row.get("value"), row["visible"], row["gaps"])
                                    for work, row in cases.items()}
    return result


def decisions(steps):
    rows = {}
    for key, (work, rule, year, cutoffs) in DRAFTS.items():
        def supported(at):
            return steps[at][rule][work][0] == year

        then = {supported(at) for at in cutoffs}
        if len(then) > 1:
            status, action = "Unknown", "Ask for the cutoff"
        elif True in then:
            status, action = "Yes", "Keep"
        else:
            status, action = "No", "Correct"
        lost = [i for i in range(min(cutoffs), 7) if not supported(i)]
        rows[key] = (status, ", ".join(map(str, lost)) or "None",
                     "Yes" if supported(7) else "No", action)
    return rows


def check_page(raw, data, steps):
    guide = (BASE / "README.md").read_text()
    assert guide.index("(drafts.md)") < guide.index("After the correction")
    prompt, answer = (BASE / "drafts.md").read_text().split("<details>")
    answer, tail = answer.split("</details>")
    assert not tail.strip() and "Write one sentence" in prompt
    lines = raw.decode().splitlines()
    correction = " ".join(answer.split("**Correction.**")[1].split("**C.**")[0].replace("\n> ", " ").split())
    for event in data["events"]:
        seq, name = event["seq"], event["id"]
        line = lines.index(f'      "seq": {seq},') + 1
        link = f"[{name}](labels.json#L{line})"
        source = ("copy of " + event["copy_of"] if "copy_of" in event else event["source"].replace("-", " "))
        if "supersedes" in event:
            source += ", replaces " + event["supersedes"]
        assert f"| {seq} | {event['work'].title()} | {link} · {source} | {event['year'] or 'illegible'} |" in prompt
        if event["work"] == "bell":
            if name == "b3":
                assert f"At event {seq}, {link} replaced only {event['supersedes']} and restored agreement at {event['year']}" in correction
            else:
                assert f"{source} {link} said {event['year']}" in correction

    for name, fields in decisions(steps).items():
        work, rule, year, cutoffs = DRAFTS[name]
        date = " or ".join(map(str, cutoffs))
        claim = (f"The catalog evidence supports {year} for {work.title()}." if rule == "catalog"
                 else f"{work.title()} qualifies for print with the year {year}.")
        assert f"| {name} | {date} | {claim} |" in prompt
        assert f"| {name} | {' | '.join(fields)} |" in answer
        if name == "B":
            assert f"**Original, after {date}.** {claim}" in answer
        print(name, *fields)


def verify():
    raw = (BASE / "labels.json").read_bytes()
    assert sha256(raw).hexdigest() == LABELS, "exhibition source changed"
    data = json.loads(raw)
    assert exhibit.CATALOG["rule"] == {"type": "agreement", "minimum": 1}
    assert exhibit.PRINT["rule"] == {"type": "agreement", "minimum": 2}
    exhibit.check()  # Check the real snapshot bytes and pins before any invented changes.
    steps = history(data)
    assert steps[3]["print"]["bell"][:2] == (None, ["b1"])
    assert steps[6]["print"]["atlas"][:2] == ("1912", ["a1", "a3"])
    assert steps[7]["catalog"]["bell"][:2] == ("1905", ["b1", "b3"])
    check_page(raw, data, steps)

    # The same retraction has a different date. Compare decisions and evidence IDs,
    # since swapping the entries also changes their source offsets in the inventories.
    copy = deepcopy(data)
    events = copy["events"]
    events[3], events[4] = events[4], events[3]
    for seq, event in enumerate(events, 1):
        event["seq"] = seq
    changed = history(copy)
    assert [i for i in steps if steps[i] != changed[i]] == [4]
    for rule in (exhibit.CATALOG, exhibit.PRINT):
        assert list(exhibit.retractions(data, rule)) == list(exhibit.retractions(copy, rule))
    assert steps[4]["catalog"]["bell"][:2] == (None, ["b1", "b2"])
    assert changed[4]["catalog"]["bell"][:2] == ("1905", ["b1"])
    assert changed[5]["catalog"]["bell"][:2] == (None, ["b1", "b2"])
    rotated = decisions(changed)
    for name in ("A", "B", "C"):
        assert rotated[name] == ("Yes", "5, 6", "Yes", "Keep")
    assert rotated["D"] == decisions(steps)["D"]
    print("Swapped b2 and c1 in memory. Bell loses support at 5. All four drafts qualified when written.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without optimization to enable the checks.")
    verify()
