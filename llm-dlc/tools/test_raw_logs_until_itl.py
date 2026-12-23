#!/usr/bin/env python3
"""Test for raw_logs_until_itl.py, to be deleted with it. Made-up logs in a temporary home."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import artifacts
import raw_logs_until_itl as raw


class RawLogs(unittest.TestCase):
    @mock.patch("artifacts.os.fsync", lambda fd: None)
    def test_what_no_commit_saves_is_saved_once_and_only_this_projects(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(out):
            home, root = Path(tmp), "/home/made-up/code/project"
            main, helper, other, scratch, claude, talk, child, *vague = (f"{n:08x}-0000-0000-0000-000000000000" for n in range(10))
            projects, talks = home / ".claude/projects", home / "conversation_summaries.db"

            def write(path, *rows):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("".join(json.dumps(r) + "\n" for r in rows))
                os.utime(path, (0, 0))
                return path

            def codex(sid, folder, session=None):
                return write(home / f".codex/sessions/2026/12/20/rollout-2026-12-20T10-00-00-{sid}.jsonl",
                             {"payload": {"id": sid, "session_id": session or sid, "cwd": folder}})

            codex(main, root, "../no-session"), codex(other, root + "ile"), codex(scratch, "/tmp/made-up")
            grows = codex(helper, root + "-removed-workspace", main)
            for sid, entry in zip(vague, ('{"payload": ', '{"payload": null}', '{"payload": {}}')):
                codex(sid, None).write_text(entry)  # its first entry says nothing: saved all the same
            ours, second = projects / "-home-made-up-code-project", projects / "-home-made-up-code-project-b"
            write(ours / f"{claude}.jsonl", {"n": 1})
            agent = write(ours / claude / "subagents/agent-a.jsonl", {"n": 2})
            write(ours / claude / "tool-results/long.txt", "made up")
            (second / other / "subagents").mkdir(parents=True)
            (second / other / "subagents/agent-a.jsonl").symlink_to(agent)
            with contextlib.closing(sqlite3.connect(talks)) as db, db:
                db.execute("CREATE TABLE conversation_summaries (conversation_id, parent_conversation_id, workspace_uris)")
                db.executemany("INSERT INTO conversation_summaries VALUES (?, ?, ?)",
                               [(talk, None, json.dumps(["file://" + root])), (child, talk, json.dumps(["file://" + root])), (other, None, "[]")])
            for sid in (talk, child, other):
                write(home / f"brain/{sid}/.system_generated/logs/transcript_full.jsonl", {"n": 3})

            def rows():
                with contextlib.closing(artifacts.Archive()) as archive:
                    return archive.db.execute("SELECT kind, access, session, logical, raw_bytes FROM occurrences ORDER BY id").fetchall()

            def state(value, which="1"):
                with contextlib.closing(sqlite3.connect(tmp + "/archive/journal.sqlite")) as db, db:
                    db.execute(f"UPDATE occurrences SET state=? WHERE {which}", (value,))

            with mock.patch.dict(os.environ, {"HOME": tmp, "AGY_HOME": tmp, "ITL_ORIGINALS_HOME": tmp + "/archive",
                                              "ITL_ORIGINALS_RESERVE": "0", "ITL_ORIGINALS_OFF": ""}), \
                    mock.patch.object(raw.vm_inventory, "default_root", lambda: Path(root)), mock.patch.object(raw, "TRACES", home / "traces"), \
                    mock.patch.object(raw.codex_rollout, "SESSIONS", home / ".codex/sessions"), mock.patch.object(artifacts, "kick"):
                self.assertEqual(raw.check(), 1)
                self.assertEqual(raw.save(), 0)
                name = "transcripts/codex/rollout-2026-12-20T10-00-00-{}.jsonl".format
                folder = f"claude/{ours.name}/{claude}"
                self.assertEqual({tuple(r)[:4] for r in rows()}, {
                    ("session-transcript", "restricted", main, name(main)), ("session-transcript", "restricted", main, name(helper)),
                    *(("session-transcript", "restricted", sid, name(sid)) for sid in vague),
                    *(("session-transcript", "restricted", talk, f"transcripts/agy/{sid}/.system_generated/logs/transcript_full.jsonl") for sid in (talk, child)),
                    ("session-transcript", "restricted", claude, f"transcripts/{folder}.jsonl"),
                    ("session-transcript", "restricted", claude, f"transcripts/{folder}/subagents/agent-a.jsonl"),
                    ("tool-output", "restricted", claude, f"tool-outputs/{folder}/tool-results/long.txt")})
                self.assertEqual((raw.check(), raw.save(), len(rows())), (0, 0, 10))     # nothing lacks a copy, nothing is saved twice
                with grows.open("a") as f:
                    f.write("more\n")
                raw.save()
                self.assertEqual((len(rows()), rows()[-1]["raw_bytes"]), (11, len("more\n")))  # only what it gained
                spot = home / raw.SPOT
                self.assertEqual({p.relative_to(spot).as_posix() for p in spot.rglob("*") if p.is_file()}, {"README.md", f"{main}/{grows.name}"})

                # An older part of a log counts as much as its newest one.
                state("remote_verified")
                first = f"id=(SELECT min(id) FROM occurrences WHERE logical='{name(helper)}')"
                for value, code, said in (("integrity_failure", 1, "DAMAGED COPY"), ("withdrawn", 0, "withdrawn"), ("transferring", 0, "waits")):
                    state(value, first)
                    out.truncate(0)
                    self.assertEqual((raw.check(), said in out.getvalue()), (code, True))

                # One log that can't be saved doesn't keep the others from it.
                seal, tried = artifacts.Archive.capture_stream, []

                def fails_once(archive, path, *args, **more):
                    tried.append(path)
                    if len(tried) == 1:
                        raise PermissionError("made up")
                    return seal(archive, path, *args, **more)

                for path in (grows, agent):
                    write(path, {"n": "a longer entry than the last one was, in both of these files"})
                with mock.patch.object(artifacts.Archive, "capture_stream", fails_once):
                    self.assertEqual((raw.save(), len(tried), len(rows())), (1, 2, 12))

                # Antigravity's logs don't drop out in silence when its list of them can't be read.
                talks.write_text("no database")
                with self.assertRaises(sqlite3.DatabaseError):
                    raw.check()


if __name__ == "__main__":
    unittest.main()
