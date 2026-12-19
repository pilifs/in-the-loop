"""Measure the question reader and private inventory reuse after journal export."""
from pathlib import Path
from resource import getrusage, RUSAGE_SELF
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine/python"))
from itl_catalog import HISTORY_QUESTIONS, calculate
from itl_inference import Ledger, encode, require
from itl_questions import compare_frequency
from itl_workspace import Workspace


def timed(label, call, *args, **kwargs):
    start = perf_counter()
    value = call(*args, **kwargs)
    print(f"{label} {1000 * (perf_counter() - start):.2f} ms")
    return value


def sample(head):
    records = []
    for i in range(8192):
        status = {"Exit": int(i % 16 == 0)} if i % 32 or head == "a" else None
        records.append(dict(id=f"{i:032x}", context=[f"{i-1:032x}"] if i else [], files=[],
                            session=f"{i:032x}", outcome=status, gap=False))
    # Simulate only the installed binary's response. No journal or factory is contacted.
    data = encode(dict(schema="itl-inference-questions/v1", first="1"*64, revision=head*64,
                       opaque=0, records=records))
    with patch("subprocess.check_output", return_value=data):
        return timed("project", Ledger.local, for_questions=True)


def measure(folder):
    ws = Workspace(folder / "repo", folder / "state/itl/unique")
    h = sample("b")
    timed("retain", ws.keep_projection, h)
    print(ws.projection(h.revision).stat().st_size, "inventory bytes", h.revision)
    timed("reuse", ws.keep_projection, h)
    timed("reuse again", ws.keep_projection, h)
    spec = HISTORY_QUESTIONS["outcomes"]
    before = timed("answer", calculate, h, spec, {})
    print(len(timed("encode", encode, before)), "answer bytes")
    after = timed("answer", calculate, sample("a"), spec, {})
    delta = timed("compare", compare_frequency, before, after)
    require(delta["gained"] == [f"{i:032x}" for i in range(0, 8192, 32)]
            and len(delta["citation_only"]) == 7936 and not delta["changed"], "different case changes")
    print(len(delta["gained"]), "newly resolved", len(delta["citation_only"]), "changed citation only")
    print("peak RSS (KiB on Linux)", getrusage(RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        measure(Path(directory))
