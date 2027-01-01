"""Replay the canonical writer's ancestry decision without moving the line.

Use completed attempts that recorded the incoming head *before* preparing the candidate. In particular, a
two-parent candidate that is itself the selected head can move the line forward. A bare merge commit cannot
tell us which head was selected. The ledger says nothing about another session's uncommitted files.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from factory.base import pair_replay
from factory.landing import commit_writer, landing
import git_objects

ROOT = Path(__file__).resolve().parents[2]
WATCH = [landing]
OUTSIDE_GIT = True


def movement(key, incoming, request, receipt):
    if "pairReplay" in receipt:
        # A divergent pair still takes the merge decision. The writer then
        # applies the reviewed changes linearly and admits a different commit.
        if pair_replay.valid(receipt, incoming) and receipt["pairReplay"]["request"] == request:
            return "merge"
    elif receipt["kind"] == "SubmissionSatisfied":
        return "already"
    elif receipt["after"] == incoming:
        return "forward"
    elif receipt["parents"] == [receipt["before"], incoming]:
        return "merge"
    raise ValueError(f"unrecognized landing at {key}")


def selections():
    ledger = commit_writer.Authority(ROOT).directory / "events.sqlite"
    with closing(sqlite3.connect(f"file:{ledger}?mode=ro", uri=True)) as db:
        rows = db.execute("""SELECT kind, id, payload
                             FROM events WHERE kind IN ('SubmissionRecorded', 'CommitLanded', 'SubmissionSatisfied')
                             ORDER BY seq""")
        selected = {}
        for kind, key, payload in rows:
            row = json.loads(payload)
            attempt = row["attempt"]
            if kind == "SubmissionRecorded":
                selection = row.get("selection", {})
                if head := selection.get("incoming"):
                    selected[attempt] = row["before"], head, selection.get("pairRequest")
            elif attempt in selected:
                line, incoming, request = selected[attempt]
                if line != row["before"] or kind != row["kind"]:
                    raise ValueError(f"inconsistent landing at {key}")
                yield key, line, incoming, movement(key, incoming, request, row)


def history():
    def record(row):
        key, line, incoming, expected = row
        result = git_objects.git(ROOT, "merge-base", line, incoming)
        result.check_returncode()
        base = result.stdout.decode().strip()
        return key, {"already": base == incoming, "forward": base == line}, expected

    # The replay guard covers the whole process while answering, including any thread still starting Git.
    with ThreadPoolExecutor(8) as pool:
        records = list(pool.map(record, selections()))
    yield from records


def answer(given):
    return landing.movement(**given)
