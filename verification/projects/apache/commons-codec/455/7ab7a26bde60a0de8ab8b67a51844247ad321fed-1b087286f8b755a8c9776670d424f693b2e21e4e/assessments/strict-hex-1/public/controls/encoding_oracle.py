"""Check literal RFC encodings and unchanged controls against the selected original Codec JAR."""
import json
from pathlib import Path

OUTPUTS = {0: b"", 10: b"=09", 62: b"=3D", 25121: b"a=20", 65792: b"=FF=FF"}
PROBES = list(OUTPUTS)


def check(lines):
    rows = [json.loads(line) for line in lines]
    if [r["input"] for r in rows] != PROBES:
        raise ValueError("the JVM omitted or reordered a registered input")
    libraries = json.loads(Path(__file__).with_name("libraries.json").read_bytes())
    by_digest = {v["sha256"]: side for side, v in libraries.items()}
    problems = []
    for row in rows:
        side = by_digest[row["origins"]["org.apache.commons.codec.net.QuotedPrintableCodec"]]
        landed = side == "codec-fix"
        expected = OUTPUTS[row["input"]].hex() if landed else None
        if (row["predicate"] is not landed or row["encoded"] != expected
                or row["lenient"] != b"a ".hex() or row["three"] != b"abc".hex()):
            problems.append((row["input"], "the predicate, direct byte encoding or an unchanged control differs"))
    return problems
