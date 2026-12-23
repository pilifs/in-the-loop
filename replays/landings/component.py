"""The reviews and follow-up work that a landing asks for, as the commit ledger recorded them."""
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace

from factory.landing import commit_writer
import writer_projections
import writer_review_inputs

WATCH = [writer_projections, writer_review_inputs]
OUTSIDE_GIT = True


class Files(commit_writer.Authority):
    """What a landing's decision read from Git. READ holds it: `trees`, the entry of a path at a revision, and `blobs`,
    the content of an object. With a repository, what is missing is read there and kept."""

    def __init__(self, read, root=None):
        self.read, self.root = read, root

    def command(self, *args, data=None):
        if "cat-file" in args:
            name = args[-1]
            if self.root and name not in self.read["blobs"]:
                done = super().command(*args)
                self.read["blobs"][name] = None if done.returncode else _content(done.stdout)
            found = self.read["blobs"].get(name)
            text = found if isinstance(found, str) else json.dumps(found)
            return SimpleNamespace(returncode=128 * (found is None), stdout=text.encode(), stderr=b"")
        at = args.index("--")
        revision, paths, end = args[at - 1], args[at + 1:], b"\0" if "-z" in args else b"\n"
        tree = self.read["trees"].setdefault(revision, {})
        if self.root and (new := [p for p in paths if p not in tree]):
            listed = super().command("--literal-pathspecs", "ls-tree", "-z", revision, "--", *new).stdout.decode()
            tree.update(dict.fromkeys(new), **{path: entry for entry, path in (row.split("\t") for row in listed.split("\0") if row)})
        rows = [f"{tree[p]}\t{p}".encode() for p in paths if tree.get(p)]
        return SimpleNamespace(returncode=0, stdout=b"".join(row + end for row in rows), stderr=b"")


def _content(data):
    try:
        return json.loads(data)
    except ValueError:
        return data.decode(errors="replace")


def history():
    root = Path(__file__).parents[2]
    ledger = commit_writer.Authority(root).directory / "events.sqlite"
    with sqlite3.connect(f"file:{ledger}?mode=ro", uri=True) as db:
        rows = db.execute("""SELECT payload, detail FROM events JOIN deliveries ON event = id
                             WHERE kind = 'CommitLanded' AND consumer = 'projections' AND state = 'done' ORDER BY seq""").fetchall()
    for event, recorded in ((json.loads(a), json.loads(b)) for a, b in rows):
        if "projections" in recorded:  # a few were settled by hand
            event = {k: event.get(k) for k in ("id", "before", "after", "submission")} | {"changedPaths": event["evidence"].get("changedPaths", [])}
            read = {"trees": {}, "blobs": {}}
            decide(Files(read, root), event)
            yield event["id"], {"event": event, "read": read}, _decision(**recorded)


def decide(authority, event):
    event = {**event, "submission": event.get("submission") or "", "evidence": {"changedPaths": event["changedPaths"]}}
    reviews, consumers, problems = writer_projections.wanted(authority, event)
    return _decision(reviews, sorted(consumers), problems)


def _decision(reviews, projections, ambiguousInputs=()):
    # A receipt is the digest of the whole result, which a trimmed case doesn't have.
    return {"reviews": [{k: v for k, v in r.items() if k != "receipt"} for r in reviews], "projections": projections,
            "ambiguousInputs": list(ambiguousInputs)}


def answer(landing):
    return decide(Files(landing["read"]), landing["event"])
