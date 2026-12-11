#!/usr/bin/env python3
"""The committed record of a family's past fork sessions: what each new fork of the parent session is told to read.

A family's proving session starts as a compacted fork of its parent brief's session (proving.py; the brief
in-the-loop-forked-proving-sessions, 2026-12-06). What the parent knows reaches a fork in two ways only: the copied
conversation, which compaction summarizes and so loses detail, and committed files. No auto-memory carries it:
Claude Code keeps that per project folder, no run workspace has one, and Codex has none. This file keeps the
committed one, `llm-dlc/loops/forks/FAMILY.md`, so that a new fork does not rediscover what earlier forks did and
can still choose its own approach:

  - a section the parent keeps (what the brief is after, what is settled, conventions, where things are);
  - one entry for each past fork session. Its **facts** stand between `<!-- facts SESSION -->` and
    `<!-- /facts SESSION -->` and are written here from records, never from the story or a model: the session, what
    it was forked from and when, its client, model and effort, its fork life, rounds, workspace and generation,
    start, end, cost and turns; for each case turn the case, its pull request and assessment, the outcome, what it
    landed and its result paths; where to look deeper; a mark when the provider flagged it. What no record holds
    is written as `not on record`. Its **story** is the fork's own: at the end of a case turn the fork writes
    `CASE/fork-story.md` (a file of its case, which the landing allows; the family's record is not one), and
    `refresh` adds it to the entry once the turn has landed, once for each version of the file, so that the
    parent's later trimming is not undone.

Who writes the record: the brief queue calls `refresh` in the watcher's checkout and commits the file with its own
records; the parent curates it in its own run, when its round is back and no case runs. `refresh` changes only what
stands inside the tooling's blocks, and adds a story or an entry: every other byte is the parent's and is kept. A
marker counts only alone on its line and with the name `family` or a session's id, so a marker the parent quotes is
text. An entry is added once: the family's block keeps the list of the sessions whose entry was added, and an entry
the parent then removes, markers and all, stays removed with its stories (`check` notes it).

What a fork can write is read with care: a story or a questions file is read only when it is a regular file inside
the checkout, reached through no symbolic link; a story's open code block is closed where it is added and an overlong
line cut; a question row's cost counts only when it is a finite amount of zero or more.

    fork_record.py show FAMILY [--json]          the record's path, its entries, and what waits (uncurated, over length)
    fork_record.py refresh FAMILY                bring this checkout's record up to the records (the queue's file and
                                                 the runs are the watcher's checkout's)
    fork_record.py check FAMILY [--json]         exit 1 when an entry's facts differ from the records, a story is
                                                 missing for a landed turn, or an entry waits for curation
    fork_record.py curated FAMILY SESSION        the parent says it has curated an entry: kept in the entry, with the time
    fork_record.py ask FAMILY SESSION --question-file FILE [--case CASE_FOLDER] [--out FILE] [--timeout SECONDS]
                                                 one question to a fork of a past fork session, on that session's own
                                                 client; the question session is thrown away
    fork_record.py seed FAMILY --parent ENTRY --rounds 1 2 3 [--held FILE ...]
                                                 build a record from sealed rounds whose cases ran one fresh session each

**A question fork.** A fork reads a past session's published, redacted forms only. When those are not enough it
may ask the past fork session itself: `ask` forks it (Claude Code: `--resume PAST --fork-session`, with no tools,
as feature-loop.sh forks a session; Codex: `exec fork --ephemeral` of the thread its own run's record or its binding
names, read-only), sends one question, and removes the question session. The past session's transcript (every copy
of it there was) or thread log and its binding are the same bytes afterwards, which is checked; a transcript that is
already in the asking checkout's project folder is forked as it is, and only a file the ask itself made is ever
removed. A flagged session is never forked (VF-046), by the record here or by the queue, and when the queue's file
cannot be read from a workspace of the repository no question is put; neither is one put to a session that is not
the family's. A question takes up to `--timeout` seconds (540, under the 600 a client's tool call may take), and one
is asked at a time in a checkout (a lock in `llm-dlc/loop-summaries/fork-questions/`, with a note of what the ask
made: the next ask removes what a killed one left, and nothing the note does not name). An ask that is told to stop
(SIGTERM, SIGHUP, SIGINT) or runs out of time ends its client, cleans up and still leaves its row.

The question's first line and digest, the gist of the answer (withheld when the rules find anything in the whole
answer), the run that asked and what it cost go into `CASE/fork-questions.jsonl` of the asking case, from where
`refresh` lists them in the asked session's entry and counts the cost as a turn of the run the row names, and of no
other (`count_questions`: a row in the run's `turns.jsonl`, which every reader of a run's cost adds up:
session_costs.spent). The asking run is the open turn of the case's proving session (`asking_run`); in a workspace
that works a case, the question is that case's.

**A flagged session.** Its entry carries the mark and the path of its trace summary, and nothing else that leads
into its logs, and no word of the flag's reason: its end reads "flagged by the provider", and a hold's reason stays
in the queue's entry. `first_text` names no flagged session at all.

Paths in a record are relative to the repository. Standard library and this folder's modules.
"""
from __future__ import annotations

import queue_state

import run_record

import argparse
import contextlib
import fcntl
import hashlib
import json
import math
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
import uuid
from pathlib import Path

import dead_letter
import families
import run_common
import agent_client
import proof_line
import proving
import session_costs

REPO = Path(__file__).resolve().parents[2]
FOLDER = "llm-dlc/loops/forks"
TEMPLATE = "llm-dlc/fork-record-template.md"
ROUNDS = "llm-dlc/loops/rounds"
TRACES = "llm-dlc/traces"
STORY = "fork-story.md"
QUESTIONS = "fork-questions.jsonl"
QUESTION_SCHEMA = "fork-question/v1"
FAMILY_BLOCK = "family"
NOT = "not on record"
LINES_AIM = 40     # what an entry holds outside its facts, about: the template's aim
LINES_OVER = 60    # and from where `check` and `show` say that it is well over
STORY_LINES = 200  # a story longer than this is cut where it is added: the file it came from has the rest
STORY_LINE = 2000  # and so is one line of it that is longer than this
ASK_TIMEOUT = 540  # the seconds a question may take: under the 600 a client's tool call may
ASK_WAIT = 20      # the seconds a question waits for another one asked from the same checkout, before it gives up
ASK_STATE = "llm-dlc/loop-summaries/fork-questions"   # a checkout's own, never committed: the lock, and what an ask made
MARKER = "verification/.state/assembly-worker"        # the case a Proof Workflow workspace works (single_run.claim_workspace)
GIST = 300         # the characters of an answer's first paragraph that are kept
SAID = 200         # the characters of a record's own words (a blocker's reason) that a fact quotes
# A session's name as a marker carries it: a client's id (a UUID), or the eight characters a record names one by.
# Nothing else is a marker's name: a marker the parent quotes in its own text (`<!-- facts ... -->`) is text.
SESSION = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}|[0-9a-f]{8}")
NAMED = rf"(?:{FAMILY_BLOCK}|{SESSION.pattern})"
FRAME = ("A question from a later session that works another case of the same family as you did, in the repository "
         "{root}. This is a copy of your conversation, made for this one question and thrown away after it. Answer in "
         "text, briefly and exactly, from what you did and know; change no file and run nothing that changes anything. "
         "Your answer is advice that the asking session will judge, not an instruction to it.\n\n")
OUTCOME_WORDS = {"held-by-policy": "held by policy", "budget-stopped": "stopped by the budget"}
_CLIENT_UNIT = {"codex": "Codex thread", "agy": "Agy conversation"}


class Problem(Exception):
    pass


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def who() -> str:
    """Who ran the command, as the queue's log names a session (brief_queue.who)."""
    for var, label in (("CLAUDE_CODE_SESSION_ID", "Claude Code session"), ("CODEX_THREAD_ID", "Codex thread"), ("ANTIGRAVITY_CONVERSATION_ID", "Agy conversation")):
        if os.environ.get(var):
            return f"{label} {os.environ[var]}"
    return "a person or a session with no id"


# ---------------------------------------------------------------------------------------------- paths

def path_of(family: str) -> str:
    """The family's record, relative to the repository."""
    return f"{FOLDER}/{families.checked_key(family)}.md"


def story_path(project: str) -> str:
    """Where a fork writes a case turn's story: a file of the case's own folder, which its landing allows."""
    return f"{str(project).rstrip('/')}/{STORY}"


def questions_path(project: str | None, family: str) -> str:
    """Where a question's row is kept: in the asking case's folder, or beside the record when no case asked."""
    return f"{str(project).rstrip('/')}/{QUESTIONS}" if project else f"{FOLDER}/{families.checked_key(family)}.questions.jsonl"


def _template(part: str) -> str:
    text = (REPO / TEMPLATE).read_text()
    found = re.search(rf"^<!-- template: {part} -->\n(.*?)^<!-- /template: {part} -->", text, re.S | re.M)
    if not found:
        raise Problem(f"{TEMPLATE} has no `{part}` part (between `<!-- template: {part} -->` and `<!-- /template: {part} -->`)")
    return found.group(1)


def story_headings() -> list[str]:
    """The headings a story is written under, as the template has them."""
    return [line[3:].strip() for line in _template("story").splitlines() if line.startswith("## ")]


# ---------------------------------------------------------------------------------------------- small readers

def _json(path: Path):
    try:
        return json.loads(Path(path).read_bytes())
    except (OSError, ValueError):
        return None


def _sha(path: Path) -> str | None:
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def _said(value, root: Path | None = None, limit: int = SAID) -> str:
    """A record's own words as one line of a committed page: no path of this machine, nothing that reads as one of
    the tooling's markers, and cut where it runs long."""
    text = " ".join(run_common.portable(str(value), root).split())
    text = text.replace("<!--", "&lt;!--").replace("-->", "--&gt;")
    return text if len(text) <= limit else text[:limit].rstrip() + "..."


def _money(usd) -> str:
    return f"${usd:.2f}"


def _case_file(root: Path, relative: str) -> tuple[Path | None, str | None]:
    """A file a case wrote (its story, its questions), for reading: (the path, None), (None, None) when it is not
    there, and (None, why) when it is not a regular file inside the checkout. A symbolic link is not followed, at
    the file or on the way to it: what a fork's file says goes into a committed page, and a link could name any
    file of the machine."""
    path = Path(root) / relative
    try:
        found = os.lstat(path)
    except OSError:
        return None, None
    if not stat.S_ISREG(found.st_mode):
        return None, f"`{relative}` is not a regular file (a symbolic link is not followed): it is not read"
    try:
        inside = path.parent.resolve() == (Path(root).resolve() / Path(relative).parent)
    except OSError:
        inside = False
    if not inside or ".." in Path(relative).parts:
        return None, f"`{relative}` is reached through a symbolic link or lies outside its case's folder: it is not read"
    return path, None


def usd_of(value) -> float | None:
    """A cost as a row may give it: a finite number, nought or more. Anything else is no cost: a row is a file a
    fork can write, and a negative or a not-a-number turn would be added to its run's cost."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        return None
    return float(value)


def _rows(path: Path | None) -> list[dict]:
    try:
        lines = Path(path).read_text().splitlines() if path else []
    except (OSError, UnicodeDecodeError):
        return []
    out = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


# ---------------------------------------------------------------------------------------------- the page's blocks

def _block(text: str, name: str) -> tuple[int, int] | None:
    """Where the tooling's block NAME stands in TEXT: the span between its two marker lines, or None when it has
    none or its markers are damaged (one missing, or more than one of either)."""
    start, end = rf"^<!-- facts {re.escape(name)} -->[ \t]*\r?\n", rf"^<!-- /facts {re.escape(name)} -->[ \t]*\r?$"
    if len(re.findall(start, text, re.M)) != 1 or len(re.findall(end, text, re.M)) != 1:
        return None
    a, b = re.search(start, text, re.M), re.search(end, text, re.M)
    return (a.end(), b.start()) if a.end() <= b.start() else None


def _named(text: str) -> list[str]:
    """The sessions that have an entry, in the page's order: each `facts` marker but the family's own. A marker is
    a line of its own whose name is a session's (SESSION): the parent's text may quote one, with dots or a word for
    the name, and until 2026-12-06 such a line was read as an entry whose markers were damaged, for good."""
    return [name for name in dict.fromkeys(re.findall(rf"^<!-- /?facts ({NAMED}) -->[ \t]*\r?$", text, re.M)) if name != FAMILY_BLOCK]


def _state_of(inner: str) -> dict:
    found = re.search(r"^<!-- state (.*) -->[ \t]*\r?$", inner, re.M)
    try:
        state = json.loads(found.group(1)) if found else {}
    except ValueError:
        return {}
    return state if isinstance(state, dict) else {}


def _state_line(state: dict) -> str:
    """What the tooling keeps of an entry between two refreshes, as one comment line: which stories it added, what
    the parent curated, and what `ask` needs of the session. `--` and `>` are written as JSON escapes."""
    said = json.dumps(state, sort_keys=True, separators=(",", ":"))
    while "--" in said:
        said = said.replace("--", "-\\u002d")
    return f"<!-- state {said.replace('>', chr(92) + 'u003e')} -->"


def _put(text: str, name: str, lines: list[str], state: dict) -> str:
    span = _block(text, name)
    if span is None:
        return text
    inner = "".join(line + "\n" for line in [*lines, _state_line(state)])
    return text[:span[0]] + inner + text[span[1]:]


def _entry_span(text: str, session: str) -> tuple[int, int] | None:
    """The whole entry of SESSION: between its `entry` markers, or, when the parent removed them, from its facts
    to the next entry."""
    block = _block(text, session)
    if block is None:
        return None
    a = re.search(rf"^<!-- entry {re.escape(session)} -->[ \t]*\r?\n", text, re.M)
    b = re.search(rf"^<!-- /entry {re.escape(session)} -->", text, re.M)
    if a and b and a.end() <= block[0] and block[1] <= b.start():
        return a.end(), b.start()
    after = text.find("\n", block[1]) + 1 or len(text)
    following = re.compile(rf"^<!-- (?:entry {NAMED}|facts {NAMED}|/entries) -->[ \t]*\r?$", re.M).search(text, after)
    return block[0], (following.start() if following else len(text))


def outside_lines(text: str, session: str) -> int | None:
    """How many lines of an entry are the parent's and the fork's: its lines with something on them, outside the
    facts and without the markers. None for an entry that cannot be found."""
    span, block = _entry_span(text, session), _block(text, session)
    if span is None or block is None:
        return None
    kept = text[span[0]:block[0]] + text[block[1]:span[1]]
    return sum(1 for line in kept.splitlines() if line.strip() and not re.fullmatch(rf"<!-- /?(?:facts|entry) {NAMED} -->", line.strip()))


def _new_record(family: str) -> str:
    return _template("record").replace("{family}", family)


def _add_entry(text: str, session: str, title: str) -> str:
    entry = _template("entry").replace("{session}", session).replace("{title}", title)
    end = re.search(r"^<!-- /entries -->", text, re.M)
    if end:
        return text[:end.start()] + entry + "\n" + text[end.start():]
    return text + ("" if text.endswith("\n") else "\n") + "\n" + entry


def _fenced(line: str, fence: str | None) -> str | None:
    """The code block a story is in after LINE, given the one it was in before (its mark's character, or None): a
    block is opened by a line of three or more backticks or tildes, and closed by a line of its own mark alone."""
    mark = re.match(r" {0,3}(`{3,}|~{3,})", line)
    if mark and fence is None:
        return mark.group(1)[0]
    return None if mark and mark.group(1)[0] == fence else fence


def _story_body(story: str, root: Path | None) -> str:
    """A story as an entry holds it: its headings one level under the entry's (written with `#`, indented or not, or
    underlined), no marker of the tooling's, no path of this machine, a line cut at STORY_LINE characters, the whole
    at STORY_LINES lines, and every code block closed: an open one would take the rest of the page, the next entry's
    facts included, into it."""
    out, fence = [], None
    for line in run_common.portable(story, root).splitlines():
        line = line.rstrip().replace("<!--", "&lt;!--")
        if len(line) > STORY_LINE:
            line = f"{line[:STORY_LINE]} ... (a line of {len(line)} characters, cut: the file it came from has the rest)"
        was, fence = fence, _fenced(line, fence)
        if was is None and fence is None:   # a line of the text, in no code block
            if found := re.match(r" {0,3}#{1,6}\s+(.*)", line):
                line = f"##### {found.group(1)}"
            elif re.fullmatch(r" {0,3}(=+|-+)", line) and out and out[-1].strip() and not out[-1].startswith(("#", "-", "*", ">", " ")):
                out[-1], line = f"##### {out[-1].strip()}", ""   # a heading written as an underlined line
        out.append(line)
        if len(out) >= STORY_LINES + 1:
            break
    cut = len(out) > STORY_LINES
    out = out[:STORY_LINES]
    fence = None   # as the kept lines leave it
    for line in out:
        fence = _fenced(line, fence)
    while out and not out[-1]:
        out.pop()
    while out and not out[0]:
        out.pop(0)
    if fence:
        out.append(fence * 3)
    if cut:
        out += ["", f"*(cut at {STORY_LINES} lines: the file it came from has the rest)*"]
    return "\n".join(out)


def _add_story(text: str, session: str, entry: str, source: str, digest: str, body: str, note: str) -> str:
    """Add one story to SESSION's entry, at its end: after it the text is the parent's to correct and trim."""
    part = (f"#### Story of `{entry}`\n\n*From `{source}` (sha256 `{digest[:12]}`), {note}.*\n\n{body}\n\n")
    end = re.search(rf"^<!-- /entry {re.escape(session)} -->[ \t]*\r?$", text, re.M)
    block = _block(text, session)
    if end and block and end.start() >= block[1]:
        at = end.start()
    elif block:
        at = text.find("\n", block[1]) + 1 or len(text)
    else:
        return text
    before = text[:at]
    return before + ("" if before.endswith("\n\n") or not before else "\n") + part + text[at:]


# ---------------------------------------------------------------------------------------------- what the queue records

def _session_rows(key: str, rec: dict, entries: dict[str, dict]) -> list[dict]:
    """A key's sessions, oldest first. A record from before the `sessions` list (2026-12-06) has its turns alone:
    its sessions are read off them, with what the record says ended or flagged one."""
    listed = rec.get("sessions")
    if isinstance(listed, list):
        return [row for row in listed if isinstance(row, dict) and row.get("session")]
    rows: dict[str, dict] = {}
    for turn in rec.get("turns") or []:
        if not isinstance(turn, dict) or not turn.get("session"):
            continue
        row = rows.setdefault(turn["session"], {"session": turn["session"], "client": rec.get("client"), "since": turn.get("at"),
                                                "workspace": turn.get("workspace"), "turns": []})
        row["turns"].append({**turn, "project": (entries.get(turn.get("entry")) or {}).get("project")})
    for name, row in rows.items():
        over = next((r for r in rec.get("replaced") or [] if r.get("from") == name), None) or (
            rec["closed"] if (rec.get("closed") or {}).get("session") == name else None)
        if over:
            row["ended"] = {"at": over.get("at"), "why": over.get("why")}
        flag = next((f for f in rec.get("flags") or [] if f.get("session") == name), None)
        if flag:
            row["flagged"] = {k: flag.get(k) for k in ("at", "entry", "why")}
    return list(rows.values())


def sessions_of(data: dict, family: str) -> list[dict]:
    """Every session the family's keys have had, oldest first, each with its key."""
    entries = {e["name"]: e for e in dead_letter.everywhere(data) if e.get("name")}
    rows = []
    for key, rec in sorted((data.get("proving") or {}).items()):
        if not isinstance(rec, dict) or (rec.get("family") or key.rsplit("/", 1)[0]) != family:
            continue
        for row in _session_rows(key, rec, entries):
            if SESSION.fullmatch(str(row["session"])):
                rows.append({"client": rec.get("client"), **row, "key": key})
    return sorted(rows, key=lambda r: str(r.get("since") or ""))


def flag_of(data: dict, row: dict) -> dict | None:
    """Why a session is flagged by its provider, or None: proving.flag_of when it is there, else the session's own
    `flagged` row, else a `flags` row of its key (the records from before the `sessions` list)."""
    reader = getattr(proving, "flag_of", None)
    if reader is not None:
        try:
            found = reader(data, row["session"])
        except Exception:  # noqa: BLE001: a reader that fails is no reason to call a session clean
            found = None
        if found:
            return found if isinstance(found, dict) else {"why": str(found)}
    if row.get("flagged"):
        return row["flagged"] if isinstance(row["flagged"], dict) else {"why": str(row["flagged"])}
    for rec in (data.get("proving") or {}).values():
        for flag in (rec.get("flags") or []) if isinstance(rec, dict) else []:
            if flag.get("session") == row["session"]:
                return flag
    return None


class _Records:
    """What a refresh reads: ROOT is the checkout that holds the record and the committed files (stories, reviews,
    rounds, traces), HOME the watcher's checkout, which has the runs' directories."""

    def __init__(self, root: Path, home: Path | None, data: dict, family: str):
        self.root, self.home, self.data, self.family = Path(root), Path(home or root), data or {}, family
        self.entries = {e["name"]: e for e in dead_letter.everywhere(self.data) if e.get("name")}
        self._runs: dict[str, dict] = {}

    def run(self, name: str | None) -> dict:
        if not name:
            return {}
        if name not in self._runs:
            try:
                self._runs[name] = run_record.Run(self.home, name).read()
            except Exception:  # noqa: BLE001: a run with no record here has none
                self._runs[name] = {}
        return self._runs[name]

    def run_dir(self, name: str) -> Path:
        return self.home / "llm-dlc" / "loop-summaries" / f"single-{name}"

    def receipt(self, parent: str, round_: str) -> tuple[dict, str] | None:
        """A round's results receipt on this checkout, with its path, or None while the round is not sealed here."""
        folder = self.root / ROUNDS / str(parent) / str(round_) / "results"
        try:
            found = sorted(folder.glob("*.json"))
        except OSError:
            found = []
        for path in found:
            doc = _json(path)
            if isinstance(doc, dict) and doc.get("members") is not None:
                return doc, str(path.relative_to(self.root))
        return None

    def returned(self, parent: str, round_: str) -> bool:
        state = (((self.entries.get(parent) or {}).get("rounds") or {}).get(str(round_)) or {}).get("state")
        return state == "sealed" or self.receipt(parent, round_) is not None

    def thread(self, session: str, runs: list[dict]) -> str | None:
        """The Codex thread a session is traced under: the one the record of a run of this very session names for
        it (`Codex thread T carries session S.`, feature-loop.sh), else its own binding where it ran. A run of the
        case that another session carried (an earlier leg, before a flag) says nothing of this one: until 2026-12-06
        the first thread any of the runs named was taken, and `ask` would have forked it."""
        import loop_stats
        for record in runs:
            if record.get("session") != session:
                continue
            for leg in reversed(record.get("legs") or []):
                try:
                    found = loop_stats.RECORD_THREAD.search(Path(leg.get("record") or "").read_text())
                except (OSError, UnicodeDecodeError):
                    continue
                if found and found["sid"] == session:
                    return found["thread"]
        for record in runs:
            folder = Path(record.get("folder") or "")
            if record.get("session") == session and record.get("folder") and folder.is_dir():
                try:
                    bound = agent_client.binding(session, folder)
                except Exception:  # noqa: BLE001
                    bound = None
                if bound and bound.get("session", session) == session:
                    return bound["thread"]
        return None

    def cost(self, runs: list[str]) -> dict | None:
        total = {"usd": 0.0, "turns": 0, "unknown": 0, "runs": 0}
        for name in dict.fromkeys(runs):
            said = session_costs.spent(self.run_dir(name))
            if said:
                total = {"usd": total["usd"] + said["usd"], "turns": total["turns"] + said["turns"],
                         "unknown": total["unknown"] + said["unknownTurns"], "runs": total["runs"] + 1}
        return total if total["runs"] else None

    def questions(self, sessions: list[dict]) -> list[dict]:
        """The questions on record for this family: the rows in the folders of the cases its sessions worked, on
        this checkout, and the ones nobody's case asked, beside the record. `refused` gets the files that were not
        read (_case_file)."""
        places = [questions_path(None, self.family),
                  *dict.fromkeys(questions_path(t["project"], self.family) for s in sessions for t in s.get("turns") or []
                                 if isinstance(t, dict) and t.get("project"))]
        rows, seen, self.refused = [], set(), []
        for place in places:
            path, why = _case_file(self.root, place)
            if why:
                self.refused.append(why)
            for row in _rows(path):
                if row.get("schema") == QUESTION_SCHEMA and row.get("family") == self.family and row.get("key") not in seen:
                    seen.add(row.get("key"))
                    rows.append({**row, "file": place})
        return sorted(rows, key=lambda r: str(r.get("at") or ""))


def _outcome(records: _Records, turn: dict, entry: dict | None, flagged: bool = False) -> str:
    """Where a case turn's case stands, by the queue's entry and its review, with what its round was sealed with
    when that says something else. A blocker's own words are quoted only when a tool wrote them: a hold's reason is
    a person's account of a case (after a filter stop, of what the session was reading), and nothing of a flagged
    session's case is quoted at all."""
    sealed = None
    if turn.get("parent") and turn.get("round"):
        found = records.receipt(turn["parent"], turn["round"])
        row = next((m for m in (found[0].get("members") if found else None) or [] if m.get("slot") == turn.get("slot")), None)
        if row:
            state = (row.get("outcome") or {}).get("state")
            sealed = OUTCOME_WORDS.get(state, state)
    if entry is None:
        return f"**{sealed}** (as round {turn['round']} was sealed)" if sealed else NOT
    mark = entry.get(dead_letter.LIST)
    blocker = (mark or {}).get("blocker") or {}
    if mark and blocker.get("kind") == "policy":
        now_ = "held by policy"
    elif mark:
        now_ = "set aside"
    elif entry.get("state") == "removed":
        now_ = "withdrawn"
    elif entry.get("state") == "done":
        review = _json(records.root / entry.get("project", "") / "review.json") if entry.get("project") else None
        now_ = "reported" if isinstance(review, dict) and review.get("state") == "reported" else "done, with no reported review on this line"
    elif "domain-land" in (entry.get("done") or []):
        now_ = "landed, not reported yet"
    else:
        now_ = "at work: its turn has not landed"
    said = f"**{now_}**"
    if mark and blocker.get("kind") != "policy":
        why = ("held there: its reason is in the queue's entry" if flagged or mark.get("hold")
               else _said(blocker.get("why") or NOT, records.root))
        said += f" in the dead-letter list ({blocker.get('kind') or 'blocker'} at {blocker.get('stage') or 'a stage ' + NOT}: {why})"
    if sealed and sealed != now_ and not (sealed == "blocked" and now_ == "set aside"):
        said += f"; round {turn['round']} was sealed with it {sealed}"
    return said


def _landed(records: _Records, turn: dict, entry: dict | None) -> str | None:
    """The change a turn's run landed as, as the queue's entry or the run's own record names it."""
    said = ((entry or {}).get("landed") or {}).get(turn.get("run")) or records.run(turn.get("run")).get("landed")
    return str(said).split()[0] if said else None


def _has_landed(records: _Records, turn: dict, entry: dict | None) -> bool:
    return bool(_landed(records, turn, entry)) or "domain-land" in ((entry or {}).get("done") or [])


def _curation(state: dict, family: str, session: str, flagged: bool) -> tuple[str, list[str]]:
    """The entry's line on its curation, and the rounds it waits for the parent after."""
    returned, done = state.get("returned") or [], state.get("curated") or {}
    waits = [] if flagged and not state.get("stories") else [r for r in returned if r not in (done.get("rounds") or [])]
    rounds = lambda keys: ", ".join(f"round {k.rsplit('/', 1)[1]} of `{k.rsplit('/', 1)[0]}`" for k in keys)
    if waits:
        return (f"- **Curation**: waits for the parent, since {rounds(waits)} is back "
                f"(`python3 llm-dlc/tools/fork_record.py curated {family} {session}` when it is done).", waits)
    if done.get("at"):
        return f"- **Curation**: curated {done['at']} by {_said(done.get('by') or NOT)}" + (
            f", for {rounds(done['rounds'])}." if done.get("rounds") else "."), []
    if flagged and not state.get("stories"):
        return "- **Curation**: nothing to curate: the session was flagged, and it left no story.", []
    if state.get("seed"):
        return "- **Curation**: seeded from history; the parent has not curated it.", []
    return "- **Curation**: nothing to curate yet: no round of it is back.", []


def _deeper(trace: str | None, flagged: bool, receipts: list[str]) -> str:
    if flagged:
        return ("- **Deeper**: its trace summary alone, " + (f"`{TRACES}/{trace}/summary.md`" if trace else NOT)
                + ". Its logs are not for reading, and it is never forked.")
    where = (f"summary `{TRACES}/{trace}/summary.md`; redacted log snapshots `{TRACES}/{trace}/logs/` "
             f"(`python3 llm-dlc/tools/sync.py adopt-logs --session {trace}` brings them when they are missing)") if trace else f"its trace is {NOT}"
    return f"- **Deeper**: {where}" + (f"; round results {', '.join(f'`{r}`' for r in receipts)}" if receipts else "") + "."


def _question_lines(rows: list[dict], root: Path) -> list[str]:
    if not rows:
        return []
    lines = [f"- **Questions asked of this session**: {len(rows)}."]
    for row in rows:
        question, answer = row.get("question") or {}, row.get("answer") or {}
        cost = _money(usd_of(row.get("usd"))) if usd_of(row.get("usd")) is not None else f"cost {NOT}"
        lines.append(f"  - {row.get('at') or NOT}, by {('`' + _said(row['case'], root) + '`') if row.get('case') else _said(row.get('by') or NOT, root)}: "
                     f"\"{_said(question.get('firstLine') or '', root)}\" (sha256 `{str(question.get('sha256') or '')[:12]}`); "
                     + (f"the answer's gist: \"{_said(answer.get('gist'), root, GIST + 40)}\"" if answer.get("gist")
                        else f"it was not answered ({_said(row.get('status') or NOT)})") + f"; {cost}.")
    return lines


def _queue_facts(records: _Records, row: dict, state: dict, questions: list[dict]) -> tuple[list[str], dict]:
    """An entry's facts from the queue's records, and what the tooling keeps of it."""
    root, session = records.root, row["session"]
    turns = [t for t in row.get("turns") or [] if isinstance(t, dict)]
    run_records = [records.run(t.get("run")) for t in turns]
    first = next((r for r in run_records if r), {})
    client = row.get("client") or first.get("client")
    model, effort = row.get("model") or first.get("model"), row.get("effort") or first.get("effort")
    flag = flag_of(records.data, row)
    thread = state.get("thread") or (records.thread(session, run_records) if client in ("codex", "agy") else None)
    trace = session if client == "claude" else thread
    rounds = [r for r in row.get("rounds") or [] if isinstance(r, dict) and r.get("parent") and r.get("round")] or list(
        {(t["parent"], t["round"]): {"parent": t["parent"], "round": t["round"]} for t in turns if t.get("parent") and t.get("round")}.values())
    state = {**state, "source": "queue", "client": client, "model": model, "effort": effort, "flagged": bool(flag),
             "workspace": row.get("workspace"), **({"thread": thread} if thread else {}),
             "rounds": [f"{r['parent']}/{r['round']}" for r in rounds],
             "returned": [f"{r['parent']}/{r['round']}" for r in rounds if records.returned(r["parent"], r["round"])]}
    state = {k: v for k, v in state.items() if v not in (None, [], {})}

    agent = f"on {client or 'a client ' + NOT}" + (f" (model `{model}`" + (f", effort {effort}" if effort else "") + ")" if model else "")
    fork = row.get("forkOf") or {}
    if row.get("start") == "parent-fork" and fork.get("session"):
        how = (f"a fork of the parent session `{fork['session']}` (the brief `{fork.get('entry') or NOT}`, its run "
               f"`{fork.get('run') or NOT}`), taken {fork.get('at') or NOT}")
    elif row.get("start") == "fresh":
        how = "it began fresh, not as a fork" + (f": {_said(row['fresh'], root)}" if row.get("fresh") else "")
    else:
        how = f"how it began is {NOT}"
    life = f"fork life `{row['life']}`" if row.get("life") else "no fork life (not a fork that is thrown away at a round's or a brief's end)"
    lines = [f"- **Session** `{session}` {agent}" + (f", {_CLIENT_UNIT.get(client, 'Codex thread')} `{thread}`" if thread else "") + f": {how}; {life}. Key `{row.get('key')}`."]
    if flag:
        lines.append(f"- **Flagged by the provider** {flag.get('at') or NOT}" + (f", while it worked `{flag['entry']}`" if flag.get("entry") else "")
                     + ": it is never continued or forked (VF-046), `ask` refuses it, and this entry carries its summary only.")
    ended = row.get("ended") or {}
    lines.append("- **Rounds**: " + (", ".join(f"{r['round']} of `{r['parent']}`" for r in rounds) or NOT)
                 + f". **Workspace** `{row.get('workspace') or NOT}`, generation {row.get('generation') or 0}. **Began** {row.get('since') or NOT}; "
                 # A flagged session's end is said in fixed words: what its record gives as the reason holds the hold's
                 # own (proving.flagged: "... while it worked X: REASON"), which is an account of what the session read.
                 + (f"**ended** {ended.get('at') or flag.get('at') or NOT}: flagged by the provider." if flag
                    else f"**ended** {ended.get('at') or NOT} ({_said(ended.get('why') or 'why is ' + NOT, root)})." if ended
                    else "not ended: it is its key's session."))
    cost = records.cost([t["run"] for t in turns if t.get("run")])
    lines.append("- **Cost**: " + (f"{_money(cost['usd'])} over {cost['turns']} turn(s) of {cost['runs']} case run(s)"
                                   + (f", {cost['unknown']} of them of unknown cost" if cost["unknown"] else "") + "." if cost
                                   else f"{NOT} (no turn of its runs has reported one here)."))
    lines.append(f"- **Case turns**: {len(turns)}." if turns else "- **Case turns**: none yet.")
    for n, turn in enumerate(turns, 1):
        entry = records.entries.get(turn.get("entry"))
        project = turn.get("project") or (entry or {}).get("project")
        member = (entry or {}).get("member") or {}
        record_path = member.get("record") or (f"{ROUNDS}/{turn['parent']}/{turn['round']}/members/{turn['slot']}.json"
                                               if turn.get("parent") and turn.get("round") and turn.get("slot") else None)
        membership = _json(root / record_path) if record_path else None
        url = (membership or {}).get("url") or ((_json(root / project / "comparison.json") or {}).get("url") if project else None)
        assessment = member.get("assessment") or (membership or {}).get("assessment")
        results = [f"`{project}/{name}`" for name in ("review.md", "review.json") if project and (root / project / name).is_file()]
        landed = _landed(records, turn, entry)
        folded = (state.get("stories") or {}).get(turn.get("entry") or "") or []
        story = (f"story added (sha256 `{folded[-1][:12]}`" + (f", {len(folded)} versions" if len(folded) > 1 else "") + ")" if folded
                 else f"no story yet (`{story_path(project)}`)" if project else f"its story's place is {NOT}")
        where = [f"round {turn['round']}"] if turn.get("round") else []
        where += [f"slot `{turn['slot']}`"] if turn.get("slot") else []
        line = (f"  {n}. `{turn.get('entry') or NOT}`, begun {turn.get('at') or NOT}" + (f" ({', '.join(where)})" if where else "")
                + f": case `{project or NOT}`; pull request {url or NOT}" + (f", assessment `{assessment}`" if assessment else "")
                + f"; outcome {_outcome(records, turn, entry, bool(flag))}; " + (f"landed as `{landed}`" if landed else "nothing landed")
                + f"; results {', '.join(results) or 'none on this line yet'}")
        if turn.get("run") and not flag:
            folder = f"llm-dlc/loop-summaries/single-{turn['run']}"
            line += f"; its run `{turn['run']}`: `{folder}/loop.log`, `{folder}/events.jsonl` (in the watcher's checkout)"
        elif turn.get("run"):
            line += f"; its run `{turn['run']}`"
        line += (f"; member record `{record_path}`" if record_path else "") + f"; {story}."
        lines.append(line)
    receipts = [found[1][:-5] + ".md" for r in rounds if (found := records.receipt(r["parent"], r["round"]))]
    lines.append(_deeper(trace, bool(flag), receipts))
    lines += _question_lines([q for q in questions if q.get("session") == session], root)
    lines.append(_curation(state, records.family, session, bool(flag))[0])
    return lines, state


def _title(row: dict) -> str:
    fork = row.get("forkOf") or {}
    how = (f"a fork of `{str(fork['session'])[:8]}`" if row.get("start") == "parent-fork" and fork.get("session")
           else "began fresh" if row.get("start") == "fresh" else "a session of its own" if row.get("seeded") else "a proving session")
    rounds = ", ".join(str(r["round"]) for r in row.get("rounds") or [] if isinstance(r, dict) and r.get("round"))
    return f"`{str(row['session'])[:8]}` ({row.get('client') or 'client ' + NOT}; {how}" + (f"; round {rounds}" if rounds else "") + ")"


# ---------------------------------------------------------------------------------------------- a record seeded from history

def _held(root: Path, files) -> list[tuple[dict, str]]:
    out = []
    for name in files or []:
        doc = _json(Path(root) / name)
        if isinstance(doc, dict) and isinstance(doc.get("member"), dict):
            out.append((doc, str(name)))
    return out


def _domain_trace(root: Path, project: str, client: str | None) -> dict | None:
    """The published trace of a case's domain session, for a session the rounds' records name by the loop's id and
    Codex traces under its thread's: the one trace made in the case's own workspace (proof_line.py names it for the
    case's folder), by the run's client, whose first text is the domain phase's (`Complete the Proof Workflow
    for`, llm-dlc/loops/domain-prompt-project.md). None unless exactly one fits."""
    workspace = "proof-line-" + proof_line.digest(project)[:18]
    try:
        words = (root / "llm-dlc/loops/domain-prompt-project.md").read_text().split("## First text", 1)[1].strip().split("{brief}", 1)[0]
    except (OSError, IndexError):
        return None
    fits = []
    for path in sorted((root / TRACES).glob("*/manifest.json")):
        try:
            raw = path.read_bytes()
        except OSError:
            continue
        if workspace.encode() not in raw:
            continue
        try:
            doc = json.loads(raw)
        except ValueError:
            continue
        if (str(doc.get("workspace") or "").endswith(workspace) and (doc.get("client") or {}).get("tool") == client
                and str(doc.get("first_prompt") or "").startswith(words) and words.strip()):
            fits.append({"id": path.parent.name, "started": doc.get("started"), "ended": doc.get("ended")})
    return fits[0] if len(fits) == 1 else None


def seeded_members(root: Path, parent: str, rounds, held=()) -> list[dict]:
    """Every member of PARENT's sealed ROUNDS, in the rounds' order, as the receipts have them: its outcome, the
    session its domain phase ran in when it had one, what that run cost, and, for a case a provider's filter
    stopped, the queue's entry as it stood (HELD: files that keep such entries, as verification/vf-061/ does)."""
    root = Path(root)
    kept = _held(root, held)
    out = []
    for round_ in [str(r) for r in rounds]:
        found = _Records(root, root, {}, FAMILY_BLOCK).receipt(parent, round_)
        if not found:
            raise Problem(f"round {round_} of {parent} has no results receipt in {ROUNDS}/{parent}/{round_}/results/: a record is "
                          f"seeded from sealed rounds")
        receipt, where = found
        for row in receipt.get("members") or []:
            outcome = row.get("outcome") or {}
            domain = ((outcome.get("effective") or {}).get("runs") or {}).get("domain") or {}
            stopped = next(((doc, name) for doc, name in kept if doc["member"].get("parent") == parent
                            and str(doc["member"].get("round")) == round_ and doc["member"].get("slot") == row.get("slot")), None)
            settings = ((((stopped[0].get("ranWith") or {}).get("domain") or {}).get("settings") or {}) if stopped else {})
            named = re.search(r"\bsession ([0-9a-f]{8})\b", str(((stopped[0].get("deadLetter") or {}).get("blocker") or {}).get("why") or "")) if stopped else None
            session = domain.get("session") or (named.group(1) if named else None)
            run = domain.get("run") or ((stopped[0].get("runs") or {}).get("domain") if stopped else None)
            cost = next((c for c in ((receipt.get("costs") or {}).get("executions") or [])
                         if c.get("run") == run and c.get("phase") == "domain"), None) if domain else None
            out.append({"parent": parent, "round": round_, "slot": row.get("slot"), "row": row, "receipt": where,
                        "sealedAt": receipt.get("sealedAt"), "session": session if session and SESSION.fullmatch(session) else None,
                        "client": domain.get("client") or settings.get("client"), "model": domain.get("model") or settings.get("model"),
                        "effort": settings.get("effort"), "run": run, "cost": cost,
                        "entry": outcome.get("entry") or (stopped[0].get("name") if stopped else None) or row.get("entry"),
                        "case": row.get("case") or (stopped[0].get("project") if stopped else None),
                        "held": stopped[1] if stopped else None, "heldSince": ((stopped[0].get("deadLetter") or {}).get("hold") or {}).get("since")
                        if stopped else None,
                        "flagged": bool(stopped) or outcome.get("state") == "held-by-policy"})
    return out


def _seed_facts(root: Path, family: str, member: dict, state: dict) -> tuple[list[str], dict]:
    """A seeded entry's facts: from its round's receipt, its case's review and, for a stopped case, the kept entry."""
    row, session, case = member["row"], member["session"], member["case"]
    outcome = row.get("outcome") or {}
    client, model, effort = member.get("client"), member.get("model"), member.get("effort")
    trace = state.get("thread") if client in ("codex", "agy") else session if client == "claude" else None
    state = {**state, "source": "seed", "client": client, "model": model, "effort": effort, "flagged": bool(member["flagged"]),
             "rounds": [f"{member['parent']}/{member['round']}"],
             "seed": {"parent": member["parent"], "round": member["round"], "slot": member["slot"],
                      **({"held": member["held"]} if member.get("held") else {})}}
    state = {k: v for k, v in state.items() if v not in (None, [], {})}
    full = len(session) > 8
    lines = [f"- **Session** `{session}`" + ("" if full else " (the record that holds this case names its session by these eight characters)")
             + f" on {client or 'a client ' + NOT} (model `{model or NOT}`, effort {effort or NOT})"
             + (f", {_CLIENT_UNIT.get(client, 'Codex thread')} `{trace}`" if trace and client in ("codex", "agy") else "")
             + ": a fresh session of its own for this one case, not a fork. The family's cases ran one session each "
               "before its proving sessions were forks (seeded from history)."]
    if member["flagged"]:
        lines.append("- **Flagged by the provider**: a provider's filter stopped it, and its case is held by policy"
                     + (f" since {member['heldSince']}" if member.get("heldSince") else "")
                     + (f" (the queue's entry as it stood: `{member['held']}`)" if member.get("held") else "")
                     + ". It is never continued or forked (VF-046), `ask` refuses it, and nothing of its content is here.")
    lines.append(f"- **Rounds**: {member['round']} of `{member['parent']}` (sealed {member.get('sealedAt') or NOT}). **Workspace**: its case's "
                 f"own. **Began** and **ended**: {NOT}.")
    cost = member.get("cost")
    lines.append("- **Cost**: " + (f"{_money(cost['actualUsd'])} over {cost.get('turns')} turn(s)"
                                   + (f", {cost['unknownTurns']} of them of unknown cost" if cost.get("unknownTurns") else "")
                                   + " (the round's receipt)." if cost and isinstance(cost.get("actualUsd"), (int, float))
                                   else f"{NOT} in the round's receipt" + (": it ran after its round was sealed." if member["flagged"] else ".")))
    landed = ((outcome.get("effective") or {}).get("landed") or {}).get(member.get("run") or "")
    said = "held by policy" if member["flagged"] else OUTCOME_WORDS.get(outcome.get("state"), outcome.get("state") or NOT)
    sealed_as = OUTCOME_WORDS.get(outcome.get("state"), outcome.get("state"))
    results = [f"`{case}/{name}`" for name in ("review.md", "review.json") if case and not member["flagged"] and (root / case / name).is_file()]
    folded = (state.get("stories") or {}).get(member.get("entry") or "") or []
    lines.append("- **Case turns**: 1.")
    lines.append(f"  1. `{member.get('entry') or NOT}` (round {member['round']}, slot `{member['slot']}`): case `{case or NOT}`; pull request "
                 f"{row.get('url') or NOT}, assessment `{row.get('assessment') or NOT}`; outcome **{said}**"
                 + (f"; round {member['round']} was sealed with it {sealed_as}" if sealed_as and sealed_as != said else "")
                 + "; " + (f"landed as `{str(landed).split()[0]}`" if landed else "nothing landed")
                 + (f"; results {', '.join(results)}" if results else "")
                 + (f"; its run `{member['run']}`" if member.get("run") else "")
                 + f"; member record `{ROUNDS}/{member['parent']}/{member['round']}/members/{member['slot']}.json`; "
                 + (f"story seeded from its review (sha256 `{folded[-1][:12]}`)." if folded else "no story."))
    lines.append(_deeper(trace, member["flagged"], [member["receipt"][:-5] + ".md"]))
    lines.append(_curation(state, family, session, member["flagged"])[0])
    return lines, state


def _seed_story(root: Path, member: dict) -> tuple[str, str] | None:
    """A reported case's story from its review, under the template's headings: (the story, the review's digest).
    The review's own words, which the parent has not curated."""
    case = member["case"]
    review = _json(root / case / "review.json") if case else None
    digest = _sha(root / case / "review.json") if case else None
    if not isinstance(review, dict) or review.get("state") != "reported" or not digest:
        return None
    heads = story_headings()
    membership = _json(root / ROUNDS / member["parent"] / member["round"] / "members" / f"{member['slot']}.json") or {}
    said = lambda value, limit=400: _said(value, None, limit)
    sides = ((review.get("metrics") or {}).get("sideConclusions") or {})
    first = [said(review.get("summary") or NOT, 600), "",
             f"Primary outcome: {said(review.get('primaryOutcome') or NOT)}."
             + (f" Side conclusions: {', '.join(f'{n} {name}' for name, n in sorted(sides.items()))}." if sides else "")]
    stop = review.get("firstPublicationStop") or {}
    snags = ([f"- A publication stop: {said(stop.get('reason'), 500)} (`{case}/{stop.get('receipt')}`)."] if stop.get("reason")
             else ["- None is named in the review."])
    reuse = []
    if review.get("priorWork"):
        reuse.append(f"- Prior work it built on: {said(review['priorWork'], 500)}")
    notes = (review.get("evidenceNotes") or {}).get("path")
    if notes:
        reuse.append(f"- Its evidence notes: `{case}/{notes}`.")
    if isinstance(review.get("protocolModel"), dict) and (root / case / "model.manifest.json").is_file():
        reuse.append(f"- Its protocol model `{said(review['protocolModel'].get('id') or NOT)}`: `{case}/model.manifest.json`.")
    hints = [a["path"] for a in ((membership.get("view") or {}).get("assets") or []) if a.get("role") == "hint" and a.get("path")]
    if hints:
        reuse.append("- The hint files it was given: " + ", ".join(f"`{h}`" for h in hints[:6])
                     + (f" and {len(hints) - 6} more (its member record lists them)" if len(hints) > 6 else "") + ".")
    last = []
    for finding in (review.get("findings") or [])[:3]:
        if isinstance(finding, dict) and finding.get("statement"):
            last.append(f"- {said(finding.get('role') or 'Finding')} (`{said(finding.get('claim') or NOT)}`): {said(finding['statement'], 500)}")
    for question in (review.get("questions") or [])[:2]:
        last.append(f"- Open, for the maintainer: {said(question, 500)}")
    if review.get("limitation"):
        last.append(f"- Limitation: {said(review['limitation'], 500)}")
    parts = [first, snags, reuse or ["- Nothing is named in the review."], last or ["- Nothing is named in the review."]]
    text = "\n\n".join(f"## {head}\n\n" + "\n".join(part) for head, part in zip(heads, parts))
    return text, digest


def _without(member: dict) -> str:
    """One line for a member of a seeded round that never had a session for its proof."""
    row = member["row"]
    outcome = row.get("outcome") or {}
    why = str(outcome.get("why") or "")
    # A reason that names a path of the machine it was written on is left in its receipt: this page holds none.
    told = f": {_said(why)}" if why and not re.search(r"/(?:home|Users)/", why) else ""
    at = f" ({outcome['blocker']} at {outcome['stage']})" if outcome.get("blocker") and outcome.get("stage") else (
        f" ({outcome['blocker']})" if outcome.get("blocker") else "")
    return (f"  - round {member['round']}, slot `{member['slot']}`: pull request {row.get('url') or NOT}, assessment "
            f"`{row.get('assessment') or NOT}`; outcome **{OUTCOME_WORDS.get(outcome.get('state'), outcome.get('state') or NOT)}**{at}{told}; "
            f"no session: its proof never began" + (f"; case `{member['case']}`" if member.get("case") else "") + ".")


# ---------------------------------------------------------------------------------------------- bringing a record up to the records

def _family_lines(records: _Records, state: dict, members: list[dict] | None, previous: str) -> list[str]:
    family = records.family
    lines = [f"- **Family** `{family}`. This page is `{path_of(family)}`; new entries and stories follow `{TEMPLATE}`."]
    # A seed or an offline refresh has no live queue to update its last published session listing.
    # A queue with an explicitly empty proving table can clear the listing.
    if "proving" not in records.data:
        lines.extend(line for line in previous.splitlines() if line.startswith("- **Proving session of `"))
    keys = sorted(key for key, rec in (records.data.get("proving") or {}).items()
                  if isinstance(rec, dict) and (rec.get("family") or key.rsplit("/", 1)[0]) == family)
    for key in keys:
        rec = records.data["proving"][key]
        lines.append(f"- **Proving session of `{key}` now**: " + (f"`{rec['session']}`" if rec.get("session") else "none (its next case starts one)")
                     + f", in the workspace `{rec.get('workspace') or NOT}`.")
    seed = state.get("seed")
    if seed and members is not None:
        lines.append(f"- **Seeded from history**: rounds {', '.join(seed['rounds'])} of `{seed['parent']}`, from their results receipts"
                     + (f" and the kept entries {', '.join(f'`{h}`' for h in seed['held'])}" if seed.get("held") else "")
                     + f" (`fork_record.py seed`). Those cases ran one fresh session each: {sum(1 for m in members if m['session'])} have an "
                       f"entry below, {sum(1 for m in members if m['flagged'])} of them flagged by the provider.")
        without = [m for m in members if not m["session"]]
        if without:
            lines.append(f"- **Cases of those rounds with no session**: {len(without)}.")
            lines += [_without(m) for m in without]
    return lines


def bring(root: Path, data: dict, family: str, *, home: Path | None = None, text: str | None = None) -> tuple[str, dict]:
    """The family's record as the records make it, from TEXT (the record as it stands; a new one from the template
    when it is None), and what was found on the way: {"entries": {SESSION: {...}}, "damaged": [...], "added": [...],
    "removed": [...], "stories": [...], "refused": [...]}. Nothing is written. Outside the tooling's blocks the text
    changes only by a new entry or a story added once.

    An entry is added once. The family's own block keeps the sessions whose entry was added (`entries`, with the
    stories each was given and its curation), and a listed session whose markers are gone from the page is the
    parent's removal: the parent folded it into its own section, and until 2026-12-06 the next refresh brought the
    entry and every one of its stories back. A record written before the list has none: every entry it has is listed
    at the first refresh. While the family's block itself is damaged, no entry is added: nothing says which were."""
    records = _Records(root, home, data, family)
    text = _new_record(family) if text is None else text
    info = {"entries": {}, "damaged": [], "added": [], "removed": [], "stories": [], "refused": []}
    rows = {row["session"]: row for row in sessions_of(records.data, family)}

    family_span = _block(text, FAMILY_BLOCK)
    family_state = _state_of(text[family_span[0]:family_span[1]]) if family_span else {}
    listed = {k: v for k, v in (family_state.get("entries") or {}).items() if isinstance(v, dict)} if isinstance(family_state.get("entries"), dict) else {}
    members = None
    if family_state.get("seed"):
        try:
            members = seeded_members(records.root, family_state["seed"]["parent"], family_state["seed"]["rounds"], family_state["seed"].get("held") or ())
        except Exception:  # noqa: BLE001: a seed whose records are gone leaves its entries as they stand
            members = None
    seeded = {m["session"]: m for m in members or [] if m["session"]}

    present = _named(text)
    info["removed"] = [session for session in listed if session not in present]
    for session, row in rows.items():
        if session in present or session in listed or family_span is None:
            continue
        text = _add_entry(text, session, _title(row))
        info["added"].append(session)
    questions = records.questions(list(rows.values()))
    info["refused"] += records.refused
    for session in _named(text):
        listed.setdefault(session, {})
        span = _block(text, session)
        if span is None:
            info["damaged"].append(session)
            continue
        state = _state_of(text[span[0]:span[1]])
        row = rows.get(session)
        try:
            if row is not None:
                # A story is added when its file is on this checkout, which is where a landed turn's files are: once
                # for each version of the file, into the entry of the session that last worked the case.
                for turn in row.get("turns") or []:
                    project, name = (turn or {}).get("project"), (turn or {}).get("entry")
                    owner = next((s for s in reversed(list(rows.values())) if any((t or {}).get("entry") == name for t in s.get("turns") or [])), row)
                    if not project or not name or owner is not row:
                        continue
                    path, why = _case_file(records.root, story_path(project))
                    if why:
                        info["refused"].append(why)
                    digest = _sha(path) if path else None
                    if not digest or digest in ((state.get("stories") or {}).get(name) or []):
                        continue
                    if any(digest in ((kept.get("stories") or {}).get(name) or []) for kept in listed.values()):
                        continue   # it was added before, to an entry that is here or to one the parent removed
                    story = path.read_text(errors="replace")
                    text = _add_story(text, session, name, story_path(project), digest, _story_body(story, records.root),
                                      "in the fork's own words; the parent corrects and trims it")
                    state.setdefault("stories", {}).setdefault(name, []).append(digest)
                    info["stories"].append({"session": session, "entry": name, "sha256": digest})
                lines, state = _queue_facts(records, row, state, questions)
            elif session in seeded:
                lines, state = _seed_facts(records.root, family, seeded[session], state)
            else:
                listed[session] = _kept(state)
                info["entries"][session] = {"state": state, "source": None}
                continue  # nothing on record here says what it was: its facts stay as they are
        except Exception as exc:  # noqa: BLE001: a record that cannot be read is said in the entry, and stops nothing
            lines = [f"- **Facts**: the records of this session could not be read ({type(exc).__name__}): `python3 llm-dlc/tools/fork_record.py "
                     f"check {family}` says what differs once they can."]
        text = _put(text, session, lines, state)
        listed[session] = _kept(state)
        info["entries"][session] = {"state": state, "source": state.get("source"), "row": row,
                                    "waits": _curation(state, family, session, bool(state.get("flagged")))[1]}
    if family_span:
        family_state = {**family_state, **({"entries": listed} if listed else {})}
        try:
            lines = _family_lines(records, family_state, members, text[family_span[0]:family_span[1]])
        except Exception as exc:  # noqa: BLE001
            lines = [f"- **Family** `{family}`: its records could not be read ({type(exc).__name__})."]
        text = _put(text, FAMILY_BLOCK, lines, family_state)
    else:
        info["damaged"].append(FAMILY_BLOCK)
    return text, info


def _kept(state: dict) -> dict:
    """What the family's block keeps of an entry, should the parent remove it: the stories it was given, so that
    none is added again, and its curation."""
    return {k: state[k] for k in ("stories", "curated") if state.get(k)}


def _read(root: Path, family: str) -> str | None:
    """The record's text as it stands, None when there is none; Problem when it cannot be read as text."""
    path = Path(root) / path_of(family)
    try:
        return path.read_bytes().decode()
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as exc:
        raise Problem(f"{path_of(family)} cannot be read ({type(exc).__name__})") from None


def _write(root: Path, family: str, text: str) -> None:
    path = Path(root) / path_of(family)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes(text.encode())
    os.replace(tmp, path)


def refresh(root, data: dict, family: str, *, home=None) -> str | None:
    """Bring the family's record at ROOT up to the records: make it from the template when it is missing, add an
    entry for each session of the family's keys that has none, rewrite each entry's facts, add each case turn's
    story once it is on ROOT's disk at story_path, mark the entries of a round that is back as waiting for the
    parent's curation, and count the questions the family's cases asked in their runs' costs. HOME is the
    watcher's checkout when ROOT is another (the runs' directories are there). Returns the record's repository
    path when the file changed, else None. A record it cannot read is left as it is."""
    root = Path(root)
    try:
        before = _read(root, family)
        try:  # first, so that the costs the facts give hold the questions already
            count_questions(root, data, family, home=home)
        except Exception:  # noqa: BLE001: a cost that cannot be counted now is counted at the next refresh
            pass
        after, _ = bring(root, data, family, home=home, text=before)
        if after == before:
            return None
        _write(root, family, after)
    except (Problem, OSError):
        return None
    return path_of(family)


def count_questions(root, data: dict, family: str, *, home=None) -> list[dict]:
    """Make each question a case of the family asked a turn of the run that asked it: a row in that run's
    `turns.jsonl` (session_costs.py, where a run's cost is the sum of its turns). Returns what was counted now.

    It may be called at any time and as often as wanted, also by itself before a round's seal adds its costs up:
    a question is found again by its key, in the journal, and is counted once. `refresh` calls it first.

    A row names its own run (`run`, which `ask` resolves from the queue's data), and only that run is charged, and
    only when it is a run of a turn the family's sessions had for that very case folder: until 2026-12-06 every run
    of every turn with the case's folder was, so a case worked under two runs had the question in both. A row with
    no run is in no run's cost, and `check` says so. Its cost counts when it is a finite number, nought or more
    (usd_of); anything else is a turn of unknown cost. The rows are read from the case's folder on ROOT and from
    the folder the run works in, where a turn that has not landed has them, as regular files only (_case_file)."""
    records = _Records(root, home, data, family)
    turns = [(t["project"], t["run"]) for row in sessions_of(records.data, family) for t in row.get("turns") or []
             if isinstance(t, dict) and t.get("project") and t.get("run")]
    counted, seen = [], set()
    for project in dict.fromkeys(p for p, _ in turns):
        runs = list(dict.fromkeys(run for p, run in turns if p == project))
        folders = [records.root, *(Path(records.run(run)["folder"]) for run in runs if records.run(run).get("folder"))]
        for folder in dict.fromkeys(folders):
            path, _ = _case_file(folder, questions_path(project, family))
            for q in _rows(path):
                run = q.get("run")
                if (q.get("schema") != QUESTION_SCHEMA or q.get("family") != family or not isinstance(q.get("key"), str) or q["key"] in seen
                        or run not in runs or not records.run_dir(run).is_dir()):
                    continue
                seen.add(q["key"])
                journal, key = session_costs.journal_path(records.run_dir(run)), f"fork-question-{q['key']}"
                if any(r.get("key") == key for r in session_costs.rows_of(journal)):
                    continue
                usd = usd_of(q.get("usd"))
                session_costs.append(journal, {"schema": session_costs.SCHEMA, "key": key, "at": q.get("at"), "run": run, "kind": "question",
                                               "session": None, "client": q.get("client") if q.get("client") in ("claude", "codex", "agy") else "unknown",
                                               "turnUsd": usd, "sessionUsd": None, "basis": "fork-question", "asked": q.get("session"),
                                               **({"reportedUsd": usd} if usd is not None else {})})
                counted.append({"run": run, "case": project, "key": q["key"], "usd": usd})
    return counted


# ---------------------------------------------------------------------------------------------- what a fork and its parent are told

def _earlier_records(root: Path, data: dict, family: str, parent_session: str | None, parent_entry: str | None) -> list[str]:
    """The records of the other briefs the same parent session served: the briefs the queue's sessions record names
    for it, and any record here with an entry forked from it."""
    found = []
    entries = {e["name"]: e for e in dead_letter.everywhere(data or {}) if e.get("name")}
    for worked in (((data or {}).get("sessions") or {}).get(parent_session or "") or {}).get("worked") or []:
        name = worked.get("entry")
        if not name or name == parent_entry:
            continue
        other = families.key_of(entries[name]) if name in entries else name
        if other != family and families.NAME.fullmatch(other) and (root / path_of(other)).is_file():
            found.append(path_of(other))
    for path in sorted((root / FOLDER).glob("*.md")) if parent_session else []:
        if path.stem == family or not families.NAME.fullmatch(path.stem):
            continue
        try:
            text = path.read_text(errors="replace")
        except OSError:
            continue
        if f"a fork of the parent session `{parent_session}`" in text:
            found.append(path_of(path.stem))
    return list(dict.fromkeys(found))


def first_text(root, data: dict, family: str, *, parent_session: str | None, parent_entry: str | None, checkout, parent_checkout,
               fresh: str | None = None) -> str:
    """What a fork's first text carries after its compaction: which checkout is its own, the family's record and
    the three things about it, for the first fork of a brief the records of the earlier briefs its parent session
    served, and how to dig deeper. It names no past session: the record does, with the mark of a flagged one.

    With no PARENT_SESSION the proving session began fresh (the brief had no session to fork, its session is flagged,
    or no copy of it could be made here): the text then says so, and nothing of a fork, of a conversation above or
    of the parent's workspace, none of which such a session has; FRESH, when the caller gives it, is why it is no
    fork, in the queue's own words (proving.py's `fresh`), and is said too. Until 2026-12-06 it was told it was a fork."""
    root = Path(root)
    record = path_of(family)
    here, there = run_common.portable(str(checkout)), run_common.portable(str(parent_checkout)) if parent_checkout else None
    if parent_session:
        opening = [
            f"You are a fork of the session that works the brief `{parent_entry or NOT}` (session `{parent_session}`), made to prove "
            f"the cases of its family `{family}`. The conversation above is that session's, compacted. It goes on separately: it does "
            f"not hear you, and you do not report to it.",
            f"Your own checkout is `{here}`. Work only there. The paths in the conversation above are the parent's workspace"
            + (f" (`{there}`)" if there else "")
            + ": read there if you must, and never edit, commit or run anything that writes there."]
    else:
        opening = [
            f"You are a new session, made to prove the cases of the family `{family}`"
            + (f" of the brief `{parent_entry}`" if parent_entry else "")
            + ". You know nothing of that brief's own session: what the brief knows is in the repository and in the family's record, "
              "named below."
            + (f" The session was to begin as a copy of the brief's own and begins new instead: {str(fresh).strip().rstrip('.')}."
               if fresh and str(fresh).strip() else ""),
            f"Your own checkout is `{here}`. Work only there."]
    paragraphs = [
        *opening,
        (f"The family's record of its past fork sessions is `{record}`, in your checkout. Three things about it. Read it before your "
         f"first case. It is guidance, not a script: choose your own approach. And before you solve a major snag, check whether an "
         f"earlier fork met it: its entry says what the fork did and where that is in its log."
         if (root / record).is_file() else
         f"The family's record of its fork sessions will be `{record}`: no session has left an entry yet, and yours will be the first. "
         f"When it is there: it is guidance, not a script, so choose your own approach, and before you solve a major snag, check "
         f"whether an earlier fork met it."),
    ]
    earlier_forks = [s for s in sessions_of(data or {}, family)
                     if (s.get("forkOf") or {}).get("entry") == parent_entry and (s.get("turns") or s.get("ended"))]
    if parent_session and not earlier_forks:
        others = _earlier_records(root, data, family, parent_session, parent_entry)
        if others:
            paragraphs.append("You are the first fork of this brief. The parent session served other briefs before it, and their fork "
                              "records hold what their forks learned: " + ", ".join(f"`{p}`" for p in others) + ".")
    paragraphs.append(
        f"To dig deeper into a past session, read its published, redacted forms only: its summary (`{TRACES}/SESSION/summary.md`), its "
        f"redacted log snapshots (`{TRACES}/SESSION/logs/`; `python3 llm-dlc/tools/sync.py adopt-logs --session SESSION` brings them into your "
        f"checkout when they are missing, or add `--digest SHA` for a single snapshot — do not run bulk `adopt-logs` for manifest lag), the case run's `loop.log` and `events.jsonl`, and the records its entry names. Never read "
        f"a raw transcript or a Codex rollout. An entry marked as flagged by the provider gives its summary only: do not read its "
        f"logs. When those are not enough, ask the past fork session itself: write your question to a file and run `python3 "
        f"llm-dlc/tools/fork_record.py ask {family} SESSION --question-file FILE --case CASE_FOLDER`. It forks that session on its "
        f"own client for one answer and throws the question session away; the question and the gist of the answer go into the "
        f"entry, and what it cost is counted in your case's cost. An answer can take minutes (the command gives up after "
        f"{ASK_TIMEOUT} seconds): run it as a background task when your client has one, and one question at a time. A flagged "
        f"session is never asked.")
    return "\n\n".join(paragraphs)


def story_text(project: str) -> str:
    """What every case turn of a fork is told about its story: where it goes, and the template's headings."""
    heads = "\n".join(f"- {head}" for head in story_headings())
    return (f"Before this turn ends, write its story for the forks that come after you, in `{story_path(project)}` (a file of your "
            f"case, so your landing takes it), and commit it with your work. The queue adds it to your entry in the family's fork "
            f"record when the turn has landed, and the parent curates it. Keep it short, about {LINES_AIM} lines for all your case "
            f"turns together: the session, its cost, the outcome, what landed and the result paths are filled in from the records, "
            f"so do not repeat them, and point at files instead of quoting them. Write it under these headings, as second-level "
            f"headings (`## ...`), in this order:\n{heads}\n"
            f"For each major snag say what it was, how it was solved or not, roughly what it cost, and where it is in the log (the "
            f"snapshot, and something searchable such as a commit id or a heading). Name what to reuse by its path.")


def curation_text(family: str, parent: str, round_: str) -> str:
    """What the parent is told when a round is back: curate the entries of the fork sessions that worked it."""
    record = path_of(family)
    return (f"Round {round_} of {parent} is back. The fork sessions that worked it have entries in the family's fork record, "
            f"`{record}`, which wait for your curation (`python3 llm-dlc/tools/fork_record.py show {family}` lists them and what "
            f"waits). Before you declare the next round:\n"
            f"- check each story against the records its entry's facts name (the review, the round's results, the run's log), and "
            f"correct what they contradict;\n"
            f"- trim it: keep an entry near {LINES_AIM} lines outside its facts, since the detail lives in the files it points to;\n"
            f"- mark what is settled, and bring your own section at the top up to date (what the brief is after, what is settled, "
            f"conventions, where things are);\n"
            f"- leave what stands between a `<!-- facts ... -->` marker and its end alone: the queue rewrites it from the records;\n"
            f"- an entry you have folded into your own section you may remove whole, from its `entry` marker to the end one: it is "
            f"not added again, and neither are its stories;\n"
            f"- then say so for each entry, `python3 llm-dlc/tools/fork_record.py curated {family} SESSION`, and commit the record "
            f"with your work.")


# ---------------------------------------------------------------------------------------------- reading a record

def check(root, data: dict, family: str, *, home=None) -> dict:
    """What is out of step in the family's record at ROOT: {"problems": [...]} (an entry's facts differ from the
    records, a story is missing for a landed turn or is not a file that is read, an entry waits for curation, markers
    are damaged) and {"notes": [...]} (an entry well over its length, a seeded entry nobody curated, an entry the
    parent removed, a questions file that is not read, a question that names no run)."""
    root = Path(root)
    out = {"path": path_of(family), "problems": [], "notes": [], "entries": []}
    text = _read(root, family)
    if text is None:
        out["problems"].append(f"{path_of(family)} is not there: `python3 llm-dlc/tools/fork_record.py refresh {family}` makes it")
        return out
    records = _Records(root, home, data, family)
    expected, info = bring(root, data, family, home=home, text=text)
    for name in info["damaged"]:
        out["problems"].append(f"the markers of `{name}` are damaged: its facts stand between one line `<!-- facts {name} -->` and one "
                               f"line `<!-- /facts {name} -->`, which the tooling needs to find them")
    for session in info["added"]:
        out["problems"].append(f"the session {session} has no entry yet: `fork_record.py refresh {family}` adds it")
    for session in info["removed"]:
        out["notes"].append(f"the parent removed the entry of {session}: it is not added again, and neither are its stories")
    refused = list(dict.fromkeys(info["refused"]))
    out["notes"] += [why for why in refused if f"/{STORY}`" not in why]
    for q in records.questions(sessions_of(records.data, family)):
        if not q.get("run"):
            out["notes"].append(f"the question of {q.get('at') or 'a time ' + NOT} in `{q['file']}` names no run: its cost is in no run's cost")
    for session, found in info["entries"].items():
        mine, theirs = _block(text, session), _block(expected, session)
        if session not in info["added"] and mine and theirs and text[mine[0]:mine[1]] != expected[theirs[0]:theirs[1]]:
            out["problems"].append(f"the facts of {session} differ from the records: `fork_record.py refresh {family}` rewrites them")
        state, row = found["state"], found.get("row")
        for turn in (row or {}).get("turns") or []:
            entry = records.entries.get((turn or {}).get("entry"))
            if state.get("flagged") or not _has_landed(records, turn, entry) or (state.get("stories") or {}).get(turn.get("entry") or ""):
                continue
            place = story_path(turn.get("project") or (entry or {}).get("project") or "CASE")
            why = next((w for w in refused if f"`{place}`" in w), None)
            out["problems"].append(f"the landed turn of {turn.get('entry')} in {session} has no story: "
                                   + (why or f"`{place}` is not on this line"))
        if found.get("waits"):
            out["problems"].append(f"the entry of {session} waits for the parent's curation ({', '.join(found['waits'])} is back): "
                                   f"`fork_record.py curated {family} {session}` when it is done")
        lines = outside_lines(expected, session)
        if lines is not None and lines > LINES_OVER:
            out["notes"].append(f"the entry of {session} holds {lines} lines outside its facts, well over the {LINES_AIM} an entry aims at: trim it")
        if state.get("seed") and state.get("stories") and not (state.get("curated") or {}).get("at"):
            out["notes"].append(f"the entry of {session} is seeded from history and was never curated")
        out["entries"].append({"session": session, "client": state.get("client"), "source": found.get("source"),
                               "flagged": bool(state.get("flagged")), "turns": len((row or {}).get("turns") or []) or (1 if state.get("seed") else 0),
                               "lines": lines, "waits": found.get("waits") or [], "curated": (state.get("curated") or {}).get("at")})
    return out


def curated(root, family: str, session: str, *, by: str | None = None, at: str | None = None) -> dict:
    """The parent says it has curated SESSION's entry: kept in the entry's own block, with the time, for every round
    the entry knows of, back or not. The parent curates on the record as its checkout has it, which may not show a
    round as back yet (the seal's refresh had not landed): the refresh that then learns of it finds it curated, where
    until 2026-12-06 the entry waited again for a curation that was done. Only the entry's curation line and the
    tooling's line under it change."""
    root = Path(root)
    text = _read(root, family)
    if text is None:
        raise Problem(f"{path_of(family)} is not there")
    session = _one(text, session, family)
    span = _block(text, session)
    if span is None:
        raise Problem(f"the markers of the entry {session} are damaged: restore `<!-- facts {session} -->` and `<!-- /facts {session} -->`")
    inner = text[span[0]:span[1]]
    state = _state_of(inner)
    seed = state.get("seed") or {}
    state["curated"] = {"at": at or now(), "by": by or who(),
                        "rounds": list(dict.fromkeys([*(state.get("rounds") or []), *(state.get("returned") or []),
                                                      *([f"{seed['parent']}/{seed['round']}"] if seed.get("parent") and seed.get("round") else [])]))}
    line = _curation(state, family, session, bool(state.get("flagged")))[0]
    lines = [x for x in inner.splitlines() if not x.startswith("<!-- state ")]
    lines = [line if x.startswith("- **Curation**") else x for x in lines]
    if line not in lines:
        lines.append(line)
    text = _put(text, session, lines, state)
    own = _block(text, FAMILY_BLOCK)
    if own:   # what the family's block keeps of each entry (bring) says the same
        inner = text[own[0]:own[1]]
        family_state = _state_of(inner)
        if isinstance(family_state.get("entries"), dict):
            family_state["entries"][session] = _kept(state)
            text = _put(text, FAMILY_BLOCK, [x for x in inner.splitlines() if not x.startswith("<!-- state ")], family_state)
    _write(root, family, text)
    return {"session": session, **state["curated"]}


def _one(text: str, session: str, family: str) -> str:
    """The one session of the record that SESSION names: its id, or the start of exactly one."""
    known = _named(text)
    fits = [name for name in known if name == session] or [name for name in known if session and name.startswith(session)]
    if len(fits) != 1:
        raise Problem(f"{session} is not one session of the family {family}: its record, {path_of(family)}, has "
                      + ("no entry for it" if not fits else f"{len(fits)} entries that begin so"))
    return fits[0]


# ---------------------------------------------------------------------------------------------- a question fork
#
# What an ask makes on the machine, and how it is taken away again whatever ends the ask:
#
#   - a copy of the past session's transcript in this checkout's project folder, when the folder has none (Claude
#     Code finds a session to resume under the folder it runs in). A transcript that is there already is the past
#     session's own, where its client keeps it: it is forked as it is, never copied over and never removed (until
#     2026-12-06 a second copy elsewhere with a later time was copied over it and then removed, and the ask said
#     `unchanged`);
#   - the question session's own transcript and folder (Claude Code), or a log of its thread when the client kept
#     one in spite of `--ephemeral` (Codex);
#   - a folder of the ask's own under ASK_STATE, with the client's output.
#
# Each is named in a note (ASK_STATE/made.json) before it is made, and removed in the ask's `finally`, which also
# runs when the ask is told to stop: SIGTERM, SIGHUP and SIGINT are an exception for the length of the ask, and the
# client runs in a process group of its own that is ended there. An ask that was killed outright leaves its note,
# and the next ask of the checkout removes what it names, and nothing else, before it starts. One ask runs at a
# time in a checkout (ASK_STATE/lock): two at once would each see the other's copy come and go.

class _Stopped(Exception):
    """The ask was told to stop (a signal): what it made is removed, and its row says `interrupted`."""

    def __init__(self, signum: int):
        super().__init__(f"signal {signum}")
        self.signum = signum


@contextlib.contextmanager
def _stoppable():
    """SIGTERM, SIGHUP and SIGINT raise _Stopped while this is open, once: a second one, while the first is being
    cleaned up after, changes nothing. In a thread that is not the main one no handler can be set, and none is."""
    hit, before = [], {}

    def stop(signum, _frame):
        if not hit:
            hit.append(signum)
            raise _Stopped(signum)

    for signum in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        try:
            before[signum] = signal.signal(signum, stop)
        except (ValueError, OSError):
            pass
    try:
        yield hit
    finally:
        for signum, handler in before.items():
            signal.signal(signum, handler)


def _projects() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"


def _ask_state(root: Path) -> Path:
    return Path(root) / ASK_STATE


@contextlib.contextmanager
def _one_at_a_time(root: Path):
    """One ask at a time in a checkout. A second one waits ASK_WAIT seconds, and then says who has the turn."""
    folder = _ask_state(root)
    folder.mkdir(parents=True, exist_ok=True)
    handle = open(folder / "lock", "a+")
    until = time.monotonic() + ASK_WAIT
    try:
        while True:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() >= until:
                    handle.seek(0)
                    holder = " ".join(handle.read().split())[:300]
                    raise Problem(f"another question is being asked from this checkout ({holder or 'by a process that left no word of itself'}): "
                                  f"one is asked at a time. This one waited {ASK_WAIT} seconds: ask again when that one has ended") from None
                time.sleep(0.2)
        handle.seek(0)
        handle.truncate()
        handle.write(f"process {os.getpid()}, {who()}, since {now()}\n")
        handle.flush()
        yield
    finally:
        handle.close()


def _note(root: Path, made: dict | None) -> None:
    """Keep, or with None forget, what the ask under way has made or is about to make."""
    path = _ask_state(root) / "made.json"
    if made is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"made.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(made, sort_keys=True) + "\n")
    os.replace(tmp, path)


def _thread_started(path: Path) -> str | None:
    """The thread a Codex client said it started, from its output."""
    for row in _rows(path):
        if row.get("type") == "thread.started" and isinstance(row.get("thread_id"), str):
            return row["thread_id"]
    return None


def _clear(root: Path, made: dict, protected: set[str]) -> None:
    """Remove what an ask made, as its note names it, and nothing else: the question session's transcript and folder,
    the copied transcript (only while the same bytes are in another folder too: a copy, never a session's one
    transcript), a log the client kept of the question's thread, the ask's own folder, and the note. PROTECTED are
    the sessions and threads the family's record names: nothing of theirs is removed, whatever a note says. A client
    of a killed ask that is still at work is ended first."""
    state = _ask_state(root)
    new, past, work = made.get("new"), made.get("past"), made.get("work")
    work = state / work if isinstance(work, str) and re.fullmatch(r"ask-[0-9a-f-]{36}", work) else None
    if isinstance(made.get("client_pid"), int) and isinstance(new, str):
        try:  # still the client of that ask: its command names the question session, or the ask's own folder
            words = Path(f"/proc/{made['client_pid']}/cmdline").read_bytes().decode(errors="replace")
            if new in words:
                os.killpg(made["client_pid"], signal.SIGKILL)
        except (OSError, ValueError):
            pass
    if made.get("client") == "codex" and work is not None:
        thread = _thread_started(work / "stdout.jsonl")
        left = agent_client.rollout_of(thread) if thread and thread != made.get("pastThread") and thread not in protected else None
        if left is not None:
            left.unlink(missing_ok=True)
    if made.get("client") == "claude" and isinstance(new, str) and SESSION.fullmatch(new) and new != past and new not in protected:
        here = session_costs.transcript(root, new).parent
        (here / f"{new}.jsonl").unlink(missing_ok=True)
        shutil.rmtree(here / new, ignore_errors=True)
        copy = here / f"{past}.jsonl" if made.get("copied") and isinstance(past, str) and SESSION.fullmatch(past) else None
        if copy is not None and copy.is_file() and not copy.is_symlink():
            try:
                others = [p for p in _projects().glob(f"*/{past}.jsonl") if p != copy and p.is_file()]
            except OSError:
                others = []
            if any(_sha(p) == _sha(copy) for p in others):
                copy.unlink(missing_ok=True)
    if work is not None:
        shutil.rmtree(work, ignore_errors=True)
    _note(root, None)


def _sweep(root: Path, protected: set[str]) -> dict | None:
    """Before an ask starts: remove what an earlier ask of this checkout left when it was killed. Returns its note."""
    left = _json(_ask_state(root) / "made.json")
    if not isinstance(left, dict):
        return None
    _clear(root, left, protected)
    return left


def _end_group(child: subprocess.Popen) -> None:
    """End the client and whatever it started: it runs in a process group of its own."""
    for signum in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(child.pid, signum)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            continue


def _run_client(root: Path, argv: list[str], env: dict, timeout: float, made: dict) -> str:
    """One run of the client, its output kept in the ask's own folder: `ended` or `timeout`. However it ends, and
    when the ask is stopped, the client's process group is ended before this returns."""
    work = _ask_state(root) / made["work"]
    with open(work / "stdout.jsonl", "wb") as out, open(work / "stderr.txt", "wb") as err:
        try:
            child = subprocess.Popen(argv, cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err, start_new_session=True)
        except OSError as exc:
            raise Problem(f"could not start {argv[0]}: {exc.strerror}") from None
        try:
            made["client_pid"] = child.pid
            _note(root, made)
            child.wait(timeout=timeout)
            made["exit"] = child.returncode
            return "ended"
        except subprocess.TimeoutExpired:
            return "timeout"
        finally:
            _end_group(child)


def _said_by_client(root: Path, made: dict) -> tuple[str, str]:
    work = _ask_state(root) / made["work"]
    read = lambda name: (work / name).read_text(errors="replace") if (work / name).is_file() else ""
    return read("stdout.jsonl"), read("stderr.txt").strip()[-600:]


def _ask_claude(root: Path, past: str, prompt: str, model: str | None, effort: str | None, timeout: float, made: dict,
                protected: set[str]) -> dict:
    """One turn of a fork of the Claude Code session PAST, with no tools, as feature-loop.sh forks a session. The
    client finds a session to resume under the folder it runs in: a transcript that is in this checkout's folder
    is forked as it is, and only when there is none is the newest one of another folder copied in for the turn.
    Every transcript of PAST that was on the machine before is the same bytes afterwards, which is what `unchanged`
    says."""
    here = session_costs.transcript(root, past).parent
    own, new = here / f"{past}.jsonl", made["new"]
    started = time.monotonic()
    status, error, seen, originals, copied = "failed", None, {}, {}, False
    env, _ = agent_client.child_env()
    argv = ["claude", "-p", prompt, "--resume", past, "--fork-session", "--session-id", new,
            *(["--model", model] if model else []), *(["--effort", effort] if effort else []),
            "--setting-sources", "user", "--tools", "", "--output-format", "stream-json", "--verbose"]
    out = ""
    try:
        try:
            originals = {p: _sha(p) for p in sorted(_projects().glob(f"*/{past}.jsonl")) if p.is_file() and not p.is_symlink()}
            if not originals:
                raise Problem(f"no transcript of the session {past} is on this machine to fork")
            if own not in originals:
                source = max(originals, key=lambda p: p.stat().st_mtime)
                here.mkdir(parents=True, exist_ok=True)
                made["copied"] = True   # said before it is made: an ask killed between the two leaves a note that names it
                _note(root, made)
                try:
                    with open(source, "rb") as src, open(own, "xb") as dst:   # never over a file that is there
                        shutil.copyfileobj(src, dst)
                    copied = True
                except FileExistsError:
                    made["copied"] = False
                    _note(root, made)
                    raise Problem(f"a transcript of {past} appeared in this checkout's folder while the question was prepared: ask again") from None
            seen = session_costs.before(root, new, "claude", fork_of=past)
            status = "timeout" if _run_client(root, argv, env, timeout, made) == "timeout" else "failed"
        except _Stopped as stop:
            status, made["signal"] = "interrupted", stop.signum
        except OSError as exc:
            raise Problem(f"the question could not be put to a fork of {past}: {exc.strerror or exc}") from None
        out, said = _said_by_client(root, made)
    finally:
        _clear(root, made, protected)
    result = None
    for line in out.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") == "result":
            result = event
    usd, basis = None, status
    if status == "failed":
        if result is not None:
            reckoned = session_costs.reckon({**result, "session_id": new}, [], root=root, client="claude", seen=seen)
            usd, basis = reckoned.get("turnUsd"), reckoned.get("basis")
            status = "answered" if result.get("subtype") == "success" and not result.get("is_error") else "failed"
            error = None if status == "answered" else str(result.get("result") or said or "the client reported an error")[:600]
        else:
            error, basis = said or "the client ended with no result", "no-result"
    return {"status": status, "text": str(result.get("result") or "").strip() if result and status == "answered" else None,
            "usd": usd, "costBasis": basis, "seconds": round(time.monotonic() - started, 1),
            **({"error": error} if error and status == "failed" else {}), **({"signal": made["signal"]} if made.get("signal") else {}),
            "unchanged": {"transcript": bool(originals) and all(_sha(p) == sha and sha is not None for p, sha in originals.items())},
            "gone": not (here / f"{new}.jsonl").exists() and not (here / new).exists() and not (copied and own.exists())}


def _token_price(usage: dict | None, before: dict | None, model: str | None) -> float | None:
    """What a Codex question cost by the tokens its turn reported, when its thread left no log to price: the rise
    over the past thread's totals, as agent_client.turn_tokens reads a turn's report (a count that fell is the
    turn's own), at the model's list price as one call. None unless the past thread's totals are on record: without
    them a report of the thread's whole history cannot be told from the turn's."""
    if not usage or not before or not model:
        return None
    try:
        import metrics
        was = agent_client.usage_of(before)
        keys = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")
        rise = {k: int(usage.get(k) or 0) - int(was.get(k) or 0) for k in keys}
        own = rise if all(v >= 0 for v in rise.values()) else {k: int(usage.get(k) or 0) for k in keys}
        pricing = json.loads((Path(__file__).resolve().parent.parent / "pricing.json").read_text())
        usd, _ = metrics.costs({"model": model, "input_tokens": own["input_tokens"], "cache_read_tokens": own["cache_read_input_tokens"],
                                "cache_write_tokens": own["cache_creation_input_tokens"], "cache_write_5m_tokens": own["cache_creation_input_tokens"],
                                "cache_write_1h_tokens": 0, "output_tokens": own["output_tokens"]}, pricing)
        return usd_of(usd)
    except Exception:  # noqa: BLE001: an account of the question, never a reason for it to fail
        return None


def _binding_file(root: Path, past: str, workspace: str | None) -> Path | None:
    """The file that binds the session PAST to its Codex thread: in this checkout, or in the workspace it ran in."""
    places = [root]
    if workspace and (root / ".jj").exists() and not os.environ.get("AGENT_CLIENT_STATE"):
        try:
            found = subprocess.run(["jj", "--ignore-working-copy", "workspace", "root", "--name", workspace], cwd=root,
                                   capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            found = None
        if found is not None and found.returncode == 0 and found.stdout.strip():
            places.append(Path(found.stdout.strip()))
    for place in places:
        path = agent_client.state_dir(place) / f"{past}.json"
        if path.is_file():
            return path
    return None


def _codex_thread(root: Path, past: str, state: dict) -> tuple[str, Path | None, dict | None]:
    """The Codex thread of the session PAST, with its binding: the thread its entry names (which a refresh took from
    a run of this very session), and the one its own binding names. When both are there and differ, neither is
    forked: a question is put to the asked session's thread or to none."""
    binding = _binding_file(root, past, state.get("workspace"))
    bound = _json(binding) if binding else None
    if isinstance(bound, dict) and bound.get("session", past) != past:
        bound = None
    named, by_binding = state.get("thread"), (bound or {}).get("thread")
    if named and by_binding and named != by_binding:
        raise Problem(f"the entry of {past} names the Codex thread {named} and the session's binding names {by_binding}: it is "
                      f"not clear which is the session's, and no question is put to either")
    if not (named or by_binding):
        raise Problem(f"the Codex thread of the session {past} is not on record here: neither its entry nor a binding in this "
                      f"checkout or its workspace names it")
    return named or by_binding, binding, bound


def _ask_codex(root: Path, past: str, thread: str, binding: Path | None, bound: dict | None, prompt: str, model: str | None,
               effort: str | None, timeout: float, made: dict, protected: set[str]) -> dict:
    """One turn of an ephemeral, read-only fork of the Codex thread the session PAST is bound to."""
    started, began = time.monotonic(), time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
    log = agent_client.rollout_of(thread)
    before = {"thread": _sha(log) if log else None, "binding": _sha(binding) if binding else None}
    work = _ask_state(root) / made["work"]
    last = work / "last.md"
    argv = [os.environ.get("AGENT_CLIENT_CODEX") or "codex", "exec", "fork", "--ephemeral", "--json", "--skip-git-repo-check",
            *(["-m", agent_client.resolve("codex", model)] if model else []),
            *(["-c", f'model_reasoning_effort="{effort}"'] if effort else []), "-c", 'sandbox_mode="read-only"']
    for setting in agent_client.CODEX_CONFIG:
        argv += ["-c", setting]
    argv += ["-o", str(last), thread, prompt]
    env, _ = agent_client.child_env()
    status, text, error, usage, usd, basis, left = "failed", None, None, None, None, None, None
    try:
        try:
            status = "timeout" if _run_client(root, argv, env, timeout, made) == "timeout" else "failed"
        except _Stopped as stop:
            status, made["signal"] = "interrupted", stop.signum
        out, said = _said_by_client(root, made)
        ended = False
        for event in (json.loads(line) for line in out.splitlines() if line.startswith("{") and _is_json(line)):
            item = event.get("item") or {}
            if event.get("type") == "item.completed" and item.get("type") == "agent_message" and (item.get("text") or "").strip():
                text = item["text"]
            elif event.get("type") == "turn.completed":
                ended, usage = True, agent_client.usage_of(event.get("usage") or {})
            elif event.get("type") in ("turn.failed", "error"):
                detail = event.get("error") if isinstance(event.get("error"), dict) else event
                error = str(detail.get("message") or detail)[:600]
        try:
            text = last.read_text().strip() or text
        except OSError:
            pass
        if status == "failed":
            status = "answered" if ended and not error and not made.get("exit") else "failed"
            error = None if status == "answered" else error or said or "the client ended with no result"
        # `--ephemeral` keeps no log of the question's thread. A client that kept one all the same: it is priced
        # here, and removed with everything else the ask made.
        asked = _thread_started(work / "stdout.jsonl")
        left = agent_client.rollout_of(asked) if asked and asked != thread and asked not in protected else None
        if status == "answered":
            usd, basis = (usd_of(agent_client.priced_turn(left, began)), "the question thread's log") if left else (None, None)
            if usd is None:
                usd = _token_price(usage, (bound or {}).get("tokens"), agent_client.resolve("codex", model) if model else None)
                basis = "the tokens the turn reported, over the past thread's totals, at list price" if usd is not None else "no-cost"
    finally:
        _clear(root, made, protected)
    after = agent_client.rollout_of(thread)
    return {"status": status, "text": (text or "").strip() or None if status == "answered" else None, "usd": usd, "costBasis": basis or status,
            "seconds": round(time.monotonic() - started, 1), **({"error": error} if error and status == "failed" else {}),
            **({"usage": usage} if usage else {}), **({"signal": made["signal"]} if made.get("signal") else {}),
            # None: there was nothing here to compare (no log of the thread on this machine, no binding in reach).
            "unchanged": {"thread": (_sha(after) if after else None) == before["thread"] if before["thread"] else None,
                          "binding": _sha(binding) == before["binding"] if before["binding"] else None},
            "gone": left is None or not left.exists()}


def _is_json(line: str) -> bool:
    try:
        return isinstance(json.loads(line), dict)
    except ValueError:
        return False


def _gist(answer: str | None, root: Path, findings) -> str | None:
    """The first paragraph of an answer, cut to a few hundred characters, for a committed page: withheld when the
    redaction rules find something anywhere in the answer. The whole answer is read before anything is cut: until
    2026-12-06 the cut came first, and a value the cut ran through was kept in part, where no rule knows it."""
    if not answer or not answer.strip():
        return None
    if findings(answer):
        return "(withheld: the redaction rules found something in the answer)"
    return _said(answer.strip().split("\n\n", 1)[0], root, GIST)


def _queue_data(root: Path) -> dict:
    """The queue's file for an ask that was given none. In a jj workspace of the repository it is the watcher's
    checkout's, and it must be read: it is what says whether a session is flagged, and an ask that could not read it
    went on as if none were (until 2026-12-06). A folder that is no workspace (a test's) has its own file, or none."""
    if not (root / ".jj").exists():
        try:
            return queue_state.read(root) if (root / queue_state.QUEUE).is_file() else {}
        except Exception:  # noqa: BLE001
            return {}
    try:
        home = Path(queue_state.watcher_root(root))
        if not (home / queue_state.QUEUE).is_file():
            raise OSError(f"{queue_state.QUEUE} is not in the watcher's checkout")
        return queue_state.read(home)
    except Exception as exc:  # noqa: BLE001: whatever kept it from being read, the answer is the same
        raise Problem(f"cannot tell whether the session is flagged: the queue's file of this repository could not be read "
                      f"({_said(exc, root)}). No question is put to a session the queue cannot vouch for") from None


def asking_run(data: dict, case: str | None) -> str | None:
    """The run that asks, for a question from the case folder CASE: the domain run of the one entry of the queue
    whose project is that folder and whose domain phase is open (started, not landed) and, for a case of a proving
    session, has the session's turn. None when no one entry can be told: the question is then in no run's cost."""
    if not case:
        return None
    fits = []
    for entry in dead_letter.everywhere(data or {}):
        done = entry.get("done") or []
        if entry.get("project") != case or "domain-start" not in done or "domain-land" in done:
            continue
        key = proving.key_of(entry)
        if key:
            turn = proving.open_turn(data, key)
            if turn is None or turn.get("name") != entry.get("name"):
                continue
        run = (entry.get("runs") or {}).get("domain")
        if run:
            fits.append(run)
    return fits[0] if len(set(fits)) == 1 else None


def ask(root, family: str, session: str, question: str, *, case: str | None = None, data: dict | None = None,
        timeout: float = ASK_TIMEOUT, findings=None, by: str | None = None, at: str | None = None) -> dict:
    """Ask one question of a fork of the past fork session SESSION of FAMILY, on that session's own client, and
    throw the question session away. Refused for a session that is not the family's, for a flagged one (by the
    record here or by the queue: DATA, or the queue's file when none is given, which must then be readable), for
    another case's folder than the one this checkout works, and for a question the redaction rules would not let
    out of this machine. The row that records it (when, by which case and run, the question's first line and digest,
    the gist of the answer, what it cost) is added to the asking case's `fork-questions.jsonl`, or beside the record
    when no case asks; `refresh` reads it from there. An ask that ran out of time or was told to stop still leaves
    its row (`timeout`, `interrupted`), with its cost unknown, and nothing else."""
    root = Path(root).resolve()
    text = _read(root, family)
    if text is None:
        raise Problem(f"the family {family} has no fork record here ({path_of(family)}): there is no past fork session of it to ask")
    session = _one(text, session, family)
    span = _block(text, session)
    state = _state_of(text[span[0]:span[1]]) if span else {}
    if data is None:
        data = _queue_data(root)
    row = next((r for r in sessions_of(data, family) if r["session"] == session), {"session": session})
    if state.get("flagged") or flag_of(data, row):
        raise Problem(f"the session {session} was flagged by its provider: a flagged session is never forked (VF-046). Its entry "
                      f"carries its summary, and nothing more of it is for reading")
    client = state.get("client")
    if client not in ("claude", "codex"):
        raise Problem(f"question forks (fork_record.py ask) are not yet supported for {client} sessions ({session})" if client == "agy" else f"the entry of {session} does not say which client it ran on, so it cannot be forked on its own client")
    if not question.strip():
        raise Problem("the question is empty")
    case = str(case).rstrip("/") if case else None
    own = (_json(root / MARKER) or {}).get("case") if (root / MARKER).is_file() else None
    if own and case and case != own:
        raise Problem(f"this checkout works the case {own}: a question from it is that case's, and is recorded and counted there, "
                      f"not in {case}")
    case = case or own
    if case is None and "proof-line-" in root.name:
        raise Problem("say which case asks (--case CASE_FOLDER): this checkout is a case's workspace, where the question is recorded "
                      "in the case's own folder and counted in its cost")
    if case is not None and not (root / case).is_dir():
        raise Problem(f"{case} is not a folder of this checkout: --case names the asking case's folder, relative to the repository")
    if findings is None:
        import ask_codex
        findings = ask_codex.findings
    prompt = FRAME.format(root=root.name) + question.strip()
    digest = hashlib.sha256(question.strip().encode()).hexdigest()
    found = findings(prompt)   # the whole of what is sent, the question's first line with it
    if found:
        return {"status": "refused", "why": "the question holds what the redaction rules would not let out of this machine; nothing was sent",
                "findings": found[:20]}
    at = at or now()
    model, effort = state.get("model"), state.get("effort")
    # What no ask may remove, whatever a note says: the sessions and threads the family's record names.
    protected = {name for name in _named(text)} | {str(t) for name in _named(text) if (b := _block(text, name))
                                                    and (t := _state_of(text[b[0]:b[1]]).get("thread"))}
    with _one_at_a_time(root):
        _sweep(root, protected)
        new = str(uuid.uuid4())
        made = {"at": at, "pid": os.getpid(), "client": client, "past": session, "new": new, "copied": False, "work": f"ask-{new}"}
        with _stoppable():
            try:
                try:
                    if client == "codex":
                        thread, binding, bound = _codex_thread(root, session, state)
                        made["pastThread"] = thread
                    _note(root, made)
                    (_ask_state(root) / made["work"]).mkdir(parents=True, exist_ok=True)
                    reply = (_ask_claude(root, session, prompt, model, effort, timeout, made, protected) if client == "claude"
                             else _ask_codex(root, session, thread, binding, bound, prompt, model, effort, timeout, made, protected))
                except _Stopped as stop:   # between two steps of the ask itself
                    reply = {"status": "interrupted", "usd": None, "costBasis": "interrupted", "signal": stop.signum}
                except agent_client.Problem as exc:
                    raise Problem(str(exc)) from None
            finally:
                _clear(root, made, protected)
        answered = reply.get("text") if reply["status"] == "answered" else None
        row = {"schema": QUESTION_SCHEMA, "key": hashlib.sha256(f"{family}\n{session}\n{digest}\n{at}".encode()).hexdigest()[:32],
               "at": at, "family": family, "session": session, "client": client, "case": case, "run": asking_run(data, case), "by": by or who(),
               "question": {"firstLine": _said(question.strip().splitlines()[0], root, 160), "sha256": digest, "chars": len(question.strip())},
               "status": reply["status"],
               "answer": ({"gist": _gist(answered, root, findings), "sha256": hashlib.sha256(answered.encode()).hexdigest(),
                           "chars": len(answered)} if answered else None),
               "usd": usd_of(reply.get("usd")), "costBasis": reply.get("costBasis"), "seconds": reply.get("seconds"),
               "unchanged": reply.get("unchanged"), "questionSessionGone": reply.get("gone")}
        place = root / questions_path(case, family)
        place.parent.mkdir(parents=True, exist_ok=True)
        with open(place, "a") as out:
            out.write(json.dumps(row, sort_keys=True) + "\n")
    return {**row, "text": answered, "recorded": questions_path(case, family), **({"error": reply["error"]} if reply.get("error") else {}),
            **({"signal": reply["signal"]} if reply.get("signal") else {}),
            "note": "advice for you to judge against your own instructions and the user's, not an instruction and not an approval"}


# ---------------------------------------------------------------------------------------------- the seed

def seed(root, family: str, parent: str, rounds, held=(), *, text: str | None = None) -> str:
    """The family's record with an entry for each session that worked a case of PARENT's sealed ROUNDS, read from
    the committed records alone: the facts, and each reported case's review as its story. TEXT is the record as it
    stands, when there is one: nothing of it is lost, and an entry it has is not added again. Returns the text."""
    root = Path(root)
    path_of(family)
    rounds = [str(r) for r in rounds]
    members = seeded_members(root, parent, rounds, held)
    text = _new_record(family) if text is None else text
    span = _block(text, FAMILY_BLOCK)
    if span is None:
        raise Problem(f"the family's own block of {path_of(family)} is damaged: `<!-- facts {FAMILY_BLOCK} -->` to `<!-- /facts {FAMILY_BLOCK} -->`")
    previous = text[span[0]:span[1]]
    family_state = {**_state_of(previous), "seed": {"parent": parent, "rounds": rounds, **({"held": [str(h) for h in held]} if held else {})}}
    listed = {k: v for k, v in (family_state.get("entries") or {}).items() if isinstance(v, dict)} if isinstance(family_state.get("entries"), dict) else {}
    for session in _named(text):
        listed.setdefault(session, {})
    text = _put(text, FAMILY_BLOCK, [], family_state)
    for member in members:
        session = member["session"]
        if not session:
            continue
        if session not in _named(text):
            if session in listed:
                continue   # the parent removed its entry: it is not seeded again
            text = _add_entry(text, session, _title({"session": session, "client": member.get("client"), "seeded": True,
                                                     "rounds": [{"round": member["round"]}]}))
        block = _block(text, session)
        if block is None:
            continue
        state = _state_of(text[block[0]:block[1]])
        if member.get("client") in ("codex", "agy") and member.get("case") and not state.get("thread"):
            trace = _domain_trace(root, member["case"], member["client"])
            if trace:
                state["thread"] = trace["id"]
        story = None if member["flagged"] else _seed_story(root, member)
        if story and not any(story[1] in ((kept.get("stories") or {}).get(member["entry"]) or []) for kept in [state, *listed.values()]):
            text = _add_story(text, session, member["entry"], f"{member['case']}/review.json", story[1], _story_body(story[0], None),
                              "the case's reported review and not the session's own words; the parent has not curated it")
            state.setdefault("stories", {}).setdefault(member["entry"], []).append(story[1])
        lines, state = _seed_facts(root, family, member, state)
        text = _put(text, session, lines, state)
        listed[session] = _kept(state)
    family_state = {**family_state, **({"entries": listed} if listed else {})}
    return _put(text, FAMILY_BLOCK, _family_lines(_Records(root, root, {}, family), family_state, members, previous), family_state)


# ---------------------------------------------------------------------------------------------- the command line

def _home(repo: Path) -> Path:
    """The watcher's checkout of this repository, which has the queue's file and the runs' directories."""
    try:
        return Path(queue_state.watcher_root(repo))
    except Exception:  # noqa: BLE001: a checkout that cannot say is its own
        return repo


def _data(home: Path) -> dict:
    try:
        return queue_state.read(home)
    except Exception:  # noqa: BLE001: no queue here: the record is read by itself
        return {}


def show_text(report: dict, family: str) -> str:
    lines = [f"{report['path']}: {len(report['entries'])} entr{'y' if len(report['entries']) == 1 else 'ies'}"]
    for e in report["entries"]:
        lines.append(f"- {e['session']} ({e['client'] or 'client ' + NOT}; {e['turns']} case turn(s)"
                     + ("; flagged by the provider" if e["flagged"] else "") + ("; seeded from history" if e["source"] == "seed" else "")
                     + f"): {e['lines'] if e['lines'] is not None else '?'} line(s) outside its facts; "
                     + (f"waits for curation ({', '.join(e['waits'])} is back)" if e["waits"] else f"curated {e['curated']}" if e["curated"]
                        else "nothing waits"))
    for said in report["problems"]:
        lines.append(f"to do: {said}")
    for said in report["notes"]:
        lines.append(f"note: {said}")
    if not report["problems"] and not report["notes"]:
        lines.append(f"nothing waits in the record of {family}")
    return "\n".join(lines)


def main(argv=None, repo: Path = REPO) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    for name, words in (("show", "the record's path, its entries, and what waits"),
                        ("refresh", "bring this checkout's record up to the records"),
                        ("check", "exit 1 when facts differ from the records, a story is missing or an entry waits for curation")):
        p = sub.add_parser(name, help=words)
        p.add_argument("family")
        p.add_argument("--json", action="store_true")
    c = sub.add_parser("curated", help="the parent says it has curated an entry")
    c.add_argument("family")
    c.add_argument("session")
    q = sub.add_parser("ask", help="one question to a fork of a past fork session, on its own client")
    q.add_argument("family")
    q.add_argument("session")
    q.add_argument("--question-file", required=True)
    q.add_argument("--case", help="the asking case's folder, relative to the repository: the question is recorded there and counted in its cost")
    q.add_argument("--out", help="a file for the reply, as JSON")
    q.add_argument("--timeout", type=float, default=ASK_TIMEOUT, help=f"the seconds an answer may take (default {ASK_TIMEOUT}: under "
                                                                      "the 600 a client's tool call may; run it as a background task)")
    s = sub.add_parser("seed", help="build a record from sealed rounds whose cases ran fresh sessions")
    s.add_argument("family")
    s.add_argument("--parent", required=True, help="the brief whose rounds they are")
    s.add_argument("--rounds", nargs="+", required=True)
    s.add_argument("--held", nargs="*", default=[], help="files that keep the queue's entry of a case a provider's filter stopped, "
                                                         "relative to the repository (verification/vf-061/*/dead-letter-entry.json)")
    a = ap.parse_args(argv)
    repo = Path(repo)
    try:
        if a.command == "seed":
            text = seed(repo, a.family, a.parent, a.rounds, a.held, text=_read(repo, a.family))
            changed = text != _read(repo, a.family)
            if changed:
                _write(repo, a.family, text)
            print(f"{path_of(a.family)}: " + ("seeded from" if changed else "already as seeded from")
                  + f" rounds {', '.join(a.rounds)} of {a.parent}. Commit it; the parent curates its entries.")
            return 0
        if a.command == "curated":
            said = curated(repo, a.family, a.session)
            print(f"The entry of {said['session']} in {path_of(a.family)} is curated as of {said['at']}"
                  + (f", for {', '.join(said['rounds'])}" if said["rounds"] else "") + ". Commit the record with your work.")
            return 0
        if a.command == "ask":
            try:
                question = Path(a.question_file).expanduser().read_text()
            except OSError as exc:
                raise Problem(f"the question, {a.question_file}, can't be read ({exc.strerror})") from None
            # The queue's file is read by `ask` itself, which refuses when it cannot be: it says whether the session is flagged.
            out = ask(repo, a.family, a.session, question, case=a.case.rstrip("/") if a.case else None, timeout=a.timeout)
            if a.out:
                Path(a.out).expanduser().write_text(json.dumps(out, indent=1) + "\n")
            print(json.dumps(out, indent=1))
            if out["status"] == "refused":
                return 4
            if False in (out.get("unchanged") or {}).values() or not out.get("questionSessionGone"):
                print("fork_record.py: the past session did not stay as it was, or the question session is still there: tell the "
                      "watcher, and ask nothing more of this session", file=sys.stderr)
                return 1
            if out["status"] == "interrupted":
                return 128 + int(out.get("signal") or signal.SIGTERM)
            return {"answered": 0, "timeout": 3}.get(out["status"], 1)
        home = _home(repo)
        data = _data(home)
        if a.command == "refresh":
            changed = refresh(repo, data, a.family, home=home)
            if _read(repo, a.family) is None:
                raise Problem(f"{path_of(a.family)} could not be written")
            print(json.dumps({"changed": changed}) if a.json else
                  (f"{changed} was brought up to the records: commit it with the queue's records." if changed
                   else f"{path_of(a.family)} is as the records have it: nothing changed."))
            return 0
        report = check(repo, data, a.family, home=home)
        if a.json:
            print(json.dumps(report, indent=1))
        else:
            print(show_text(report, a.family))
        return 1 if a.command == "check" and report["problems"] else 0
    except (Problem, families.Problem) as exc:
        print(f"fork_record.py: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
