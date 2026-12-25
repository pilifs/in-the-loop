"""The ancestry decision shared by the writer and a checkout with no installed writer.

Use completed attempts that recorded the incoming head *before* preparing the candidate. In particular, a
two-parent candidate that is itself the selected head can move the line forward. A bare merge commit cannot
tell us which head was selected. The ledger says nothing about another session's uncommitted files.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from factory.landing import commit_writer, landing
import git_objects

ROOT = Path(__file__).resolve().parents[2]
WATCH = [landing]
OUTSIDE_GIT = True


def selections():
    ledger = commit_writer.Authority(ROOT).directory / "events.sqlite"
    with closing(sqlite3.connect(f"file:{ledger}?mode=ro", uri=True)) as db:
        rows = db.execute("""SELECT kind, id, json_extract(payload, '$.attempt'), json_extract(payload, '$.before'),
                                    json_extract(payload, '$.selection.incoming'), json_extract(payload, '$.after'),
                                    json_extract(payload, '$.parents')
                             FROM events WHERE kind IN ('SubmissionRecorded', 'CommitLanded', 'SubmissionSatisfied')
                             ORDER BY seq""")
        selected = {}
        for kind, key, attempt, before, head, after, parents in rows:
            if kind == "SubmissionRecorded":
                if head:
                    selected[attempt] = before, head
            elif attempt in selected:
                line, incoming = selected[attempt]
                if line != before:
                    raise ValueError(f"the line changed during {key}")
                if kind == "SubmissionSatisfied":
                    expected = "already"
                elif after == incoming:
                    expected = "forward"
                elif json.loads(parents) == [line, incoming]:
                    expected = "merge"
                else:
                    raise ValueError(f"unrecognized landing at {key}")
                yield key, line, incoming, expected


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
