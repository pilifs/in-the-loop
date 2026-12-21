"""Two samples of Witness opening reports, each with the earlier Duet ballots."""
import csv
from hashlib import sha256
from io import StringIO
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3] / "loops/pelican-swarm-benchmark"
PINS = {
    "duet": "2db77fa818edfe8ae23a938b7d1244764ba014258837a1641f7f8aaadb9caeb1",
    "witness": "18bf997a57bfeb8ac0f8d836a77df76a7e0041396438973406fde60fdf53c353",
}


def table(name):
    raw = (ROOT / (name + "-study") / (name + ".csv")).read_bytes()
    if sha256(raw).hexdigest() != PINS[name]:
        raise ValueError("changed " + name + " table")
    stream = StringIO(raw.decode("ascii"))
    next(stream)
    rows = {}
    for line, row in enumerate(csv.DictReader(stream), 3):
        if row["id"] in rows:
            raise ValueError("duplicate observation")
        rows[row["id"]] = (line, row)
    return rows


def reading(h, key, kind, source, labels, **attributes):
    gaps = {}
    if re.fullmatch("[BF]{8}", labels):
        attributes.update(labels=labels, total=labels.count("B"))
    else:
        gaps = dict(labels="unclear " + kind, total="unclear " + kind)
    links = [] if kind == "panel" else [("references", attributes["story"], "ballots")]
    h.add(key, kind, source, mode="derived", facts=attributes, gaps=gaps, links=links)


def project(ledger):
    duet = table("duet")
    copies = [ledger(), ledger()]
    for key, (line, row) in table("witness").items():
        if not key.startswith("witnessaudit"):
            continue
        display, peer, copy, number = re.fullmatch(
            r"witnessaudit(early|late)(critic|defender)([12])-(\d+)", key).groups()
        story = f"story-{int(number) + 1:04d}"
        h = copies[int(copy) - 1]
        if story not in h:
            # Brief occupies position 1 for two trials, then 2 for two, in each block.
            ballots = [duet[f"duetbefore{i}-{number}"] for i in range(1, 9)]
            labels = "".join("?" if r["code"] not in ("1", "2") else "B" if r["code"] == position else "F"
                             for (_, r), position in zip(ballots, "11221122", strict=True))
            lines = ",".join(str(n) for n, _ in ballots)
            reading(h, story, "panel", "duet.csv lines " + lines, labels)
        reading(h, key, "report", f"witness.csv line {line}", row["code"],
                story=story, display=display, peer=peer, copy=int(copy), sameInput=row["paired"][1] == "1")
    return copies


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    from itl_inference import Ledger
    for slot, h in zip(("first", "second"), project(Ledger), strict=True):
        with (Path(sys.argv[2]) / (slot + ".jsonl")).open("xb") as stream:
            h.write(stream)
        print(slot, len(h), h.revision)
