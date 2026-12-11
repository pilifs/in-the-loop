"""Check the literal, independent array controls and the tuple required by the predicate."""
import json
from pathlib import Path

PROBES = [0]


def literal_readback(position, lower, upper):
    text = "abcdef"
    literal = "c"
    matches = lower <= position and position + len(literal) <= upper and text.startswith(literal, position)
    return f"({len(literal) if matches else 0},{lower},{upper})"


def check(lines):
    rows = [json.loads(line) for line in lines]
    if [row["input"] for row in rows] != PROBES:
        return ["expected one observation on selector zero"]
    row, = rows
    libraries = json.loads(Path(__file__).with_name("libraries.json").read_text())
    origin = row["origins"]["org.apache.commons.text.matcher.StringMatcher"]
    bounds = {libraries["text-parent"]["sha256"]: (5, 5), libraries["text-fix"]["sha256"]: (1, 5)}
    matcher_classes = {
        libraries["text-parent"]["sha256"]: "1b10a539ed1641a211ae19fff6cf386ef8c5f908f56d69e57602f8eafcf779c4",
        libraries["text-fix"]["sha256"]: "5cc91b2b925ac277a388cdf4b79350139731b3e66b5b2dee952f94ee7a744c7f",
    }
    if row["matcherClass"] != matcher_classes[origin] or row["langClass"] != "503f50174541048a9d104aa84e08663b0307d941ebe9d06867985c6307dd0ddb":
        return ["matcher or conversion class differs from the registered member"]
    expected = literal_readback(2, *bounds[origin])
    correct = literal_readback(2, 1, 5)
    if row["array"] != correct or row["arrayMiss"] != literal_readback(3, 1, 5):
        return ["direct array hit or miss differs"]
    if row["sequence"] != expected or row["predicate"] is not (row["sequence"] == correct):
        return ["sequence readback or predicate differs"]
    return []
