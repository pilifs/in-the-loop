"""Replay a locked book with its other cover. Never dispatch a model."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter, process_time

import art

client = Path(__file__).resolve().parents[2] / "engine/python"
if (client / "itl.py").is_file():
    sys.path.insert(0, str(client))
from itl import Choice, Claim, History, Node, Output


SCREENS = tuple(f"{i:02}.svg" for i in range(1, 14))
OTHER = ("alternate.svg", *SCREENS[1:])


def digest(data):
    return sha256(data).hexdigest()


def checked(path, pin):
    data = path.read_bytes()
    if digest(data) != pin:
        raise ValueError(f"lock mismatch for {path.name}")
    return data


def history(manifest, events, evidence, binary):
    """Model both covers as artifacts of the same locked editorial decision."""
    files = manifest["files"]
    final = "event/" + manifest["final_event"]
    queries = sorted({row["sha256"] for row in evidence})
    nodes = [Node("query/" + pin, kind="artifact", sha256=pin) for pin in queries]
    for event in events:
        needs = ["event/" + key for key in event["parents"]]
        needs += ["query/" + pin for pin in event.get("evidence", [])]
        nodes.append(Node("event/" + event["id"], needs, kind="decision",
                          basis=event["role"], sha256=event.get("output_sha256")))
    nodes.append(Node("source", [final], kind="artifact", sha256=files["book.json"]))
    covers = {"selected": SCREENS[0], "runner-up": OTHER[0]}
    for name, path in covers.items():
        nodes.append(Node(name, ["source"], kind="design"))
        nodes.append(Node(path, [name], kind="artifact", sha256=files[path]))
    for path in SCREENS[1:]:
        nodes.append(Node(path, ["source"], kind="artifact", sha256=files[path]))
    choice = Choice("editor", [("selected", 1), ("runner-up", 2)], basis="locked cover order")
    claims = [Claim(k, [k]) for k in ("cover", *SCREENS[1:])]
    claims.append(Claim("book", [c.id for c in claims]))
    revision = digest(json.dumps(manifest, sort_keys=True).encode())
    return History(nodes, claims, revision=revision, choices=[choice],
                   outputs=[Output("cover", choice.id, covers)], binary=binary)


def viewer(data, *, template="viewer.html", marker="__DATA__"):
    """Embed only displayed fields. The browser treats SVGs as images and text as data."""
    payload = json.dumps(data, allow_nan=False).replace("<", r"\u003c")
    return _template(template).replace(marker, payload)


def _template(template):
    # A study keeps its page in the folder that this reader leaves (restructure.md#projects).
    places = (Path(__file__).resolve().parent, Path(__file__).resolve().parents[2] / "loops/pelican-swarm-benchmark")
    page = next((p for p in places if (p / template).is_file()), places[0]).joinpath(template).read_text(encoding="utf-8")
    for tag in ("style", "script"):
        block = page.split(f"<{tag}>", 1)[1].split(f"</{tag}>", 1)[0]
        pin = b64encode(sha256(block.encode()).digest()).decode()
        page = page.replace(f"__{tag.upper()}_HASH__", pin)
    return page


def viewer_chunks(data, *, template, marker):
    """Stream a large event map without allocating a second copy of its JSON."""
    before, after = _template(template).split(marker)
    yield before
    encoder = json.JSONEncoder(allow_nan=False)
    for part in encoder.iterencode(data):
        yield part.replace("<", r"\u003c")
    yield after


def _timed(render, path):
    wall, cpu = perf_counter(), process_time()
    render()
    return dict(seconds=perf_counter() - wall, cpu_seconds=process_time() - cpu,
                model_calls=0, model_usd=0, pdf_sha256=digest(path.read_bytes()))


def build(directory: Path, binary: str = "itl") -> dict:
    """Check a cover replacement, build it twice and compare all 13 SVGs."""
    submission = directory / "submission"
    run = json.loads((directory / "run.json").read_bytes())
    raw = (submission / "manifest.json").read_bytes()
    if run.get("manifest_sha256") and digest(raw) != run["manifest_sha256"]:
        raise ValueError("lock mismatch for manifest.json")
    manifest = json.loads(raw)
    events = [json.loads(line) for line in checked(directory / "events.jsonl",
                                                  manifest["events_sha256"]).splitlines()]
    evidence = json.loads(checked(directory / "evidence.json", manifest["evidence_sha256"]))
    files = manifest["files"]
    book = json.loads(checked(submission / "book.json", files["book.json"]))
    draft = (json.loads(checked(submission / "draft.json", files["draft.json"]))
             if "draft.json" in files else None)
    checked(submission / "book.pdf", files["book.pdf"])
    images = {k: checked(submission / k, files[k]) for k in (*SCREENS, OTHER[0])}
    if images[OTHER[0]] == images[SCREENS[0]]:
        raise ValueError("the runner-up must have a distinct cover")

    start = perf_counter()
    with history(manifest, events, evidence, binary) as h:
        proposal = h.reselect(ranks={"editor": {"runner-up": 0}})
        receipt = proposal.receipt()
        review = h.check(receipt, expected=proposal.question)
        pick = review.decisions["editor"]
        reuse = review.impact.reusable("book")
        reopened = [k for k in h.claims if review.impact.status(k) == "reopened"]
        if (pick.proposed != "runner-up" or reuse != SCREENS[1:] or reopened != ["cover", "book"]):
            raise ValueError("the checked decision does not permit cover-only assembly")
    ledger = dict(history=h.pin, receipt=digest(receipt), question=review.question,
                  check_seconds=perf_counter() - start, original=pick.previous,
                  alternate=pick.proposed, reuse=reuse, reopened=reopened)

    out = directory / "replay"
    out.mkdir(mode=0o700)
    (out / "history.json").write_bytes(h.export())
    (out / "receipt.json").write_bytes(receipt)
    # Both paths start with verified inputs in memory. The cold path recreates all
    # screens for the same target and also writes their sources and transcript.
    cold = out / "cold"
    cold.mkdir()
    target = dict(book, cover=book["alternate"], alternate=book["cover"])
    ledger["cold"] = _timed(lambda: art.render(cold, target, run["vehicle"]), cold / "book.pdf")
    for path, key in zip(SCREENS, OTHER):
        checked(cold / path, files[key])
    # Only feed bytes from our own renderer to librsvg, even if someone
    # substituted a second manifest along with an SVG.
    if images[SCREENS[0]] != art.svg(book["cover"], run["vehicle"], book["title"]).encode():
        raise ValueError("selected cover differs from source")
    alt = out / "alternate.pdf"
    ledger["incremental"] = _timed(lambda: art.pdf(alt, [images[k].decode() for k in OTHER]), alt)
    if ledger["incremental"]["pdf_sha256"] != ledger["cold"]["pdf_sha256"]:
        raise ValueError("reused screens failed to reproduce the cold PDF")
    ledger["matched_screens"] = len(SCREENS)
    (out / "ledger.json").write_text(json.dumps(ledger, indent=2) + "\n")

    fields = ("id", "parents", "agent", "role", "model", "cli", "seconds", "ok", "choice",
              "reason", "alternatives", "evidence", "input_sha256", "output_sha256", "spread")
    data = dict(ledger=ledger, book=book, draft=draft, final=manifest["final_event"],
                team=manifest.get("winning_line", []),
                run={k: run[k] for k in ("profile", "workflow", "vehicle", "agents")},
                images={k: b64encode(raw).decode() for k, raw in images.items()},
                files={k: files[k] for k in images},
                events=[dict({k: row.get(k) for k in fields}, usd=(row.get("usage") or {}).get("usd"))
                        for row in events], evidence=evidence)
    (directory / "viewer.html").write_text(viewer(data), encoding="utf-8")
    return ledger


def verify(directory, binary="itl"):
    """Recheck a production using only local records, with no writes or model calls."""
    from panel import locked

    run, book = locked(directory)
    root = directory / "submission"
    manifest = json.loads((root / "manifest.json").read_bytes())
    checked(directory / "assignment.md", run["inputs"]["assignment"])
    events = [json.loads(line) for line in (directory / "events.jsonl").read_bytes().splitlines()]
    evidence = json.loads((directory / "evidence.json").read_bytes())
    for row in evidence:
        if digest(json.dumps(row["rows"]).encode()) != row["sha256"]:
            raise ValueError("query result changed")
    for event in events:
        key = event["id"]
        if not key or Path(key).name != key:
            raise ValueError("invalid event ID")
        checked(directory / "calls" / (key + ".in"), event["input_sha256"])
        checked(directory / "calls" / (key + ".out"), event["output_sha256"])
    if (len(events) != manifest["calls"] or len(events) > run["credits"]
            or len({e["agent"] for e in events if e["ok"]}) != run["agents"]):
        raise ValueError("incomplete production ledger")
    transcript = json.loads((root / "transcript.json").read_bytes())
    for i, scene in enumerate([book["cover"], *book["spreads"]]):
        title = book["title"] if i == 0 else None
        if (transcript[f"{i+1:02}"] != (title or scene["text"])
                or art.svg(scene, run["vehicle"], title).encode() != (root / SCREENS[i]).read_bytes()):
            raise ValueError("screen differs from source")
    out = directory / "replay"
    ledger = json.loads((out / "ledger.json").read_bytes())
    with history(manifest, events, evidence, binary) as h:
        if h.pin != ledger["history"] or h.export() != (out / "history.json").read_bytes():
            raise ValueError("history changed")
        receipt = checked(out / "receipt.json", ledger["receipt"])
        review = h.check(receipt, expected=h.reselect(ranks={"editor": {"runner-up": 0}}).question)
        if review.impact.reusable("book") != SCREENS[1:]:
            raise ValueError("unexpected reuse")
    expected = ledger["cold"]["pdf_sha256"]
    checked(out / "alternate.pdf", expected)
    checked(out / "cold/book.pdf", expected)
    for name, key in zip(SCREENS, OTHER):
        checked(out / "cold" / name, manifest["files"][key])
    return dict(run=run["id"], calls=len(events), screens=len(SCREENS), receipt=ledger["receipt"])


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser(description=verify.__doc__)
    parser.add_argument("directories", nargs="+", type=Path)
    parser.add_argument("--itl", default="itl")
    args = parser.parse_args()
    for directory in args.directories:
        print(json.dumps(verify(directory, args.itl)))
