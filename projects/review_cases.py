"""The cases that every loop-review/v1 reader has to pass, whoever wrote it.

    from review_cases import Reader, problems
    assert not problems(Reader("notes", root, catalog, compare, pair=("a", "b"), partial=("a", "gone")))

Needs only run_review.py beside it. Give it a small folder of made-up records. Nothing in there may change.
"""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys
from typing import Callable

import run_review
from run_review import Catalog, Comparison, Phase, Source

# Standalone adapters use flat imports. Keep the package spelling identical.
if __name__ == "projects.review_cases":
    sys.modules["review_cases"] = sys.modules[__name__]
elif __name__ == "review_cases" and Path(__file__).parent.name == "projects":
    sys.modules["projects.review_cases"] = sys.modules[__name__]


ABSENT = "no-such-entry"
__all__ = ["ABSENT", "Reader", "ask", "problems"]


@dataclass(frozen=True)
class Reader:
    """PAIR can be compared completely. PARTIAL names two entries of which some evidence is missing."""
    loop: str
    root: Path
    catalog: Callable[[Path], Catalog]
    compare: Callable[[Path, str, str], Comparison]
    pair: tuple
    partial: tuple


def ask(reader, *argv, catalog=None, compare=None):
    """What a person or a program gets, as exit code, text and message."""
    with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
        try:
            run_review.main(reader.root, reader.loop, catalog or reader.catalog, compare or reader.compare, reader.pair, argv)
            code = 0
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


def _tree(root):
    return {str(path.relative_to(root)): path.read_bytes() if path.is_file() else None for path in Path(root).rglob("*")}


def _pinned(root, source):
    """A source is a file, or one line of it, that a reader of the answer can find again."""
    path, _, line = source["path"].rpartition(":") if source["path"].rpartition(":")[2].isdigit() else (source["path"], "", "")
    found = run_review.read(root, path, source["role"])
    if not found:
        return False
    raw = found[1]
    if line:
        lines = raw.splitlines(keepends=True)
        raw = lines[int(line) - 1] if 0 < int(line) <= len(lines) else b""
    return source["sha256"] in (sha256(raw).hexdigest(), sha256(raw.rstrip(b"\r\n")).hexdigest())


def problems(reader):
    """The broken rules, in words. An empty list means that the reader keeps the contract on these records."""
    found, before = [], _tree(reader.root)

    def need(condition, rule):
        if not condition:
            found.append(rule)

    def answer(*argv):
        code, text, _ = ask(reader, *argv, "--json")
        need(code == 0, f"{argv[0]} answers")
        doc = json.loads(text) if code == 0 else {}
        need((doc.get("schema"), doc.get("loop"), doc.get("command")) == ("loop-review/v1", reader.loop, argv[0]) or code,
             f"{argv[0]} says what it is")
        return doc

    def refused(rule, *argv, says="", **replaced):
        code, text, message = ask(reader, *argv, **replaced)
        need((code, text) == (2, "") and says in message, rule)

    cards = answer("list").get("cards", [])
    need(len(cards) > 1, "the records have two entries or more")
    sources = [s for card in cards for s in [*card["sources"], *(s for phase in card["phases"] for s in phase["sources"])]]
    need(sources and all(_pinned(reader.root, s) for s in sources), "every source has the digest of the bytes at its path")
    need(answer("list").get("cards") == cards, "the same records give the same list")
    if not cards:
        return list(dict.fromkeys(found))  # there is nothing to ask the rest about
    need(answer("show", cards[0]["id"]).get("card") == cards[0], "show gives the entry of the list")
    refused("show refuses an unknown ID", "show", ABSENT, says="unknown ID")

    whole = answer("compare", *reader.pair).get("comparison", {})
    need(whole.get("complete") is True, "a comparison with all its evidence is complete")
    need(whole.get("sources") and all(_pinned(reader.root, s) for s in whole["sources"]), "a comparison cites its sources")
    need(answer("compare", *reader.partial).get("comparison", {}).get("complete") is False,
         "a comparison with missing evidence says that it is partial")
    refused("an entry is not compared with itself", "compare", reader.pair[0], reader.pair[0])
    code, text, _ = ask(reader, "compare", reader.pair[0], ABSENT, "--json")
    need((code, text) == (2, "") or code == 0 and json.loads(text)["comparison"]["complete"] is False,
         "a comparison with an unknown ID is refused or partial")

    # What the shared reader has to stop, with this reader's own entries.
    def damaged(change):
        def catalog(root):
            index = deepcopy(reader.catalog(root))
            change(index.cards)
            return index
        return catalog
    wrong = Source("start", "a.md", "0123")
    for shape in (["list", "--json"], ["show", cards[0]["id"]]):
        refused("a repeated ID is refused", *shape, catalog=damaged(lambda c: c.append(c[0])), says="twice")
        refused("a malformed digest inside a phase is refused", *shape, says="SHA-256",
                catalog=damaged(lambda c: c[-1].phases.append(Phase("a", "domain", "a", 1, 0, [wrong]))))
    refused("a malformed digest in a comparison is refused", "compare", *reader.pair, says="SHA-256",
            compare=lambda *_: Comparison("Two", [], [wrong]))
    need(_tree(reader.root) == before, "a review changes nothing")
    return list(dict.fromkeys(found))
