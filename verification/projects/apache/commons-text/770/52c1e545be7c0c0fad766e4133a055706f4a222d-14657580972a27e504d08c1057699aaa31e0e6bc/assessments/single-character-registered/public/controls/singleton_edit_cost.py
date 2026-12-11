"""Check the independent integer scores and predicate against each pinned side."""
import json
from pathlib import Path

PROBES = [0]


def check(lines):
    rows = [json.loads(line) for line in lines]
    if [row["input"] for row in rows] != PROBES:
        return ["Expected one replay at selector zero"]
    row = rows[0]
    libraries = json.loads(Path(__file__).with_name("libraries.json").read_text())
    scores = {libraries["text-parent"]["sha256"]: 1, libraries["text-fix"]["sha256"]: 0}
    archive = row["origins"]["org.apache.commons.text.similarity.DamerauLevenshteinDistance"]
    if (row["accent"] != scores[archive] or row["predicate"] is not (row["accent"] == 0)
            or row["distinctAccentBoxes"] is not True or row["equalAscii"] != 0 or row["unequalAscii"] != 1):
        return ["Equal-accent score, predicate or unchanged ASCII controls differ"]
    return []
