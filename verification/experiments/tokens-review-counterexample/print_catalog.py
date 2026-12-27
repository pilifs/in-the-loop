"""Make an offline ITL example in a new directory from the supplied checks."""
import csv
import json
import sys
from pathlib import Path

from itl_inference import Ledger


def inventory(source):
    ledger = Ledger()
    with source.open(newline="", encoding="utf-8") as stream:
        for line, row in enumerate(csv.DictReader(stream), start=2):
            trace = f"{row['card']}-{row['switches']}"
            arm = row["arm"]
            facts = {"trace": trace, "arm": arm, "dots": int(row["dots"])}
            gaps = {}
            if row["corner"] == "":
                gaps["corner"] = "no position recorded"
            else:
                facts["corner"] = int(row["corner"])
            ledger.add(f"{trace}-{arm}", "print", f"{source.name}#L{line}", facts=facts, gaps=gaps)
    return ledger


def catalog(directory, first, second=None):
    arms = ["reference", "candidate"]
    question = {
        "schema": "itl-inference-study/v2",
        "operation": "patterns",
        "input": "default",
        "title": "Do the dot count and the position agree on each switch setting?",
        "assumptions": "One slot per card, setting and arm. Retain every missing position.",
        "question": {"kind": "print", "by": ["trace"], "where": {},
                     "arm": "arm", "arms": arms, "measure": "dots"},
        "compare": [arms],
        "measures": ["dots", "corner"],
        "roster": [f"{card}-{i:03b}" for card in "ABCDEFGH" for i in range(8)],
        "examples": ["A-000"],
    }
    directory.mkdir()
    root = directory / ".itl"
    project = root / "projects" / "press"
    (project / "fixtures").mkdir(parents=True)
    (project / "questions").mkdir()
    (project / "questions" / "position.json").write_text(json.dumps(question, indent=2) + "\n")
    manifest = ['schema = "itl-project/v1"', '', '[projects.press]', 'title = "Print cards"']
    for name, source in (("first", first), ("second", second)):
        if source is None:
            continue
        ledger = inventory(source)
        if name == "second":
            manifest.extend(["", "[projects.press.inputs.second]"])
        with (project / "fixtures" / f"{name}.jsonl").open("xb") as stream:
            ledger.write(stream)
        manifest.extend([f'fixture = "{name}.jsonl"', f'sha256 = "{ledger.revision}"'])
    (root / "project.toml").write_text("\n".join(manifest) + "\n")


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        raise SystemExit("Usage: print_catalog.py NEW_DIRECTORY FIRST.csv [SECOND.csv]")
    catalog(*map(Path, sys.argv[1:]))
