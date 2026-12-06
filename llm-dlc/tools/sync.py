#!/usr/bin/env python3
"""Publish Claude Code session traces for this repo.

Layout (llm-dlc/specification.md has the full spec, llm-dlc/README.md the procedure):

  llm-dlc/index.json                                 checked in: one row per session, for lookups
  llm-dlc/traces/README.md                           checked in: every session added up (llm-dlc/traces-readme-template.md)
  llm-dlc/traces/<session-id>/manifest.json          checked in: stats, log pointer, commits
  llm-dlc/traces/<session-id>/summary.md             checked in: readable summary (llm-dlc/summary-template.md)
  llm-dlc/traces/<session-id>/metrics.json           checked in: tables for charts (metrics.py); the row for each
                                                     model and tool call is built on demand (sync.py events)
  llm-dlc/traces/<session-id>/runs/<record>.md       checked in: a feature-loop.sh run of the session, redacted
  llm-dlc/traces/metrics.json                        checked in: those tables added up over all sessions
  llm-dlc/traces/loops.json, loops.md                checked in: the loops added up by category, loop, run, cycle
                                                     and item, as data and as a page (loop_stats.py)
  llm-dlc/traces/<session-id>/logs/<sha256>.jsonl.gz gitignored: immutable redacted log snapshots
  llm-dlc/decisions/<name>.md                        checked in: a parallel run's decisions, rendered from its
                                                     record <name>.jsonl (decisions.py, which writes the record)

Public URL of a log: https://terminalvalue.net/raw-traces/<session-id>/<sha256>.jsonl.gz

Identifiers:
  session   the Claude Code session UUID
  log       sha256 of the *uncompressed* redacted JSONL; a snapshot file never changes
  commit    each change made in a session carries the trailer
              LLM-Trace: <session-id> sha256:<log-sha256>
            and the manifest lists those changes (jj change id, git SHA once immutable). Commits made before
            2026-11-21 also carry two links above it, which every reader still takes:
              LLM-Trace-Summary: <repo URL>/blob/main/llm-dlc/traces/<session-id>/summary.md
              LLM-Trace-Log: https://terminalvalue.net/raw-traces/<session-id>/<sha256>.jsonl.gz

Commands:
  sync.py hook                  Claude Code Stop/SessionEnd hook: Langfuse only, leaves the repo alone
  sync.py hook-commit           Claude Code PostToolUse hook: traces a plain `jj commit` or `git commit`
  sync.py trace [REV]           what a commit's LLM-Trace lines resolve to now: the session, its summary, and its
                                log, public, withdrawn or pending and where it waits
  sync.py events SESSION [--to FILE]
                                the row for each model call and tool call of a session, which its metrics.json
                                names by digest and does not hold: built again from the log, and compared
  sync.py sync [--all | ID...] [--full]
                                snapshot sessions of this repo from ~/.claude/projects: those named, or
                                else those whose transcript, commits, note or files changed since they
                                were last synced (--all: every one); only what a transcript gained since
                                the last sync is redacted, --full redacts it all and trusts no cache;
                                in the default workspace, also publishes the loops' run records (runs/)
  sync.py commit -m MSG [-m ..] finish @ with trailers matching its manifest (alias: jj trace-commit);
                                each -m is one paragraph, as in git; then runs `check` on the result,
                                counting its notes, and fails if it finds an error
  sync.py regenerate            after a merge: rewrite index.json, traces/README.md, traces/metrics.json,
                                traces/loops.json, traces/loops.md, README.md's index table and the decision
                                views from the session files and decision records, which settles their
                                conflicts; lists any other conflict and exits 1 if one is left. It also
                                takes from the repository's other workspaces the logs of the merged sessions
                                that are stored only there (adopt-logs)
  sync.py standing [SESSION ROLE... | --end SESSION]
                                the standing sessions: ones meant to stay open for days in a role (the advisor,
                                a queue's watcher), which README.md's table lists apart, under their roles. With
                                a session and a role, record it; --end returns it to the ordinary rows. The
                                change is to llm-dlc/standing-sessions.json; commit it as any change
  sync.py adopt-logs [--json] [--local]
                                a checked answer for every log a manifest names: stored here and sound, taken
                                (from the private archive by its digest, then from the workspace that stores
                                it), published, withdrawn or missing; a damaged file here is set aside; and each
                                unpublished trace line whose log no manifest lists, with who holds its binding
                                and its bytes. Exits 1 when bytes are missing or a binding is listed nowhere
  sync.py upload                upload logs that commits point at to the CDN, verify, record URLs
  sync.py push [JJ PUSH ARGS]   record outstanding traces in a last commit, upload, check, then `jj git push`,
                                moving any --bookmark to it, once the revision to push is shown to hold
                                exactly the checked files and uploaded logs; leaves @ empty (alias: jj trace-push).
                                It first requires a passed default test run covering @- (lib/tools/
                                default_run.py gate --run: one is run inline when none is recorded);
                                --skip-tests REASON is the user's word to push without
  sync.py checkpoint --rev REV [--dry-run]
                                put one committed revision on origin's `develop`, forward only, for others to
                                read while work goes on: it reads no working copy, runs no test, uploads no
                                log and waits for nothing; it refuses if what the push would expose holds a
                                conflict, a raw payload, a credential or an undecided redaction decision
                                (checkpoint.py). --bootstrap creates `develop` where origin's `main` is
  sync.py release --rev REV [--dry-run]
                                move origin's `main` forward to exactly that commit of `develop`, and record the
                                promotion in an annotated alpha tag on it (`promotion-alpha/<commit>`), in one
                                atomic update that only goes through if `main` is where it was (promotion.py).
                                Nothing is committed on top and nothing merged back: the logs the commits name
                                are published from the bytes already sealed, the originals and the default run
                                are accounted for as `promote` does, and a small receipt in the tag names the
                                inventory. It reads no working copy and changes no workspace. `show [REV]`
                                prints the record of the promotion that made REV `main`, whichever writer made
                                it; `pilot` the measurements; `render` brings a checkout's pages up to what is
                                on record, as an ordinary change. --skip-tests REASON is the user's alone
  sync.py release rehearse --rev REV [--base REV] [--keep]
                                the whole promotion of REV on stand-ins it makes (rehearsal.py): a bare
                                repository for the remote, a clean clone on this checkout's commit, folders for
                                the CDN and the private store, a copy of this machine's facts. Nothing real is
                                written; what the stand-ins hold afterwards is checked and reported
  sync.py release facts [--restore] [--json]
                                the facts a promotion reads (bindings, publications), as the private archive
                                holds them in sealed batches beside this machine's files; --restore adds what
                                the files lack, after the state folder was lost or on a machine that takes over
  sync.py promote --inventory (--rev REV [--base REV] | --of PROMOTION) [--json]
                                the release inventory of a range (promotion.py): what Git says a promotion of REV
                                must account for (commits, trace lines, jobs) and what holds each (a recorded
                                publication or binding, a custody receipt, or what an older record only claims);
                                --of compares it with what a promotion already made recorded. Changes nothing
  sync.py promote --rev REV [--dry-run]
                                move origin's `main` forward to a commit of `develop`: the commits between
                                them are frozen, their logs uploaded and their originals accounted for in a
                                candidate workspace of its own, the record is a commit on top, the default
                                run must cover that tree, and `main` moves only if it is still where the
                                promotion found it (promote.py). --dry-run prints the review view and what
                                would block; --skip-tests REASON is the user's alone
  sync.py check [--remote] [--full]
                                verify hashes, trailers and redaction (--remote: re-download uploads);
                                a log already scanned under these rules is not scanned again, --full
                                scans every one (LLM_TRACES_FULL=1 does that for sync, check and push)
  sync.py scan [--all | ID...] [--full]
                                preview a publish: what the redactor changed and what it left to judge;
                                a session named by ID is scanned whatever its age. Like review and
                                stamp, it redacts only what a transcript gained since its last sync and
                                does not rescan what check scanned; --full does all of it again
  sync.py unpublish SID SHA [--reason TEXT]
                                delete one log from R2 and purge it from the CDN cache (for leaks);
                                with a reason, record the log as withdrawn in the manifest
  sync.py review [--full]       list what `check` would flag, masked, with an id for each finding, and the
                                values of review kinds that stand redacted in logs not uploaded yet
                                (`redacted`: the id is the one in the marker)
  sync.py review show ID        where one finding occurs, masked
  sync.py review --checkpoint REV
                                the values a checkpoint of REV is refused for that the remote does not
                                already hold, masked, with path and blob, and the refusals no acceptance clears
  sync.py review accept ID... [--checkpoint REV] --reason TEXT
                                record findings as false positives; a person at a terminal only
  sync.py allow                 the allow list: values a person approved, which stay in a log as found, and
                                proposals for one
  sync.py allow propose ID... --reason TEXT [--no-commit]
                                propose a redacted value of a review kind for the allow list, by the id in
                                its marker (an agent may; optional, for a log's readability: nothing waits
                                for it); commits the proposal (--no-commit leaves it in @)
  sync.py allow approve [ID...] approve proposals, all or those named; a person at a terminal only;
                                commits the decision (--no-commit leaves it in @). The value stays in
                                every log made afterwards, and is put back in a log not uploaded yet when
                                that log is sealed again before its upload
  sync.py allow rekey [--dry-run] [--no-commit] | --copy PATH
                                name the list's entries under this machine's key in place of the plain
                                hash of their value; a person at a terminal only, anyone with --dry-run
                                or on a copy; says which proposals it could not rename
  sync.py allow add VALUE --kind KIND --reason TEXT [--no-commit]
                                allow a value before it is found; a person at a terminal only
  sync.py allow drop ID...      remove entries, proposed or approved
  sync.py allow vouch           say that the decisions `check` finds no record of were a person's;
                                a person at a terminal only
  sync.py delegate [status | request --run NAME | on CODE [--fresh] | off]
                                a person lets one run's watcher take routine redaction decisions, and takes
                                that back (delegation.py); off unless a person turned it on
  sync.py delegate approve ID... --evidence KIND:DETAIL --reason TEXT
                                the designated watcher approves proposals whose origin the command can check
  sync.py delegate withhold SESSION SHA256 --reason TEXT   (a person: sync.py review withhold ...)
                                keep a log that is not uploaded out of publication for good (private-only)
  sync.py delegate mask ID... --reason TEXT                (a person: sync.py review mask ...)
                                add a value to this machine's redactions; withhold the unpublished logs with it
  sync.py review escalate ID... --reason TEXT [--contained TEXT]
                                one masked record for a person to decide; `review close ID --reason TEXT` ends it
  sync.py decisions [--at REV]  the decisions in the allow list and the reviewed findings that no person is
                                recorded as having taken, here or in a commit (status 1 when there is one)
  sync.py stamp [--full]        after a change to redaction_rules.py: rescan everything, then
                                record the rules as applied, so older files aren't scanned again;
                                open errors refuse it, and nothing is proposed for the allow list
  sync.py stamp --equivalent    keep the last stamp's date for rules that give the same results as
                                the stamped ones at @- on every transcript, log and published file
  sync.py init                  per-clone jj config (file size limit, trace-push alias)
  sync.py perf [N] [COMMAND]    where the last N commands' time went: phases, bytes, cache hits,
                                subprocesses, network requests (LLM_TRACES_PERF=1 prints each as it ends)
  sync.py langfuse SID[:live]... | --all | --pending
                                send one or more sessions' finished turns to Langfuse by hand (commit and sync never do;
                                the Stop hook does at the end of each turn); --pending lists the sessions
                                with turns to send, --all sends them (tools/langfuse-loop.sh waits for more)

A change whose message carries an In-The-Loop-Runtime trailer was contributed from a released copy on a
user's machine, where nothing was traced (runtime mode, retired on 2026-11-27: llm-dlc/retired.md). No
session of this repository made it, and it is never stamped.

Standard library only. The hook never fails a session; errors go to
~/.local/state/llm-traces/hook.log.
"""
from __future__ import annotations

import base64
import contextlib
import gzip
import hashlib
import hmac
import json
import os
import re
import shutil
import signal
import socket
import string
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import zlib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import decisions  # llm-dlc/tools/decisions.py
import detections  # llm-dlc/tools/detections.py: what a scan found, by the content's digest, for the whole machine
import codex_rollout  # llm-dlc/tools/codex_rollout.py: Codex sessions, read as Claude Code transcripts
import loop_stats  # llm-dlc/tools/loop_stats.py
import metrics  # llm-dlc/tools/metrics.py
import redaction_rules  # llm-dlc/tools/redaction_rules.py
import redactor  # llm-dlc/tools/redactor.py: what decides a cached result
import transfers  # llm-dlc/tools/transfers.py: the host's one transfer budget, which admits every request below
from measure import perf  # llm-dlc/tools/measure.py
from redactor import LocalCache, _mask, atomic_write, decoded, decompress, gz_digest, prefix_digests, sha256
from redaction_rules import MARKER_ID, NEVER_REVIEWED, REDACTION_POLICY, REVIEW_PATTERNS, older_than_stamp, unkeyed_id

REPO = Path(__file__).resolve().parents[2]
CHANGES = REPO / "llm-dlc"
TRACES = CHANGES / "traces"
# The checkout this file is in and its traces, whatever a test points REPO and TRACES at: what no test may write
# (kept_from_tests) and whose working copy no test snapshots (jj).
OWN_REPO, OWN_TRACES = REPO, TRACES
# Set by the test runner for every test it starts (lib/tools/test_costs.py, tier_runs).
UNDER_TEST = "ITL_UNDER_TEST"
# Where older commits keep their manifests: before the changes/ layout, then before llm-dlc/.
LEGACY_TRACES = ("traces", "changes/traces")
INDEX = CHANGES / "index.json"
# The standing sessions: ones meant to stay open for days in a role (the advisor, a queue's watcher), which the
# README lists apart from the ordinary rows, under their roles (VF-074). Written by `sync.py standing`.
STANDING = CHANGES / "standing-sessions.json"
CHANGES_README = CHANGES / "README.md"
SUMMARY_TEMPLATE = CHANGES / "summary-template.md"
SESSION_NOTES = CHANGES / "session-notes"
LOOP_SUMMARIES = CHANGES / "loop-summaries"  # feature-loop.sh's run records: gitignored, published redacted (runs/)
TRACES_README = TRACES / "README.md"
TRACES_README_TEMPLATE = CHANGES / "traces-readme-template.md"
METRICS_ROLLUP = TRACES / "metrics.json"
PRICING = CHANGES / "pricing.json"
DECISIONS = CHANGES / "decisions"  # parallel runs' decision records and their views (decisions.py)
INDEX_SCHEMA = "llm-trace-index/v1"
LANGFUSE_ENV = CHANGES / "infra" / "langfuse" / ".env"
STATE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "llm-traces"
EXTRA_REDACTIONS = Path.home() / ".config" / "llm-traces" / "redact.txt"
# Cloudflare API token with Zone:Read and Cache Purge on the CDN zone; only `unpublish` uses it.
PURGE_TOKEN = Path.home() / ".config" / "llm-traces" / "cloudflare-token"
# An R2 API token for the llm-traces bucket (Object Read & Write): account_id=, access_key_id= and
# secret_access_key= lines. With it, puts and deletes go to R2's S3 API (R2Client); without it, wrangler.
R2_CREDENTIALS = Path.home() / ".config" / "llm-traces" / "r2-credentials"
# Where the private archive of original outputs keeps its R2 tokens (llm-dlc/tools/artifacts.py): secrets of this
# machine like the one above, so the redactor removes them from every log.
ORIGINALS_CREDENTIALS = Path.home() / ".config" / "in-the-loop"
SCHEMA = "llm-trace-manifest/v1"
# Wrangler keeps its OAuth tokens here; the spec forbids printing them, redaction removes them anyway.
WRANGLER_CONFIGS = (Path.home() / ".config" / ".wrangler" / "config" / "default.toml",
                    Path.home() / ".wrangler" / "config" / "default.toml")
# Published logs (SHA-256 prefixes) whose findings a person reviewed and left up, so `check` does
# not raise them again. Listed by hash, not by policy: when a new policy flags other published
# logs, nobody has reviewed those yet, and they should warn. See the specification's history note.
ACCEPTED_LOGS = frozenset({
    "2315687ce7e9", "2ed48e0ccf0e", "3f9d33960b46", "4e5d02bfeb4c", "5026337d0f66", "5ec7a7c2be3b", "7fe45409baf7",
    "9aa1dc1182d6", "9b6989b99898", "ad2f8907be5d", "c57cac191c00", "d0d9da508c7a", "dbfac310a6e0",
})
# False positives a person has reviewed. An entry covers one kind and one exact value, so it survives
# new log snapshots and a different value still warns.
REVIEWED = CHANGES / "reviewed-findings.json"
REVIEWED_SCHEMA = "llm-trace-reviewed/v1"
CONFIRMATION = "false positive"
# The allow list: false positives named by their value, so that a person can read the list and add
# to it without a scan. An agent proposes an entry by finding id, and the value stays out of the
# file until a person approves it at a terminal. Only kinds the redactor leaves in the logs can be
# listed: a value it removes would be published by the list itself.
ALLOWLIST = CHANGES / "allowlist.json"
ALLOWLIST_SCHEMA = "llm-trace-allowlist/v1"
ALLOWABLE_KINDS = frozenset(kind for kind, _, _ in REVIEW_PATTERNS)
# Real values of the findings the last scan saw, by id, so that proposing and approving need no
# rescan. Local to this machine and never printed to an agent.
FINDINGS_CACHE = STATE / "finding-values.json"
TRAILER = "LLM-Trace"
TRAILER_RE =re.compile(rf"^{TRAILER}: (\S+)(?: sha256:([0-9a-f]{{64}}))?\s*$", re.M)
LINK_TRAILERS = ("LLM-Trace-Summary", "LLM-Trace-Log")  # convenience links next to LLM-Trace
DEFAULT_BRANCH = "main"        # summary links point at the published copy on this branch
# Hooks inherit the PATH Claude Code started with, which may predate ~/.local/bin.
JJ = shutil.which("jj") or str(Path.home() / ".local" / "bin" / "jj")
MAX_ATTR = 64 * 1024           # truncate large tool outputs sent to Langfuse
LIVE_SECONDS = 600             # a transcript written this recently may have an unfinished turn
EDIT_TOOLS = {"Edit", "Write", "NotebookEdit", "MultiEdit", "apply_patch"}  # apply_patch: Codex
# Logs are served from R2 by the Worker in llm-dlc/infra/cdn; the URL path is the object key.
CDN_BASE = "https://terminalvalue.net"
CDN_BUCKET = "llm-traces"
CDN_DIR = CHANGES / "infra" / "cdn"
NODE = shutil.which("node") or str(Path.home() / ".local" / "bin" / "node")
WRANGLER = CDN_DIR / "node_modules" / "wrangler" / "bin" / "wrangler.js"  # pinned in llm-dlc/infra/cdn/package.json
UPLOADS = STATE / "uploads.json"  # the upload record (UploadRecord)
UPLOAD_JOBS = 4                # logs a push handles at once (LLM_TRACES_UPLOAD_JOBS)
PUT_JOBS = 1                   # of them, wrangler puts at once (LLM_TRACES_PUT_JOBS); see upload_jobs
PERF_LOG = STATE / "perf.jsonl"  # one record per command: where its time went (`sync.py perf`)
PERF_LOG_LINES = 2000          # kept when the file is trimmed
# Snapshots are named by their uncompressed content, so the level changes only the .gz bytes of
# new snapshots, never an identifier, and stored ones are never rewritten. On a 79 MB log (Nov 3
# 2026): level 9, Python's default, 1.66 s and 16.9% of the size; 6, 1.25 s and 17.0%; 3, 0.49 s and
# 20.2%; 1, 0.42 s and 21.9%. Decompression takes 0.2 s at any level.
GZIP_LEVEL = 6


def format_perf(record: dict) -> str:
    lines = [f"{record['command']} at {record['at']}: {record['wall']:.1f} s wall, {record['cpu']:.1f} s CPU, "
             f"{record['child_cpu']:.1f} s in subprocesses"]
    for path, p in sorted(record["phases"].items(), key=lambda kv: -kv[1]["wall"]):
        lines.append(f"  {p['wall']:8.2f} s wall {p['cpu']:8.2f} s cpu {p['child_cpu']:7.2f} s sub  ×{p['calls']:<4} {path}")
    for key, n in record["counters"].items():
        lines.append(f"  {n:>14,} {key}" if isinstance(n, int) else f"  {n:>14,.3f} {key}")
    return "\n".join(lines)


def save_perf(command: str) -> dict:
    """Append this command's record to PERF_LOG, trimmed to its last PERF_LOG_LINES lines now and then."""
    record = perf.record(command)
    try:
        STATE.mkdir(parents=True, exist_ok=True)
        with open(PERF_LOG, "a") as f:
            f.write(json.dumps(record) + "\n")
        if PERF_LOG.stat().st_size > 4 * 1024 * 1024:
            kept = PERF_LOG.read_text().splitlines()[-PERF_LOG_LINES:]
            atomic_write(PERF_LOG, "\n".join(kept) + "\n")
    except OSError:
        pass  # measurements only
    if os.environ.get("LLM_TRACES_PERF"):
        print(format_perf(record), file=sys.stderr)
    return record


def cmd_perf(args: list[str]) -> int:
    """The last N command records (default 5), or those of one command: `perf [N] [COMMAND]`."""
    n = int(args[0]) if args and args[0].isdigit() else 5
    command = next((a for a in args if not a.isdigit()), None)
    try:
        records = [json.loads(line) for line in PERF_LOG.read_text().splitlines() if line.strip()]
    except (OSError, ValueError):
        records = []
    records = [r for r in records if command in (None, r["command"])][-n:]
    print("\n\n".join(format_perf(r) for r in records) or "no measurements yet")
    return 0


def _cmd(*args: str) -> str:
    perf.count(f"subprocess {Path(args[0]).name}")
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=10, cwd=REPO).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def read_env(path: Path) -> dict[str, str]:
    env = {}
    if path.exists():
        for line in path.read_text().splitlines():
            m = re.match(r"^([A-Z0-9_]+)=(.*)$", line.strip())
            if m:
                env[m[1]] = m[2].strip().strip('"')
    return env


def read_r2_credentials(path: Path | None = None) -> dict[str, str]:
    """The key=value lines of the R2 token file (R2_CREDENTIALS), keys lowercased; {} without it."""
    out = {}
    path = path or R2_CREDENTIALS
    if path.exists():
        for line in path.read_text().splitlines():
            k, sep, v = line.strip().partition("=")
            if sep and not k.startswith("#"):
                out[k.strip().lower()] = v.strip().strip('"')
    return out


def _hostnames() -> set[str]:
    names = {socket.gethostname()}
    try:
        names.add(Path("/etc/hostname").read_text().strip())
    except OSError:
        pass
    names = {n.split(".")[0] for n in names if n}
    return {n for n in names if len(n) >= 4 and n.lower() not in ("localhost",)}


def rotating_literals() -> list[str]:
    """The protected literals that change by themselves: wrangler's OAuth tokens, which wrangler replaces whenever a
    command of it finds the access token expired (an hour after the last refresh), whoever runs that command and for
    whichever project. They are redacted like every other secret (personal_literals). They are named apart because
    every cached redaction, scan and check is filed under the literal set (Redactor.fingerprint), so a refresh makes
    the next command in each workspace sync and check every session again (literals_note says so when it happens)."""
    found = []
    for cfg in WRANGLER_CONFIGS:
        try:
            found += re.findall(r'^(?:oauth_token|refresh_token)\s*=\s*"([^"]+)"', cfg.read_text(), re.M)
        except OSError:
            pass
    return found


def home_literals() -> list[tuple[str, str]]:
    """This machine's home directory in the two forms a text holds it, each with what is written in its place: the
    path (`~`) and the path with every other character a dash, as a client names a project's folder
    (`-home-user`). The redactor's kind `home` is these two (personal_literals), and so are the forms a commit
    message is refused for (home_named) and a line of the queue's records is an error for (record_home_lines);
    run_common.portable and jobs/setup.py's portable write the same replacements."""
    home = str(Path.home())
    return [(home, "~"), (re.sub(r"[^A-Za-z0-9]", "-", home), "-home-user")]


def home_named(text: str) -> int:
    """How many times TEXT names this machine's home directory, in either form, as the redactor reads it: wherever
    one of the two literals stands, also inside another name (a folder that begins like the home, an option that
    ends like its dashed form). The redactor's literals have no boundary, and the check after a commit reads the
    manifest's copy of the message with them, so a narrower count here would let through what that check then
    raises as an error. home_in_other_names says how many of the count are such names."""
    return sum(text.count(literal) for literal, _ in home_literals())


def home_in_other_names(text: str) -> int:
    """How many of home_named's count are not the home itself: the path where another name goes on after it
    (`/home/annette` for the home `/home/ann`) or where it stands inside a longer path, and the dashed form where
    it does not begin a client's folder name (`go-home-annual`). They are refused and redacted like the home, and
    whoever is refused is told that they are there."""
    (path, _), (dashed, _) = home_literals()
    whole = (len(re.findall(rf"(?<![A-Za-z0-9_.\-]){re.escape(path)}(?![A-Za-z0-9_\-]|\.[A-Za-z0-9_])", text))
             + len(re.findall(rf"(?<![A-Za-z0-9_\-]){re.escape(dashed)}(?![A-Za-z0-9_])", text)))
    return home_named(text) - whole


def without_home(text: str) -> str:
    """TEXT with each of the two forms written as the redactor writes it (`~`, `-home-user`)."""
    for literal, shown in home_literals():
        text = text.replace(literal, shown)
    return text


def personal_literals() -> tuple[list[tuple[str, str, int, str]], str]:
    """(literal, replacement, re flags, kind) for this machine: home path, hostname, emails,
    account identifiers, and the secrets of the local tools. Emails match case-insensitively.
    GitHub noreply addresses are public by design and are kept."""
    pairs: list[tuple[str, str, int, str]] = []
    user = os.environ.get("USER") or Path.home().name
    pairs += [(literal, shown, 0, "home") for literal, shown in home_literals()]
    pairs += [(h, "host", re.I, "hostname") for h in sorted(_hostnames())]  # sorted: two names of one length kept a set's order,
    emails = {_cmd("git", "config", "--get", "user.email"), _cmd(JJ, "config", "get", "user.email")}
    try:
        config = json.loads((Path.home() / ".claude.json").read_text())
        account = config.get("oauthAccount") or {}
        emails.add(account.get("emailAddress") or "")
        ids = (account.get("accountUuid"), account.get("organizationUuid"), config.get("userID"))
        pairs += [(v, "[REDACTED:account-id]", 0, "account-id") for v in ids if isinstance(v, str) and len(v) >= 12]
    except (OSError, ValueError):
        pass
    emails = {e.lower() for e in emails if e and not e.lower().endswith("@users.noreply.github.com")}
    emails = sorted(emails)                                                 # which differs from one process to the next
    pairs += [(e, "user@example.com", re.I, "email") for e in emails]
    pairs += [(e.split("@")[0], "user", re.I, "email") for e in emails if len(e.split("@")[0]) >= 4]
    env = read_env(LANGFUSE_ENV)
    # Values of secret-looking keys, except bare URLs without credentials (NEXTAUTH_URL).
    secrets = [v for k, v in env.items() if re.search(r"SECRET|PASSWORD|KEY|SALT|AUTH|DATABASE_URL", k)
               and len(v) >= 12 and not re.fullmatch(r"[a-z][a-z0-9+.\-]*://[^@]*", v)]
    pk, sk = env.get("LANGFUSE_INIT_PROJECT_PUBLIC_KEY"), env.get("LANGFUSE_INIT_PROJECT_SECRET_KEY")
    if pk and sk:  # the Basic auth header sync.py sends to Langfuse
        secrets.append(base64.b64encode(f"{pk}:{sk}".encode()).decode())
    if PURGE_TOKEN.exists():
        secrets.append(PURGE_TOKEN.read_text().strip())
    # Both keys; the account id is not a secret (it is in every R2 endpoint) and is left alone.
    secrets += [v for k, v in read_r2_credentials().items() if k in ("access_key_id", "secret_access_key")]
    # The private archive's tokens (artifacts.py): the writer's and each reader's.
    for credential in sorted(ORIGINALS_CREDENTIALS.glob("r2-originals-*")) if ORIGINALS_CREDENTIALS.is_dir() else []:
        secrets += [v for k, v in read_r2_credentials(credential).items() if k in ("access_key_id", "secret_access_key")]
    secrets += rotating_literals()
    secrets.append(finding_key().hex())  # the key of the review kinds' ids: quoted anywhere, it is removed like the others
    pairs += [(v, "[REDACTED:local-secret]", 0, "local-secret") for v in secrets if len(v) >= 12]
    if EXTRA_REDACTIONS.exists():
        for line in EXTRA_REDACTIONS.read_text().splitlines():
            if line.strip() and not line.startswith("#"):
                lit, _, rep = line.partition("=>")
                pairs.append((lit.strip(), rep.strip() or "[REDACTED]", 0, "redact.txt literal"))
    pairs.sort(key=lambda p: -len(p[0]))
    return pairs, user


FINDING_KEY = "finding-ids.key"  # in STATE: the key of the review kinds' finding ids (finding_key)
_FINDING_KEYS: dict[str, bytes] = {}
_OWN_KEYS: set[str] = set()  # the state folders whose key could not be read or made: this process marks under one of its own


def _read_finding_key(path: Path) -> bytes | None:
    try:
        key = bytes.fromhex(path.read_text().strip())
    except FileNotFoundError:
        return None
    except ValueError:
        key = b""
    if len(key) < 16:
        raise OSError(f"{path} holds no key: move it away, and the next command makes one (markers made under the key it "
                      "held are then never put back, and proposals named under it name nothing)")
    return key


def finding_key() -> bytes:
    """The key the ids of the review kinds are made under (redaction_rules.finding_id): 32 random bytes, made once
    on this machine, in the state folder, readable by this user alone. It is in no commit, no log (it is one of this
    machine's secrets, personal_literals, so the redactor removes it wherever it is quoted) and no record of the
    archive. A marker in a log and an entry of the allow list name a value by an id under it, so neither can be
    matched to a value by hashing candidates, as a plain hash can for an address or a short name. Made with a link,
    which fails when a key is already there: two first commands at once keep one key. Losing it loses no decision
    (an approved value is known by the value) and exposes nothing: markers made under it are then never put back,
    and proposals named under it name nothing (`sync.py allow rekey` says which). When the file cannot be read or
    made, this process uses a key of its own and says so in the hook log: what it marks stays marked."""
    path = STATE / FINDING_KEY
    if (key := _FINDING_KEYS.get(str(path))) is not None:
        return key
    try:
        key = _read_finding_key(path)
        if key is None:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(f".{path.name}.{os.getpid()}.{os.urandom(4).hex()}.tmp")
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with open(fd, "w") as f:
                    f.write(os.urandom(32).hex() + "\n")
                os.link(tmp, path)
            except FileExistsError:
                pass  # another command made it first: that one is the key
            finally:
                tmp.unlink(missing_ok=True)
            key = _read_finding_key(path)
            if key is None:
                raise OSError(f"{path} could not be made")
    except OSError as e:
        log(f"the key of the finding ids could not be read or made ({e}): this command marks under a key of its own, "
            "and what it marks cannot be put back by an approval")
        key = os.urandom(32)
        _OWN_KEYS.add(str(path))
    _FINDING_KEYS[str(path)] = key
    return key


def finding_key_kept() -> bool:
    """Whether this machine's key is the one in use. When it could not be read or made, this command marks under a key
    of its own, which is gone when it ends: an id made under it may stand in a log, as a marker nothing puts back,
    and must not be written into the allow list, where it would name nothing from the next command on."""
    finding_key()
    return str(STATE / FINDING_KEY) not in _OWN_KEYS


def finding_key_id(key: bytes | None = None) -> str:
    """What says which key ids were made under, and nothing of the key: the allow list records it (`ids`)."""
    return hmac.new(key or finding_key(), b"llm-trace finding ids", hashlib.sha256).hexdigest()[:16]


def finding_id(kind: str, value: str) -> str:
    """A finding's id on this machine: keyed for a review kind, the plain hash for a kind the redactor removes."""
    return redactor.finding_id(kind, value, finding_key())


def load_reviewed() -> dict[str, dict]:
    return json.loads(REVIEWED.read_text())["findings"] if REVIEWED.exists() else {}


def load_allowlist() -> dict[str, dict]:
    return json.loads(ALLOWLIST.read_text())["entries"] if ALLOWLIST.exists() else {}


def allowed_ids() -> dict[str, dict]:
    """Approved entries of the allow list, by finding id, as load_reviewed gives them."""
    return {fid: e for fid, e in load_allowlist().items() if e.get("status") == "approved"}


class Redactor(redactor.Redactor):
    """The rules with this machine's literals, less the false positives a person has reviewed. With AT, a commit,
    the decisions are the ones that commit's two files hold and no working copy's: what a promotion of that commit
    publishes under (promotion.py). The earlier writer read them so, from its candidate workspace on the commit;
    the new one, asked from any checkout, read the asking checkout's files until 2026-12-02, so that a decision
    its commit did not carry, or an edit nobody had committed, could waive a finding in what `main` then named.
    Raises RuntimeError when the commit's files cannot be read: no answer is not "no decisions" in one reading
    and every decision in another."""

    def __init__(self, at: str | None = None) -> None:
        # A decision nobody is known to have taken waives nothing: an entry patched into either file leaves its
        # finding raised, here and in every check, until a person settles it (unrecorded_decisions).
        open_ = unrecorded_decisions(at)
        if at is None:
            reviewed, allowed = load_reviewed(), allowed_ids()
        else:
            held = decisions_at(at)
            reviewed, allowed = held.get(REVIEWED.name, {}), held.get(ALLOWLIST.name, {})
        reviewed = {fid: e for fid, e in reviewed.items() if fid not in open_.get(REVIEWED.name, {})}
        allowed = {fid: e for fid, e in allowed.items() if fid not in open_.get(ALLOWLIST.name, {})}
        # An approved value is known by the value itself, whatever names its entry (an id under this machine's key,
        # under another's, or the plain hash of before policy 10): it is left in a log as found, and a finding of it
        # is left out, under the id this machine gives it.
        key = finding_key()
        approved = sorted({(e["kind"], e["value"]) for e in allowed.values()
                           if isinstance(e.get("value"), str) and e.get("kind") in ALLOWABLE_KINDS})
        allowed = {redactor.finding_id(e["kind"], e["value"], key): e for e in allowed.values()
                   if isinstance(e.get("value"), str) and e.get("kind") in ALLOWABLE_KINDS}
        super().__init__(personal_literals(), reviewed | allowed, (key.hex(), [list(pair) for pair in approved], sorted(reviewed)))
        self.at = at
        self.kept: set[str] = set()  # the ids of what it marked that remember_marked has kept

    def fingerprint(self) -> str:
        """Of the rules this process loaded (detections.LOADED), not of what the files hold when a cache is opened:
        every cache keyed by it, and the detection store, then file a result under the rules that made it."""
        try:
            return detections.loaded_fingerprint(self)
        except OSError:
            return super().fingerprint()

    def lasting_fingerprint(self) -> str:
        """fingerprint() of the same rules and literals less the ones that change by themselves (rotating_literals):
        the same before and after wrangler refreshes its tokens. It keys no cache. It tells a literal set that
        differs only by such a refresh from one a person changed (literals_note)."""
        rotating = set(rotating_literals())
        pairs, user = self.inputs
        h = hashlib.sha256(f"{redactor.CACHE_VERSION}\0{sys.version}\0".encode())
        for data in detections.LOADED or ():
            h.update(data + b"\0")
        h.update(json.dumps(([list(p) for p in pairs if p[0] not in rotating], user), ensure_ascii=False).encode())
        return h.hexdigest()


# --------------------------------------------------------------------------- transcripts

def claude_project_dir() -> Path:
    return Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(REPO))


sid_of = codex_rollout.session_id  # a transcript's session id: its name, or for a Codex rollout the id in it


_ASKED: frozenset[str] | None = None


def asked_threads() -> frozenset[str]:
    """The Codex threads ask_codex.py asked a question of: a consultation, kept as an exchange file where the
    asking session's run is, and not a session of this checkout. A forked one starts from a session of somewhere
    else, which is not this repository's to publish."""
    global _ASKED
    if _ASKED is None:
        folder = os.environ.get("ASK_CODEX_STATE")
        if not folder:
            r = subprocess.run(["jj", "--ignore-working-copy", "workspace", "root", "--name", "default"], cwd=REPO,
                               capture_output=True, text=True)
            folder = Path(r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else REPO) / "llm-dlc" / "loop-summaries" / "exchanges"
        try:
            named = json.loads((Path(folder) / "threads.json").read_text())
        except (OSError, ValueError):
            named = {}
        _ASKED = frozenset(str(t.get("thread")) for t in named.values() if isinstance(t, dict)) if isinstance(named, dict) else frozenset()
    return _ASKED


def codex_transcripts() -> list[Path]:
    """The rollouts of the Codex sessions started in this checkout, less the threads that were only asked a question."""
    found = codex_rollout.rollouts_in(REPO)
    return [p for p in found if sid_of(p) not in asked_threads()] if found else []  # no rollout: nothing to ask jj


def session_transcripts() -> list[Path]:
    """Every session of this checkout: its Claude Code transcripts, then the rollouts of the Codex
    sessions started in the repo."""
    return sorted(claude_project_dir().glob("*.jsonl")) + codex_transcripts()


def transcript_of(sid: str) -> Path:
    """A session's transcript: Claude Code's if there is one, else the Codex rollout with that id, else the transcript
    wherever it is on this machine (another workspace's project folder). The last is what lets `sync.py sync SESSION`
    re-render a session that ran in another workspace after a merge left its manifest in conflict (2026-11-27: the
    merge of a promotion's record with the line, on the Fable session's manifest)."""
    claude = claude_project_dir() / f"{sid}.jsonl"
    if claude.exists():
        return claude
    elsewhere = transcript_anywhere(sid) if sid not in asked_threads() else None  # a thread only asked is no session here
    return next((p for p in codex_transcripts() if sid_of(p) == sid), None) or elsewhere or claude


def current_here(sid: str, live: bool, transcript: Path, me: str | None) -> bool:
    """Whether a sync gives a session this checkout's @ (link_commits): the session running the command, or a live
    one whose transcript is this checkout's own. A live session synced by name from another workspace's transcript
    is not: on 2026-11-27 a sync of the live Fable session in the workspace merge-fixes put its trace line on that
    workspace's working copy, and its own workspace's check failed until adopt-logs (VF-079)."""
    return sid == me or (live and own_transcript(transcript))


def own_transcript(transcript: Path) -> bool:
    """Whether a transcript is one of this checkout's own: in its project folder, or a Codex rollout started in it."""
    return transcript.parent == claude_project_dir() or transcript in codex_transcripts()


def log_entries(data: bytes) -> list[dict]:
    """A log's entries, a Codex rollout's as Claude Code transcript entries (codex_rollout.claude_view)."""
    entries = read_jsonl(data)
    return codex_rollout.claude_view(entries) if codex_rollout.looks_like_rollout(entries) else entries


def edited_paths(b: dict) -> list[str]:
    """The files an edit tool's call names: one for Claude Code's tools, any number for Codex's patches."""
    if b.get("name") not in EDIT_TOOLS:
        return []
    inp = b.get("input") or {}
    return [p for p in inp.get("file_paths") or [inp.get("file_path") or inp.get("notebook_path")] if isinstance(p, str)]


def read_jsonl(data: bytes) -> list[dict]:
    out = []
    for line in data.decode(errors="replace").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def ts_ns(ts: str | None) -> int:
    if not ts:
        return 0
    return int(datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp() * 1e9)


def blocks(msg: dict) -> list[dict]:
    content = (msg or {}).get("content")
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [b for b in content or [] if isinstance(b, dict)]


def is_prompt(e: dict) -> bool:
    return (e.get("type") == "user" and not e.get("isSidechain") and not e.get("isMeta")
            and not any(b.get("type") == "tool_result" for b in blocks(e.get("message"))))


def text_of(msg: dict) -> str:
    return "\n".join(b.get("text", "") for b in blocks(msg) if b.get("type") == "text")


def _usage_zero() -> dict:
    return {k: 0 for k in ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")}


def _window(index: int, started: str | None) -> dict:
    return {"index": index, "started": started, "ended": None, "turns": 0, "api_calls": 0,
            "usage": _usage_zero(), "peak_context_tokens": 0}


def summarize(entries: list[dict], repo_prefix: str) -> dict:
    """High-level stats of one transcript, split into context windows at compactions."""
    windows = [_window(0, None)]
    seen_msgs, seen_tools, tools, errors, files = set(), set(), {}, 0, set()
    models, title, version, first_prompt = set(), None, None, None
    for e in entries:
        version = version or e.get("version")
        if e.get("type") == "system" and e.get("subtype") == "compact_boundary":
            windows.append(_window(len(windows), e.get("timestamp")))
        w = windows[-1]
        if e.get("timestamp"):
            w["started"] = w["started"] or e["timestamp"]
            w["ended"] = e["timestamp"]
        if e.get("type") == "ai-title":
            title = e.get("aiTitle") or title
        elif is_prompt(e):
            w["turns"] += 1
            first_prompt = first_prompt or text_of(e["message"])[:200]
        elif e.get("type") == "assistant":
            msg = e.get("message") or {}
            if msg.get("model") and not msg["model"].startswith("<"):
                models.add(msg["model"])
            mid = msg.get("id") or e.get("requestId")
            if mid and mid not in seen_msgs:
                seen_msgs.add(mid)
                u = msg.get("usage") or {}
                w["api_calls"] += 1
                for k in w["usage"]:
                    w["usage"][k] += int(u.get(k) or 0)
                ctx = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
                w["peak_context_tokens"] = max(w["peak_context_tokens"], ctx)
            for b in blocks(msg):
                if b.get("type") == "tool_use" and b.get("id") not in seen_tools:
                    seen_tools.add(b.get("id"))
                    tools[b.get("name")] = tools.get(b.get("name"), 0) + 1
                    errors += bool((b.get("codexResult") or {}).get("is_error"))
                    for path in edited_paths(b):
                        files.add(path[len(repo_prefix) + 1:] if path.startswith(repo_prefix + "/") else path)
        elif e.get("type") == "user":
            errors += sum(1 for b in blocks(e.get("message")) if b.get("type") == "tool_result" and b.get("is_error"))
    total = _usage_zero()
    for w in windows:
        for k in total:
            total[k] += w["usage"][k]
    started, ended = windows[0]["started"], windows[-1]["ended"]
    return {
        "title": title, "first_prompt": first_prompt,
        "client": {"tool": "codex" if codex_rollout.looks_like_view(entries) else "claude-code", "version": version},
        "models": sorted(models),
        "started": started, "ended": ended,
        "duration_seconds": round((ts_ns(ended) - ts_ns(started)) / 1e9) if started and ended else None,
        "stats": {"turns": sum(w["turns"] for w in windows), "api_calls": len(seen_msgs),
                  "tool_calls": len(seen_tools), "tool_errors": errors, "compactions": len(windows) - 1,
                  "peak_context_tokens": max(w["peak_context_tokens"] for w in windows), "usage": total},
        "tools": dict(sorted(tools.items(), key=lambda kv: (-kv[1], kv[0]))),
        "files_touched": sorted(files),
        "context_windows": windows,
    }


# --------------------------------------------------------------------------- log snapshots

def session_dir(sid: str) -> Path:
    return TRACES / sid


def log_path(sid: str, sha: str) -> Path:
    return session_dir(sid) / "logs" / f"{sha}.jsonl.gz"


def store_log(sid: str, data: bytes) -> dict:
    """Content-addressed snapshot: named by the sha256 of the uncompressed bytes, never rewritten.
    Its sizes come from the bytes in hand; `check` is what proves a stored file holds them."""
    with perf.phase("store log"):
        sha = hashlib.sha256(data).hexdigest()
        path = log_path(sid, sha)
        if not path.exists():
            with perf.phase("compress"):
                gz = gzip.compress(data, compresslevel=GZIP_LEVEL, mtime=0)  # mtime=0: same input, same .gz bytes
            atomic_write(path, gz)
            perf.count("log snapshots written")
            perf.count("log bytes compressed", len(data))
        return {"sha256": sha, "bytes": len(data), "lines": data.count(b"\n"), "gzip_bytes": path.stat().st_size,
                "path": str(path.relative_to(REPO))}


def log_info(sid: str, sha: str) -> dict:
    """Sizes of a stored log: its content in bytes and lines, and the gzip file in bytes."""
    data = load_log(sid, sha)
    return {"bytes": len(data), "lines": data.count(b"\n"), "gzip_bytes": log_path(sid, sha).stat().st_size}


def load_log(sid: str, sha: str) -> bytes | None:
    path = log_path(sid, sha)
    if not path.exists():
        return None
    with perf.phase("decompress"):
        data = gzip.decompress(path.read_bytes())
    perf.count("log loads")
    perf.count("log bytes decompressed", len(data))
    return data


class TestWroteTraces(AssertionError):
    """A test wrote, or was about to write, into the traces of the checkout its tools run from."""


def kept_from_tests(path: Path) -> None:
    """Refuses, under the test runner, a write into this checkout's own traces: a session's manifest, summary, metrics
    or log, the folder's README. A test gives the functions it calls a folder of its own (TRACES, and REPO with it),
    and one that does not would rewrite real sessions' files: until 2026-12-04 a test of cmd_sync marked every
    session `ended` whose manifest said `open` and whose transcript was not among its three made-up ones, in the
    working copy, and the next `sync.py commit` then synced those sessions again, a 190 MB log among them. The
    guard makes that test fail where it writes, whoever writes the next one."""
    if os.environ.get(UNDER_TEST) and Path(os.path.abspath(path)).is_relative_to(OWN_TRACES):
        raise TestWroteTraces(f"a test was about to write {path}, a trace file of the checkout it runs from: point sync.TRACES (and "
                              f"sync.REPO) at a folder of the test's own ({UNDER_TEST} is set, so this is a test run)")


_write_atomically = atomic_write


def atomic_write(path: Path, data: str | bytes, private: bool = False) -> None:  # noqa: F811
    """redactor.atomic_write, which no test may point at this checkout's traces (kept_from_tests)."""
    kept_from_tests(path)
    _write_atomically(path, data, private)


def write_if_changed(path: Path, text: str) -> bool:
    """Write a generated file only when its content differs, atomically. Whether it was written."""
    try:
        if path.read_text() == text:
            perf.count("generated files unchanged")
            return False
    except OSError:
        pass
    atomic_write(path, text)
    perf.count("generated files written")
    return True


# --------------------------------------------------------------------------- local caches
#
# Results kept between commands, on this machine only, so that bytes already redacted or scanned
# are not processed again. An entry is used only when its exact inputs are shown to be the same:
# the content, by its SHA-256, and everything else that decides the result, by a fingerprint.
# Redacted logs, scans and verified snapshots are decided by redactor.py and the rules alone, and
# their fingerprint (Redactor.fingerprint) covers those two files, the Python version and this
# machine's redaction literals: an edit to the rest of sync.py keeps them. What also depends on the
# rest of sync.py or on metrics.py (a session's synced state, check's metrics entries, the Stop
# hook's cursor) adds tools_digest(). Anything else, a missing or damaged file included, means the
# work is done again. `--full` (or LLM_TRACES_FULL=1) trusts no cached result and records fresh
# ones. The files hold digests, lengths, kinds, finding ids, masked values and counts, never a
# finding's value or any log content.

TRANSCRIPT_CACHE = STATE / "transcript-cache.json"
SCAN_CACHE = STATE / "scan-cache.json"
TRACE_FILE = "trace-file"      # detections.py: a committed file of a session (summary, manifest, metrics, notes)
CHECK_CACHE = STATE / "check-cache.json"
# One per workspace: a session's state (session_state) holds this checkout's trace files and commits, and the
# fingerprint names the checkout. Until 2026-11-25 every workspace shared one file, so a commit in one emptied the
# other's entries, and the next commit there synced every session, each with a full-history `jj log`: 5 to 15
# minutes instead of seconds while two workspaces committed in turn (VF-069).
def sync_cache_path(repo: Path) -> Path:
    return STATE / f"sync-cache-{hashlib.sha256(str(repo).encode()).hexdigest()[:16]}.json"


SYNC_CACHE = sync_cache_path(REPO)


def full_audit(args: list[str]) -> bool:
    return "--full" in args or bool(os.environ.get("LLM_TRACES_FULL"))


_tools_digest: str | None = None


def tools_digest() -> str:
    """SHA-256 of the source of sync.py, metrics.py and codex_rollout.py (how a Codex log is read), read once:
    for results that depend on more than the redactor and the rules (Redactor.fingerprint)."""
    global _tools_digest
    if _tools_digest is None:
        h = hashlib.sha256()
        for source in (Path(__file__), Path(metrics.__file__), Path(codex_rollout.__file__)):
            h.update(source.read_bytes() + b"\0")
        _tools_digest = h.hexdigest()
    return _tools_digest


def redacted_incrementally(raw: bytes, sid: str, key: str, redact: Redactor, cache: LocalCache | None) -> bytes:
    """redactor.redacted_incrementally, reusing session sid's stored logs. The values it marked are kept on this
    machine (remember_marked): the log no longer holds them."""
    data = redactor.redacted_incrementally(raw, key, redact, cache, lambda sha: load_log(sid, sha))
    remember_marked(redact, sid)
    return data


class ScanCache(redactor.ScanCache):
    """This checkout's scan cache, and behind it the machine's detection store (detections.py). `check` keeps in the
    first only what it used, so a log another workspace, a checkpoint or a release scanned is not in it; the store
    holds every result by the content's digest, the rules and the literals, and the same bytes are scanned once on
    this machine whoever asks. Neither holds a decision: cached_leaks and cached_review apply those as they are
    when asked."""

    def __init__(self, redact: Redactor, path: Path | None = ..., trusted: bool = True) -> None:
        path = SCAN_CACHE if path is ... else path  # read now: tests point it elsewhere
        super().__init__(redact, path, trusted)
        self.decided: dict[tuple[str, str], str] = {}  # (session, log) -> what `check` made of a log not yet public
        # The machine's store is beside the cache file; a cache kept in memory only (path None) has none.
        self.store = detections.Detections.beside(redact, path.parent, trusted) if path is not None else None
        self.answered: dict[tuple[str, str], str | None] = {}  # (digest, scope) -> session, of what was answered with no scan

    def hits(self, sid: str | None, sha: str, data, size: int | None = None) -> dict:
        if self.store is None:
            return super().hits(sid, sha, data, size)
        scope = detections.TRACE_LOG if sid is not None else TRACE_FILE
        n = size if size is not None else None if callable(data) else len(data)
        known = self.entries.get(sha)
        # A row that does not hold what a scan of a log keeps is no result: the log is read again and the row replaced.
        whole = lambda e: (isinstance(e.get("leaks"), dict) and isinstance(e.get("review"), dict) and isinstance(e.get("marked"), dict)
                           and isinstance(e.get("bytes"), int))
        if known is None or (n is not None and known["bytes"] != n):
            if (entry := self.store.get(sha, scope, n)) is not None and whole(entry):
                self.entries[sha] = entry
                perf.count("detection store hits")
            elif sid is not None:  # the session's earlier logs, wherever they were scanned: this one goes on from the longest
                for digest, earlier in self.store.of_session(sid, scope).items():
                    if whole(earlier):
                        self.entries.setdefault(digest, earlier)
        before = self.entries.get(sha)
        entry = super().hits(sid, sha, data, size)
        if entry is not before:
            self.store.put(sha, scope, {"leaks": entry["leaks"], "review": entry["review"], "marked": entry.get("marked") or {},
                                        "plain": entry.get("plain") or {}}, entry["bytes"], sid)
        else:
            self.answered[sha, scope] = sid
        return entry

    def complete_store(self) -> int:
        """Give the machine's store what this checkout's file answered and the store does not hold: results from
        before there was a store (2026-12-02), or from a store that was emptied. `check` keeps in the file only
        what it used and the file is one for the machine, so a result that is only there is gone at the next
        check of another workspace; in the store, every workspace, a checkpoint and a promotion find it. An entry of
        the file was made under the rules and literals in use (its fingerprint), which is what the store keys by.
        Returns how many were given."""
        if self.store is None or not self.store.trusted or not self.answered:
            return 0
        given = 0
        for scope in sorted({scope for _, scope in self.answered}):
            digests = [sha for sha, s in self.answered if s == scope and sha in self.entries]
            held = self.store.known(digests, scope)
            rows = [(sha, {"leaks": self.entries[sha]["leaks"], "review": self.entries[sha]["review"],
                           "marked": self.entries[sha].get("marked") or {}, "plain": self.entries[sha].get("plain") or {}}, self.entries[sha]["bytes"],
                     self.answered[sha, scope]) for sha in digests if sha not in held]
            if rows:
                self.store.put_many(rows, scope)
                given += len(rows)
        self.answered.clear()
        perf.count("detection store completed from the scan cache", given)
        return given

    def save(self, keep: set[str] | None = None) -> None:
        self.complete_store()
        super().save(keep)


class CheckCache(redactor.CheckCache):
    def __init__(self, redact: Redactor, path: Path | None = ..., trusted: bool = True) -> None:
        super().__init__(redact, CHECK_CACHE if path is ... else path, trusted)


# --------------------------------------------------------------------------- manifest

def manifest_path(sid: str) -> Path:
    return session_dir(sid) / "manifest.json"


def load_manifest(sid: str) -> dict:
    path = manifest_path(sid)
    return with_publications(sid, json.loads(path.read_text())) if path.exists() else {}


def with_publications(sid: str, m: dict) -> dict:
    """A session's manifest as read, with the URL of each log that is on record as public and whose manifest does not
    say so yet. A promotion used to write the URL into the manifest in a commit of its own; one that moves `main` to
    the commit itself writes none, and a log's publication is a recorded fact and a release tag in Git (promotion.py,
    published_urls). Every reader of a manifest then sees one answer, whichever writer published the log, and the
    session's next sync, or `sync.py release render`, writes it down. A withdrawn log is never given a URL."""
    logs = m.get("logs")
    if isinstance(logs, dict) and any(isinstance(i, dict) and not i.get("url") and not i.get("withdrawn") for i in logs.values()):
        try:
            import promotion  # llm-dlc/tools/promotion.py
            urls = promotion.published_urls(sys.modules[__name__])
            again = promotion.resealed(sys.modules[__name__])
        except Exception:
            return m
        for sha, info in list(logs.items()):
            if isinstance(info, dict) and not info.get("url") and not info.get("withdrawn"):
                if url := urls.get((sid, sha)):
                    info["url"] = url
                elif (new := again.get((sid, sha))) and (url := urls.get((sid, new))) and not sealed_again(logs, sha):
                    # Sealed again before its upload, by a release that changes no workspace: the manifest learns here
                    # which log it was published as, and that log's URL.
                    info["resealed"] = new
                    other = logs.setdefault(new, {"bytes": None, "lines": None, "gzip_bytes": None, "url": None})
                    if isinstance(other, dict) and not other.get("withdrawn"):
                        other["url"] = url
    return m


def sealed_again(logs, sha: str | None) -> str | None:
    """The log a session's manifest says this one was sealed again as before its upload (Uploader.sealed_again):
    `logs[sha]["resealed"]`, the name of another log of the session. The log a commit names is then never public
    itself: it stays in the private archive, and the other one is what was published in its place."""
    info = logs.get(sha) if isinstance(logs, dict) and sha else None
    new = info.get("resealed") if isinstance(info, dict) else None
    return new if isinstance(new, str) and re.fullmatch(r"[0-9a-f]{64}", new) and new != sha else None


def published_as(logs, sha: str | None) -> tuple[str | None, str | None]:
    """(log, URL) of what is public for a log a commit or a manifest names: the log itself, or the one it was sealed
    again as. (None, None) when neither is."""
    for name in (sha, sealed_again(logs, sha)):
        info = logs.get(name) if isinstance(logs, dict) and name else None
        if isinstance(info, dict) and info.get("url"):
            return name, info["url"]
    return None, None


def save_manifest(sid: str, m: dict) -> None:
    write_if_changed(manifest_path(sid), json.dumps(m, indent=2, ensure_ascii=False) + "\n")


def all_manifests() -> dict[str, dict]:
    return {p.parent.name: with_publications(p.parent.name, json.loads(p.read_text())) for p in sorted(TRACES.glob("*/manifest.json"))}


def transcript_anywhere(sid: str) -> Path | None:
    """A session's transcript wherever it is on this machine: in any Claude Code project folder (every workspace
    has its own), or Codex's rollout of that thread. None when this machine has none (it ran on another)."""
    found = sorted((Path.home() / ".claude" / "projects").glob(f"*/{sid}.jsonl"))
    if not found:
        home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        found = sorted((home / "sessions").glob(f"*/*/*/rollout-*{sid}.jsonl"))
    return max(found, key=lambda f: f.stat().st_mtime) if found else None


def end_idle_elsewhere(here: set[str], now: float | None = None) -> list[str]:
    """Mark `ended` each session whose manifest says `open`, whose transcript is not in this checkout's folder
    (`here` are synced by the loop of cmd_sync), and that has written nothing for LIVE_SECONDS. Its transcript is
    looked for in every workspace's folder; a session with none on this machine goes by its manifest's last
    activity. A session that ran in another workspace was last synced by its own commits while it was still
    running, and nothing else read it again, so its row stayed `open` for good (VF-074). Only the status changes:
    the log, which the commits' trailers name, is as its workspace stored it. Returns the sessions it ended."""
    now = time.time() if now is None else now
    ended, standing = [], set(standing_sessions())
    for sid, m in all_manifests().items():
        # A standing session is meant to stay open between its turns: its own workspace's sync says when it ends.
        if sid in here or sid in standing or m.get("status") != "open":
            continue
        transcript = transcript_anywhere(sid)
        if transcript is not None:
            last = transcript.stat().st_mtime
        else:
            try:
                last = datetime.fromisoformat(str(m.get("ended")).replace("Z", "+00:00")).timestamp()
            except ValueError:
                continue
        if now - last < LIVE_SECONDS:
            continue
        save_manifest(sid, {**m, "status": "ended"})
        ended.append(sid)
    return ended


def standing_sessions() -> dict[str, dict]:
    """The standing sessions (STANDING): session id -> its role, since when, and who recorded it."""
    try:
        doc = json.loads(STANDING.read_text())
    except (OSError, ValueError):
        return {}
    return {sid: e for sid, e in (doc.get("sessions") or {}).items() if isinstance(e, dict) and e.get("role")}


def cmd_standing(args: list[str]) -> int:
    """`sync.py standing [SESSION ROLE... | --end SESSION]`: list, record or end a standing session."""
    entries = standing_sessions()
    if args[:1] == ["--end"] and len(args) == 2:
        sid = args[1]
        if entries.pop(sid, None) is None:
            print(f"{sid} is not a standing session", file=sys.stderr)
            return 1
    elif len(args) >= 2 and not args[0].startswith("-"):
        sid, role = args[0], " ".join(args[1:]).strip()
        if not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", sid):
            print(f"not a session id: {sid}", file=sys.stderr)
            return 2
        was = entries.get(sid) or {}
        entries[sid] = {"role": role, "since": was.get("since") or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                        "recordedBy": os.environ.get("CLAUDE_CODE_SESSION_ID") or os.environ.get("CODEX_THREAD_ID")
                        or "a person, at their terminal"}
    elif args:
        print("usage: sync.py standing [SESSION ROLE... | --end SESSION]", file=sys.stderr)
        return 2
    if args:
        write_if_changed(STANDING, json.dumps({"schema": "standing-sessions/v1", "sessions": dict(sorted(entries.items()))},
                                              indent=2, ensure_ascii=False) + "\n")
        write_index()
    for sid, e in sorted(entries.items(), key=lambda kv: kv[1]["since"]):
        print(f"{sid}  {e['role']}  (since {e['since']})")
    if not entries:
        print("no standing sessions")
    return 0


def redacted(transcript: Path, sid: str, known: str | None, redact: Redactor, key: str,
             cache: LocalCache | None = None) -> bytes:
    """A transcript's log. One older than the rules' stamp was redacted by them when `known`, its
    last log, was stored. Otherwise only what was appended since the cache's entry under `key`."""
    if known and older_than_stamp(transcript) and (data := load_log(sid, known)) is not None:
        perf.count("transcripts not redacted again (older than the stamp)")
        return data
    return redacted_incrementally(transcript.read_bytes(), sid, key, redact, cache)


def transcript_cache(redact: Redactor, full: bool = False) -> LocalCache:
    return LocalCache(TRANSCRIPT_CACHE, redact.fingerprint(), trusted=not (full or full_audit([])))


def sync_cache(redact: Redactor, trusted: bool = True) -> LocalCache:
    """Each session's state (session_state) as it was right after it was last synced. The
    fingerprint covers what process() reads besides the session's own files and commits: the
    rules and redactor (in redact's), the rest of the tools, the templates, prices and reviewed
    findings, and the repo. Not the allow list: process() redacts by the rules alone, and an approved entry only
    leaves a finding out of what `check` and `scan` report (Redactor.reviewed), so approving or proposing one changes
    no manifest. Until 2026-11-26 it was hashed here too, and every allow-list commit, which the setup runs made often,
    made the next commit in each workspace sync every session again (VF-070, item 4)."""
    h = hashlib.sha256(f"{redact.fingerprint()}\0{tools_digest()}\0{REPO}\0{repo_web_url()}\0{has_jj()}\0".encode())
    for source in (SUMMARY_TEMPLATE, PRICING, REVIEWED):
        h.update((source.read_bytes() if source.exists() else b"-") + b"\0")
    return LocalCache(SYNC_CACHE, h.hexdigest(), trusted=trusted and not full_audit([]))


def literals_note(redact: Redactor, states: LocalCache) -> str | None:
    """Why this command is about to sync and check every session again, when the reason is this machine's literal
    set: the sync cache's file is of another literal set than the one in use. Beside the cache a small file keeps the
    two fingerprints the cache was last saved under (no literal is in either). When only the rotating ones changed
    (rotating_literals), the note names wrangler's token refresh, which nobody in this checkout did: on 2026-12-03 a
    `wrangler pages deployment list` of another project refreshed the token at 15:46, and the next commit in each of
    two workspaces took 803 and 834 seconds, almost all of it checking logs whose cached results were filed under the
    old token. None, and nothing kept, for a redactor that is not this machine's (a test's stand-in)."""
    lasting = getattr(type(redact), "lasting_fingerprint", None)
    if lasting is None or states.path is None:
        return None
    now = {"all": redact.fingerprint(), "lasting": lasting(redact)}
    kept = states.path.with_suffix(".literals.json")
    try:
        was = json.loads(kept.read_text())
    except (OSError, ValueError):
        was = None
    if was != now:
        try:
            atomic_write(kept, json.dumps(now), private=True)
        except OSError:
            pass
    if not isinstance(was, dict) or was.get("all") == now["all"]:
        return None
    if was.get("lasting") == now["lasting"]:
        return ("note  wrangler's OAuth token was refreshed since the last sync here (by any wrangler command on this machine, of this "
                "project or another). The token is one of the literals every cached redaction, scan and check is filed under, so "
                "this command syncs and checks every session again: minutes, once in each workspace")
    return ("note  this machine's protected literals changed since the last sync here (a credential, a name or redact.txt), so "
            "this command syncs and checks every session again: minutes, once in each workspace")


INDEX_TEMPLATE = ('change_id ++ "\\t" ++ commit_id ++ "\\t" ++ immutable ++ "\\t" ++ empty ++ "\\t" ++ '
                  'current_working_copy ++ "\\t" ++ author.timestamp().utc().format("%s") ++ "\\t" ++ '
                  'json(description) ++ "\\n"')


def commit_index() -> list[dict] | None:
    """In one jj call, every change link_commits could stamp or list for any session: those that
    carry a session trailer and the mutable ancestors of @. None without jj, or if the call fails."""
    if not has_jj():
        return None
    r = jj("log", "--no-graph", "-r", f'description(substring:"{TRAILER}: ") | (mutable() & ::@)', "-T", INDEX_TEMPLATE)
    if r.returncode:
        return None
    out = []
    for line in r.stdout.splitlines():
        cid, commit, immutable, empty, at, when, desc = line.split("\t", 6)
        out.append({"change_id": cid, "commit_id": commit, "immutable": immutable == "true", "empty": empty == "true",
                    "at": at == "true", "author": int(when), "description": json.loads(desc)})
    return out


MADE_MARGIN = 120  # seconds around a session's span in which a change may count as made by it


def session_state(transcript: Path, status: str, current: bool, index: list[dict] | None) -> dict:
    """Everything process() reads or writes for one session, read cheaply: the size, time and inode
    of its transcripts (taken before they are read, so a later write shows), the commits that
    link_commits stamps or lists (with a margin around the session's span for the ones it may have
    made), its note, and the bytes of the files it wrote. A session whose state is the one recorded
    right after it was last processed would be processed into the same files and descriptions."""
    sid = sid_of(transcript)

    def stat(p: Path):
        try:
            st = p.stat()
            return [st.st_size, st.st_mtime_ns, st.st_ino]
        except OSError:
            return None

    def digest(p: Path):
        try:
            return sha256(p.read_bytes())
        except OSError:
            return None

    subdir = transcript.parent / sid / "subagents"
    sources = [[p.name, stat(p)] for p in [transcript, *(sorted(subdir.glob("*.jsonl")) if subdir.is_dir() else [])]]
    files = [[p.name, digest(p)] for p in (manifest_path(sid), summary_path(sid), metrics_path(sid), notes_path(sid),
                                           *run_copies(sid))]
    logs = sorted(p.name for p in (session_dir(sid) / "logs").glob("*.jsonl.gz"))
    commits = None
    if index is not None:
        m, span = load_manifest(sid), None
        if m.get("started") and m.get("ended"):
            span = [datetime.fromisoformat(m[k].replace("Z", "+00:00")).timestamp() for k in ("started", "ended")]
        trailer = f"{TRAILER}: {sid}"
        commits = sorted(([c["change_id"], c["immutable"], c["commit_id"] if c["immutable"] else None, c["empty"],
                           c["at"], c["description"]] for c in index
                          if trailer in c["description"] or (current and c["at"])
                          or (span and not c["immutable"] and span[0] - MADE_MARGIN <= c["author"] <= span[1] + MADE_MARGIN)),
                         key=json.dumps)
    return {"status": status, "current": current, "sources": sources, "files": files, "logs": logs, "commits": commits}


def running_session() -> str | None:
    """The session that runs this command, as Claude Code or Codex tells its tools. Codex first: a
    Codex started from a Claude Code session passes the Claude session's variables on to its commands."""
    return os.environ.get("CODEX_THREAD_ID") or os.environ.get("CLAUDE_CODE_SESSION_ID") or None


def running_transcript(me: str | None, paths: list[Path]) -> Path | None:
    """The transcript of the session running this command, when it is none of `paths`: a session whose client
    keeps it in another workspace's project folder (it was started there, and works here), found wherever it is on
    this machine. A sync of a checkout's own sessions used to pass it over, so a commit it made from a second
    workspace carried no trace line of it and `check` said nothing (2026-12-02: the advisor's session, committing
    from a workspace of its own, landed a commit without its line; naming it with `sync.py sync SESSION` was the
    way round, and that renders every other session too). None when it is among `paths`, when no session runs the
    command, or when this machine has no transcript of it."""
    if not me or me in asked_threads() or any(p.stem == me or sid_of(p) == me for p in paths):
        return None
    return transcript_anywhere(me)


COMMITS_MADE = "commits-made.jsonl"
COMMITS_MADE_MOST = 512 * 1024  # bytes: the older half is dropped past it


def note_commit_made(change_id: str, sid: str | None) -> None:
    """Record that the session `sid` made the change, as `sync.py commit` and the commit hook know it when they
    run: by the session's own word (running_session, the hook's payload), not by a guess from dates. `check`
    reads it (unbound_commits). One line a commit, in the state folder every workspace of this machine shares, so
    the workspace a line is landed in knows what the one it was made in knew."""
    if not sid:
        return
    try:
        STATE.mkdir(parents=True, exist_ok=True)
        path = STATE / COMMITS_MADE
        if path.exists() and path.stat().st_size > COMMITS_MADE_MOST:
            lines = path.read_text().splitlines()
            atomic_write(path, "\n".join(lines[len(lines) // 2:]) + "\n", private=True)
        with open(path, "a") as f:
            f.write(json.dumps({"change": change_id, "session": sid, "workspace": REPO.name,
                                "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}) + "\n")
    except OSError as e:
        log(f"commit of {change_id[:12]} by {sid} not recorded: {e}")


def unbound_commits() -> tuple[list[str], list[str]]:
    """(warnings, notes) for the commits of this line, not yet on `main`, that a session is on record as having
    made (note_commit_made) and that carry no trace line of that session. One that can still be described is a
    warning with the command that stamps it; one a checkpoint has published can only be said."""
    try:
        rows = [json.loads(line) for line in (STATE / COMMITS_MADE).read_text().splitlines() if line.strip()]
    except (OSError, ValueError):
        return [], []
    made: dict[str, set[str]] = {}
    for row in rows:
        if isinstance(row, dict) and row.get("change") and row.get("session"):
            made.setdefault(row["change"], set()).add(row["session"])
    if not made or not has_jj():
        return [], []
    warnings, notes = [], []
    for c in jj_commits("::@ ~ ::trunk()"):
        named = {sid for sid, sha in session_trailers(c["description"]) if sha}
        for sid in sorted(made.get(c["change_id"], set()) - named):
            where = f"change {c['change_id'][:12]} ({commit_summary(c['description']) or 'no description'})"
            if c["immutable"]:
                notes.append(f"{where}: made by session {sid} and published without a trace line of it")
            else:
                warnings.append(f"{where}: made by session {sid} and carries no trace line of it: "
                                f"python3 llm-dlc/tools/sync.py sync {sid} stamps it while it can be described")
    return warnings, notes


def sync_session(transcript: Path, redact: Redactor, status: str,
                 cache: LocalCache | None = None) -> tuple[str, dict, list[dict], list[tuple]]:
    """Snapshot one session's log (and subagent logs) and rewrite its manifest. Returns the session
    id, the manifest, the log's entries, and (agent, entries) of each subagent log."""
    sid = sid_of(transcript)
    old = load_manifest(sid)
    # A session that ran in another workspace keeps that workspace, which its log's paths name: rendered here, it is
    # rendered as its own workspace would render it.
    workspace = old["workspace"] if old.get("workspace") and not own_transcript(transcript) else redact.string(str(REPO))
    data = redacted(transcript, sid, old.get("log", {}).get("sha256"), redact, sid, cache)
    entries = log_entries(data)
    log = store_log(sid, data)
    known_subagents = {s["agent"]: s["log"]["sha256"] for s in old.get("subagents", [])}
    subagents, subagent_entries = [], []
    subdir = transcript.parent / sid / "subagents"
    for sub in sorted(subdir.glob("*.jsonl")) if subdir.is_dir() else []:
        sub_data = redacted(sub, sid, known_subagents.get(sub.stem), redact, f"{sid}/{sub.stem}", cache)
        sub_entries = log_entries(sub_data)
        s = summarize(sub_entries, redact.string(str(REPO)))
        subagents.append({"agent": sub.stem, "models": s["models"], "stats": s["stats"],
                          "log": store_log(sid, sub_data)})
        subagent_entries.append((sub.stem, sub_entries))
    m = {
        "schema": SCHEMA,
        "session_id": sid,
        "status": status,
        **summarize(entries, redact.string(str(REPO))),
        "log": log,
        "subagents": subagents,
        "commits": old.get("commits", []),
        "logs": old.get("logs") or {sha: {"url": url} for sha, url in old.get("uploads", {}).items()},
        # The version of the rules the current log's bytes were made under. A log the rules of a later version
        # leave as it is keeps the version it was made under: until 2026-12-03 every manifest took the new number
        # at its next sync, so the first commit after a bump carried hundreds of manifests whose only change it
        # was (455 of them, on 2026-12-02), in a commit about something else. The rules' own version is
        # REDACTION_POLICY in redaction_rules.py, once; that no stored log would change under it is `check`'s to say.
        "redaction_policy": old["redaction_policy"] if isinstance(old.get("redaction_policy"), int)
        and (old.get("log") or {}).get("sha256") == log["sha256"] else REDACTION_POLICY,
        "generator": "llm-dlc/tools/sync.py",
        # The workspace the session ran in, as its log names it: a summary rendered elsewhere (a promotion's
        # candidate) shortens the paths of edited files by it, as the workspace's own sync does.
        "workspace": workspace,
    }
    save_manifest(sid, m)
    return sid, m, entries, subagent_entries


# --------------------------------------------------------------------------- jj

_describes = 0  # how many `jj describe` calls this process made: cmd_sync re-reads the commit index only after one


def jj(*args: str) -> subprocess.CompletedProcess:
    # Snapshotting must not skip files; the default limit for new files is 1 MiB.
    global _describes
    started = time.perf_counter()
    if args and args[0] == "describe":
        _describes += 1
    # A test that asks about the checkout it runs from (its commits, to compare with what sync works out) reads the
    # repository as it is and snapshots nothing: until 2026-12-04 each such `jj log` took a snapshot of a working copy
    # other sessions were writing, an operation of the real repository a call, a thousand calls a test run.
    asis = ["--ignore-working-copy"] if os.environ.get(UNDER_TEST) and REPO == OWN_REPO else []
    try:
        return subprocess.run([JJ, "--quiet", *asis, "--config", "snapshot.max-new-file-size=100MiB", *args],
                              capture_output=True, text=True, timeout=60, cwd=REPO)
    finally:
        perf.count(f"subprocess jj {args[0]}")
        perf.count(f"subprocess jj {args[0]} seconds", time.perf_counter() - started)


def has_jj() -> bool:
    return (REPO / ".jj").is_dir() and os.access(JJ, os.X_OK)


COMMIT_TEMPLATE = ('change_id ++ "\\t" ++ commit_id ++ "\\t" ++ immutable ++ "\\t" ++ '
                   'json(description) ++ "\\n"')


def jj_commits(revset: str, must: bool = False) -> list[dict]:
    r = jj("log", "--no-graph", "-r", revset, "-T", COMMIT_TEMPLATE)
    if must and r.returncode:
        raise RuntimeError(f"jj: {r.stderr.strip()[:300]}")
    out = []
    for line in r.stdout.splitlines():
        cid, commit, immutable, desc = line.split("\t", 3)
        out.append({"change_id": cid, "commit_id": commit, "immutable": immutable == "true",
                    "description": json.loads(desc)})
    return out


def repo_web_url() -> str | None:
    """https URL of the `origin` remote on GitHub (or a similar forge), if there is one."""
    url = _cmd("git", "-C", str(REPO), "config", "--get", "remote.origin.url")
    m = re.match(r"^(?:git@([^:]+):|ssh://git@([^/]+)/|https://([^/]+)/)(.+?)(?:\.git)?/?$", url)
    return f"https://{m[1] or m[2] or m[3]}/{m[4]}" if m else None


def summary_url(sid: str) -> str:
    rel = f"{summary_path(sid).relative_to(REPO)}"
    base = repo_web_url()
    return f"{base}/blob/{DEFAULT_BRANCH}/{rel}" if base else rel


def _is_session_trailer(line: str, sid: str) -> bool:
    return bool(re.match(rf"^{TRAILER}: {re.escape(sid)}(\s|$)", line)
                or (re.match(rf"^({'|'.join(LINK_TRAILERS)}): ", line) and f"/{sid}/" in line))


def set_trailer(desc: str, sid: str, sha: str) -> str:
    """Replace this session's trailers (any old sha, or none) with the identifier of the given log:
    `LLM-Trace: SESSION sha256:LOG`, and nothing else. The identifier is true from the moment the commit is made
    and stays so: `sync.py trace REV` says what it resolves to now (the session's summary, the log's URL once a
    promotion published it, or where the log waits until then). Until 2026-11-21 two link lines stood above it,
    `LLM-Trace-Summary` (a URL on `main`) and `LLM-Trace-Log` (the CDN's URL): both were promises about a
    promotion that had not happened yet. Commits that carry them keep them, and every reader takes either form."""
    lines = [ln for ln in desc.rstrip("\n").split("\n") if not _is_session_trailer(ln, sid)]
    body = "\n".join(lines).rstrip("\n")
    # Join an existing trailer block (e.g. Co-Authored-By) rather than start a new paragraph.
    sep = "\n" if re.search(r"(^|\n)[A-Za-z][A-Za-z-]*: .+$", body) else ("\n\n" if body else "")
    return f"{body}{sep}{TRAILER}: {sid} sha256:{sha}\n"


def cmd_trace(args: list[str]) -> int:
    """`sync.py trace [REV]`: what the LLM-Trace lines of a commit (default @-) resolve to in this checkout now.
    For each: the session and its summary, and the log: public at its URL, withdrawn and why, or pending, with
    where it is stored meanwhile. Reads no working copy and contacts nothing."""
    if len(args) > 1:
        print("usage: sync.py trace [REV]", file=sys.stderr)
        return 2
    r = jj("--ignore-working-copy", "log", "--no-graph", "-r", args[0] if args else "@-", "-T", COMMIT_TEMPLATE)
    if r.returncode:
        print(f"cannot read that revision: {r.stderr.strip()[:200]}", file=sys.stderr)
        return 1
    roots = None
    for row in r.stdout.splitlines():
        change, commit, _, desc = row.split("\t", 3)
        desc = json.loads(desc)
        found = [(sid, sha) for sid, sha in TRAILER_RE.findall(desc)]
        print(f"{change[:12]} {commit[:12]}  {commit_summary(desc) or '(no description)'}" + ("" if found else "\n  no LLM-Trace line"))
        for sid, sha in found:
            m = load_manifest(sid)
            info = (m.get("logs") or {}).get(sha) if sha else None
            print(f"  session {sid}" + (f"  {m.get('title') or ''}".rstrip() if m else "  (no manifest of it in this checkout: its workspace's line brings it)"))
            if m:
                print(f"    summary  {summary_path(sid).relative_to(REPO)}")
            if not sha:
                print("    log      not named (a trailer from before logs were named by their hash)")
                continue
            if info and info.get("withdrawn"):
                state = f"withdrawn: {info['withdrawn']}"
                if info.get("withheldOccurrence"):
                    state += f" (restricted occurrence {info['withheldOccurrence']})"
            elif info and info.get("url"):
                state = f"public  {info['url']}"
            elif (new := sealed_again(m.get("logs"), sha)):
                url = published_as(m.get("logs"), sha)[1]
                state = (f"sealed again before its upload as {new[:12]}, with the values a person approved put back and the "
                         "values of review kinds nobody approved redacted: " + (f"public  {url}" if url else "pending")
                         + "; the log as the commit names it is in the private archive")
            elif log_path(sid, sha).exists():
                state = "pending: stored in this workspace; a promotion uploads it"
            else:
                roots = workspace_roots() if roots is None else roots
                rel = log_path(sid, sha).relative_to(REPO)
                where = next((str(root) for root in roots if (root / rel).exists()), None)
                state = (f"pending: stored in the workspace {where}; a promotion takes it from there" if where else
                         "pending, and stored in no workspace of this machine" + ("" if info else "; the manifest here does not list it"))
            print(f"    log      {sha[:12]}  {state}")
            print(f"    originals  python3 llm-dlc/tools/artifacts.py list --session {sid}")
    return 0


def commit_summary(desc: str) -> str | None:
    """The summary line, or None while the change has no message besides trailers."""
    first = desc.strip().split("\n", 1)[0]
    return None if not first or re.match(r"^[A-Za-z][A-Za-z-]*: ", first) and not commit_body(desc) else first


def commit_body(desc: str) -> str:
    """The description without its summary line and trailer block: the change's narrative."""
    paras = desc.strip().split("\n\n")[1:]
    if paras and all(re.match(r"^[A-Za-z][A-Za-z-]*: ", ln) for ln in paras[-1].split("\n")):
        paras = paras[:-1]
    return "\n\n".join(paras).strip()


def session_trailers(desc: str) -> list[tuple[str, str]]:
    return TRAILER_RE.findall(desc)


def link_commits(sid: str, m: dict, current: bool, publishing: bool = False) -> None:
    """Stamp this session's trailer on the mutable changes it made, then record every
    change that carries its trailer (mutable or not) in the manifest.

    A session "made" the mutable ancestors of @ created while it ran, plus @ itself if the
    session is the one running now (`current`), except a change that carries the runtime trailer,
    which came from a released copy on a user's machine (llm-dlc/retired.md) and is never stamped. @ is re-stamped with the latest log on every
    sync, together with the manifest in its tree, so the two always agree. Other changes are
    stamped once, if they have no trailer for this session yet, and then left alone;
    immutable ones are never touched. When publishing, every change below @ is about to be
    pushed unchanged, so its git SHA is recorded now rather than by a later commit.

    A `commit --only` makes its commit beside the working copy (BESIDE): that change stands where @ does above, and
    @ itself, which then holds other sessions' files or a merge in progress, is stamped for nobody. The ancestors
    are that change's too: those of a merge in progress reach the other line's commits through its second parent,
    and the commit made is not built on them (until 2026-12-04 they were described again with this session's
    trailer and listed in its manifest)."""
    at = BESIDE["change"] if BESIDE else jj_commits("@")[0]["change_id"]
    if m.get("started") and m.get("ended"):
        made = (f'mutable() & ::{at if BESIDE else "@"} & author_date(after:"{m["started"]}") & author_date(before:"{m["ended"]}")'
                f' & ~(empty() & description(exact:""))')
        if BESIDE:
            made = f"({made}) ~ {BESIDE['working']}"
        if current:
            made = f"({made}) | {at if BESIDE else '@'}"
        for c in jj_commits(made):
            if runtime_made(c["description"]):
                continue  # contributed from a released copy: no session here made it, whenever it is dated
            stamped = any(s_id == sid and sha for s_id, sha in session_trailers(c["description"]))
            if c["change_id"] != at and stamped:
                continue
            new = set_trailer(c["description"], sid, m["log"]["sha256"])
            if new != c["description"]:
                jj("describe", "-r", c["change_id"], "-m", new)
    commits = []
    # jj lists children first; the manifest lists commits oldest first.
    for c in reversed(jj_commits(f'description(substring:"{TRAILER}: {sid}")')):
        shas = [s for s_id, s in TRAILER_RE.findall(c["description"]) if s_id == sid]
        commits.append({"change_id": c["change_id"],
                        "commit_id": c["commit_id"] if c["immutable"] or (publishing and c["change_id"] != at) else None,
                        "immutable": c["immutable"],
                        "summary": commit_summary(c["description"]),
                        "body": commit_body(c["description"]),
                        "log_sha256": (shas[0] or None) if shas else None,
                        # A fold keeps both descriptions: every further log of the session it names (VF-096).
                        **({"also_log_sha256": list(dict.fromkeys(x for x in shas[1:] if x and x != shas[0]))}
                           if any(x and x != shas[0] for x in shas[1:]) else {})})
    m["commits"] = commits
    save_manifest(sid, m)


def commit_logs(c: dict) -> list:
    """Every log a commit entry of a manifest names. A commit names one log of a session as a rule, but a fold
    (jj squash of one change into another) keeps both descriptions, and with them both trailers (VF-096): the
    first is `log_sha256`, which the pages and metrics read, and any others are `also_log_sha256`."""
    return [sha for sha in [c.get("log_sha256"), *(c.get("also_log_sha256") or [])] if sha]


def finalize_logs(sid: str, m: dict) -> None:
    """m["logs"] lists every log still referenced (current, subagents, commit trailers) with its
    sizes and, once uploaded, its URL. Local snapshots nothing references any more are deleted."""
    keep = {m["log"]["sha256"]} | {s["log"]["sha256"] for s in m.get("subagents", [])}
    keep |= {sha for c in m.get("commits", []) for sha in commit_logs(c)}
    keep |= {sha for sha, info in m.get("logs", {}).items() if info.get("withheldOccurrence")}
    keep |= {new for sha in sorted(keep) if (new := sealed_again(m.get("logs"), sha))}  # what a kept log was published as
    logs = {}
    for sha in sorted(keep):
        entry = {"bytes": None, "lines": None, "gzip_bytes": None, "url": None, **(m.get("logs", {}).get(sha) or {})}
        if None in (entry["bytes"], entry["lines"], entry["gzip_bytes"]) and log_path(sid, sha).exists():
            entry.update(log_info(sid, sha))  # a log never changes: its name is its hash
        logs[sha] = entry
    m["logs"] = logs
    for path in (session_dir(sid) / "logs").glob("*.jsonl.gz"):
        if path.name.split(".")[0] not in keep:
            path.unlink()
    save_manifest(sid, m)


# --------------------------------------------------------------------------- summary and index

def notes_path(sid: str) -> Path:
    """An optional hand-written note on a session, for what its log and commits cannot say."""
    return SESSION_NOTES / f"{sid}.md"


def summary_path(sid: str) -> Path:
    return session_dir(sid) / "summary.md"


def _when(ts: str | None) -> str:
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).strftime("%Y-%m-%d %H:%M UTC") if ts else "?"


def _clip(text: str, limit: int) -> str:
    """Shorten at a paragraph or line break, closing a code fence the cut left open."""
    text = text.strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    cut = cut[:max(cut.rfind("\n\n"), cut.rfind("\n"), limit // 2)].rstrip()
    if cut.count("```") % 2:
        cut += "\n```"
    return cut + "\n\n*… (shortened; the log has the full text)*"


def _escape_html(text: str) -> str:
    """Keep `<placeholder>` text visible on GitHub, which would drop it as an unknown tag.
    Code spans and fenced blocks are left alone: they already render literally."""
    parts = re.split(r"(```.*?```|`[^`\n]*`)", text, flags=re.S)
    return "".join(p if i % 2 else p.replace("<", "&lt;") for i, p in enumerate(parts))


def _prompt_text(e: dict) -> str:
    text = re.sub(r"<system-reminder>.*?</system-reminder>", "", text_of(e["message"]), flags=re.S)
    return re.sub(r"\x1b\[[0-9;]*m", "", text).strip()


def _turn_md(n: int, turn: list[dict], repo_prefix: str) -> str | None:
    """One prompt and its outcome, or one line for a slash command; None for noise."""
    first, text = turn[0], _prompt_text(turn[0])
    if first.get("isCompactSummary"):
        return f"*{_when(first.get('timestamp'))}: context compacted; the conversation continues from a summary.*"
    if cmd := re.search(r"<command-name>(.*?)</command-name>", text):
        out = re.search(r"<local-command-stdout>(.*?)</local-command-stdout>", text, re.S)
        return f"*{_when(first.get('timestamp'))}: `{cmd[1]}`{': ' + out[1].strip() if out else ''}*"
    if not text or text.startswith("<local-command") or re.fullmatch(r"/\S+", text):
        return None
    tools, files, reply = {}, [], ""
    for e in turn:
        for b in blocks(e.get("message")) if e.get("type") == "assistant" else []:
            if b.get("type") == "tool_use":
                tools[b.get("name")] = tools.get(b.get("name"), 0) + 1
                for path in edited_paths(b):
                    path = path[len(repo_prefix) + 1:] if path.startswith(repo_prefix + "/") else path
                    files += [path] if path not in files else []
            elif b.get("type") == "text" and b.get("text", "").strip():
                reply = b["text"]
    quoted = "\n".join("> " + ln if ln else ">" for ln in _escape_html(_clip(text, 800)).split("\n"))
    parts = [f"### {n}. {_when(first.get('timestamp'))}", quoted]
    if reply:
        parts.append("**Reply:**\n\n" + _escape_html(_clip(reply, 1500)))
    meta = []
    if tools:
        meta.append(f"{sum(tools.values())} tool calls ("
                    + ", ".join(f"{k} {v}" for k, v in sorted(tools.items(), key=lambda kv: -kv[1])) + ")")
    if files:
        meta.append("edited " + ", ".join(f"`{f}`" for f in files))
    if meta:
        parts.append("<sub>" + " · ".join(meta) + "</sub>")
    return "\n\n".join(parts)


def render_summary(sid: str, m: dict, entries: list[dict], repo_prefix: str) -> None:
    """Write summary.md from the template. It is derived from the redacted log, the manifest and
    the session's optional hand-written note, which `check` scans for secrets, so it is safe to
    publish and can be rebuilt from a published log and this repo."""
    s, u = m["stats"], m["stats"]["usage"]
    repo = repo_web_url()
    changes = []
    for c in m.get("commits", []):
        ref = f"[`{c['commit_id'][:12]}`]({repo}/commit/{c['commit_id']})" if c.get("commit_id") and repo \
            else f"change `{c['change_id'][:12]}`"
        if not c.get("summary"):  # the working copy before its first commit message
            changes.append(f"### (in progress)\n\n{ref}, not yet described")
            continue
        withdrawn = c.get("log_sha256") and (m.get("logs", {}).get(c["log_sha256"]) or {}).get("withdrawn")
        again = sealed_again(m.get("logs"), c.get("log_sha256"))  # published under another name: the link goes there
        log_ref = (f" · log `{c['log_sha256'][:12]}` withdrawn: {_escape_html(withdrawn)}" if withdrawn
                   else f" · log `{c['log_sha256'][:12]}`, published as [log `{again[:12]}`]({log_url(sid, again)})" if again
                   else f" · [log `{c['log_sha256'][:12]}`]({log_url(sid, c['log_sha256'])})" if c.get("log_sha256") else "")
        changes.append(f"### {_escape_html(c['summary'])}\n\n{ref}{log_ref}"
                       + (f"\n\n{_escape_html(c['body'])}" if c.get("body") else ""))
    turns, n = [], 0
    for turn in turns_of(entries):
        if (md := _turn_md(n + 1, turn, repo_prefix)) is not None:
            n += md.startswith("### ")
            turns.append(md)
    subagents = "".join(f"\n- `{a['agent']}`: {a['stats']['turns']} turns, {a['stats']['tool_calls']} tool calls, "
                        f"[log]({log_url(sid, a['log']['sha256'])})" for a in m.get("subagents", []))
    note = notes_path(sid)
    withdrawn = [f"- `{sha[:12]}`: {_escape_html(info['withdrawn'])}"
                 for sha, info in sorted(m.get("logs", {}).items()) if info.get("withdrawn")]
    notes = ([note.read_text().strip()] if note.exists() else []) + \
            (["**Withdrawn logs**\n\n" + "\n".join(withdrawn)] if withdrawn else [])
    values = {
        "notes": "## Notes\n\n" + "\n\n".join(notes) if notes else "",
        "runs": runs_section(sid),
        "title": m.get("title") or (m.get("first_prompt") or "Untitled session").split("\n")[0][:80],
        "session_id": sid, "status": m["status"],
        "when": f"{_when(m.get('started'))} to {_when(m.get('ended'))}"
                + (f" ({m['duration_seconds'] // 60} min)" if m.get("duration_seconds") else ""),
        "models": ", ".join(f"`{x}`" for x in m.get("models", [])) or "?",
        "client": f"{m['client']['tool']} {m['client']['version'] or ''}".strip(),
        "activity": f"{s['turns']} prompts, {s['api_calls']} API calls, {s['tool_calls']} tool calls "
                    f"({s['tool_errors']} failed), {s['compactions']} compactions",
        "tokens": f"{u['output_tokens']:,} output, {u['input_tokens']:,} input, "
                  f"{u['cache_read_input_tokens']:,} cache read, {u['cache_creation_input_tokens']:,} cache write; "
                  f"peak context {s['peak_context_tokens']:,}",
        "log_url": log_url(sid, m["log"]["sha256"]),
        "log_sha256": m["log"]["sha256"],
        "log_sha256_short": m["log"]["sha256"][:12],
        "log_size": f"{m['log']['gzip_bytes'] / 1e6:.1f} MB",
        "changes": "\n\n".join(changes) or "*No commits yet.*",
        "turns": "\n\n".join(turns) or "*No prompts yet.*",
        "files": "\n".join(f"- `{f}`" for f in m.get("files_touched", [])) or "*None.*",
        "tools": ", ".join(f"{k} {v}" for k, v in m.get("tools", {}).items()) or "*None.*",
        "subagents": subagents.strip() or "*None.*",
    }
    text = string.Template(SUMMARY_TEMPLATE.read_text()).safe_substitute(values)
    write_if_changed(summary_path(sid), re.sub(r"\n{3,}", "\n\n", text).rstrip() + "\n")


# --------------------------------------------------------------------------- run records
#
# feature-loop.sh keeps a record of each run in llm-dlc/loop-summaries/ (gitignored): its header
# names the session, then come the instruction, a line per commit and how the run ended. The record
# holds local paths, so it is published only as a copy redacted by the transcripts' rules, beside
# the session it names (runs/<record>.md), and linked from that session's summary. A record still
# being written is published as it stands and again as it grows: a run that was killed never writes
# an end line, and would otherwise never be published. Only the default workspace publishes: the
# records of a run that worked in another workspace are that workspace's until run_records.py copies
# them into the default one, which no command of a run does today.

RUN_HEADER = re.compile(r"^Started (?P<started>[^,\n]+), .*?\bsession (?P<sid>[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\b",
                        re.M)
RUN_END = re.compile(r"^(?P<how>Ended|Stopped|Interrupted) (?P<when>\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)(?P<rest>.*)$", re.M)
RUN_CYCLE = re.compile(r"^- cycle \d+, ", re.M)
RUNS_BEGIN, RUNS_END = "<!-- runs:begin (generated by llm-dlc/tools/sync.py) -->", "<!-- runs:end -->"


def runs_dir(sid: str) -> Path:
    return session_dir(sid) / "runs"


def run_copies(sid: str) -> list[Path]:
    """A session's published run records, oldest first (their names start with the start time)."""
    return sorted(runs_dir(sid).glob("*.md"))


def publishes_runs() -> bool:
    """Whether this checkout publishes run records: the default workspace, or a checkout without jj.
    The default workspace is the one that holds the repository, whose .jj/repo is a directory; in a
    workspace added later it is a file naming that one. Told without running jj, as sync runs none."""
    return not (REPO / ".jj").is_dir() or (REPO / ".jj" / "repo").is_dir()


def run_records() -> list[tuple[Path, str | None]]:
    """Each record feature-loop.sh wrote in LOOP_SUMMARIES, with the session its header names (None if
    it names none). Other files there, such as integration reports, are not runs."""
    out = []
    for path in sorted(LOOP_SUMMARIES.glob("*.md")) if LOOP_SUMMARIES.is_dir() else []:
        text = path.read_text(errors="replace")
        if text.startswith("# Feature loop:"):
            # the session whose log holds the run: the Codex thread the record names, for a loop Codex carried
            out.append((path, (loop_stats.record_session(text) or m["sid"]) if (m := RUN_HEADER.search(text)) else None))
    return out


def redacted_record(path: Path, redact: Redactor) -> str:
    """A run record as published: every line through the rules that redact the transcripts."""
    return "\n".join(redact.string(line) for line in path.read_text(errors="replace").split("\n"))


def publish_runs(redact: Redactor) -> None:
    """Write the redacted copy of each record whose session has a trace here, if it changed."""
    if not publishes_runs():
        return
    with perf.phase("run records"):
        for path, sid in run_records():
            if sid and manifest_path(sid).exists():
                write_if_changed(runs_dir(sid) / path.name, redacted_record(path, redact))
                remember_marked(redact, sid)  # a value of a review kind is a marker in the copy, as in a log


def run_notes(redact: Redactor | None = None) -> list[str]:
    """For `check`: the records that are not published, or not as they stand now."""
    records = run_records()
    if records and not publishes_runs():
        return [f"{len(records)} run record(s) in {LOOP_SUMMARIES.relative_to(REPO)} are not published here: "
                f"only the default workspace publishes them"]
    notes, redact = [], redact or Redactor()
    for path, sid in records:
        if sid is None:
            notes.append(f"run record {path.name} names no session, so it is not published")
        elif not manifest_path(sid).exists():
            notes.append(f"run record {path.name}: its session {sid} has no trace here, so it is not published")
        elif not (copy := runs_dir(sid) / path.name).exists() or copy.read_text() != redacted_record(path, redact):
            notes.append(f"run record {path.name} has changed since it was last published (the next sync publishes it)")
    return notes


def run_line(copy: Path) -> str:
    """One run in a summary's list, read from the published copy: start, end, cycles, how it ended."""
    text = copy.read_text(errors="replace")
    started = m["started"] if (m := RUN_HEADER.search(text)) else "?"
    cycles = len(RUN_CYCLE.findall(text))
    ends = list(RUN_END.finditer(text))
    if ends:
        end = ends[-1]
        how = f"{end['how']}{end['rest']}".strip()
        span, how = f"{started} to {end['when']}", how if how.endswith(".") else how + "."
    else:
        span, how = f"from {started}", "No end recorded: still running when last published, or stopped without a line."
    return (f"- [{copy.stem}](runs/{copy.name}): {span}, {cycles} cycle{'' if cycles == 1 else 's'} with a commit. "
            + _escape_html(how))


def runs_section(sid: str) -> str:
    """The summary's list of the session's loop runs, between markers so that a summary rendered
    elsewhere can be brought up to date in place (splice_runs); empty for a session with none."""
    if not (copies := run_copies(sid)):
        return ""
    return (f"{RUNS_BEGIN}\n## Loop runs\n\nThe runs of `llm-dlc/tools/feature-loop.sh` this session worked in, "
            "each with its record, redacted: the instruction, a line per commit, and how the run ended.\n\n"
            + "\n".join(run_line(c) for c in copies) + f"\n{RUNS_END}")


def splice_runs(sid: str) -> bool:
    """Bring the list of runs in a session's summary.md up to date without rendering the rest, for a
    session whose transcript is not here to render it from. Whether the summary was written."""
    path, block = summary_path(sid), runs_section(sid)
    if not path.exists():
        return False
    text = path.read_text()
    if RUNS_BEGIN in text and RUNS_END in text:
        start, end = text.index(RUNS_BEGIN), text.index(RUNS_END) + len(RUNS_END)
        text = text[:start] + block + text[end:]
    elif block:
        at = text.find("\n## Changes\n")
        text = text[:at + 1] + block + "\n\n" + text[at + 1:] if at >= 0 else text.rstrip() + "\n\n" + block + "\n"
    else:
        return False
    return write_if_changed(path, text)


INDEX_BEGIN, INDEX_END = "<!-- index:begin (generated by llm-dlc/tools/sync.py) -->", "<!-- index:end -->"


def metrics_path(sid: str) -> Path:
    return session_dir(sid) / "metrics.json"


def session_metrics(sid: str, m: dict, entries: list[dict], redact: Redactor,
                    subagents: list[tuple[str, list[dict]]] | None = None) -> str:
    """metrics.json of a session, from its redacted logs and manifest and from the price list.
    `subagents`: (agent, entries) of the manifest's subagent logs, when the caller has them.
    The file leaves out the row for each model call and tool call and names their text by its digest
    (metrics.bounded); `sync.py events SESSION` builds that text again."""
    return metrics.dumps(metrics.bounded(whole_metrics(sid, m, entries, redact, subagents)))


def whole_metrics(sid: str, m: dict, entries: list[dict], redact: Redactor,
                  subagents: list[tuple[str, list[dict]]] | None = None) -> dict:
    """Everything metrics.py makes of a session's logs, the per-call tables included."""
    if subagents is None:
        subagents = [(s["agent"], log_entries(load_log(sid, s["log"]["sha256"]) or b"")) for s in m.get("subagents", [])]
    return metrics.session(m, entries, subagents, json.loads(PRICING.read_text()), redact.string)


def metrics_files(manifests: dict[str, dict] | None = None) -> list[tuple[dict, dict]]:
    """(manifest, metrics.json) of every session that has both, oldest first: what the files over all
    sessions are made from. Read once for the lot of them."""
    manifests = all_manifests() if manifests is None else manifests
    found = [(m, json.loads(metrics_path(sid).read_text())) for sid, m in manifests.items()
             if m.get("schema") == SCHEMA and metrics_path(sid).exists()]
    found.sort(key=lambda pair: pair[0].get("started") or "")
    return found


def render_rollup(manifests: dict[str, dict] | None = None, found: list[tuple[dict, dict]] | None = None) -> str:
    """llm-dlc/traces/metrics.json: a function of the session metrics files, like the overview."""
    found = metrics_files(manifests) if found is None else found
    return metrics.dumps(metrics.rollup(found, json.loads(PRICING.read_text())))


# The loops added up (loop_stats.py): which prompts of which session were a loop's, by the published
# run records, and what the verification jobs a cycle submitted came to. Paths by function, not by
# constant, so that a test that points TRACES and REPO elsewhere points these there too.

def loops_data_path() -> Path:
    return TRACES / "loops.json"


def loops_page_path() -> Path:
    return TRACES / "loops.md"


def proposed_sources() -> list[dict]:
    """The sources this machine's jobs fetched from outside its allow list and no person has answered yet
    (jobs/pipeline.py `proposed_sources`, the user's rule of 2026-11-29): none when the pipeline cannot be read."""
    import importlib.util
    try:
        spec = importlib.util.spec_from_file_location("jobs_pipeline_sources", Path(__file__).resolve().parents[2] / "jobs" / "pipeline.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.proposed_sources()
    except Exception:  # noqa: BLE001  (a check that cannot read the pipeline still checks the rest)
        return []


def verification_layout():
    """verification/layout.py: a job and its result by id, flat or under the day it was submitted."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("verification_layout", Path(__file__).resolve().parents[2] / "verification" / "layout.py")
    layout = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(layout)
    return layout


def verification_jobs() -> list[dict]:
    """Each verification job (verification/jobs/ID.json) with what its result, if it has one, says
    it took (verification/results/ID/result.json), as loop_stats reads them. A file that is not
    JSON, or not a job, is left out: the pipeline's own `validate` is what reports it."""
    layout = verification_layout()
    out = []
    for path in layout.jobs(REPO).values():
        try:
            job = json.loads(path.read_text())
            submitted, links = job.get("submitted") or {}, job.get("links") or {}
            row = {"id": job["id"], "at": submitted.get("at"), "session": submitted.get("session"),
                   "supersedes": job.get("supersedes"), "examples": links.get("examples") or []}
            result = (layout.find_result(REPO, job["id"]) or REPO / layout.result_rel(job["id"])) / "result.json"
            if result.exists():
                r = json.loads(result.read_text())
                usage = r.get("usage") or {}
                row.update(status=r.get("status"), wall_seconds=usage.get("wallSeconds") or r.get("wallSeconds"),
                           cpu_seconds=usage.get("cpuSeconds"), peak_memory_bytes=usage.get("peakMemoryBytes"))
        except (ValueError, KeyError, TypeError, AttributeError, OSError):
            continue
        out.append(row)
    return out


def render_loops(manifests: dict[str, dict] | None = None, found: list[tuple[dict, dict]] | None = None) -> tuple[str, str]:
    """(llm-dlc/traces/loops.json, llm-dlc/traces/loops.md): a function of the session metrics files,
    the manifests, the published run records and the verification jobs, so a sync rewrites them
    identically and `check` can tell when they are stale."""
    found = metrics_files(manifests) if found is None else found
    records = [(copy.stem, copy.read_text(errors="replace")) for m, _ in found for copy in run_copies(m["session_id"])]
    try:
        doc = loop_stats.loops(found, records, verification_jobs(), json.loads(PRICING.read_text()))
        return metrics.dumps(doc), loop_stats.page(doc)
    except Exception as e:  # noqa: BLE001: statistics must never stop a commit, least of all a loop's own
        # Whatever a record, a session file or a job holds that loop_stats cannot read, the commit
        # under way goes on: the two files say what failed, and `check` warns until it is fixed.
        failed = loop_stats.failure(f"{type(e).__name__}: {e}")
        return metrics.dumps(failed), loop_stats.page(failed)


def loops_warnings() -> list[str]:
    """For `check`: the loop statistics on disk are a report of a failure, not statistics."""
    try:
        error = json.loads(loops_data_path().read_text()).get("error")
    except (OSError, ValueError):
        return []  # missing or unreadable is check_global_files' error
    return [f"{loops_data_path().relative_to(REPO)}: the loop statistics could not be computed ({error}); "
            "the commits are unaffected, and llm-dlc/tools/loop_stats.py needs a fix"] if error else []


def metrics_problems(sid: str, m: dict, data, redact: Redactor, checks: CheckCache | None = None,
                     logs: list[str | None] | None = None, rendered: bool = True) -> tuple[list[str], list[str]]:
    """(errors, warnings) for a session's metrics.json. Without the log here, as in a fresh clone,
    the file can only be read. With it, the file must be what the log gives, and its token totals
    must equal the manifest's, which `summarize` counts separately. data may be a function giving
    the log. With `checks`, `logs` is the SHA-256 of the content of the log and of each subagent
    log as stored (None for one not stored): whether the file is what they give is then worked out
    once for each set of inputs."""
    path = metrics_path(sid)
    if not path.exists():
        return [f"{sid}: metrics.json is missing (run: python3 llm-dlc/tools/sync.py sync {sid})"], []
    text = path.read_text()
    doc = json.loads(text)
    errors, warnings = [], []
    if doc.get("schema") not in (metrics.SCHEMA, metrics.WHOLE_SCHEMA):  # the whole document until a rendering
        errors.append(f"{sid}: metrics.json has unknown schema {doc.get('schema')}")
    elif rendered and doc.get("schema") != metrics.SCHEMA:
        errors.append(f"{sid}: metrics.json still holds its per-call tables (run sync)")
        data = None   # said once: it cannot be what a rendering gives
    if not rendered:  # between two renderings the file describes an earlier log of the session (RENDERING)
        data = None
    if data is not None:
        key = same = None
        if checks is not None and logs is not None:
            key = "metrics:" + sha256(json.dumps([tools_digest(), logs, m, text, PRICING.read_text()], sort_keys=True,
                                                 ensure_ascii=False).encode())
            if (entry := checks.get(key)) is not None:
                perf.count("metrics cache hits")
                same = entry["same"]
        if same is None:
            same = text == session_metrics(sid, m, log_entries(data() if callable(data) else data), redact)
            if key:
                checks.put(key, {"same": same})
        if not same:
            errors.append(f"{sid}: metrics.json does not match the log and manifest (run sync)")
    usages = [m["stats"]["usage"]] + [s["stats"]["usage"] for s in m.get("subagents", [])]
    pairs = (("input_tokens", "input_tokens"), ("output_tokens", "output_tokens"),
             ("cache_read_tokens", "cache_read_input_tokens"), ("cache_write_tokens", "cache_creation_input_tokens"))
    for ours, theirs in pairs if rendered else ():
        if doc.get("totals", {}).get(ours) != sum(u[theirs] for u in usages):
            errors.append(f"{sid}: {ours} in metrics.json differs from the manifest")
    if unpriced := doc.get("totals", {}).get("unpriced_calls"):
        models = [r["model"] for r in doc.get("by_model", []) if r["unpriced_calls"]]
        warnings.append(f"{sid}: {unpriced} model call(s) count as $0: add {models} to llm-dlc/pricing.json")
    return errors, warnings


def promotion_watermark() -> list[tuple[str, str]]:
    """The row of the overview that says which promotion was on record when the page was rendered: the one that made
    the remote's `main` what this repository last saw it to be (promotion.latest). A page is rendered when it is
    asked for, not when `main` moves, and a promotion writes no page: a reader of `main` tells from this row that
    the page is of an earlier promotion, and that the logs a later one published are not counted as uploaded in it
    yet (`sync.py release render` brings it up). No row where the repository knows of no promotion."""
    try:
        import promotion  # llm-dlc/tools/promotion.py
        found = promotion.latest(sys.modules[__name__])
    except Exception:
        return []
    if not found or not found["record"].get("id"):
        return []
    return [("Rendered when `main` was", f"`{found['commit'][:12]}`, promotion `{found['record']['id']}`")]


def write_index() -> None:
    """llm-dlc/index.json lists every session with the commits it made, so a reader can go from
    a commit or a date to a session without opening every manifest. The same rows are rendered as
    a table in llm-dlc/README.md, between the index markers."""
    rows, manifests, standing = [], all_manifests(), standing_sessions()
    for sid, m in manifests.items():
        if m.get("schema") != SCHEMA:
            continue
        rows.append({
            "session_id": sid, "title": m.get("title"), "status": m.get("status"),
            **({"role": standing[sid]["role"]} if sid in standing else {}),
            "started": m.get("started"), "ended": m.get("ended"), "models": m.get("models", []),
            "turns": m.get("stats", {}).get("turns"),
            "log_sha256": m.get("log", {}).get("sha256"),
            "manifest": str(manifest_path(sid).relative_to(CHANGES)),
            "summary": str(summary_path(sid).relative_to(CHANGES)),
            "commits": [{k: c.get(k) for k in ("change_id", "commit_id", "summary")} for c in m.get("commits", [])],
        })
    rows.sort(key=lambda r: r["started"] or "")
    index = {"schema": INDEX_SCHEMA, "sessions": rows}
    write_if_changed(INDEX, json.dumps(index, indent=2, ensure_ascii=False) + "\n")
    if CHANGES_README.exists():
        # The standing sessions first, under their roles, then every other session (VF-074).
        held = [r for r in rows if r.get("role")]
        table = (["**Standing sessions**, meant to stay open for days in a role (`sync.py standing`):", "",
                  "| Role | Started | Session | Prompts | Commits | Status |", "|---|---|---|---|---|---|"]
                 + [f"| {r['role'].replace('|', '/')} | {_when(r['started'])} | "
                    f"[{r['session_id'][:8]}]({r['summary']}) | {r['turns']} | {len(r['commits'])} | {r['status']} |"
                    for r in sorted(held, key=lambda r: r["started"] or "")]
                 + ["", "**Every other session:**", ""]) if held else []
        table += ["| Started | Session | Prompts | Commits | Status |", "|---|---|---|---|---|"]
        for r in reversed(rows):
            if r.get("role"):
                continue
            title = (r["title"] or r["session_id"]).replace("|", "\\|")
            table.append(f"| {_when(r['started'])} | [{title}]({r['summary']}) | {r['turns']} | "
                         f"{len(r['commits'])} | {r['status']} |")
        readme = CHANGES_README.read_text()
        start, end = readme.find(INDEX_BEGIN), readme.find(INDEX_END)
        if 0 <= start < end:
            write_if_changed(CHANGES_README, readme[:start + len(INDEX_BEGIN)] + "\n" + "\n".join(table) + "\n" + readme[end:])
    write_if_changed(TRACES_README, render_traces_readme(manifests))
    found = metrics_files(manifests)
    write_if_changed(METRICS_ROLLUP, render_rollup(found=found))
    data, page = render_loops(found=found)
    write_if_changed(loops_data_path(), data)
    write_if_changed(loops_page_path(), page)
    decisions.render_all(DECISIONS)


def _table(header: list[str], rows: list[list]) -> str:
    """A Markdown table; a header cell ending in `>` right-aligns its numeric column."""
    names = [h.rstrip(">") for h in header]
    rules = ["---:" if h.endswith(">") else "---" for h in header]
    return "\n".join("| " + " | ".join(str(c) for c in row) + " |" for row in [names, rules, *rows])


def _elapsed(seconds: int | None) -> str:
    if seconds is None:
        return "?"
    minutes = seconds // 60
    days, hours, mins = minutes // 1440, minutes // 60 % 24, minutes % 60
    return f"{days} d {hours} h" if days else f"{hours} h {mins} min" if hours else f"{mins} min"


def _cached_share(u: dict) -> str:
    read = u["input_tokens"] + u["cache_read_input_tokens"] + u["cache_creation_input_tokens"]
    return f"{u['cache_read_input_tokens'] / read:.1%}" if read else "n/a"


def render_traces_readme(manifests: dict[str, dict] | None = None) -> str:
    """llm-dlc/traces/README.md: every session added up. It is a function of the manifests and the
    session notes alone, so a sync rewrites it identically and `check` can tell when it is stale."""
    manifests = {sid: m for sid, m in (all_manifests() if manifests is None else manifests).items()
                 if m.get("schema") == SCHEMA}
    ordered = sorted(manifests.items(), key=lambda kv: kv[1].get("started") or "")
    active = [(sid, m) for sid, m in ordered if m["stats"]["turns"]]
    idle = [sid for sid, m in ordered if not m["stats"]["turns"]]
    repo = repo_web_url()
    short = lambda sid: f"[`{sid[:8]}`]({sid}/summary.md)"
    title = lambda sid, m: (m.get("title") or sid).replace("|", "\\|")

    usage = {k: sum(m["stats"]["usage"][k] for _, m in active) for k in
             ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")}
    total = lambda key: sum(m["stats"][key] for _, m in active)

    commits: dict[str, dict] = {}  # by change id, in order of first appearance
    for sid, m in active:
        for c in m.get("commits", []):
            if c.get("summary"):  # not the working copy
                entry = commits.setdefault(c["change_id"], {**c, "sessions": []})
                entry["commit_id"] = entry.get("commit_id") or c.get("commit_id")
                entry["sessions"].append((sid, c.get("log_sha256")))
    rows = []
    for n, c in enumerate(commits.values(), 1):
        ref = f"[`{c['commit_id'][:8]}`]({repo}/commit/{c['commit_id']})" if c.get("commit_id") and repo \
            else f"change `{c['change_id'][:8]}`"
        traces = ", ".join(short(sid) + (f" ([log]({log_url(sid, sha)}))" if sha else "") for sid, sha in c["sessions"])
        rows.append([n, ref, _escape_html(c["summary"]).replace("|", "\\|"), traces])

    tools: dict[str, list[int]] = {}
    for _, m in active:
        for name, calls in m.get("tools", {}).items():
            tools.setdefault(name, [0, 0])
            tools[name][0] += calls
            tools[name][1] += 1
    calls = sum(c for c, _ in tools.values())

    logs = {(sid, sha): info for sid, m in active for sha, info in m.get("logs", {}).items()}
    gzip_mb = lambda sizes: f"{sum(n or 0 for n in sizes) / 1e6:.1f} MB"  # a log not stored here has no size yet
    notes = [(sid, notes_path(sid).read_text().strip().split("\n")[0]) for sid in manifests if notes_path(sid).exists()]
    dates = [m[k] for _, m in active for k in ("started", "ended") if m.get(k)]

    values = {
        "glance": "\n".join(f"| {k} | {v} |" for k, v in [
            ("Sessions", f"{len(active)}" + (f", plus {len(idle)} empty" if idle else "")),
            ("Period", f"{_when(min(dates))} to {_when(max(dates))}" if dates else "?"),
            ("Prompts", f"{total('turns'):,}"),
            ("Model calls", f"{total('api_calls'):,}"),
            ("Tool calls", f"{total('tool_calls'):,} ({total('tool_errors'):,} failed)"),
            ("Compactions", f"{total('compactions'):,}"),
            ("Subagents", f"{sum(len(m.get('subagents', [])) for _, m in active):,}"),
            ("Tokens written", f"{usage['output_tokens']:,}"),
            ("Tokens read", f"{usage['input_tokens'] + usage['cache_read_input_tokens'] + usage['cache_creation_input_tokens']:,}"
                            f" ({_cached_share(usage)} from cache)"),
            ("Commits with a trace", f"{len(commits):,}"),
            ("Log snapshots", f"{len(logs):,} ({gzip_mb(i.get('gzip_bytes', 0) for i in logs.values())} gzipped, "
                              f"{sum(1 for i in logs.values() if i.get('url')):,} uploaded)"),
            *promotion_watermark(),
        ]),
        "sessions": _table(
            ["Started", "Session", "Status", "Elapsed", "Models", "Prompts>", "Model calls>", "Tool calls>", "Failed>",
             "Compactions>", "Peak context>", "Commits>"],
            [[_when(m.get("started")), f"[{title(sid, m)}]({sid}/summary.md)", m["status"],
              _elapsed(m.get("duration_seconds")), ", ".join(f"`{x}`" for x in m.get("models", [])) or "?",
              f"{m['stats']['turns']:,}", f"{m['stats']['api_calls']:,}", f"{m['stats']['tool_calls']:,}",
              f"{m['stats']['tool_errors']:,}", f"{m['stats']['compactions']:,}",
              f"{m['stats']['peak_context_tokens']:,}", sum(1 for c in m.get("commits", []) if c.get("summary"))]
             for sid, m in active]),
        "empty": ("Empty sessions, with no prompts: " + ", ".join(short(sid) for sid in idle) + ".") if idle else "",
        "tokens": _table(
            ["Session", "Written>", "Fresh input>", "Cache write>", "Cache read>", "Cached>", "Read per token written>"],
            [[short(sid), f"{u['output_tokens']:,}", f"{u['input_tokens']:,}", f"{u['cache_creation_input_tokens']:,}",
              f"{u['cache_read_input_tokens']:,}", _cached_share(u),
              f"{(u['input_tokens'] + u['cache_read_input_tokens'] + u['cache_creation_input_tokens']) / u['output_tokens']:,.0f}"
              if u["output_tokens"] else "n/a"]
             for sid, u in ((sid, m["stats"]["usage"]) for sid, m in active)]),
        "tools": _table(["Tool", "Calls>", "Share>", "Sessions>"],
                        [[f"`{name}`", f"{c:,}", f"{c / calls:.1%}", s]
                         for name, (c, s) in sorted(tools.items(), key=lambda kv: (-kv[1][0], kv[0]))]),
        "commits": _table(["#>", "Commit", "Summary", "Sessions"], rows) if rows else "*No commits yet.*",
        "logs": _table(
            ["Session", "Snapshots>", "Uploaded>", "Size>", "Latest log"],
            [[short(sid), len(m.get("logs", {})), sum(1 for i in m.get("logs", {}).values() if i.get("url")),
              gzip_mb(i.get("gzip_bytes", 0) for i in m.get("logs", {}).values()),
              f"[`{m['log']['sha256'][:12]}`]({log_url(sid, m['log']['sha256'])})"
              if m["log"]["sha256"] in m.get("logs", {}) and m["logs"][m["log"]["sha256"]].get("url")
              else f"`{m['log']['sha256'][:12]}`, not uploaded"]
             for sid, m in active]),
        "notes": "\n".join(f"- [`{sid[:8]}`](../session-notes/{sid}.md): {line}" for sid, line in notes) or "*None.*",
    }
    text = string.Template(TRACES_README_TEMPLATE.read_text()).safe_substitute(values)
    return re.sub(r"\n{3,}", "\n\n", text).rstrip() + "\n"


# --------------------------------------------------------------------------- Langfuse (OTLP/JSON)

def _id(n: int, *parts: str) -> str:
    return hashlib.sha256("/".join(parts).encode()).hexdigest()[: 2 * n]


def _attr(key: str, value) -> dict:
    if isinstance(value, bool):
        v = {"boolValue": value}
    elif isinstance(value, int):
        v = {"intValue": str(value)}
    else:
        s = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        v = {"stringValue": s if len(s) <= MAX_ATTR else s[:MAX_ATTR] + "…[truncated]"}
    return {"key": key, "value": v}


def _span(trace_id, span_id, parent, name, start, end, attrs) -> dict:
    s = {"traceId": trace_id, "spanId": span_id, "name": name, "kind": 1,
         "startTimeUnixNano": str(start), "endTimeUnixNano": str(max(end, start)),
         "attributes": [_attr(k, v) for k, v in attrs.items() if v not in (None, "", [])]}
    if parent:
        s["parentSpanId"] = parent
    return s


def turns_of(entries: list[dict]) -> list[list[dict]]:
    turns, cur = [], None
    for e in entries:
        if is_prompt(e):
            cur = [e]
            turns.append(cur)
        elif cur is not None and e.get("type") in ("assistant", "user"):
            cur.append(e)
    return turns


def turn_spans(sid: str, n: int, turn: list[dict], m: dict) -> list[dict]:
    prompt = turn[0]
    tid = _id(16, sid, prompt["uuid"])
    root = _id(8, tid, "root")
    spans, tools, msgs, last_ts, answer = [], {}, {}, ts_ns(prompt["timestamp"]), ""
    for e in turn[1:]:
        t = ts_ns(e.get("timestamp"))
        if e["type"] == "assistant":
            msg = e.get("message") or {}
            key = msg.get("id") or e.get("uuid")
            g = msgs.setdefault(key, {"start": last_ts, "end": t, "msg": msg, "blocks": []})
            g["end"] = t
            g["blocks"] += blocks(msg)
            for b in blocks(msg):
                if b.get("type") == "tool_use":
                    tools[b.get("id")] = {"name": b.get("name"), "input": b.get("input"), "start": t}
                elif b.get("type") == "text" and b.get("text", "").strip():
                    answer = b["text"]
        else:
            for b in blocks(e.get("message")):
                if b.get("type") == "tool_result" and b.get("tool_use_id") in tools:
                    tools[b["tool_use_id"]].update(end=t, output=b.get("content"), error=b.get("is_error"))
        last_ts = t or last_ts
    for key, g in msgs.items():
        u = g["msg"].get("usage") or {}
        spans.append(_span(tid, _id(8, tid, "gen", key), root, "llm", g["start"], g["end"], {
            "langfuse.observation.type": "generation",
            "gen_ai.request.model": g["msg"].get("model"),
            "gen_ai.usage.input_tokens": int(u.get("input_tokens") or 0),
            "gen_ai.usage.output_tokens": int(u.get("output_tokens") or 0),
            "langfuse.observation.usage_details": {k: int(v) for k, v in u.items() if isinstance(v, int)},
            "langfuse.observation.output": [b for b in g["blocks"] if b.get("type") != "thinking" or b.get("thinking")],
        }))
    for tu_id, tool in tools.items():
        spans.append(_span(tid, _id(8, tid, "tool", tu_id), root, tool["name"] or "tool",
                           tool["start"], tool.get("end", tool["start"]), {
            "langfuse.observation.type": "tool",
            "langfuse.observation.input": tool["input"],
            "langfuse.observation.output": tool.get("output"),
            "langfuse.observation.level": "ERROR" if tool.get("error") else None,
        }))
    end = max([last_ts] + [ts_ns(e.get("timestamp")) for e in turn])
    spans.append(_span(tid, root, None, f"turn {n}", ts_ns(prompt["timestamp"]), end, {
        "langfuse.trace.name": m.get("title") or "claude-code session",
        "session.id": sid,
        "langfuse.trace.input": text_of(prompt.get("message")),
        "langfuse.trace.output": answer,
        "langfuse.trace.tags": ["claude-code"],
        "langfuse.trace.metadata.turn": n,
        "langfuse.trace.metadata.manifest": str(manifest_path(sid).relative_to(REPO)),
        # None (left out) for a session no sync has stored a log of yet: its turns are sent all the same
        "langfuse.trace.metadata.log_sha256": (m.get("log") or {}).get("sha256"),
    }))
    return spans


def langfuse_state(sid: str) -> dict:
    """What has been sent of a session: "exported", the prompt uuids of the turns sent; "complete",
    the log found to have nothing more to send; "hook_cursor", where the Stop hook reads from."""
    try:
        state = json.loads((STATE / f"{sid}.json").read_text())
    except (OSError, ValueError):
        return {"exported": []}
    return state if isinstance(state, dict) and isinstance(state.get("exported"), list) else {"exported": []}


def save_langfuse_state(sid: str, state: dict) -> None:
    atomic_write(STATE / f"{sid}.json", json.dumps(state))


def export_langfuse(sid: str, entries: list[dict], m: dict, live: bool, first_turn: int = 1) -> int:
    """Send the turns of entries not sent yet. first_turn: the number of the first turn in entries,
    when they are the end of a transcript."""
    if (config := langfuse_config()) is None:
        return 0
    host, pk, sk = config
    done = set(langfuse_state(sid)["exported"])
    turns = turns_of(entries)
    if live:  # the last turn may still be running; the Stop hook exports it when it ends
        turns = turns[:-1]
    pending = [(n, t) for n, t in enumerate(turns, first_turn) if t[0]["uuid"] not in done]
    if not pending:
        return 0
    spans = [s for n, t in pending for s in turn_spans(sid, n, t, m)]
    body = {"resourceSpans": [{"resource": {"attributes": [_attr("service.name", "claude-code")]},
                               "scopeSpans": [{"scope": {"name": "llm-traces/sync.py"}, "spans": spans}]}]}
    req = urllib.request.Request(f"{host}/api/public/otel/v1/traces", data=gzip.compress(json.dumps(body).encode()),
                                 method="POST", headers={
        "Content-Type": "application/json", "Content-Encoding": "gzip",
        "Authorization": "Basic " + base64.b64encode(f"{pk}:{sk}".encode()).decode()})
    perf.count("network requests langfuse")
    with urllib.request.urlopen(req, timeout=15) as r:
        r.read()
    state = langfuse_state(sid)  # read again: keep what else it records
    state["exported"] = sorted(set(state["exported"]) | done | {t[0]["uuid"] for _, t in pending})
    save_langfuse_state(sid, state)
    return len(pending)


# --------------------------------------------------------------------------- CDN upload

def log_url(sid: str, sha: str) -> str:
    return f"{CDN_BASE}/raw-traces/{sid}/{sha}.jsonl.gz"


def cdn_folder() -> Path | None:
    """The folder that stands in for the CDN and its bucket (LLM_TRACES_CDN=dir:PATH), as a rehearsal of a promotion
    sets it (rehearsal.py); None for the real ones. It is taken only as a rehearsal sets it, all of it: the
    rehearsal names itself (ITL_REHEARSAL), the folder is in the folder that rehearsal made and marked, and the
    state folder is in there too, so that what a command then records of a log, a publication fact or an upload,
    is never read as said of the CDN. Set any other way (beside the machine's own state folder, beside any state
    folder that is not the rehearsal's, with no rehearsal named, or to anything but a folder) it is refused and
    never passed over: whoever set it meant that nothing be published. Until 2026-12-02 any state folder but
    `~/.local/state` was enough, and the variables of a kept rehearsal left in a shell made `sync.py upload`
    record a log as public that was in a folder."""
    where = os.environ.get("LLM_TRACES_CDN", "")
    if not where:
        return None
    if not where.startswith("dir:") or not where[4:]:
        raise RuntimeError("LLM_TRACES_CDN must be dir:PATH, a folder that stands in for the CDN; nothing was sent anywhere")
    if STATE.resolve() == (Path.home() / ".local" / "state" / "llm-traces").resolve():
        raise RuntimeError("LLM_TRACES_CDN names a stand-in for the CDN, and the state folder is this machine's own: what was recorded "
                           "there would be read as published; nothing was sent anywhere")
    folder, named = Path(where[4:]), os.environ.get("ITL_REHEARSAL", "")
    root = folder.resolve().parent
    if not named or root.name != named or not (root / REHEARSAL_MARK).is_file() or root not in STATE.resolve().parents:
        raise RuntimeError("LLM_TRACES_CDN names a stand-in for the CDN, and this is not the rehearsal it belongs to (ITL_REHEARSAL names "
                           "a rehearsal, whose own folder holds the stand-in and the state folder): what was recorded would be read as "
                           "published. Nothing was sent anywhere")
    return folder


REHEARSAL_MARK = "rehearsal"                 # a file in the folder a rehearsal made, which holds its stand-ins
REHEARSAL_CHECKOUT = "in-the-loop-rehearsal"  # a file in the .git of a rehearsal's clean clone, naming the rehearsal


def rehearsal_checkout() -> str | None:
    """The rehearsal this checkout is the clean clone of, or None. Such a clone knows no remote but a folder, and
    everything else it would write to is a stand-in only in the environment its rehearsal gave the writer: kept
    with `--keep` and entered from an ordinary shell, a command there would reach the real CDN, this machine's
    state folder and its archive."""
    try:
        return (REPO / ".git" / REHEARSAL_CHECKOUT).read_text().strip() or None
    except OSError:
        return None


def rehearsal_state() -> str | None:
    """The rehearsal whose folder this command's state folder is in, or None. That folder holds copies of this
    machine's facts with the rehearsal's own added: records that logs are public, at their real addresses, of logs
    it put in a folder."""
    try:
        for parent in STATE.resolve().parents:
            # The mark names the folder it is in, as a rehearsal writes it: a stray file of that name is none.
            if (parent / REHEARSAL_MARK).is_file() and (parent / REHEARSAL_MARK).read_text().strip() == parent.name:
                return parent.name
    except OSError:
        pass
    return None


def rehearsal_problem() -> str | None:
    """Why no command runs here, for what a rehearsal left, or None. Both ways: a rehearsal's clean clone is used
    by that rehearsal alone, with its state folder, and a rehearsal's state folder by its clone alone. Until
    2026-12-02 only the first was asked, of the clone and the rehearsal's name: with a kept rehearsal's
    XDG_STATE_HOME left set in a shell, every command but `upload` ran in any checkout and read that the
    rehearsal's logs were public, and a session's next sync would have written those addresses into its manifest,
    after which nothing uploads the log."""
    clone, state, named = rehearsal_checkout(), rehearsal_state(), os.environ.get("ITL_REHEARSAL")
    if clone and not (named == clone == state):
        return (f"this checkout is the clean clone of the rehearsal {clone}, kept to be looked at. No command runs in it outside "
                "that rehearsal: its remote is a stand-in, and everything else it would write to is real")
    if state and state != clone:
        return (f"this command's state folder is the rehearsal {state}'s (XDG_STATE_HOME names a folder of it), and this checkout is "
                "not that rehearsal's clone: what the folder records as public was put in a folder. Nothing was done; unset it")
    return None


def real_cdn(what: str) -> None:
    """Refuse a request to the real CDN, its bucket or its provider while a folder stands in for them."""
    if cdn_folder() is not None:
        raise RuntimeError(f"{what}: a folder stands in for the CDN (LLM_TRACES_CDN), and nothing of a rehearsal reaches the real one")


class NotInStandIn(FileNotFoundError):
    """The folder that stands in for the CDN has no object under a log's name."""


def fetch_log(url: str) -> bytes:
    if (folder := cdn_folder()) is not None:
        try:
            return gzip.decompress((folder / url.removeprefix(CDN_BASE + "/")).read_bytes())
        except FileNotFoundError:
            raise NotInStandIn(f"the stand-in for the CDN has nothing at {url}") from None
    perf.count("network requests CDN")
    req = urllib.request.Request(url, headers={"User-Agent": "llm-traces-sync"})
    with transfers.budget().admit("cdn", "GET") as slot:  # a CDN check is a request like any other: admitted, measured
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        slot.record["bytes"] = len(data)
    return gzip.decompress(data)


def remote_matches(url: str, sha: str) -> bool:
    return served(url, sha) == "ok"


def served(url: str, sha: str) -> str:
    """What the CDN serves at a log's URL, as transfers.classify names it: `ok` (content with that SHA-256),
    `absent` (it answered that there is none), `mismatch` (other bytes under the log's name), `unauthorized`, or
    `retryable` (no usable answer: nothing is known of what it holds)."""
    try:
        return "ok" if hashlib.sha256(fetch_log(url)).hexdigest() == sha else "mismatch"
    except urllib.error.HTTPError as e:
        return transfers.classify(e, status=e.code)
    except NotInStandIn:
        return "absent"
    except (EOFError, gzip.BadGzipFile, zlib.error):
        return "mismatch"
    except OSError:
        return "retryable"


class UploadRecord:
    """The durable upload record, on this machine only: for each log ("SESSION/SHA256") a push
    started to upload, "attempted" (written before wrangler starts: the object may be in R2) or
    "verified" (the CDN served the log's content afterwards), with the time. A log not in it was
    never attempted from here. Written through on every change, atomically, so an interrupted push
    leaves it accurate. It tells the cases apart for a person and for the next push, which says
    which logs an interrupted one may have uploaded; what is uploaded is still decided by the
    manifests and the CDN, which also cover uploads from other machines."""

    def __init__(self, path: Path | None = None) -> None:
        self.path, self.lock = path or UPLOADS, threading.Lock()
        try:
            entries = json.loads(self.path.read_text())
            self.entries = entries if isinstance(entries, dict) else {}
        except (OSError, ValueError):
            self.entries = {}

    def state(self, sid: str, sha: str) -> str | None:
        return (self.entries.get(f"{sid}/{sha}") or {}).get("state")

    def mark(self, sid: str, sha: str, state: str | None) -> None:
        """Record a log's new state (None: forget it, as after `unpublish`), durably, before returning."""
        with self.lock:
            key = f"{sid}/{sha}"
            if state is None and key not in self.entries:
                return
            if state is None:
                del self.entries[key]
            else:
                self.entries[key] = {"state": state, "at": datetime.now().isoformat(timespec="seconds")}
            atomic_write(self.path, json.dumps(self.entries, indent=1, sort_keys=True) + "\n", private=True)


def upload_jobs() -> tuple[int, int]:
    """(logs handled at once, puts at once). Logs overlap their CDN reads with each other and with
    the puts. Through R2's S3 API (R2Client) every log may put at once. Through wrangler, puts run
    one at a time unless LLM_TRACES_PUT_JOBS says otherwise: every wrangler process uses the one
    OAuth login, and whether several that refresh it at once keep it valid is untested."""
    def number(name: str, default: int) -> int:
        try:
            return max(1, int(os.environ.get(name, default)))
        except ValueError:
            return default
    # The host's budget (transfers.py) is what bounds the requests in flight, whoever makes them: these are how many
    # threads of this command wait for its slots, and never more than it has.
    budget = transfers.budget().settings
    jobs = min(number("LLM_TRACES_UPLOAD_JOBS", UPLOAD_JOBS), budget["requests"])
    return jobs, min(number("LLM_TRACES_PUT_JOBS", jobs if R2Client.configured() else PUT_JOBS), budget["writes"])


class R2Client:
    """R2's S3-compatible API, signed with AWS Signature Version 4 (region "auto"), from the token in
    R2_CREDENTIALS: PUT, DELETE and HEAD of one object, standard library only. Thread-safe: it
    keeps no connection. Errors name the S3 error code only, never a key or a signature."""
    SERVICE, REGION = "s3", "auto"

    def __init__(self, account_id: str, access_key_id: str, secret_access_key: str) -> None:
        if not re.fullmatch(r"[0-9a-f]{32}", account_id):
            raise ValueError(f"{R2_CREDENTIALS}: account_id is not a Cloudflare account id")
        self.host = f"{account_id}.r2.cloudflarestorage.com"
        self.access_key_id, self._secret = access_key_id, secret_access_key

    @staticmethod
    def configured() -> bool:
        return R2_CREDENTIALS.exists()

    @classmethod
    def from_file(cls, path: Path | None = None) -> "R2Client":
        c = read_r2_credentials(path)
        missing = [k for k in ("account_id", "access_key_id", "secret_access_key") if not c.get(k)]
        if missing:
            raise ValueError(f"{path or R2_CREDENTIALS} lacks {', '.join(missing)}")
        return cls(c["account_id"], c["access_key_id"], c["secret_access_key"])

    def signed_headers(self, method: str, path: str, headers: dict[str, str], payload_sha256: str,
                       at: datetime) -> dict[str, str]:
        """headers plus host, x-amz-date, x-amz-content-sha256 and Authorization, every header signed.
        path: the request path, already URI-encoded; no query string is used."""
        amz_date, day = at.strftime("%Y%m%dT%H%M%SZ"), at.strftime("%Y%m%d")
        headers = {**headers, "x-amz-date": amz_date, "x-amz-content-sha256": payload_sha256}
        canon = {k.lower().strip(): " ".join(str(v).split()) for k, v in headers.items()}
        canon.setdefault("host", self.host)
        names = sorted(canon)
        request = "\n".join([method, path, "", *(f"{k}:{canon[k]}" for k in names), "", ";".join(names), payload_sha256])
        scope = f"{day}/{self.REGION}/{self.SERVICE}/aws4_request"
        to_sign = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope, hashlib.sha256(request.encode()).hexdigest()])
        key = f"AWS4{self._secret}".encode()
        for part in (day, self.REGION, self.SERVICE, "aws4_request"):
            key = hmac.new(key, part.encode(), hashlib.sha256).digest()
        signature = hmac.new(key, to_sign.encode(), hashlib.sha256).hexdigest()
        return {**headers, "host": canon["host"], "Authorization":
                f"AWS4-HMAC-SHA256 Credential={self.access_key_id}/{scope}, SignedHeaders={';'.join(names)}, Signature={signature}"}

    def request(self, method: str, bucket: str, key: str, body: bytes = b"", headers: dict[str, str] | None = None,
                timeout: float = 300) -> int:
        """The response status; raises RuntimeError for any other than 2xx (404 too, except for HEAD)."""
        real_cdn(f"R2 {method}")
        path = "/" + urllib.parse.quote(f"{bucket}/{key}", safe="/-_.~")
        signed = self.signed_headers(method, path, headers or {}, hashlib.sha256(body).hexdigest(),
                                     datetime.now(timezone.utc))
        signed.pop("host")  # urllib sends the same Host itself
        req = urllib.request.Request(f"https://{self.host}{path}", data=body if method == "PUT" else None,
                                     method=method, headers=signed)
        perf.count(f"network requests R2 {method}")
        with transfers.budget().admit(f"r2:{bucket}", method, write=method in ("PUT", "DELETE"),
                                      size=len(body) if method == "PUT" else None) as slot:
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    r.read()
                    return r.status
            except urllib.error.HTTPError as e:
                if (method == "HEAD" and e.code == 404) or (e.code == 412 and "if-none-match" in {k.lower() for k in headers or {}}):
                    slot.record["outcome"] = transfers.classify(status=e.code)
                    return e.code
                code = re.search(rb"<Code>([A-Za-z]{1,64})</Code>", e.read(4096) or b"")
                slot.record["outcome"] = transfers.classify(status=e.code)
                raise RuntimeError(f"R2 {method} {bucket}/{key}: HTTP {e.code}"
                                   + (f" {code.group(1).decode()}" if code else "")) from None

    def put(self, bucket: str, key: str, path: Path) -> bool:
        """Create the object if none is there: a log is named by its content, so one already under its name is
        never written over (what it holds is judged by reading it back through the CDN). Whether it was created."""
        return self.request("PUT", bucket, key, path.read_bytes(), {"content-type": "application/gzip", "if-none-match": "*"}) != 412

    def delete(self, bucket: str, key: str) -> None:
        self.request("DELETE", bucket, key)

    def exists(self, bucket: str, key: str) -> bool:
        return self.request("HEAD", bucket, key) != 404


def put_log(key: str, path: Path) -> None:
    """Put a log in R2 at key ("raw-traces/SESSION/SHA.jsonl.gz" in CDN_BUCKET): through the S3 API
    with an R2 token, through wrangler otherwise. Raises RuntimeError if it fails. In a rehearsal the bucket is a
    folder (cdn_folder), which like the bucket creates an object only where there is none."""
    if (folder := cdn_folder()) is not None:
        dest = folder / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(f".{dest.name}.{os.getpid()}.{threading.get_ident()}")
        shutil.copyfile(path, tmp)
        try:
            os.link(tmp, dest)
        except FileExistsError:
            pass
        finally:
            os.unlink(tmp)
        perf.count("stand-in CDN puts")
        return
    if R2Client.configured():
        perf.count("r2 puts")
        R2Client.from_file().put(CDN_BUCKET, key, path)
        return
    if not WRANGLER.exists():
        raise FileNotFoundError("wrangler is not installed and there is no R2 token; run: python3 llm-dlc/tools/sync.py init")
    # wrangler's put replaces whatever is under the name, where the S3 path only creates: the bucket is asked first,
    # and nothing is sent unless it answers that the name is free (until 2026-12-03 the fallback wrote over an object).
    held = wrangler_holds(f"{CDN_BUCKET}/{key}", path)
    if held == "same":
        return  # the log is there already: nothing to put
    if held == "other":
        raise RuntimeError(f"the bucket holds other bytes under {key}: nothing was written over")
    if held != "absent":
        raise RuntimeError(f"wrangler could not say what the bucket holds under {key} ({held}): nothing was put, since its put would "
                           "replace an object")
    r = wrangler_put(f"{CDN_BUCKET}/{key}", path)
    if r.returncode != 0:
        raise RuntimeError(f"wrangler r2 object put failed:\n{r.stdout}{r.stderr}")


def wrangler_get(key: str, dest: Path) -> subprocess.CompletedProcess:
    real_cdn("wrangler r2 object get")
    perf.count("subprocess wrangler r2 get")
    with transfers.budget().admit("wrangler", "GET") as slot:
        r = subprocess.run([NODE, str(WRANGLER), "r2", "object", "get", key, "--remote", "--file", str(dest)],
                           cwd=CDN_DIR, capture_output=True, text=True, timeout=300,
                           env={**os.environ, "WRANGLER_SEND_METRICS": "false"})
        slot.record["outcome"] = "ok" if r.returncode == 0 else "absent" if WRANGLER_ABSENT.search(r.stdout + r.stderr) else "retryable"
        return r


# What wrangler says of a key the bucket does not hold (R2's NoSuchKey). Any other failure is no answer.
WRANGLER_ABSENT = re.compile(r"specified key does not exist|NoSuchKey|\b404\b", re.I)


def wrangler_holds(key: str, path: Path) -> str:
    """What the bucket holds under a name the fallback is about to put: `absent`, `same` (the bytes of `path`),
    `other` (an object with other bytes), or the reason it could not be told. Two uploaders that both find the
    name free can still both put: wrangler has no put that only creates, which the S3 path has."""
    held = Path(tempfile.mkdtemp(prefix="held-", dir=STATE if STATE.is_dir() else None)) / "object"
    try:
        try:
            r = wrangler_get(key, held)
        except (OSError, subprocess.SubprocessError) as e:
            return f"{type(e).__name__}: {e}"[:200]
        if r.returncode != 0:
            said = " ".join((r.stdout + r.stderr).split())
            return "absent" if WRANGLER_ABSENT.search(said) else (said[-200:] or f"wrangler ended with {r.returncode}")
        try:
            with open(held, "rb") as theirs, open(path, "rb") as ours:
                return "same" if hashlib.file_digest(theirs, "sha256").digest() == hashlib.file_digest(ours, "sha256").digest() else "other"
        except OSError as e:
            return f"what wrangler fetched could not be read ({e.strerror})"
    finally:
        shutil.rmtree(held.parent, ignore_errors=True)


def wrangler_put(key: str, path: Path) -> subprocess.CompletedProcess:
    real_cdn("wrangler r2 object put")
    perf.count("subprocess wrangler r2 put")
    with transfers.budget().admit("wrangler", "PUT", write=True, size=path.stat().st_size) as slot:
        r = subprocess.run([NODE, str(WRANGLER), "r2", "object", "put", key, "--remote",
                            "--file", str(path), "--content-type", "application/gzip"],
                           cwd=CDN_DIR, capture_output=True, text=True, timeout=300,
                           env={**os.environ, "WRANGLER_SEND_METRICS": "false"})
        slot.record["outcome"] = "ok" if r.returncode == 0 else "retryable"
        return r


def withdrawn_logs() -> set[tuple[str, str]]:
    """(session, log) of every log this machine has on record as withdrawn (promotion.py's publication facts): a log
    withheld in one workspace is then sent from none, whichever command asks and whatever its own manifest says."""
    import promotion
    return {(sid, digest.split(":", 1)[1]) for (sid, digest), fact in promotion.publications(sys.modules[__name__]).items()
            if fact.get("disposition") == "withdrawn"}


class UploadStopped(Exception):
    """A log not uploaded because the upload was interrupted before its put started."""


class Uploader:
    """Puts logs in R2, several at once (upload_jobs). Each log is first looked for on the CDN; one
    not served there is verified against its name and scanned, then put, then read back through the
    CDN. Verifying and scanning take turns (the redactor and caches are not shared between
    threads) and read the caches `check` keeps: by the stored .gz bytes, then by content, so a
    log is scanned again only if check has not scanned exactly that content under these rules.
    With LLM_TRACES_FULL=1 nothing is taken from them."""

    def __init__(self, redact: Redactor, scans: ScanCache | None = None, checks: CheckCache | None = None,
                 record: UploadRecord | None = None, puts: int = 1, where=None, place=None) -> None:
        self.redact = redact
        self.where = where or log_path  # (session, log) -> the .gz file to send: a workspace's, or one the archive gave
        # (session, content) -> the .gz file of a log sealed again before its upload: in this checkout's traces, or
        # where a release keeps what it publishes, which changes no workspace.
        self.place = place or (lambda sid, data: log_path(sid, store_log(sid, data)["sha256"]))
        self.resealed: dict[tuple[str, str], dict] = {}  # (session, log) -> what it was sealed again as, and why
        self.scans = scans or ScanCache(redact, path=None)
        self.checks = checks or CheckCache(redact, path=None)
        self.record = record or UploadRecord()
        self.withdrawn = withdrawn_logs()
        self.cpu, self.puts = threading.Lock(), threading.Semaphore(puts)
        # Set on an interrupt, here or in cmd_upload: a worker freed by it would otherwise start the next
        # queued log before the pool is shut down. A put already running finishes; none starts after.
        self.stopped = threading.Event()

    def __call__(self, sid: str, sha: str) -> str:
        """Put one log in R2 (unless the CDN already serves it) and prove the CDN returns its bytes.
        Nothing the current redactor would change may go public."""
        try:
            return self.upload(sid, sha)
        except BaseException as e:
            if not isinstance(e, Exception):  # KeyboardInterrupt or SystemExit in this worker
                self.stopped.set()
            raise

    def stop_point(self, sid: str, sha: str) -> None:
        if self.stopped.is_set():
            raise UploadStopped(f"log {sha[:12]} of {sid} not uploaded: the upload was interrupted")

    def upload(self, sid: str, sha: str) -> str:
        self.stop_point(sid, sha)
        if (sid, sha) in self.withdrawn:
            raise RuntimeError(f"refusing to upload log {sha[:12]} of {sid}: it is on record as withdrawn on this machine")
        url = log_url(sid, sha)
        if remote_matches(url, sha):
            transfers.note_public(f"{sid}/{sha}", None)  # a case raised when it served other bytes is over
            self.record.mark(sid, sha, "verified")
            return url
        path = self.where(sid, sha)
        with self.cpu:
            stored = self.checks.snapshot(path, by_stat=False)  # by the bytes about to be sent, never by the file's stat
            if stored is None:
                raise FileNotFoundError(f"log {sha[:12]} of {sid} is neither stored locally nor on the CDN")
            actual, size, data, gz = stored
            if actual != sha:
                raise RuntimeError(f"refusing to upload log {sha[:12]} of {sid}: its content does not match its name")
            found = self.scans.hits(sid, actual, data if data is not None else (lambda gz=gz: decompress(gz)), size)
            if leaks := self.redact.cached_leaks(found):
                raise RuntimeError(f"refusing to upload log {sha[:12]} of {sid}: unredacted {leaks}")
            again = self.sealed_again(sid, sha, found, data if data is not None else decompress(gz)) if self.redact.reseals(found) else None
            del data, gz
            if again is not None and (sid, again["sha256"]) in self.withdrawn:
                raise RuntimeError(f"refusing to upload log {sha[:12]} of {sid}: sealed again it is log {again['sha256'][:12]}, which is "
                                   "on record as withdrawn on this machine. The withdrawal stands for this log too")
            if again is None:  # as it was sealed; what the rules leave for a person is said, as it always was
                for warning in self.redact.cached_review(found):
                    print(f"warn  {sid[:8]}/{sha[:12]}: {warning}")
        named = sha  # the log a commit names; what goes out is that log, or the one it was sealed again as
        if again is not None:
            sha, path = again["sha256"], again["path"]
            url = log_url(sid, sha)
            print(f"note  {sid[:8]}/{named[:12]}: sealed again as {sha[:12]} before its upload: {again['restored']} marker(s) put back "
                  f"to a value a person approved, {again['marked']} value(s) of review kinds redacted")
        if again is None or not remote_matches(url, sha):
            with self.puts:
                self.stop_point(sid, named)
                if {(sid, named), (sid, sha)} & withdrawn_logs():  # asked again here: it may have been withheld since this upload began
                    raise RuntimeError(f"refusing to upload log {named[:12]} of {sid}: it was withdrawn on this machine while its upload waited")
                self.record.mark(sid, sha, "attempted")
                put_log(f"raw-traces/{sid}/{sha}.jsonl.gz", path)
        if not remote_matches(url, sha):
            # Verified from the served URL, apart from the put: a put that created nothing found an object under
            # the log's name, and other bytes there are never written over. That is a person's to look at.
            if served(url, sha) == "mismatch":
                transfers.note_public(f"{sid}/{sha}", "the CDN serves other bytes under this log's name; nothing was written over")
                raise RuntimeError(f"log {sha[:12]} of {sid}: the CDN serves other bytes under its name at {url}. Nothing was "
                                   "written over; `transfers.py attention` lists it for a person")
            raise RuntimeError(f"uploaded {url} but the CDN does not serve content with sha256 {sha}")
        transfers.note_public(f"{sid}/{sha}", None)
        self.record.mark(sid, sha, "verified")
        if again is not None:
            self.resealed[sid, named] = again  # only now: the log it was sealed again as is public
        return url

    def sealed_again(self, sid: str, sha: str, found: dict, data: bytes) -> dict | None:
        """A log that is not public yet, brought to the decisions in force before it goes out (Rules.resealed): a
        marker whose value a person approved since the log was made is put back to the value, and a value of a review
        kind that nobody approved, which a log made before policy 10 holds as found, becomes its marker. The result
        is another log, with another name: it is stored (`place`), read under the rules like any log, and sealed in
        the private archive beside the one it replaces, which stays there as the commit named it. None when nothing
        changes. When the result would hold what the rules remove (a value put back beside text that makes it a
        credential), nothing is put back and that is said: the log is still sealed again for the values of review
        kinds nobody approved, which a log of before policy 10 holds as found, so none goes out for want of a
        restore. A published log never comes here: `upload` asks the CDN first."""
        for restore in (True, False):
            with perf.phase("seal logs again"):
                new, restored, marked = self.redact.resealed(data, restore=restore)
            remember_marked(self.redact, sid)  # the values it marked are kept here, as for a log made now
            digest = sha256(new)
            if digest == sha:
                return None
            entry = self.scans.hits(sid, digest, new)
            if not (leaks := self.redact.cached_leaks(entry)):
                break
            if not restore:  # marking alone takes values out: this cannot be, and nothing unread goes out if it is
                raise RuntimeError(f"refusing to upload log {sha[:12]} of {sid}: sealed again it would hold unredacted {leaks}")
            print(f"warn  {sid[:8]}/{sha[:12]}: with {restored} approved value(s) put back it would hold unredacted {leaks}: "
                  "no value is put back in it, and its markers stay")
        del data
        path = self.place(sid, new)
        again = {"sha256": digest, "path": path, "restored": restored, "marked": marked, "bytes": len(new),
                 "lines": new.count(b"\n"), "gzip_bytes": path.stat().st_size}
        del new
        try:  # "seal again": beside the log it replaces, when that one is in the archive (a test's made-up log is not)
            import artifacts
            if not artifacts.off():
                archive = artifacts.Archive()
                try:
                    if archive.db.execute("SELECT 1 FROM objects WHERE access='ordinary' AND digest=? AND encoding='gzip'", (sha,)).fetchone():
                        archive.seal_log(path, digest, f"llm-dlc/traces/{sid}/logs/{digest}.jsonl.gz", session=sid,
                                         notes={"stage": "sealed again before its upload", "replaces": sha, "restored": restored,
                                                "marked": marked, "workspace": REPO.name})
                finally:
                    archive.close()
        except Exception:
            log(traceback.format_exc())
        perf.count("trace logs sealed again before their upload")
        return again


def upload_log(sid: str, sha: str, redact: Redactor) -> str:
    """One log, as cmd_upload would put it, without its caches."""
    return Uploader(redact)(sid, sha)


def cmd_upload(include_at: bool = False, full: bool = False) -> int:
    """Upload every log a commit points at (and subagent logs), then record the URLs: each in its
    manifest as soon as the CDN serves it, so an interrupted push keeps what it verified."""
    try:
        real_cdn("sync.py upload")  # a rehearsal publishes through its writer alone: an upload here would write URLs into manifests
    except RuntimeError as e:
        print(f"not uploaded: {e}", file=sys.stderr)
        return 1
    failed, redact = 0, Redactor()
    full = full or full_audit([])
    # @'s log can still be replaced; upload it only when @ is about to be frozen (include_at).
    at = jj_commits("@")[0]["change_id"] if has_jj() and not include_at else None
    manifests, todo = all_manifests(), []
    for sid, m in manifests.items():
        if m.get("schema") != SCHEMA:
            continue
        wanted = {sha for c in m.get("commits", []) if c["change_id"] != at for sha in commit_logs(c)}
        wanted |= {s["log"]["sha256"] for s in m.get("subagents", [])}
        # A push also publishes each session's current log, which its committed manifest names: a session
        # that made no commit (one opened and left empty, say) would otherwise never be uploaded, and
        # check fails on every other machine, where the log is neither stored nor on the CDN.
        if include_at and m.get("log", {}).get("sha256"):
            wanted.add(m["log"]["sha256"])
        logs = m.setdefault("logs", {})
        todo += [(sid, sha) for sha in sorted(wanted)
                 if not logs.get(sha, {}).get("url") and not logs.get(sha, {}).get("withdrawn") and not published_as(logs, sha)[1]]
    gone = withdrawn_logs()
    # A withdrawal of the log a log was sealed again as stands for the log itself: sealed again it would be that log.
    again_gone = {(sid, sha) for sid, sha in todo if (new := sealed_again(manifests[sid].get("logs"), sha))
                  and ((sid, new) in gone or (manifests[sid]["logs"].get(new) or {}).get("withdrawn"))}
    if kept_back := sorted((set(todo) & gone) | again_gone):
        # Withheld in another workspace of this machine, whose manifest is not this one's: the fact is what says so.
        print(f"{len(kept_back)} log(s) are on record as withdrawn on this machine and are not uploaded: "
              + ", ".join(f"{sid[:8]}/{sha[:12]}" for sid, sha in kept_back))
        todo = [pair for pair in todo if pair not in set(kept_back)]
    record = UploadRecord()
    if interrupted := [f"{sid[:8]}/{sha[:12]}" for sid, sha in todo if record.state(sid, sha)]:
        print(f"{len(interrupted)} log(s) an earlier push started to upload are looked for on the CDN first: "
              + ", ".join(interrupted))
    jobs, puts = upload_jobs()
    uploader = Uploader(redact, ScanCache(redact, trusted=not full), CheckCache(redact, trusted=not full), record, puts)
    import promotion  # llm-dlc/tools/promotion.py: each publication is a fact, recorded when it is verified
    facts = []

    def served(sid: str, sha: str, url: str) -> None:
        if again := uploader.resealed.get((sid, sha)):
            # What went out is the log this one was sealed again as: the manifest names it beside the one the commits
            # name, which is never public, and both are facts (promotion.resealed).
            logs, named, sha = manifests[sid]["logs"], sha, again["sha256"]
            logs.setdefault(named, {})["resealed"] = sha
            logs[sha] = {**{k: again[k] for k in ("bytes", "lines", "gzip_bytes")}, "url": None, **(logs.get(sha) or {})}
            facts.append(promotion.record_publication(sys.modules[__name__], sid, named, "resealed", **{"as": promotion.qualified(sha)},
                                                    restored=again["restored"], marked=again["marked"]))
        manifests[sid]["logs"].setdefault(sha, {})["url"] = url
        save_manifest(sid, manifests[sid])
        facts.append(promotion.record_publication(sys.modules[__name__], sid, sha, "public", url=url,
                                                verified_how="read back through the CDN and hashed"))
        perf.count("logs uploaded or found on the CDN")
        print(f"uploaded {url}")

    with perf.phase("upload"):
        pool = ThreadPoolExecutor(max_workers=jobs)
        running = {pool.submit(uploader, sid, sha): (sid, sha) for sid, sha in todo}
        try:
            for done in as_completed(running):
                sid, sha = running.pop(done)
                try:
                    url = done.result()
                except UploadStopped:  # the interrupt that stopped it is raised by its own future
                    continue
                except (OSError, RuntimeError) as e:
                    print(f"ERROR {e}", file=sys.stderr)
                    failed += 1
                    continue
                served(sid, sha, url)
        finally:  # left early by an exception (Ctrl-C): start nothing new, keep what the CDN serves
            uploader.stopped.set()
            pool.shutdown(wait=True, cancel_futures=True)
            for done, (sid, sha) in running.items():
                if not done.cancelled() and done.exception() is None:
                    served(sid, sha, done.result())
    save_previewed(uploader.scans, uploader.checks)  # adds to what check keeps; drops nothing
    promotion.seal_publications(sys.modules[__name__], facts)  # the copy of those facts that survives this machine
    for sid, m in manifests.items():
        if m.get("schema") == SCHEMA:
            save_manifest(sid, m)
    return 1 if failed else 0


def cloudflare(method: str, path: str, token: str, body: dict | None = None) -> dict:
    real_cdn("the Cloudflare API")
    req = urllib.request.Request(f"https://api.cloudflare.com/client/v4{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    perf.count("network requests Cloudflare API")
    with transfers.budget().admit("cloudflare", method, write=method != "GET") as slot:  # a purge is a request like any other
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            slot.record["outcome"] = transfers.classify(status=e.code)
            return json.load(e)


def purge_url(url: str) -> None:
    """Evict one URL from every Cloudflare edge cache (including Worker Cache API entries)."""
    if not PURGE_TOKEN.exists():
        raise FileNotFoundError(f"no Cloudflare API token at {PURGE_TOKEN} (llm-dlc/specification.md, Storage)")
    token = PURGE_TOKEN.read_text().strip()
    host = urllib.parse.urlsplit(url).hostname
    zones = cloudflare("GET", f"/zones?name={host}", token)
    if not zones.get("success") or not zones.get("result"):
        raise RuntimeError(f"zone lookup for {host} failed: {zones.get('errors')}")
    r = cloudflare("POST", f"/zones/{zones['result'][0]['id']}/purge_cache", token, {"files": [url]})
    if not r.get("success"):
        raise RuntimeError(f"cache purge failed: {r.get('errors')}")


def withdrawal_occurrence(sid: str, sha: str) -> str:
    """All withdrawals refer to a verified restore of the exact log, in restricted custody."""
    import artifacts
    if not re.fullmatch(r"[A-Za-z0-9_-]+", sid) or not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError("invalid session ID or log digest")
    if artifacts.off():
        raise RuntimeError("withdrawal requires archive capture")
    path = log_path(sid, sha)
    archive = artifacts.Archive()
    try:
        return archive.snapshot_for_withdrawal(path, str(path.relative_to(REPO)), sid, sha)
    except artifacts.Unavailable as e:
        raise RuntimeError(str(e)) from e
    finally:
        archive.close()


def cmd_unpublish(args: list[str]) -> int:
    """Take one log off the CDN: delete the R2 object, purge the edge caches, forget the URL.
    With --reason, require a verified restore first and record the reason and occurrence in the manifest.
    The local snapshot stays in place."""
    reason = None
    if len(args) == 4 and args[2] == "--reason" and args[3].strip():
        args, reason = args[:2], args[3].strip()
    if len(args) != 2 or not re.fullmatch(r"[0-9a-f]{64}", args[1]):
        print("usage: sync.py unpublish SESSION_ID SHA256 [--reason TEXT]", file=sys.stderr)
        return 2
    sid, sha = args
    try:
        real_cdn("unpublish")  # a withdrawal is of the real CDN: there is nothing of it to rehearse
    except RuntimeError as e:
        print(f"ERROR {e}", file=sys.stderr)
        return 1
    if reason:
        try:
            occurrence = withdrawal_occurrence(sid, sha)
        except (OSError, RuntimeError, ValueError, EOFError) as e:
            print(f"ERROR {e}", file=sys.stderr)
            return 1
    url = log_url(sid, sha)
    if R2Client.configured():
        try:
            R2Client.from_file().delete(CDN_BUCKET, f"raw-traces/{sid}/{sha}.jsonl.gz")
        except (OSError, RuntimeError, ValueError) as e:
            print(f"ERROR {e}", file=sys.stderr)
            return 1
    else:
        with transfers.budget().admit("wrangler", "DELETE", write=True):
            r = subprocess.run([NODE, str(WRANGLER), "r2", "object", "delete",
                                f"{CDN_BUCKET}/raw-traces/{sid}/{sha}.jsonl.gz", "--remote"],
                               cwd=CDN_DIR, capture_output=True, text=True, timeout=300,
                               env={**os.environ, "WRANGLER_SEND_METRICS": "false"})
        if r.returncode != 0:
            print(f"ERROR wrangler r2 object delete failed:\n{r.stdout}{r.stderr}", file=sys.stderr)
            return 1
    try:
        purge_url(url)
    except (OSError, RuntimeError) as e:
        print(f"ERROR deleted from R2 but not purged: {e}", file=sys.stderr)
        return 1
    UploadRecord().mark(sid, sha, None)
    m = load_manifest(sid)
    entry = m.setdefault("logs", {}).setdefault(sha, {})
    entry.pop("url", None)
    import promotion  # a later fact about the same log, and the latest stands: without one, the fact of its upload
    me = sys.modules[__name__]  # would give every reader of the manifest its URL back, and no upload would send it again
    if reason:
        entry["withdrawn"] = reason
        entry["withheldOccurrence"] = occurrence
        fact = promotion.record_publication(me, sid, sha, "withdrawn", reason=reason, occurrence=occurrence)
    else:
        fact = promotion.record_publication(me, sid, sha, "unpublished", url=url)
    promotion.seal_publications(me, [fact])
    save_manifest(sid, m)
    print(f"unpublished {url}" + (f" and withdrew it: {reason}" if reason else ""))
    if any(sha in commit_logs(c) for c in m.get("commits", [])) and not reason:
        print("note: a commit still points at this log; withdraw it with --reason, or `check` will fail")
    return 0


# --------------------------------------------------------------------------- the repository coordinator

class Busy(Exception):
    """Another operation holds the repository and did not finish within the wait asked for."""


class Operation:
    """One sync.py command that changes the repository, its trace files or the local state they
    depend on, serialized with every other such command on this repository.

    Its lock (flock, so the kernel releases it when the holder dies) is exclusive for commands that
    write and shared for check and scan, which only read: they then never see a sync half done. A
    command waits for the holder, saying which command that is; the commit hook waits at most
    HOOK_LOCK_WAIT seconds and otherwise leaves its commit to the next sync, which stamps it anyway.

    Its journal (journal, done) lists the steps under way that an interruption would leave half
    done. It is written before each such step and cleared after, so it is empty whenever nothing is
    under way, and one left by a holder that was killed is read, and its steps recovered or
    reported, by the next exclusive operation (recover_step). The lock, the journal and the holder's
    name are local, under STATE/locks, keyed by the repository's path."""

    def __init__(self, command: str, exclusive: bool = True, wait: float | None = None) -> None:
        base = STATE / "locks" / hashlib.sha256(str(REPO.resolve()).encode()).hexdigest()[:16]
        self.lock_path, self.owner_path, self.journal_path = (base.with_name(base.name + s) for s in
                                                              (".lock", ".owner", ".journal.json"))
        self.command, self.exclusive, self.wait = command, exclusive, wait
        self.steps: dict[str, dict] = {}
        self.fd, self.outer, self.jj_op, self.serial, self.nested = None, None, None, 0, False
        self.started = datetime.now().isoformat(timespec="seconds")

    def holder(self) -> str:
        try:
            o = json.loads(self.owner_path.read_text())
            os.kill(o["pid"], 0)
            return f"`sync.py {o['command']}` (pid {o['pid']}, since {o['started']})"
        except (OSError, ValueError, KeyError, TypeError):
            return "a `sync.py check` or `scan`"

    def __enter__(self) -> "Operation":
        import fcntl
        global operation
        if operation is not None:  # this process holds it already: a second flock would wait for itself
            self.nested = True
            return operation
        self.lock_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
        mode = fcntl.LOCK_EX if self.exclusive else fcntl.LOCK_SH
        started = time.perf_counter()
        try:
            try:
                fcntl.flock(self.fd, mode | fcntl.LOCK_NB)
            except BlockingIOError:
                holder = self.holder()
                print(f"waiting for {holder} to finish with this repository", file=sys.stderr, flush=True)
                deadline = None if self.wait is None else time.monotonic() + self.wait
                while True:
                    if deadline is None:
                        fcntl.flock(self.fd, mode)
                        break
                    try:
                        fcntl.flock(self.fd, mode | fcntl.LOCK_NB)
                        break
                    except BlockingIOError:
                        if time.monotonic() > deadline:
                            raise Busy(holder) from None
                        time.sleep(0.05)
        except BaseException:
            os.close(self.fd)
            self.fd = None
            raise
        perf.count("lock wait seconds", time.perf_counter() - started)
        if self.exclusive:
            atomic_write(self.owner_path, json.dumps({"command": self.command, "pid": os.getpid(),
                                                      "started": self.started}), private=True)
        self.outer, operation = operation, self
        try:
            self.recover()
        except BaseException:
            self.__exit__(*sys.exc_info())
            raise
        return self

    def __exit__(self, *exc) -> None:
        global operation
        if self.nested:
            return
        operation = self.outer
        try:
            if self.exclusive:
                if not self.steps:
                    self.journal_path.unlink(missing_ok=True)
                self.owner_path.unlink(missing_ok=True)
        finally:
            os.close(self.fd)  # and with it the lock
            self.fd = None

    def save(self) -> None:
        if self.steps:
            atomic_write(self.journal_path, json.dumps({"command": self.command, "pid": os.getpid(),
                                                        "started": self.started, "jj_op": self.jj_op,
                                                        "steps": self.steps}, indent=1), private=True)
        else:
            self.journal_path.unlink(missing_ok=True)

    def recover(self) -> None:
        try:
            old = json.loads(self.journal_path.read_text())
        except FileNotFoundError:
            return
        except ValueError:  # atomic writes make this a file someone else wrote
            old = {"command": "?", "steps": {}}
        if not self.exclusive:
            print(f"warn: `sync.py {old.get('command')}` was interrupted (pid {old.get('pid')}, started "
                  f"{old.get('started')}); the next sync, commit or push recovers what it left", file=sys.stderr)
            return
        lines = [f"`sync.py {old.get('command')}` (pid {old.get('pid')}, started {old.get('started')}) was "
                 f"interrupted" + (f"; `jj op log` shows what it did after operation {old['jj_op']}" if old.get("jj_op") else "")]
        lines += [f"  {recover_step(step)}" for step in old.get("steps", {}).values()]
        print("\n".join(lines), file=sys.stderr)
        log(" | ".join(lines))
        self.journal_path.unlink(missing_ok=True)

    def begin(self, kind: str, **data) -> str:
        if self.jj_op is None and has_jj():
            self.jj_op = jj("op", "log", "-n1", "--no-graph", "--ignore-working-copy", "-T", "id.short(12)").stdout.strip()
        self.serial += 1
        key = f"{self.serial}"
        self.steps[key] = {"kind": kind, **data}
        self.save()
        return key

    def update(self, key: str, **data) -> None:
        self.steps[key].update(data)
        self.save()

    def end(self, key: str) -> None:
        self.steps.pop(key, None)
        self.save()


operation: Operation | None = None  # the one this process holds, if any


def journal(kind: str, **data) -> str | None:
    """Record in the journal a step an interruption would leave half done; outside an operation (a
    test, a library call) there is none."""
    return operation.begin(kind, **data) if operation and operation.exclusive else None


def journal_update(key: str | None, **data) -> None:
    if key and operation:
        operation.update(key, **data)


def done(key: str | None) -> None:
    if key and operation:
        operation.end(key)


@contextlib.contextmanager
def journaled(kind: str, **data):
    """A step that is done when its block ends normally, a return included. An exception leaves it
    in the journal, to be reported by the next operation, as a kill does."""
    key = journal(kind, **data)
    yield key
    done(key)


def return_working_copy(step: dict) -> str:
    """Undo hook-commit's switch of the working copy to the commit it records: if @ is still that
    commit, edit the change it found as @ again, or start a new one where it had abandoned an empty
    @. Anything else means someone moved @ since, and it is left where it is."""
    at = jj_commits("@")
    if not at or at[0]["change_id"] != step["edited"]:
        return "the working copy had already left the commit the hook recorded; left where it is"
    r = jj("edit", step["back"]) if step.get("back") else jj("new")
    if r.returncode:
        raise RuntimeError(f"could not return the working copy from {step['edited'][:12]}: {r.stderr.strip()}")
    return (f"the working copy was left on the commit it recorded, {step['edited'][:12]}; "
            + (f"returned it to {step['back'][:12]}" if step.get("back") else "started a new change above it"))


def recover_step(step: dict) -> str:
    """Recover or report one step a killed operation left in the journal."""
    kind = step.get("kind")
    if kind == "away":
        return return_working_copy(step)
    if kind == "sync":
        if not step.get("render", True):  # a commit's sync: it writes manifests alone, and each write is whole
            return "a commit's sync stopped part way: sessions it did not reach are synced by the next commit, which sees they changed"
        write_index()
        return ("a sync stopped part way: rebuilt the global files; sessions it did not reach are synced "
                "by the next commit, which sees they changed")
    if kind == "describe" and step.get("beside"):
        return (f"a commit of named paths ({step.get('summary')!r}) was made as {str(step['beside'])[:12]}, below the "
                "working copy, but its trace record did not finish: the commit stands with its files, and the next "
                "`sync.py commit` of the session that made it stamps it and commits its manifest")
    if kind == "describe":
        return (f"a commit described @ as {step.get('summary')!r} but did not finish (`jj new`); run "
                "`sync.py commit` again to finish it, or `jj describe` to change the message")
    if kind == "publish":
        return (f"a push stopped at its {step.get('stage')} stage; run `sync.py push` again. Logs it verified "
                "on the CDN are in the upload record, and a log it may have uploaded is looked for first")
    return f"an unknown step was left: {kind}"


HOOK_LOCK_WAIT = 15  # seconds hook-commit waits for another operation (its hook times out at 60)
# How each command takes the repository lock; commands not listed take none: the Stop hook writes
# only its Langfuse cursor, and hook-commit takes it itself, once it knows the call was a commit.
LOCKING = {"check": "shared", "scan": "shared", "sync": "exclusive", "render": "exclusive", "commit": "exclusive", "push": "exclusive",
           "upload": "exclusive", "unpublish": "exclusive", "stamp": "exclusive", "allow": "exclusive",
           "review": "exclusive", "delegate": "exclusive", "init": "exclusive", "regenerate": "exclusive", "adopt-logs": "exclusive",
           "standing": "exclusive"}


def _terminated(signum, frame) -> None:
    """SIGTERM and SIGHUP (a hook's timeout, a closed terminal) unwind like Ctrl-C, so that the
    finally blocks put the working copy back and the journal is current."""
    raise SystemExit(128 + signum)


# --------------------------------------------------------------------------- commands

def process(transcript: Path, redact: Redactor, status: str, live: bool, current: bool,
            publishing: bool = False, cache: LocalCache | None = None, render: bool = True) -> dict:
    """Bring a session's own tracked files up to date; the caller rebuilds the global ones once,
    with write_index. Langfuse is not contacted: the Stop hook sends turns. live: the last turn may be
    unfinished. current: the session is the one running now, so @ is its working copy.
    publishing: @ is a trace record, which carries every session with log no commit points at yet.
    render: also rewrite the session's summary.md and metrics.json. An ordinary commit does not (see RENDERING):
    it writes the manifest, which is what its trailer is checked against, and makes the other two only when the
    session has none yet, so that the links to them resolve."""
    known = {sha for c in load_manifest(sid_of(transcript)).get("commits", []) for sha in commit_logs(c)}
    with perf.phase("snapshot"):
        sid, m, entries, subagents = sync_session(transcript, redact, status, cache)
    if publishing:
        current = bool(m["stats"]["turns"]) and m["log"]["sha256"] not in known
    if has_jj():
        with perf.phase("link commits"):
            link_commits(sid, m, current, publishing)
    finalize_logs(sid, m)
    if not render or publishing:  # a commit is being made: what its tree's manifest names leaves with it
        with perf.phase("seal logs"):
            seal_logs(sid, m, transcript, redact)
    with perf.phase("summary and metrics"):
        if render or not summary_path(sid).exists():
            render_summary(sid, m, entries, m.get("workspace") or redact.string(str(REPO)))
        if render or not metrics_path(sid).exists():
            write_if_changed(metrics_path(sid), session_metrics(sid, m, entries, redact, subagents))
        else:
            perf.count("sessions left for the next rendering")
    return m


# RENDERING. The files generated from the manifests and the logs are a session's summary.md and metrics.json and,
# over all sessions, index.json, the table in llm-dlc/README.md, traces/README.md, traces/metrics.json and the loops'
# two files. Until 2026-11-21 every commit rewrote them: twelve generated files a commit, megabytes of them for a
# long session, and a conflict in the global ones at every merge of two lines. They are now rendered when they are
# published or asked for: by `sync.py promote` in its candidate, by `sync.py push`, and on demand by `sync.py sync`
# (also spelled `sync.py render`) and `sync.py regenerate`. An ordinary `sync.py commit` and the commit hook write the
# session's manifest alone. `check` compares the generated files with their inputs only when asked (`--rendered`,
# as a promotion and a push ask); it always scans them for what the redactor would change.


def langfuse_config() -> tuple[str, str, str] | None:
    env = read_env(LANGFUSE_ENV)
    host, pk, sk = env.get("LANGFUSE_HOST"), env.get("LANGFUSE_INIT_PROJECT_PUBLIC_KEY"), env.get("LANGFUSE_INIT_PROJECT_SECRET_KEY")
    return (host, pk, sk) if host and pk and sk else None


def langfuse_todo() -> list[str]:
    """Sessions that may have finished turns not yet sent to Langfuse, cheaply: those whose
    end-of-turn hook did not finish a send (hook_unsent), and those with a stored log not marked as
    fully sent. A session whose latest log was found fully sent, once it had ended, is marked in its
    state file by that log's sha."""
    todo = [sid for sid, _ in hook_unsent()]
    for sid, m in all_manifests().items():
        sha = (m.get("log") or {}).get("sha256")
        state_file = STATE / f"{sid}.json"
        try:
            marked = json.loads(state_file.read_text()).get("complete") if state_file.exists() else None
        except ValueError:
            marked = None
        if sha and marked != sha and sid not in todo:
            todo.append(sid)
    return todo


HOOK_GRACE = 120  # seconds: longer than the hooks' 60 s timeout, so a hook still running is not reported


def hook_unsent(older_than: float = 0) -> list[tuple[str, str]]:
    """(session, since) for each session whose end-of-turn hook started a send that did not finish:
    Langfuse was down, or the hook failed, timed out or was killed. The mark is set before a hook
    reads anything and cleared only after everything it found was sent, so a session without it has
    had every finished turn sent. older_than: only marks set at least that many seconds ago."""
    found = []
    for f in sorted(STATE.glob("*-*-*-*-*.json")) if STATE.is_dir() else []:  # sessions', not the caches
        if not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", f.stem):
            continue
        try:
            since = json.loads(f.read_text()).get("hook_unsent")
        except (OSError, ValueError, AttributeError):
            continue
        try:
            age = time.time() - datetime.fromisoformat(since).timestamp() if since else None
        except (TypeError, ValueError):
            age = older_than
        if age is not None and age >= older_than:
            found.append((f.stem, since))
    return found


def mark_hook_unsent(sid: str, unsent: bool) -> None:
    """Set or clear the mark that hook_unsent reads, keeping the rest of the state."""
    state = langfuse_state(sid)
    if unsent:
        state["hook_unsent"] = state.get("hook_unsent") or datetime.now(timezone.utc).isoformat(timespec="seconds")
    elif "hook_unsent" in state:
        del state["hook_unsent"]
    else:
        return
    save_langfuse_state(sid, state)


def langfuse_send(sid: str, live: bool | None = None) -> None:
    """Send one session's finished turns: from its transcript while that is on this machine, as the
    Stop hook does, which covers turns no commit has stored yet; otherwise from its stored log. A
    session still running (written in the last LIVE_SECONDS, or `live`) keeps its last turn for its
    Stop hook, and its log is not marked done, so a later run looks at that turn again."""
    if langfuse_config() is None:  # nothing is sent, so nothing is complete
        raise OSError("no Langfuse configured (llm-dlc/infra/langfuse/.env)")
    transcript = claude_project_dir() / f"{sid}.jsonl"
    if transcript.exists():
        if live is None:
            live = time.time() - transcript.stat().st_mtime < LIVE_SECONDS
        hook_export(transcript, Redactor(), live=live)
        mark_hook_unsent(sid, False)
        return
    m = load_manifest(sid)
    data = load_log(sid, m["log"]["sha256"]) if m.get("log") else None
    if data is None:
        if not m.get("log"):  # no transcript and no log was ever stored: nothing can be sent, now or later
            print(f"{sid}: nothing to send, no transcript on this machine and no stored log", file=sys.stderr)
            mark_hook_unsent(sid, False)
        return
    live = m.get("status") != "ended" if live is None else live
    export_langfuse(sid, log_entries(data), m, live=live)
    if not live:  # a live log kept its last turn back: it is not done
        state = langfuse_state(sid)
        state["complete"] = m["log"]["sha256"]
        save_langfuse_state(sid, state)
        mark_hook_unsent(sid, False)


def cmd_langfuse(args: list[str]) -> int:
    """Send these sessions' finished turns to Langfuse by hand, redacted as the Stop hook does them:
    for sessions whose hook ran while Langfuse was down or failed (langfuse_send). Commit and sync never contact
    Langfuse. The first failure stops it, and only sent turns are recorded, so a rerun resumes.
    --pending lists the sessions that may have turns to send; --all sends for all of them."""
    if args == ["--pending"]:
        for sid in langfuse_todo():
            print(sid)
        return 0
    if args == ["--all"]:
        args = langfuse_todo()
    args = list(dict.fromkeys(args))  # a session named twice is sent once
    for i, arg in enumerate(args):
        sid, _, flag = arg.partition(":")
        try:
            langfuse_send(sid, True if flag == "live" else None)
        except OSError as e:
            log(f"langfuse export deferred for {sid}: {e}")
            log("to send the sessions not sent yet: python3 llm-dlc/tools/sync.py langfuse " + " ".join(args[i:]))
            return 1
        except Exception:
            log(traceback.format_exc())
    return 0


_MAY_BREAK = re.compile(rb"[\r\x0b\x0c\x1c-\x1e\x80-\xff]")


def lines_in(raw: bytes) -> int:
    """len(decoded(raw).splitlines()): how many lines Rules.__call__ reads, and so writes, for these
    bytes of a transcript, cut after a newline. Bytes without a carriage return, another ASCII line
    break or a non-ASCII byte decode to themselves in any ASCII-compatible encoding."""
    if not _MAY_BREAK.search(raw):
        return raw.count(b"\n") + (not raw.endswith(b"\n") and bool(raw))
    return len(decoded(raw).splitlines())


def hook_export(transcript: Path, redact: Redactor, live: bool = False) -> int:
    """Send a transcript's finished turns, reading it from the hook's cursor: the start of the first
    turn not sent yet, or of the unfinished last line when every turn was sent. Turns before it are
    never sent again, so it is enough to redact and parse what follows it. The cursor is used only
    when the transcript's bytes before it have the recorded SHA-256 under the same rules and tools,
    so a replaced or truncated transcript is read whole, as is every one under --full
    (LLM_TRACES_FULL=1). It records the number of turns before it and the last title there, which
    the turns after it are numbered and named by. Without a cursor, the log `sync` last made of the
    transcript is reused (redacted_incrementally; the cache is not saved). The cursor moves only
    after a send succeeds, and over whole lines of the transcript: one that the decoder or the
    redactor splits in two (a carriage return, a raw U+2028) is read as the lines it gives.
    live: the last turn may still be running, so it is not sent and the cursor stays before it."""
    sid, fingerprint = sid_of(transcript), sha256(f"{redact.fingerprint()}\0{tools_digest()}".encode())
    raw = transcript.read_bytes()
    if codex_rollout.is_rollout(transcript):
        # A Codex log is read whole: a line means what it means only among the others (which response an item
        # belongs to), so there is no cursor to read on from. What was sent is remembered by each prompt's id.
        with perf.phase("redact"):
            log = redacted_incrementally(raw, sid, sid, redact, None if full_audit([]) else transcript_cache(redact))
        return export_langfuse(sid, log_entries(log), {**load_manifest(sid), "title": None}, live=live)
    state, start, turns_before, title = langfuse_state(sid), 0, 0, None
    cursor = state.get("hook_cursor")
    if (isinstance(cursor, dict) and not full_audit([]) and cursor.get("fingerprint") == fingerprint
            and 0 < cursor.get("source_bytes", -1) <= len(raw)
            and sha256(memoryview(raw)[:cursor["source_bytes"]]) == cursor.get("source_sha256")):
        start, turns_before, title = cursor["source_bytes"], cursor["turns"], cursor["title"]
        perf.count("transcript bytes not read again (hook cursor)", start)
    with perf.phase("redact"):
        if start:
            log = redact(decoded(raw[start:]))
        else:
            log = redacted_incrementally(raw, sid, sid, redact, None if full_audit([]) else transcript_cache(redact))
    perf.count("transcript bytes redacted (hook)", len(raw) - start)
    raw_lines = raw[start:].split(b"\n")
    counts = [lines_in(line + b"\n") for line in raw_lines[:-1]] + [lines_in(raw_lines[-1])]
    log_lines = log.split(b"\n")[:-1]  # Rules.__call__ ends every line it writes with a newline
    if sum(counts) != len(log_lines):  # never, as the redactor works: read it all, move no cursor
        counts, raw_lines = [], [b""]
        lines = [read_jsonl(log)]
    else:
        at = [0]
        for n in counts:
            at.append(at[-1] + n)
        lines = [read_jsonl(b"\n".join(log_lines[a:b])) for a, b in zip(at, at[1:])]  # read_jsonl(log), by raw line
    entries = [e for found in lines for e in found]
    for e in entries:
        if e.get("type") == "ai-title":
            title = e.get("aiTitle") or title
    m = {**load_manifest(sid), "title": title}
    sent = export_langfuse(sid, entries, m, live=live, first_turn=turns_before + 1)
    done = set(langfuse_state(sid)["exported"])
    offset, title = start, cursor["title"] if start else None
    for raw_line, found in zip(raw_lines[:-1], lines):  # the last is unfinished, or empty
        if any(is_prompt(e) and e.get("uuid") not in done for e in found):
            break
        turns_before += sum(1 for e in found if is_prompt(e))
        title = next((e.get("aiTitle") for e in reversed(found) if e.get("type") == "ai-title" and e.get("aiTitle")), title)
        offset += len(raw_line) + 1
    if offset > start:
        state = langfuse_state(sid)
        state["hook_cursor"] = {"fingerprint": fingerprint, "source_bytes": offset,
                                "source_sha256": sha256(memoryview(raw)[:offset]), "turns": turns_before, "title": title}
        save_langfuse_state(sid, state)
    return sent


def cmd_hook() -> None:
    """Stop and SessionEnd: send finished turns to Langfuse, and leave the repo alone. A transcript
    is kept on disk until a commit or a push records it, so nothing depends on this running. Codex's Stop hook
    gives the same payload (`transcript_path` is the session's rollout), and so does agent_client.py after a
    turn it ran."""
    try:
        payload = json.load(sys.stdin)
        if langfuse_config() is None:  # before reading and redacting the whole transcript
            return
        transcript = Path(payload["transcript_path"])
        if not transcript.exists():
            # A session that ended without writing a transcript (one opened and closed with no message, say)
            # has nothing to send, now or later: marking it would leave a warning nothing can clear.
            log(f"langfuse: no transcript at {transcript}, nothing to send")
            return
        # Marked before anything is read, cleared once all was sent: a hook that fails, times out
        # or is killed leaves the mark, which `check` reports and `sync.py langfuse --all` acts on.
        mark_hook_unsent(sid_of(transcript), True)
        hook_export(transcript, Redactor())
        mark_hook_unsent(sid_of(transcript), False)
    except OSError as e:  # Langfuse down: those turns are retried next time
        log(f"langfuse export deferred: {e}")
    except Exception:
        log(traceback.format_exc())


def trace_owned(path: str) -> bool:
    """Whether the trace tools write this repo path. llm-dlc/README.md counts, because `sync`
    rewrites its session table, so a hand edit to it travels with the trace record."""
    return path.startswith((str(TRACES.relative_to(REPO)) + "/", str(INDEX.relative_to(REPO)),
                            str(CHANGES_README.relative_to(REPO))))


PLAIN_COMMIT = re.compile(r"\b(?:jj\s+(?:commit|ci|new)|git\s+commit)\b")


def cmd_hook_commit() -> None:
    """PostToolUse on Bash: a commit made without `sync.py commit` gets the same treatment, so it
    carries this session's trailer and its manifest whichever way it was made. It reopens the new
    commit as @, syncs into it exactly as `sync.py commit` does, and returns to the working copy."""
    try:
        payload = json.load(sys.stdin)
        transcript = Path(payload["transcript_path"])
        if not PLAIN_COMMIT.search(payload.get("tool_input", {}).get("command", "")) or not has_jj():
            return
        at = jj_commits("@")[0]
        parents = jj_commits("parents(@)")
        if len(parents) != 1 or parents[0]["immutable"] or commit_summary(parents[0]["description"]) is None:
            return
        if any(s == sid_of(transcript) and sha for s, sha in session_trailers(parents[0]["description"])):
            return  # already recorded, for example by `sync.py commit`
        try:
            lock = Operation("hook-commit", wait=HOOK_LOCK_WAIT).__enter__()
        except Busy as e:
            log(f"hook-commit: {e} held the repository; the next sync records {parents[0]['change_id'][:12]}")
            return
        try:
            hook_commit(transcript, at, parents[0])
        finally:
            lock.__exit__(*sys.exc_info())
    except Exception:
        log(traceback.format_exc())


def hook_commit(transcript: Path, at: dict, parent: dict) -> None:
    """hook-commit's work, under the repository lock: @ and its parent are read again, since another
    operation may have moved them while the hook waited."""
    if [c["change_id"] for c in jj_commits("@")] != [at["change_id"]] or \
            [c["change_id"] for c in jj_commits("parents(@)")] != [parent["change_id"]]:
        log("hook-commit: the working copy moved while the hook waited; the next sync records the commit")
        return
    changed = jj("diff", "--name-only").stdout.splitlines()
    if any(trace_owned(p) for p in changed):
        return  # rewriting the commit below would conflict; the next sync stamps it instead
    # Journaled before the switch: a kill after it (a hook's timeout) leaves @ on a finished commit,
    # where the next edits would land, until the next operation puts it back.
    step = {"edited": parent["change_id"], "back": at["change_id"] if changed or at["description"] else None}
    key = journal("away", **step)
    jj("edit", parent["change_id"])  # abandons @ if it is empty and has no message
    try:
        redact = Redactor()
        cache = transcript_cache(redact)
        process(transcript, redact, "open", live=False, current=True, cache=cache, render=False)
        cache.save()
        note_commit_made(parent["change_id"], sid_of(transcript))
    finally:
        return_working_copy(step)
        done(key)


def cmd_sync(args: list[str], publishing: bool = False, redact: "Redactor | None" = None, render: bool = True) -> "Redactor":
    """Sync the sessions named, or else every session whose state (session_state) differs from the
    one recorded after it was last synced: one whose transcript grew, whose commits were described,
    rewritten or became immutable, whose note or generated files changed, or that went from open to
    ended. --all and --full sync every session, and so does a publish. With `render` off, as a commit
    calls it, only the manifests are written (see RENDERING); a session synced that way is rendered by
    the next sync that renders, whether or not it changed since."""
    src, full = claude_project_dir(), full_audit(args)
    named = [a for a in args if a not in ("--full", "--all")]
    every = full or publishing or "--all" in args
    paths = [transcript_of(a) for a in named] if named else session_transcripts()
    me = running_session()
    if not named and (mine := running_transcript(me, paths)) is not None:
        paths.append(mine)
    redact = redact or Redactor()
    cache, states = transcript_cache(redact, full), sync_cache(redact, trusted=not every)
    if said := literals_note(redact, states):
        print(said, flush=True)
    index, unchanged, synced = commit_index(), 0, []
    with journaled("sync", render=render):
        publish_runs(redact)  # before the sessions: their summaries list the copies
        for p in paths:
            live = time.time() - p.stat().st_mtime < LIVE_SECONDS
            sid = sid_of(p)
            status, current = "open" if live else "ended", current_here(sid, live, p, me)
            was = states.entries.get(sid) or {}
            if not named and not every and (was.get("rendered", True) or not render) and \
                    {k: v for k, v in was.items() if k != "rendered"} == session_state(p, status, current, index):
                unchanged += 1
                perf.count("sessions unchanged, not synced")
                continue
            state = session_state(p, status, current, None)  # its sources, before they are read
            synced.append(p)
            described = _describes
            with perf.phase("process"):
                m = process(p, redact, status, live, current=current, publishing=publishing, cache=cache, render=render)
            if _describes != described:
                index = commit_index()  # process described changes: their descriptions and ids are new
            else:
                perf.count("commit index reused (nothing described)")
            if publishing:  # its manifest records git SHAs that a sync outside a publish leaves out
                states.entries.pop(sid, None)
            else:
                states.entries[sid] = {**session_state(p, status, current, index), "sources": state["sources"],
                                       "rendered": render}
            s = m["stats"]
            print(f"{m['session_id']}  {s['turns']} turns  {s['tool_calls']} tools  log sha256:{m['log']['sha256'][:12]}… "
                  f"{m['log']['bytes']:,} B  commits: {len(m['commits'])}{'  (live)' if live else ''}")
        if unchanged:
            print(f"{unchanged} sessions unchanged since their last sync (--all syncs them anyway)")
        with perf.phase("seal transcripts"):
            seal_transcripts(synced)
            seal_run_records()
        if render:
            with perf.phase("metrics elsewhere"):
                here = {sid_of(p) for p in session_transcripts()}
                for sid in end_idle_elsewhere(here):
                    print(f"{sid}  ended: idle for {LIVE_SECONDS // 60} minutes, in another workspace's folder or none")
                refresh_metrics(here, redact, states)
                bound_metrics()
                render_elsewhere(here, redact, states)
        publish_runs(redact)  # again, for a session whose trace the loop above started
        if render:
            for sid in sorted({p.parent.parent.name for p in TRACES.glob("*/runs/*.md")}):
                splice_runs(sid)  # a session rendered above already lists its runs; one traced elsewhere does not
        cache.save()
        states.save()
        if render:
            with perf.phase("index"):
                write_index()  # once, after every session: it reads all their manifests
    return redact


def seal_transcripts(transcripts: list[Path]) -> None:
    """Hand each synced session's source transcript, and its subagents', to the private archive (artifacts.py), in
    restricted custody, as an append-only stream: what the file gained since it was last sealed, so a commit seals
    the turns that led to it and the transfer off this machine starts then. The redacted log is what is published;
    this is the original it was made from. Only a file in a client's own session store is sealed (a test's is not),
    and nothing here fails a sync: an error goes to the hook log."""
    try:
        import artifacts
        if artifacts.off():
            return
        todo = [(key, path, sid_of(t)) for t in transcripts for _, path in transcripts_of(t)
                if (key := artifacts.transcript_key(path))]
        if not todo:
            return
        archive = artifacts.Archive()
        try:
            for key, path, session in todo:
                if archive.capture_stream(path, key, "session-transcript", f"transcripts/{key}", session=session):
                    perf.count("transcript segments sealed")
        finally:
            archive.close()
        artifacts.kick()
    except Exception:
        log(traceback.format_exc())


def judge_sealed(sid: str, logs: list[tuple[str, Path]], redact: Redactor) -> dict[tuple[str, str], str]:
    """What the rules and the decisions in force make of each log about to be sealed, recorded at once as a fact
    (promotion.record_decisions): `eligible`, `needs-a-person` or `refused`. It is the reading `check` makes at the
    end of the commit, made when the log is sealed, so a log's first decision is seconds after its sealing and not
    the length of the commit behind it (211 s on this repository's 599 sessions, on 2026-12-02). What it finds goes
    into the detection store, where that check and every later reader find it: the log is scanned once. It decides
    nothing and authorizes nothing, and counts no finding as left out for the commit's notes. A log that cannot be
    read, or does not hold the content of its name, is not judged. Returns what was made of each."""
    import promotion  # llm-dlc/tools/promotion.py
    scans = ScanCache(redact, STATE / SCAN_CACHE.name, trusted=not full_audit([]))
    skipped, decided = redact.skipped.copy(), {}
    try:
        for sha, path in logs:
            try:
                actual, size = gz_digest(path)  # a piece at a time: the log is decompressed whole only if it is scanned
            except (OSError, EOFError, gzip.BadGzipFile, zlib.error):
                continue
            if actual != sha:
                continue
            try:
                found = scans.hits(sid, sha, lambda path=path: decompress(path.read_bytes()), size)
            except (OSError, EOFError, gzip.BadGzipFile, zlib.error):
                continue
            # A value of a review kind no longer waits for a person: it is a marker, or becomes one before the upload.
            decided[sid, sha] = "refused" if redact.cached_leaks(found) else "eligible"
    finally:
        redact.skipped = skipped
    promotion.record_decisions(sys.modules[__name__], decided, scans.store.scanner[:16] if scans.store else scans.fingerprint[:16])
    return decided


def seal_logs(sid: str, m: dict, transcript: Path, redact: Redactor | None = None) -> int:
    """Hand the redacted logs a session's manifest names to the private archive (artifacts.py, `trace-log`, the
    ordinary class), each under the digest its commits name it by, when a commit is made: the snapshot a trailer
    points at then no longer exists in the committing workspace alone. `adopt-logs`, a landing and a promotion find
    it by that digest in this machine's spool and in the store, whatever became of the workspace (until
    2026-12-02 a log lived in its workspace's folder until a promotion uploaded it, and one whose workspace was
    gone, or held the bytes while another held the manifest, was reported missing). Only a log that is not
    published yet: one with a URL is public and served from there, and needs no second copy (the first version of
    this sealed every log a synced session's manifest named, and one commit queued 2,178 published logs, 52 GB of
    them, for a private upload nobody needed). A log already sealed costs one lookup. Only the logs of a session
    whose transcript is in a client's own session store, as seal_transcripts takes only such a transcript: a
    test's made-up session is none of the archive's (until 2026-12-02 this had no such condition, and a test file
    run by hand, outside the runner that switches capture off, sealed two made-up logs into this machine's
    archive). A log is judged before it is sealed (judge_sealed), and one the rules in use would still change is
    not sealed: the ordinary class is read by any agent and kept in a store of its own, and a log that holds what
    the rules remove (one redacted under earlier rules) is a withdrawal's to keep, in the restricted class. Until
    2026-12-02 it was sealed and uploaded first and judged afterwards. A log that cannot be sealed (its file is
    damaged) is passed over and the session's others are sealed: one such log used to end the sealing of all that
    came after it, at every commit. Nothing here fails a sync: an error goes to the hook log. Returns how many
    were sealed."""
    try:
        import artifacts
        if artifacts.off() or not artifacts.transcript_key(transcript):
            return 0
        todo = [(sha, log_path(sid, sha)) for sha, info in (m.get("logs") or {}).items()
                if not info.get("withdrawn") and not info.get("url")]
        todo = [(sha, path) for sha, path in todo if path.exists()]
        if not todo:
            return 0
        sealed, refused, archive = 0, 0, artifacts.Archive()
        try:
            fresh = [(sha, path) for sha, path in todo if not archive.db.execute(
                "SELECT 1 FROM objects WHERE access='ordinary' AND digest=? AND encoding='gzip'", (sha,)).fetchone()]
            made = {}
            if fresh and redact is not None:
                with perf.phase("judge sealed logs"):
                    made = judge_sealed(sid, fresh, redact)
            for sha, path in fresh:
                if made.get((sid, sha)) == "refused":
                    refused += 1
                    continue
                if redact is not None and (sid, sha) not in made:
                    continue  # not judged (it could not be read just then): not sealed where any agent reads, until it is
                try:
                    archive.seal_log(path, sha, f"llm-dlc/traces/{sid}/logs/{sha}.jsonl.gz", session=sid,
                                     notes={"stage": "sealed when a commit named it", "workspace": REPO.name})
                except Exception:
                    log(traceback.format_exc())
                    continue
                sealed += 1
        finally:
            archive.close()
        perf.count("trace logs sealed", sealed)
        perf.count("trace logs not sealed: the rules in use would still change them", refused)
        if sealed:
            artifacts.kick()
        return sealed
    except Exception:
        log(traceback.format_exc())
        return 0


OWN_LOOP_SUMMARIES = LOOP_SUMMARIES  # where this checkout's are, whatever a test points LOOP_SUMMARIES at


def seal_run_records(folder: Path | None = None) -> int:
    """Hand the loops' private run records of this workspace (llm-dlc/loop-summaries/: never committed, the redacted
    copies under traces/ are what is published) to the private archive, in restricted custody. Each file is a stream
    of its own: what it gained since it was last sealed, or the whole of it again when it was rewritten, so a cycle's
    record leaves this machine with the commit that follows it and not at the next inventory. A file whose size and
    time are those last sealed is not opened. Nothing here fails a sync: an error goes to the hook log. Returns how
    many segments were sealed. Without `folder` it seals this checkout's own records and no others (a test's
    folder is not this checkout's)."""
    try:
        import artifacts
        if folder is None and LOOP_SUMMARIES != OWN_LOOP_SUMMARIES:
            return 0
        folder = LOOP_SUMMARIES if folder is None else Path(folder)
        if artifacts.off() or not folder.is_dir():
            return 0
        memo_path = artifacts.home() / "run-records-sealed.json"
        try:
            memo = json.loads(memo_path.read_text())
        except (OSError, ValueError):
            memo = {}
        workspace = folder.resolve().parents[1].name
        todo = []
        for path in sorted(p for p in folder.rglob("*") if p.is_file() and not p.is_symlink()):
            rel, st = path.relative_to(folder).as_posix(), path.stat()
            if memo.get(f"{workspace}/{rel}") != [st.st_size, st.st_mtime_ns]:
                todo.append((rel, path, [st.st_size, st.st_mtime_ns]))
        if not todo:
            return 0
        sealed, archive = 0, artifacts.Archive()
        try:
            for rel, path, mark in todo:
                if archive.capture_stream(path, f"run-records/{workspace}/{rel}", "run-record", f"llm-dlc/loop-summaries/{rel}",
                                          notes={"workspace": workspace, "stage": "sealed at a sync of the workspace"}):
                    sealed += 1
                memo[f"{workspace}/{rel}"] = mark
        finally:
            archive.close()
            artifacts.write_durably(memo_path, json.dumps(memo, indent=1, sort_keys=True).encode())
        perf.count("run record segments sealed", sealed)
        if sealed:
            artifacts.kick()
        return sealed
    except Exception:
        log(traceback.format_exc())
        return 0


def refresh_metrics(here: set[str], redact: Redactor, states: LocalCache) -> int:
    """Rewrite metrics.json of each session whose transcript is not in this checkout's Claude
    project folder (`here`: the ids that are), from its stored logs and manifest, as `check`
    recomputes it. Such a session was traced in another jj workspace, whose folder is named after
    that workspace's path, and merged since; sync can't process() it, yet its metrics follow the
    price list and metrics.py, which change here. A session is recomputed once for each set of its
    logs: the entry under "metrics:SID" in the sync cache, whose fingerprint covers the prices and
    the tools, so editing either recomputes every one. One whose log isn't stored here is left as
    it is. Returns how many files changed."""
    changed = 0
    for sid, m in all_manifests().items():
        if sid in here or m.get("schema") != SCHEMA or not metrics_path(sid).exists():
            continue
        logs = [m["log"]["sha256"]] + [s["log"]["sha256"] for s in m.get("subagents", [])]
        if states.entries.get(f"metrics:{sid}") == logs:
            continue
        if (data := load_log(sid, logs[0])) is None:
            continue
        text = session_metrics(sid, m, log_entries(data), redact)
        if write_if_changed(metrics_path(sid), text):
            changed += 1
            print(f"{sid}  metrics.json recomputed from its stored log (transcript in another workspace's folder)")
        states.entries[f"metrics:{sid}"] = logs
    return changed


def bound_metrics() -> int:
    """Rewrite each metrics.json that still holds its per-call tables (every one written before 2026-11-21) as the
    file without them. It needs no log: the file is metrics.bounded of what it held, which is what a rendering
    from the same log gives. A session rendered just now is already so. Returns how many files changed."""
    changed = 0
    for sid in all_manifests():
        path = metrics_path(sid)
        if not path.exists():
            continue
        with path.open() as stream:
            if metrics.WHOLE_SCHEMA not in stream.read(200):
                continue
        changed += write_if_changed(path, metrics.dumps(metrics.bounded(json.loads(path.read_text()))))
    if changed:
        print(f"{changed} session(s): metrics.json rewritten without its per-call tables (sync.py events SESSION builds them)")
    return changed


def cmd_events(args: list[str]) -> int:
    """`sync.py events SESSION [--to FILE]`: the row for each model call and each tool call of a session, which its
    metrics.json names by digest and does not hold. Built from the session's current log, its manifest and the
    price list, as the file was: the log is read from this workspace, or from its public URL when it is not stored
    here, and is checked against its name either way. Says whether the text is the one the file names (it is at the
    revision that rendered the file; a later price list or metrics.py can give another). Changes nothing in the
    checkout."""
    to = None
    if "--to" in args:
        at = args.index("--to")
        to, args = (args[at + 1] if at + 1 < len(args) else None), args[:at] + args[at + 2:]
        if to is None:
            args = []
    if len(args) != 1:
        print("usage: sync.py events SESSION [--to FILE]", file=sys.stderr)
        return 2
    sid = args[0]
    m = load_manifest(sid)
    if not m or not (m.get("log") or {}).get("sha256"):
        print(f"no manifest with a log for session {sid} in this checkout", file=sys.stderr)
        return 1

    def log_of(sha: str) -> bytes | None:
        if (data := load_log(sid, sha)) is None:
            url = ((m.get("logs") or {}).get(sha) or {}).get("url")
            if not url:
                print(f"log {sha[:12]} is not stored in this workspace and has no public URL yet "
                      f"(python3 llm-dlc/tools/sync.py adopt-logs takes it from the workspace that stores it)", file=sys.stderr)
                return None
            try:
                data = fetch_log(url)
            except (OSError, EOFError, gzip.BadGzipFile) as e:
                print(f"log {sha[:12]} could not be read from {url}: {e}", file=sys.stderr)
                return None
        if hashlib.sha256(data).hexdigest() != sha:
            print(f"log {sha[:12]} is not the content its name says", file=sys.stderr)
            return None
        return data

    logs = [log_of(m["log"]["sha256"])] + [log_of(s["log"]["sha256"]) for s in m.get("subagents", [])]
    if any(data is None for data in logs):
        return 1
    subagents = [(s["agent"], log_entries(data)) for s, data in zip(m.get("subagents", []), logs[1:])]
    doc = whole_metrics(sid, m, log_entries(logs[0]), Redactor(), subagents)
    text = metrics.events(doc)
    digest = hashlib.sha256(text.encode()).hexdigest()
    named = (json.loads(metrics_path(sid).read_text()).get("events") or {}) if metrics_path(sid).exists() else {}
    print(f"{sid}: {len(doc['calls']):,} model calls, {len(doc['tools']):,} tool calls, {len(text.encode()):,} bytes, sha256:{digest}")
    if not named:
        print("  metrics.json here names no such text (it still holds the tables, or the session has no file yet)")
    elif named.get("sha256") == digest:
        print("  the text metrics.json names")
    else:
        print(f"  NOT the text metrics.json names (sha256:{named.get('sha256')}): the file was rendered from another log "
              f"of the session, or under another price list or metrics.py; python3 llm-dlc/tools/sync.py sync {sid} renders it again")
    if to:
        Path(to).write_text(text)
        print(f"  written to {to}")
    return 0 if not named or named.get("sha256") == digest else 1


def render_elsewhere(here: set[str], redact: Redactor, states: LocalCache) -> int:
    """Rewrite summary.md of each session whose transcript is not in this checkout's project folder, from its stored
    current log and its manifest: what its own workspace's sync would write, which that workspace's commits no longer
    do (RENDERING). refresh_metrics has done its metrics.json. Only a session whose manifest records its workspace
    is rendered, since the summary shortens paths by it: an older session's summary stays as its workspace left it.
    Once for each manifest and log, by the entry "summary:SID" in the sync cache. Returns how many files changed."""
    changed = 0
    for sid, m in all_manifests().items():
        if sid in here or m.get("schema") != SCHEMA or not m.get("workspace"):
            continue
        key = sha256(json.dumps([m, [s["log"]["sha256"] for s in m.get("subagents", [])]], sort_keys=True, ensure_ascii=False).encode())
        if states.entries.get(f"summary:{sid}") == key and summary_path(sid).exists():
            continue
        if (data := load_log(sid, m["log"]["sha256"])) is None:
            continue
        before = summary_path(sid).read_bytes() if summary_path(sid).exists() else None
        render_summary(sid, m, log_entries(data), m["workspace"])
        if summary_path(sid).read_bytes() != before:
            changed += 1
            print(f"{sid}  summary.md rendered from its stored log (transcript in another workspace's folder)")
        states.entries[f"summary:{sid}"] = key
    return changed


def transcripts_of(p: Path) -> list[tuple[str, Path]]:
    """A session's transcript and its subagents', each with its key in the transcript cache."""
    sid = sid_of(p)
    subdir = p.parent / sid / "subagents"
    return [(sid, p)] + ([(f"{sid}/{s.stem}", s) for s in sorted(subdir.glob("*.jsonl"))] if subdir.is_dir() else [])


def redacted_now(path: Path, sid: str, key: str, redact: Redactor, cache: LocalCache | None) -> tuple[bytes, bytes]:
    """(raw bytes, log) of a transcript as it is now, redacted only from where the log `sync` last
    stored for it ends (redacted_incrementally). For commands that store no log: the cache entry
    this makes names a log that is never stored, so their caller must not save the cache."""
    raw = path.read_bytes()
    return raw, redacted_incrementally(raw, sid, key, redact, cache)


def preview_caches(redact: Redactor, full: bool) -> tuple[ScanCache, CheckCache, LocalCache]:
    """The caches `scan`, `review` and `stamp` read: what `check` scanned and verified, and what
    `sync` redacted. --full (or LLM_TRACES_FULL=1) trusts none of them."""
    full = full or full_audit([])
    return ScanCache(redact, trusted=not full), CheckCache(redact, trusted=not full), transcript_cache(redact, full)


def save_previewed(scans: ScanCache, checks: CheckCache) -> None:
    """Add what this preview scanned and verified to what the cache files hold now, read again
    (a --full preview read none of it, and a `check` may have saved since): `check` drops the
    entries it no longer needs, a preview reads too little to judge that. An entry is the result
    of its content under the fingerprint, so a fresh one and a stored one are the same. The
    transcript cache is not saved (redacted_now)."""
    for cache in (scans, checks):
        cache.entries = LocalCache(cache.path, cache.fingerprint).entries | cache.entries
        cache.save(keep=set(cache.entries))


def cmd_scan(args: list[str]) -> int:
    """Preview a publish without writing anything: redact each transcript in memory, then report
    what the redactor changed, what it would still change (an error: a rule that is not
    idempotent) and what it leaves for a person to judge. Output is masked, because it lands in
    the transcript of the session that runs it. Only what a transcript gained since its last
    `sync` is redacted, and a log `check` scanned is not scanned again; --full does it all."""
    src, full = claude_project_dir(), full_audit(args)
    args = [a for a in args if a != "--full"]
    named = args not in ([], ["--all"])
    paths = [transcript_of(a) for a in args] if named else session_transcripts()
    redact, errors = Redactor(), 0
    scans, checks, transcripts = preview_caches(redact, full)
    for p in paths:
        for key, path in transcripts_of(p):
            if not named and older_than_stamp(path):
                continue
            name = sid_of(p) if path == p else f"{sid_of(p)} agent {path.stem}"
            raw, data = redacted_now(path, sid_of(p), key, redact, transcripts)
            found = scans.hits(sid_of(p), sha256(data), data)
            kinds = Counter(k.decode() for k in re.findall(rb"\[REDACTED:([a-z.\-]+)(?:#[0-9a-f]+)?\]", data))
            print(f"{name}: {len(raw):,} B raw, {len(data):,} B redacted; "
                  + (", ".join(f"{k} {n}" for k, n in kinds.most_common()) if kinds else "no redaction markers"))
            for kind in redact.cached_leaks(found):
                print(f"  ERROR still unredacted after redaction: {kind}")
                errors += 1
            for warning in redact.cached_review(found):
                print(f"  warn  {warning}")
            waiting, back = redact.marked_ids(found)
            if waiting:
                print(f"  note  {len(waiting)} value(s) of review kinds are redacted and not reviewed ({_kinds_of(waiting)})")
            if back:
                print(f"  note  {len(back)} value(s) approved since stand redacted: put back when the log is sealed again")
    save_previewed(scans, checks)
    if redact.skipped:
        print(f"left out as reviewed false positives: {_skipped(redact)}")
    return 1 if errors else 0


def _skipped(redact: Redactor) -> str:
    return ", ".join(f"{kind} ×{n}" for kind, n in sorted(redact.skipped.items()))


def _kinds_of(found) -> str:
    """(kind, id) pairs as `kind ×n` words."""
    return ", ".join(f"{kind} ×{n}" for kind, n in sorted(Counter(kind for kind, _ in found).items()))


def texts_to_check(redact: Redactor, everything: bool = False, transcripts: LocalCache | None = None):
    """(session, text) for what a push would publish, plus the tracked files published with it.
    A transcript or log older than the rules' stamp has been checked by them and is left out,
    with whatever it was found to hold, unless `everything` asks for it. With `transcripts`, a
    transcript is redacted only from where its last stored log ends (redacted_now)."""
    for where, _, _, content, _ in scan_targets(redact, everything, transcripts):
        yield where[:8], (content if isinstance(content, bytes) else content()).decode(errors="replace")


def scan_targets(redact: Redactor, everything: bool, transcripts: LocalCache | None,
                 checks: CheckCache | None = None):
    """(session, session or None, SHA-256, content, length) for each text texts_to_check gives, as
    `check` scans it: the second session, for ScanCache.hits, is None for a file that is not a log;
    content is bytes, or for a stored log a function giving them, called only if needed.
    With `checks`, a stored log's .gz bytes verified before are not decompressed to name it."""
    def due(path: Path) -> bool:
        return everything or not older_than_stamp(path)

    for p in session_transcripts():
        sid = sid_of(p)
        for key, path in transcripts_of(p):
            if due(path):
                data = redacted_now(path, sid, key, redact, transcripts)[1] if transcripts is not None \
                    else redact(path.read_text(errors="replace"))
                yield sid, sid, sha256(data), data, len(data)
    for sid, m in all_manifests().items():
        for sha, info in m.get("logs", {}).items():
            path = log_path(sid, sha)
            if info.get("url") or (info.get("withdrawn") and info.get("withheldOccurrence")) or not path.exists() or not due(path):
                continue
            if published_as(m.get("logs"), sha)[1]:
                continue  # sealed again and published under that name: this one never goes out
            if checks is None:
                data = load_log(sid, sha)
                yield sid, sid, sha256(data), data, len(data)
            elif (stored := checks.snapshot(path)) is not None:
                actual, size, data, gz = stored
                yield sid, sid, actual, data if data is not None else (lambda gz=gz: decompress(gz)), size
        for path in (summary_path(sid), manifest_path(sid), metrics_path(sid), notes_path(sid), *run_copies(sid)):
            if path.exists():
                yield sid, None, sha256(content := path.read_bytes()), content, len(content)


def open_findings(redact: Redactor, everything: bool = False, values: bool = False,
                  full: bool = False) -> dict[str, dict]:
    """Everything `check` or `scan` would raise now, by id: level, kind, masked value, count and
    where. A text already scanned under these rules (by `check`, `scan` or an earlier call) is
    not scanned again, and a transcript is redacted only from where its last stored log ends;
    --full trusts neither. Each row also has its "value" when it is known, from this scan or the
    last ones (remember_findings); with `values`, every row has it, scanning everything again
    if one is not known. A value is real: never print one unmasked to an agent."""
    scans, checks, transcripts = preview_caches(redact, full)
    skipped = Counter(redact.skipped)
    found: dict[str, dict] = {}
    marked: dict[tuple[str, str], dict] = {}
    for where, sid, sha, content, size in scan_targets(redact, everything, transcripts, checks):
        entry, where = scans.hits(sid, sha, content, size), where[:8]
        for level, part in (("ERROR", "leaks"), ("warn", "review")):
            for kind, rows in entry[part].items():
                for fid, (masked, n) in rows.items():
                    if redact.decided(kind, fid, entry.get("plain")):
                        redact.skipped[kind] += n
                        continue
                    row = found.setdefault(fid, {"level": level, "kind": kind, "masked": masked, "count": 0,
                                                 "where": set()})
                    row["count"] += n
                    row["where"].add(where)
        for kind, mid in redact.marked_ids(entry)[0]:  # a marker nobody approved the value of: a redaction to review
            row = marked.setdefault((kind, mid), {"level": "redacted", "kind": kind, "masked": NOT_HELD, "count": 0, "where": set()})
            row["count"] += entry["marked"][kind][mid]
            row["where"].add(where)
    save_previewed(scans, checks)
    known = {fid: (f["kind"], f["value"]) for fid, f in load_findings_cache().items()} | scans.values | redact.marked
    known = {fid: pair for fid, pair in known.items() if redact.id_of(*pair) == fid}  # the id names the kind and the value, under this redactor's key
    for fid, row in found.items():
        if fid in known:
            row["value"] = known[fid][1]
    by_marker = {(kind, fid[:MARKER_ID]): fid for fid, (kind, _) in known.items()}
    for (kind, mid), row in marked.items():  # under its whole id where its value is held here, else under the marker's
        if (fid := by_marker.get((kind, mid))) is not None:
            row.update(value=known[fid][1], masked=_mask(known[fid][1]))
        if fid is not None and (standing := found.get(fid)) is not None:
            # The same value also stands as found, in a log made before policy 10: one row, of the value that is
            # still to be seen, with every place either was found. Filed over it, the marker's row hid that one.
            standing["count"] += row["count"]
            standing["where"] |= row["where"]
            continue
        found[fid or mid] = row
    if values and any("value" not in row for row in found.values()):
        perf.count("findings scanned again for their values")
        redact.skipped = skipped
        # Every row with its value, as asked: a marker whose value is held nowhere here any more (its transcript is
        # gone, and so is this machine's record of it) can be listed, and cannot be shown, proposed or approved.
        return {fid: row for fid, row in scanned_findings(redact, everything).items() if "value" in row}
    remember_findings({fid: row for fid, row in found.items() if "value" in row})
    return found


def scanned_findings(redact: Redactor, everything: bool = False) -> dict[str, dict]:
    """open_findings worked out from the texts alone, with every value: no cache is read. A transcript is redacted
    whole, so the value of each marker in what it gives is known again (Rules.marked); a marker in a stored log
    whose transcript is gone keeps the value this machine held of it, or none."""
    found: dict[str, dict] = {}
    marked: dict[tuple[str, str], dict] = {}
    approved = redact.approved_markers()
    for where, _, _, content, _ in scan_targets(redact, everything, None):
        text = content.decode(errors="replace")
        for level, hits in (("ERROR", redact.leak_hits(text)), ("warn", redact.review_hits(text))):
            for kind, values in hits.items():
                for value, n in values.items():
                    row = found.setdefault(redact.id_of(kind, value), {"level": level, "kind": kind, "masked": _mask(value),
                                                                       "value": value, "count": 0, "where": set()})
                    row["count"] += n
                    row["where"].add(where[:8])
        for kind, rows in redactor.markers_in(content).items():
            for mid, n in rows.items():
                if (kind, mid) not in approved:
                    row = marked.setdefault((kind, mid), {"level": "redacted", "kind": kind, "masked": NOT_HELD, "count": 0, "where": set()})
                    row["count"] += n
                    row["where"].add(where[:8])
    known = {fid: (f["kind"], f["value"]) for fid, f in load_findings_cache().items()} | redact.marked
    by_marker = {(kind, fid[:MARKER_ID]): fid for fid, (kind, value) in known.items() if redact.id_of(kind, value) == fid}
    for (kind, mid), row in marked.items():
        if (fid := by_marker.get((kind, mid))) is not None:
            row.update(value=known[fid][1], masked=_mask(known[fid][1]))
        if fid is not None and (standing := found.get(fid)) is not None:
            # The same value also stands as found, in a log made before policy 10: one row, of the value that is
            # still to be seen, with every place either was found. Filed over it, the marker's row hid that one.
            standing["count"] += row["count"]
            standing["where"] |= row["where"]
            continue
        found[fid or mid] = row
    remember_findings({fid: row for fid, row in found.items() if "value" in row})
    return found


def load_findings_cache() -> dict[str, dict]:
    try:
        return json.loads(FINDINGS_CACHE.read_text())
    except (OSError, ValueError):
        return {}


def remember_findings(found: dict[str, dict]) -> None:
    """Keep what a scan found, merged with what earlier scans did, for `allow propose` and `allow approve`. The file
    holds real values, so only its owner can read it. Since policy 10 it is also where this machine keeps the value
    of each marker it made (remember_marked): a log no longer holds it, and only the session's transcript and the
    restricted archive do besides. So one command's merge must not undo another's: it is read, merged and written
    under a lock, where until then the later of two writers won. A marked value's row keeps every place it was seen."""
    if not found:
        return
    import fcntl
    try:
        FINDINGS_CACHE.parent.mkdir(parents=True, exist_ok=True)
        with open(FINDINGS_CACHE.with_suffix(".lock"), "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            cache = load_findings_cache()
            for fid, f in found.items():
                row = {"level": f["level"], "kind": f["kind"], "value": f["value"], "count": f["count"], "where": sorted(f["where"])}
                if f["level"] == "redacted" and (old := cache.get(fid)) and old.get("level") == "redacted":
                    row["where"] = sorted(set(row["where"]) | set(old.get("where") or []))
                    row["count"] = max(row["count"], int(old.get("count") or 0))
                cache[fid] = row
            atomic_write(FINDINGS_CACHE, json.dumps(cache, ensure_ascii=False), private=True)
    except OSError:
        pass  # the next propose or approve reads the transcripts instead


NOT_HELD = "(its value is not held on this machine)"  # in place of a masked value, for a marker nothing here explains
NOT_SHOWN = "(redacted: its mask is shown at a person's terminal)"


def shown_mask(row: dict) -> str:
    """What a listing prints of a finding's value. A value that stands in the logs is masked, as ever. A value the
    logs hold a marker for is in no log, and an agent's session is a log: no part of it is printed (three characters
    and a length of an address would be most of what the marker's keyed id keeps back) except to a person at a
    terminal, so a caller that is neither (a script, a pipe) gets none either. The words around the marker
    (`review show`) are what an agent judges it by."""
    return NOT_SHOWN if row.get("level") == "redacted" and row.get("masked") != NOT_HELD and not person_at_terminal() else row["masked"]


def remember_marked(redact: Redactor, where: str | None = None) -> int:
    """Keep the values this redactor marked since it was last asked (Rules.marked), by their ids, with the session
    they were marked in: what `review`, `allow propose` and `allow approve` then show and take, and what puts a
    value back once a person has approved it. Returns how many were new to this redactor."""
    kept = getattr(redact, "kept", None)
    if kept is None:
        return 0
    new = {fid: pair for fid, pair in redact.marked.items() if fid not in kept}
    if new:
        remember_findings({fid: {"level": "redacted", "kind": kind, "value": value, "count": 0,
                                 "where": {where[:8]} if where else set()} for fid, (kind, value) in new.items()})
        kept.update(new)
        perf.count("marked values kept", len(new))
    return len(new)


def person_at_terminal() -> bool:
    """A check that an agent's shell fails: it has no terminal, and Claude Code and Codex each mark the environment
    of the commands they run (Codex may give a command a terminal, so the mark is what tells)."""
    return sys.stdin.isatty() and sys.stdout.isatty() and not in_agent_session()


def in_agent_session() -> bool:
    """Whether this command was started by an agent's session, Claude Code's or Codex's."""
    return bool(os.environ.get("CLAUDECODE") or os.environ.get("CODEX_THREAD_ID") or os.environ.get("CODEX_SESSION_ID"))


# --------------------------------------------------------------------------- a person's decisions, and a record of them
#
# Two files hold decisions only a person takes: the allow list's approved entries and the reviewed findings. The
# commands that write them refuse an agent's shell (person_at_terminal), and Claude Code is denied the files by
# .claude/settings.json. Codex has no such bar that works (probed 2026-11-19, CLI 0.170: a file marked `read` in a
# permission profile is patched all the same once the automatic reviewer lets the request through, and one marked
# `deny` cannot be read by sync.py either), so the bar is here, for every client: the person's commands leave a
# record on this machine of each decision they wrote, and `check` reports as an error a decision in either file
# that is neither in a commit already published nor in that record. An agent that patched the file is found at its
# next commit; a person who did decide (on an earlier version of this tool, say) runs `sync.py allow vouch`.

# Published, for a decision: in a commit a promotion put on `main`. A commit that is only on the remote's `develop`
# got there by a checkpoint, which asks this very question first and confers no authority of its own.
DECISIONS_PUBLISHED = "(immutable() ~ (::remote_bookmarks(exact:develop) ~ ::trunk()))"


def _decided_path() -> Path:
    return STATE / "person-decisions.json"


def _in_order_path() -> Path:
    """Which states of the two decision files were last found in order: a cache, apart from the record of a person's
    decisions. Until 2026-12-02 it was a key of that record, and every `check`, dry run and rehearsal read the
    record, asked jj, and wrote the whole of it back: a decision a person recorded in between was lost."""
    return STATE / "decisions-in-order.json"


def _in_order() -> list[str]:
    try:
        found = json.loads(_in_order_path().read_text())
    except (OSError, ValueError):
        found = []
    return found if isinstance(found, list) else []


def load_decided() -> dict:
    try:
        doc = json.loads(_decided_path().read_text())
    except (OSError, ValueError):
        doc = {}
    return doc if isinstance(doc, dict) else {}


def _decision_digest(entry: dict) -> str:
    return sha256(json.dumps(entry, sort_keys=True, ensure_ascii=False).encode())


def record_decisions(name: str, entries: dict[str, dict]) -> None:
    """Called by the commands a person runs at their terminal, for the entries they just wrote."""
    doc = load_decided()
    doc.setdefault(name, {}).update({fid: _decision_digest(e) for fid, e in entries.items()})
    STATE.mkdir(parents=True, exist_ok=True)
    _decided_path().write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")


def _decisions(name: str, doc: dict) -> dict[str, dict]:
    """The decisions a file's document holds: the allow list's approved entries, every reviewed finding."""
    if name == ALLOWLIST.name:
        return {fid: e for fid, e in (doc.get("entries") or {}).items() if isinstance(e, dict) and e.get("status") == "approved"}
    return {fid: e for fid, e in (doc.get("findings") or {}).items() if isinstance(e, dict)}


def decision_files(rev: str | None = None) -> dict[Path, bytes]:
    """The bytes of the two decision files that are this repository's: the working copy's, or with REV the files as
    that commit holds them, nothing for one it does not have. RuntimeError when the commit could not be read: until
    2026-12-02 that read as a commit with no decisions, which is the lenient answer for whoever asks what a line
    would bring in (decision_problems says so instead), and would be a second answer beside decisions_at. A commit
    named by its full id is read once a process: it holds what it holds."""
    paths = [p for p in (ALLOWLIST, REVIEWED) if REPO in p.parents]  # a file outside the repository has no commit to ask about
    if rev is None:
        return {p: p.read_bytes() if p.exists() else b"" for p in paths}
    key = (str(REPO), rev, tuple(map(str, paths)))
    if key in _DECISION_FILES:
        return dict(_DECISION_FILES[key])
    out = {}
    for path in paths:
        r = jj("file", "show", "-r", rev, str(path.relative_to(REPO)))
        if r.returncode and "No such path" not in r.stderr:
            raise RuntimeError(f"cannot read {path.name} at {rev[:12]}: {r.stderr.strip()[:200] or 'jj gave no answer'}")
        out[path] = r.stdout.encode() if r.returncode == 0 else b""
    if re.fullmatch(r"[0-9a-f]{40}", rev):
        _DECISION_FILES[key] = dict(out)
    return out


_DECISION_FILES: dict[tuple, dict[Path, bytes]] = {}


def decisions_at(rev: str | None) -> dict[str, dict[str, dict]]:
    """{file name: {id: entry}} of the decisions the commit REV holds (with None, this working copy's files): the
    allow list's approved entries and every reviewed finding, as `_decisions` reads them. A file that is no JSON
    there holds none."""
    out = {}
    for path, data in decision_files(rev).items():
        try:
            doc = json.loads(data) if data else {}
        except ValueError:
            doc = {}
        out[path.name] = _decisions(path.name, doc if isinstance(doc, dict) else {})
    return out


def unrecorded_decisions(rev: str | None = None) -> dict[str, dict[str, dict]]:
    """{file name: {id: entry}} of the decisions in the two files that are neither in a published commit (the file
    as it is at the newest immutable ancestors of @, those only on `develop` apart), nor recorded here as a person's,
    nor recorded as the designated watcher's while a person's delegation is on (delegation.py). The commits are asked only
    when the two files changed since they were last found in order. With REV, the files as they are in that
    commit, against its own published ancestors: what a line would bring in, asked before it is merged."""
    if not has_jj():
        return {}
    current, state = {}, hashlib.sha256()
    for path, data in decision_files(rev or None).items():
        state.update(data + b"\0")
        try:
            current[path] = _decisions(path.name, json.loads(data)) if data else {}
        except ValueError:
            current[path] = {}  # allowlist_problems and reviewed_problems say what is wrong with the file
    import delegation
    state.update(delegation.fingerprint(sys.modules[__name__]))  # the watcher's record, and whether it counts
    doc = load_decided()
    if state.hexdigest() in _in_order() or state.hexdigest() in doc.get("in order", []):
        return {}
    watcher = delegation.recorded(sys.modules[__name__])
    bases = [c["commit_id"] for c in jj_commits(f"heads({DECISIONS_PUBLISHED} & ::({rev or '@'}))")] if any(current.values()) else []
    open_ = {}
    for path, decisions in current.items():
        published = []
        for base in bases if decisions else []:
            r = jj("file", "show", "-r", base, str(path.relative_to(REPO)))
            try:
                published.append(_decisions(path.name, json.loads(r.stdout)) if r.returncode == 0 else {})
            except ValueError:
                published.append({})
        recorded, delegated = doc.get(path.name) or {}, watcher.get(path.name) or {}
        missing = {fid: e for fid, e in decisions.items()
                   if not any(known.get(fid) == e for known in published)
                   and _decision_digest(e) not in (recorded.get(fid), delegated.get(fid))}
        if missing:
            open_[path.name] = missing
    if not open_:
        STATE.mkdir(parents=True, exist_ok=True)
        atomic_write(_in_order_path(), json.dumps((_in_order() + [state.hexdigest()])[-20:]) + "\n")
    return open_


def cmd_decisions(args: list[str]) -> int:
    """`sync.py decisions [--at REV]`: the decisions no person is recorded as having taken, in this working copy or
    in a commit. Status 1 when there is one: landing.py's `land` asks it of a workspace's line before merging."""
    if args and (len(args) != 2 or args[0] != "--at"):
        print("usage: sync.py decisions [--at REV]", file=sys.stderr)
        return 2
    problems = decision_problems(args[1] if args else None)
    for line in problems or ["every decision in the allow list and the reviewed findings is published or recorded as a person's"]:
        print(line)
    return 1 if problems else 0


def decision_problems(rev: str | None = None) -> list[str]:
    import delegation
    errors = delegation.problems(sys.modules[__name__])
    try:
        unrecorded = unrecorded_decisions(rev)
    except RuntimeError as e:
        return errors + [f"the decisions in the allow list and the reviewed findings could not be read ({e}): nothing says that "
                         "each is a person's"]
    for name, missing in unrecorded.items():
        how = "sync.py allow approve" if name == ALLOWLIST.name else "sync.py review accept"
        for fid, e in sorted(missing.items()):
            errors.append(f"{name}: {fid[:8]} ({e.get('kind')}) is a decision in the file that no person is recorded as having "
                          f"taken here, and it is in no published commit: only `{how}`, run by a person at their terminal "
                          f"(or by the watcher a person delegated to, with the entry unchanged since), writes one. If a person did decide it, they run `python3 llm-dlc/tools/sync.py allow vouch`; "
                          f"otherwise take it out of the file and propose it (`sync.py allow propose`)")
    return errors


def save_reviewed(findings: dict[str, dict]) -> None:
    REVIEWED.write_text(json.dumps({"schema": REVIEWED_SCHEMA, "findings": dict(sorted(findings.items()))},
                                   indent=2, ensure_ascii=False) + "\n")


def masked_excerpt(redact: Redactor, line: str, at: int, length: int, reach: int = 80) -> str:
    """The words around a finding, safe for a transcript: every finding in them is masked, and a
    word the cut left partial is dropped, since a piece of a secret no longer looks like one."""
    start, end = max(0, at - reach), at + length + reach
    value = line[at:at + length]
    excerpt = line[start:end]
    if start:
        excerpt = re.sub(r"^\S*\s?", "", excerpt)
    if end < len(line):
        excerpt = re.sub(r"\s?\S*$", "", excerpt)
    # The line is raw JSON: an escape glued to a value, at any depth of quoting, hides it from the
    # rules, which read decoded strings.
    excerpt = re.sub(r'\\+[nrt"]?', " ", excerpt)
    leaks, reviewable = redact.hits_of_line(excerpt)
    for _, hit in sorted(leaks + reviewable + [("", value)], key=lambda hit: -len(hit[1])):
        excerpt = excerpt.replace(hit, _mask(hit))
    return excerpt


def show_finding(prefix: str, limit: int = 4) -> int:
    """Where a finding occurs, masked, so that an agent can help judge it."""
    redact = Redactor()
    found = open_findings(redact, values=True)
    matches = [fid for fid in found if fid.startswith(prefix)]
    if len(matches) != 1:
        print(f"{prefix} matches {len(matches)} open finding(s)", file=sys.stderr)
        return 1
    f = found[matches[0]]
    print(f"{matches[0][:8]}  {f['level']}  {f['kind']}  ×{f['count']}  {shown_mask(f)}  in {', '.join(sorted(f['where']))}")
    excerpts: Counter = Counter()
    # Only the texts of the sessions the finding is in are read. Reading every one decompressed each stored log, about
    # 11 GB for 356 logs on 2026-11-26, and took 50 s to over 200 s for each finding an agent looked at (VF-070, item 6).
    _, checks, transcripts = preview_caches(redact, False)
    # A redacted value is in the text as its marker: the words around the marker are what is shown.
    redacted = f["level"] == "redacted"
    needle = redaction_rules.marker(f["kind"], matches[0]) if redacted else f["value"]
    for where, _, _, content, _ in scan_targets(redact, False, transcripts, checks):
        if where[:8] not in f["where"]:
            continue
        text = (content if isinstance(content, bytes) else content()).decode(errors="replace")
        for line in text.splitlines():
            if (at := line.find(needle)) >= 0:
                excerpt = masked_excerpt(redact, line, at, len(needle))
                # A marker is no value: it is shown whole, where a value is shown masked.
                excerpts[excerpt.replace(_mask(needle), needle) if redacted else excerpt] += 1
    for excerpt, n in excerpts.most_common(limit):
        print(f"  ×{n}  {excerpt}")
    if len(excerpts) > limit:
        print(f"  and {len(excerpts) - limit} other place(s)")
    return 0


def cmd_stamp(args: list[str]) -> int:
    """After a change to the rules: apply them to everything, then record that, so that the files
    of this moment aren't scanned again. Findings in those files stop being reported at that point.
    An open error refuses the stamp, since it must be fixed or settled first. An open warning does
    not: it goes on the allow list as a proposal, unless it is there already, and `check` warns
    about the proposal until a person approves or drops it. With --equivalent, the rules keep the
    date of their last stamp instead, if they give the same results as the stamped ones."""
    if args == ["--equivalent"]:
        return stamp_equivalent()
    if args not in ([], ["--full"]):
        print("usage: sync.py stamp [--equivalent | --full]", file=sys.stderr)
        return 2
    found = open_findings(Redactor(), everything=True, full=args == ["--full"])
    for fid, f in sorted(found.items()):
        print(f"{fid[:8]}  {f['level']:5}  {f['kind']}  ×{f['count']}  {shown_mask(f)}  in {', '.join(sorted(f['where']))}")
    blocking = {fid for fid, f in found.items() if f["level"] == "ERROR" or f["kind"] not in ALLOWABLE_KINDS}
    if blocking:
        print(f"refused: {len(blocking)} open error(s) would stop being reported; fix or settle them first", file=sys.stderr)
        return 1
    # Until policy 10 an open warning was carried onto the allow list as a proposal, so that it kept warning. A value
    # of a review kind is now a marker in every log made, and one that stands as found in a log not uploaded yet is
    # marked before its upload (Uploader.resealed): nothing waits for a person, and nothing is proposed for them.
    if waiting := sum(1 for f in found.values() if f["level"] != "ERROR"):
        print(f"note  {waiting} value(s) of review kinds are redacted, or will be before an upload, and nobody has reviewed "
              "them: `sync.py review` lists them, and an approval puts one back")
    redaction_rules.write_stamp()
    print(f"stamped {redaction_rules.source_hash()[:12]}")
    return 0


RULES_FILE = "llm-dlc/tools/redaction_rules.py"


def rules_differences(old: redaction_rules.Rules, new: redaction_rules.Rules, lines) -> int:
    """How many of these lines the two sets of rules redact differently, or find different
    findings in, before or after redaction."""
    differ = 0
    for line in lines:
        redacted = new(line)
        out = redacted.decode().rstrip("\n")
        differ += (old(line) != redacted or old.hits_of_line(line) != new.hits_of_line(line)
                   or (out != line and old.hits_of_line(out) != new.hits_of_line(out)))
    return differ


def rules_module(source: str, name: str):
    """The rules module whose source this is, loaded under name, apart from redaction_rules."""
    import types
    module = types.ModuleType(name)
    module.__file__ = f"<{name}>"
    sys.modules[name] = module  # what typing and dataclasses look a class's module up in
    exec(compile(source, f"{name}.py", "exec"), module.__dict__)
    return module


_compared: tuple | None = None  # in a worker of compare_rules: (old rules, new rules)


def _compare_init(old_source: str, new_source: str, inputs: tuple) -> None:
    global _compared
    _compared = (rules_module(old_source, "stamped_rules").Rules(*inputs),
                 rules_module(new_source, "current_rules").Rules(*inputs))


def _compare_worker(lines: list[str]) -> tuple[int, float]:
    start = time.process_time()
    return rules_differences(*_compared, lines), time.process_time() - start


def compare_rules(old_source: str, new_source: str, inputs: tuple, lines, processes: int | None = None) -> int:
    """rules_differences of the rules of the two sources, in one process per CPU (spawned, as
    Redactor's pool is) when there are two or more. Lines go out in batches of about a million
    characters, a few per process at a time, so that memory holds only those in flight."""
    from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
    import multiprocessing
    processes = processes or redactor.pool_processes()
    if processes < 2:
        _compare_init(old_source, new_source, inputs)
        return _compare_worker(list(lines))[0]
    differ, cpu, batches = 0, 0.0, 0

    def batched():
        batch, n = [], 0
        for line in lines:
            batch.append(line)
            n += len(line)
            if n >= 1 << 20:
                yield batch
                batch, n = [], 0
        if batch:
            yield batch

    with ProcessPoolExecutor(processes, mp_context=multiprocessing.get_context("spawn"),
                             initializer=_compare_init, initargs=(old_source, new_source, inputs)) as pool:
        pending: set = set()
        for batch in batched():
            pending.add(pool.submit(_compare_worker, batch))
            batches += 1
            while len(pending) >= 3 * processes:
                done, pending = wait(pending, return_when=FIRST_COMPLETED)
                for f in done:
                    d, c = f.result()
                    differ, cpu = differ + d, cpu + c
        for f in pending:
            d, c = f.result()
            differ, cpu = differ + d, cpu + c
    perf.count("pool processes started", processes)
    perf.count("pool chunks", batches)
    perf.count("pool worker cpu seconds", round(cpu, 3))
    return differ


def _above_stamp(source: str) -> str:
    """The hash redaction_rules.source_hash gives a file with this source."""
    return hashlib.sha256(source[:source.rindex("# --- " + "stamp")].encode()).hexdigest()


def stamp_equivalent(rev: str = "@-") -> int:
    """Keep the last stamp's date for rules whose results are unchanged: the rules committed at
    `rev`, which must carry a valid stamp, and the current ones must redact every line of every
    transcript, stored log and published file the same, and find the same in it. Then the files
    checked under the old stamp are checked under these rules too, and nothing is rescanned.
    Both are compared as source text, the current ones as read from disk now, in a pool; the
    stamp is written only if the file still holds that text when the comparison ends."""
    new_source = Path(redaction_rules.__file__).read_text()
    if _above_stamp(new_source) == redaction_rules.RULES_HASH == redaction_rules.source_hash():
        print("the rules' stamp is valid; nothing to do")
        return 0
    r = jj("file", "show", "-r", rev, RULES_FILE)
    if r.returncode:
        print(f"refused: no {RULES_FILE} at {rev}", file=sys.stderr)
        return 1
    stamped = rules_module(r.stdout, "stamped_rules")
    if stamped.RULES_HASH != _above_stamp(r.stdout):
        print(f"refused: the rules at {rev} are not stamped either; run: python3 llm-dlc/tools/sync.py stamp",
              file=sys.stderr)
        return 1
    inputs = personal_literals()
    seen: set[bytes] = set()

    def lines():
        def distinct(text: str):
            for line in text.splitlines():
                key = hashlib.blake2b(line.encode(errors="replace"), digest_size=16).digest()
                if key not in seen:
                    seen.add(key)
                    yield line
        for p in session_transcripts():
            for _, t in transcripts_of(p):
                yield from distinct(t.read_text(errors="replace"))
        for gz in sorted(TRACES.glob("*/logs/*.jsonl.gz")):
            yield from distinct(gzip.decompress(gz.read_bytes()).decode(errors="replace"))
        for sid in all_manifests():
            for f in (summary_path(sid), manifest_path(sid), metrics_path(sid), notes_path(sid)):
                if f.exists():
                    yield from distinct(f.read_text())
        for f in (REVIEWED, ALLOWLIST):
            if f.exists():
                yield from distinct(f.read_text())

    with perf.phase("compare rules"):
        differ = compare_rules(r.stdout, new_source, inputs, lines())
    if differ:
        print(f"refused: the rules give different results on {differ} of {len(seen)} line(s); "
              f"run: python3 llm-dlc/tools/sync.py stamp", file=sys.stderr)
        return 1
    if redaction_rules.source_hash() != _above_stamp(new_source):
        print(f"refused: {RULES_FILE} changed while it was compared; run this again", file=sys.stderr)
        return 1
    redaction_rules.write_stamp(stamped.RULES_GENERATED)
    print(f"stamped {redaction_rules.source_hash()[:12]}, keeping the date {stamped.RULES_GENERATED}: "
          f"{len(seen):,} distinct lines give the same results under the rules at {rev}")
    return 0


def cmd_review(args: list[str]) -> int:
    """List open findings, masked, or record some as false positives. Listing is open to anyone.
    Accepting is a person's decision, so it shows the real value and asks for it to be confirmed
    at a terminal; an agent is sent back to ask. With `--checkpoint REV` the findings are those a checkpoint of REV
    is refused for (checkpoint.reviewable): only values new to the remote's develop and main, worked out again for
    an acceptance, never one of a kind that is never waived, and never a refusal of another sort."""
    rev = None
    head = args[:args.index("--reason")] if "--reason" in args else args
    if "--checkpoint" in head:
        at = args.index("--checkpoint")
        if at + 1 >= len(head) or args[at + 1].startswith("--"):
            print("usage: sync.py review --checkpoint REV | sync.py review accept ID... --checkpoint REV --reason TEXT",
                  file=sys.stderr)
            return 2
        rev, args = args[at + 1], args[:at] + args[at + 2:]
    if rev is not None and args == []:
        import checkpoint  # llm-dlc/tools/checkpoint.py
        try:
            rows, other = checkpoint.reviewable(sys.modules[__name__], None, rev)  # under the decisions REV itself holds
        except (ValueError, RuntimeError) as e:
            print(f"cannot review a checkpoint of {rev}: {e}", file=sys.stderr)
            return 1
        for fid, f in sorted(rows.items(), key=lambda kv: (kv[1]["kind"], kv[0])):
            print(f"{fid[:8]}  {f['kind']}  ×{f['count']}  {f['masked']}  in {', '.join(sorted(f['where']))}")
        print(f"{len(rows)} value(s) new to the remote that a person may accept for a checkpoint of {rev}"
              + (f"; {len(other)} refusal(s) no acceptance clears:" if other else ""))
        for p in other:
            print(f"  {p}")
        return 0
    if args in ([], ["--full"]):
        found = open_findings(Redactor(), full=bool(args))
        proposed = load_allowlist()
        for fid, f in sorted(found.items(), key=lambda kv: (kv[1]["level"], kv[1]["kind"])):
            print(f"{fid[:8]}  {f['level']:5}  {f['kind']}  ×{f['count']}  {shown_mask(f)}  in {', '.join(sorted(f['where']))}"
                  + ("  (proposed for the allow list)" if fid in proposed else ""))
        print(f"{len(found)} open finding(s)")
        return 0
    if args[0] == "show" and len(args) == 2:
        return show_finding(args[1])
    import delegation  # withhold, mask, escalate, close (delegation.py)
    if (status := delegation.cmd_review(sys.modules[__name__], args)) is not None:
        return status
    ids = args[1:args.index("--reason")] if "--reason" in args else []
    reason = " ".join(args[args.index("--reason") + 1:]).strip() if "--reason" in args else ""
    if args[0] != "accept" or not ids or not reason:
        print("usage: sync.py review [show ID | accept ID... [--checkpoint REV] --reason TEXT | --checkpoint REV | "
              "withhold SESSION SHA256 --reason TEXT | mask ID... --reason TEXT | escalate ID... --reason TEXT | "
              "close ESCALATION --reason TEXT]", file=sys.stderr)
        return 2
    if not person_at_terminal():
        print("refused: a person must accept findings, from their own terminal. Ask them to run this command.",
              file=sys.stderr)
        return 1
    if rev is not None:
        import checkpoint  # llm-dlc/tools/checkpoint.py: the findings are worked out again for REV as it is now
        try:
            found = checkpoint.reviewable(sys.modules[__name__], None, rev)[0]
        except (ValueError, RuntimeError) as e:
            print(f"cannot review a checkpoint of {rev}: {e}", file=sys.stderr)
            return 1
    else:
        found = open_findings(Redactor(), values=True)
    chosen = {}
    for prefix in ids:
        matches = [fid for fid in found if fid.startswith(prefix)]
        if len(matches) != 1 or found[matches[0]]["kind"] in NEVER_REVIEWED:
            print(f"cannot accept {prefix}: it matches {len(matches)} open finding(s), or its kind can never be waived",
                  file=sys.stderr)
            return 1
        chosen[matches[0]] = found[matches[0]]
    for fid, f in chosen.items():
        print(f"{fid[:8]}  {f['kind']}  ×{f['count']}  in {', '.join(sorted(f['where']))}\n    {f['value']}")
    if input(f"Reason: {reason}\nType \"{CONFIRMATION}\" to record {len(chosen)} finding(s): ").strip() != CONFIRMATION:
        print("nothing recorded")
        return 1
    reviewed = load_reviewed()
    who = _cmd("git", "config", "--get", "user.name") or "maintainer"
    for fid, f in chosen.items():
        reviewed[fid] = {"kind": f["kind"], "masked": _mask(f["value"]), "reason": reason, "authorized_by": who,
                         "date": time.strftime("%Y-%m-%d")}
    save_reviewed(reviewed)
    record_decisions(REVIEWED.name, {fid: reviewed[fid] for fid in chosen})
    print(f"recorded {len(chosen)} finding(s) in {REVIEWED.relative_to(REPO)}; commit it to publish the decision"
          + ("" if rev is None else f". A checkpoint applies the decisions of the commit it pushes: commit this on the line of {rev} "
                                    "and checkpoint that commit"))
    return 0


def reviewed_problems() -> list[str]:
    """The list holds no values, so what can be checked is that each entry says who decided and why."""
    if not REVIEWED.exists():
        return []
    doc = json.loads(REVIEWED.read_text())
    if doc.get("schema") != REVIEWED_SCHEMA:
        return [f"{REVIEWED.name}: unknown schema {doc.get('schema')}"]
    errors = []
    for fid, entry in doc.get("findings", {}).items():
        if not re.fullmatch(r"[0-9a-f]{32}", fid):
            errors.append(f"{REVIEWED.name}: bad id {fid[:12]}")
        if entry.get("kind") in NEVER_REVIEWED:
            errors.append(f"{REVIEWED.name}: {fid[:8]} waives {entry['kind']}, which no review can")
        for field in ("kind", "reason", "authorized_by", "date"):
            if not str(entry.get(field) or "").strip():
                errors.append(f"{REVIEWED.name}: {fid[:8]} has no {field}")
    return errors


def allowlist_ids(path: Path | None = None) -> dict | None:
    """What the allow list says its entries are named under (`ids`: the scheme, and which key by finding_key_id),
    once `allow rekey` has named them all under a key; None for a list that says nothing."""
    try:
        ids = json.loads((path or ALLOWLIST).read_text()).get("ids")
    except (OSError, ValueError, AttributeError):
        return None
    return ids if isinstance(ids, dict) else None


def save_allowlist(entries: dict[str, dict], ids=..., path: Path | None = None) -> None:
    """Write the list. Its `ids` field is kept as it is unless the caller (`allow rekey`) gives one."""
    path = path or ALLOWLIST
    ids = allowlist_ids(path) if ids is ... else ids
    doc = {"schema": ALLOWLIST_SCHEMA, **({"ids": ids} if ids else {}), "entries": dict(sorted(entries.items()))}
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")


def rekeyed(entries: dict[str, dict], held: dict[str, dict]) -> tuple[dict[str, dict], dict]:
    """The allow list's entries, each under the id this machine's key gives its value (finding_id), and what was made
    of them. An approved entry holds its value, so it is always re-keyed, and is otherwise the entry it was: the
    decision, who took it and when are not touched. A proposal holds none (nobody has judged it), so it is re-keyed
    only when its value is still held on this machine (`held`: the private record of what scans found, by the id
    each finding had when it was found); its masked value is dropped, since a mask narrows what the value can be.
    A proposal whose value is not held keeps the name it had and is listed (`not_held`): it names nothing a scan or a
    marker can be matched to any more, and a person drops it or leaves it. Where two entries come to one id, an
    approved one stands."""
    out: dict[str, dict] = {}
    report = {"approved": 0, "proposed": 0, "already": 0, "not_held": [], "merged": [], "values": {}}
    for fid, e in sorted(entries.items(), key=lambda kv: kv[1].get("status") != "approved"):  # approved entries first
        kind, value, new = e.get("kind"), e.get("value"), None
        if e.get("status") == "approved" and isinstance(value, str) and isinstance(kind, str):
            new, entry = finding_id(kind, value), e
        elif e.get("status") == "proposed" and isinstance(kind, str):
            row = held.get(fid)
            value = row.get("value") if isinstance(row, dict) and row.get("kind") == kind else None
            if isinstance(value, str) and fid in (unkeyed_id(kind, value), finding_id(kind, value)):
                new, entry = finding_id(kind, value), {k: v for k, v in e.items() if k != "masked"}
                report["values"][new] = {**row, "where": set(row.get("where") or [])}  # kept under the new name too: `allow approve` reads it there
        if new is None and fid in out:  # its old name is the new name of an entry that stands: it names that entry's value
            report["merged"].append(fid)
        elif new is None:
            if e.get("status") == "proposed":
                report["not_held"].append(fid)
            out[fid] = e
        elif new in out:
            report["merged"].append(fid)
        else:
            out[new] = entry
            report["already" if new == fid else e["status"]] += 1
    return out, report


def _who() -> str:
    return "agent" if in_agent_session() else _cmd("git", "config", "--get", "user.name") or "maintainer"


def reason_names_home(reason: str, done: str) -> str | None:
    """Why a reason given for an entry of the allow list is refused, or None: it names this machine's home, and a
    reason is published twice as written, in the list and in the message of the commit the command makes. Asked
    before anything is recorded: until 2026-12-06 the list was written first, and the commit was refused after it
    or, with other work in the working copy, made with the path in its message."""
    if not home_named(reason):
        return None
    return (f"nothing was {done}: the reason names this machine's home directory, and it is published as written, in "
            f"{ALLOWLIST.name} and in the commit's message. {HOME_INSTEAD}, and give the command again")


def _split_reason(args: list[str]) -> tuple[list[str], str]:
    if "--reason" not in args:
        return args, ""
    at = args.index("--reason")
    return args[:at], " ".join(args[at + 1:]).strip()


def _resolve(prefixes: list[str], pool: dict[str, dict]) -> tuple[dict[str, str], list[str]]:
    """Prefix -> full id for those that name exactly one id in the pool, and those that don't."""
    done, missing = {}, []
    for prefix in prefixes:
        matches = [fid for fid in pool if fid.startswith(prefix)]
        if len(matches) == 1:
            done[prefix] = matches[0]
        else:
            missing.append(prefix)
    return done, missing


def _value_problem(kind: str, value: str, redact: Redactor) -> str | None:
    """Why this value cannot be on the allow list as this kind, if it can't."""
    if kind not in ALLOWABLE_KINDS:
        return (f"{kind} is not a kind the allow list takes ({', '.join(sorted(ALLOWABLE_KINDS))}); "
                f"the redactor removes it from logs, so the list would publish it: use `review accept`")
    leaks, reviewable = redact.hits_of_line(json.dumps(value))
    if leaks:
        return f"it holds {sorted({k for k, _ in leaks})}, which the redactor removes"
    if (kind, value) not in reviewable:
        return f"the rules do not find it as {kind}"
    return None


def cmd_allow(args: list[str]) -> int:
    """The allow list. Listing, proposing and dropping are open to anyone. Approving and adding
    are a person's decision, made at a terminal where they see the real value. None of these
    scans the logs unless a value is not known from the last scan."""
    entries = load_allowlist()
    if not args:
        for fid, e in sorted(entries.items(), key=lambda kv: (kv[1]["status"], kv[1]["kind"])):
            shown = e["value"] if e["status"] == "approved" else e.get("masked", "")
            print(f"{fid[:8]}  {e['status']:8}  {e['kind']}  {shown}  ({e['reason']}; {e['proposed_by']}"
                  + (f", approved by {e['authorized_by']}" if e["status"] == "approved" else "") + ")")
        waiting = sum(e["status"] == "proposed" for e in entries.values())
        print(f"{len(entries) - waiting} approved, {waiting} proposed"
              + ("; a person approves with: python3 llm-dlc/tools/sync.py allow approve" if waiting else ""))
        return 0
    cmd, rest = args[0], args[1:]
    if cmd == "propose":
        # A proposal is committed by the command that makes it, as an approval is (commit_allowlist). On 2026-11-27 a
        # setup agent's separate `sync.py commit --only llm-dlc/allowlist.json` of its proposal was denied by its
        # client's permission check, and the uncommitted file kept its run from landing until the user committed it.
        # --no-commit leaves it in @, for a caller that commits it with other work.
        commit = "--no-commit" not in rest
        rest = [a for a in rest if a != "--no-commit"]
        ids, reason = _split_reason(rest)
        if not ids or not reason:
            print("usage: sync.py allow propose ID... --reason TEXT [--no-commit]", file=sys.stderr)
            return 2
        if refused := reason_names_home(reason, "proposed"):
            print(refused, file=sys.stderr)
            return 2
        cache = load_findings_cache()
        done, missing = _resolve(ids, cache)
        if missing:  # not seen by the last scan: scan once
            cache = {fid: {**f, "where": sorted(f["where"])} for fid, f in open_findings(Redactor(), values=True).items()}
            done, missing = _resolve(ids, cache)
        if missing:
            print(f"cannot propose {', '.join(missing)}: no single finding has that id", file=sys.stderr)
            return 1
        redact = Redactor()
        if not finding_key_kept():
            print("cannot propose: this machine's key of the finding ids could not be read or made (the hook log says why), and a "
                  "proposal named under a key that ends with this command would name nothing", file=sys.stderr)
            return 1
        for prefix, fid in done.items():
            f = cache[fid]
            if problem := _value_problem(f["kind"], f["value"], redact):
                print(f"cannot propose {prefix}: {problem}", file=sys.stderr)
                return 1
        for fid in done.values():
            # A proposal names its finding by the keyed id and says its kind: no value, and since policy 10 no masked
            # value either. The list is published, and the first and last characters with the length narrow what an
            # address or a name can be.
            if entries.get(fid, {}).get("status") != "approved":
                entries[fid] = {"kind": cache[fid]["kind"], "status": "proposed",
                                "reason": reason, "proposed_by": _who(), "proposed_on": time.strftime("%Y-%m-%d")}
        save_allowlist(entries)
        print(f"proposed {len(done)} entr{'y' if len(done) == 1 else 'ies'} in {ALLOWLIST.relative_to(REPO)}. Nothing waits "
              f"for them: each value stays redacted until a person runs: python3 llm-dlc/tools/sync.py allow approve")
        if commit and has_jj():
            return commit_allowlist({fid: entries[fid] for fid in done.values()}, _who(), "with sync.py allow propose",
                                    verb="proposed")
        return 0
    if cmd == "drop":
        done, missing = _resolve(rest, entries)
        if not rest or missing:
            print(f"usage: sync.py allow drop ID...; no single entry for {', '.join(missing)}", file=sys.stderr)
            return 1
        for fid in done.values():
            del entries[fid]
        save_allowlist(entries)
        print(f"dropped {len(done)} entr{'y' if len(done) == 1 else 'ies'}")
        return 0
    if cmd == "rekey":
        return rekey_allowlist(rest)
    if cmd not in ("approve", "add", "vouch"):
        print(__doc__)
        return 2
    no_commit = "--no-commit" in rest
    rest = [a for a in rest if a != "--no-commit"]
    if not person_at_terminal():
        print("refused: a person must approve the allow list, from their own terminal. Ask them to run this command "
              "(where they delegated it, the run's watcher has `sync.py delegate approve`).", file=sys.stderr)
        return 1
    if cmd == "vouch":
        # A decision that is in a file with no record of who took it (see unrecorded_decisions): a person who did
        # take it says so here, and nothing in the files changes.
        missing = unrecorded_decisions()
        if not missing:
            print("every decision in the allow list and the reviewed findings is published or recorded as a person's")
            return 0
        for name, found in missing.items():
            for fid, e in sorted(found.items()):
                print(f"{name}  {fid[:8]}  {e.get('kind')}  {e.get('masked') or ''}  ({e.get('reason')}; {e.get('authorized_by')})")
        count = sum(len(found) for found in missing.values())
        if input(f"Type \"{CONFIRMATION}\" to say that a person took these {count} decision(s): ").strip() != CONFIRMATION:
            print("nothing recorded")
            return 1
        for name, found in missing.items():
            record_decisions(name, found)
        print(f"recorded {count} decision(s) as a person's, on this machine")
        return 0
    redact, today, who = Redactor(), time.strftime("%Y-%m-%d"), _cmd("git", "config", "--get", "user.name") or "maintainer"
    renamed: dict[str, str] = {}
    if not finding_key_kept():
        print("refused: this machine's key of the finding ids could not be read or made (the hook log says why), and an entry "
              "named under a key that ends with this command would be named wrongly: nothing was recorded", file=sys.stderr)
        return 1
    if cmd == "add":
        values, reason = _split_reason(rest)
        kind = values[values.index("--kind") + 1] if "--kind" in values[:-1] else ""
        values = [v for i, v in enumerate(values) if v != "--kind" and (i == 0 or values[i - 1] != "--kind")]
        if len(values) != 1 or not kind or not reason:
            print("usage: sync.py allow add VALUE --kind KIND --reason TEXT", file=sys.stderr)
            return 2
        if refused := reason_names_home(reason, "added"):
            print(refused, file=sys.stderr)
            return 2
        if problem := _value_problem(kind, values[0], redact):
            print(f"cannot allow it: {problem}", file=sys.stderr)
            return 1
        fid = finding_id(kind, values[0])
        chosen = {fid: {"kind": kind, "masked": _mask(values[0]), "reason": reason, "proposed_by": who,
                        "proposed_on": today, "value": values[0]}}
        print(f"{fid[:8]}  {kind}\n    {values[0]}")
    else:
        proposed = {fid: e for fid, e in entries.items() if e["status"] == "proposed"}
        done, missing = _resolve(rest, proposed) if rest else ({fid: fid for fid in proposed}, [])
        if missing:
            print(f"no single proposal for {', '.join(missing)}", file=sys.stderr)
            return 1
        if not done:
            print("nothing proposed")
            return 0
        cache = load_findings_cache()
        if any(fid not in cache for fid in done.values()):
            print("some values are not known from the last scan; scanning…")
            cache |= {fid: {**f, "where": sorted(f["where"])} for fid, f in open_findings(redact, values=True).items()}
        chosen = {}
        # A proposal made before policy 10 is named by the plain hash of its kind and value, and this machine's record
        # may hold the value under that name or under the keyed one a later scan gave it.
        by_plain = {unkeyed_id(f["kind"], f["value"]): f for f in cache.values() if isinstance(f.get("value"), str) and f.get("kind")}
        for fid in done.values():
            e = proposed[fid]
            f = cache.get(fid) or by_plain.get(fid)
            if f is None:
                print(f"{fid[:8]}  {e['kind']}  no longer found anywhere; left as proposed (drop it with `allow drop`)")
                continue
            keyed = finding_id(e["kind"], f["value"])
            problem = ("the cached value does not match the id" if fid not in (keyed, unkeyed_id(e["kind"], f["value"]))
                       else _value_problem(e["kind"], f["value"], redact))
            if problem:
                print(f"{fid[:8]}  {e['kind']}  cannot be approved: {problem}")
                continue
            print(f"{fid[:8]}  {e['kind']}  ×{f['count']}  in {', '.join(f['where'])}  ({e['reason']}; {e['proposed_by']})"
                  f"\n    {f['value']}")
            renamed[keyed] = fid  # the approved entry is named under this machine's key, whatever named the proposal
            chosen[keyed] = {**{k: v for k, v in e.items() if k != "masked"}, "value": f["value"]}
        if not chosen:
            return 1
    if input(f"Type \"{CONFIRMATION}\" to allow {len(chosen)} value(s): ").strip() != CONFIRMATION:
        print("nothing recorded")
        return 1
    for fid, e in chosen.items():
        if renamed.get(fid, fid) != fid:
            entries.pop(renamed[fid], None)
        entries[fid] = {**e, "status": "approved", "authorized_by": who, "approved_on": today}
    save_allowlist(entries)
    record_decisions(ALLOWLIST.name, {fid: entries[fid] for fid in chosen})
    print(f"allowed {len(chosen)} value(s) in {ALLOWLIST.relative_to(REPO)}. Nothing needs rescanning: a log made from now "
          "on keeps these values as found, a log not uploaded yet is sealed again with them put back before its upload, "
          "and a log already published stays as it is.")
    if no_commit or not has_jj():
        print("commit it to publish the decision")
        return 0
    return commit_allowlist(chosen, who)


def rekey_allowlist(args: list[str]) -> int:
    """`sync.py allow rekey [--dry-run] [--no-commit]`, or `--copy PATH` for a copy of the list: name every entry
    under this machine's key (rekeyed). Until policy 10 an entry's id was a plain hash of its kind and value, and
    the list is published: the value of a proposal that was never approved could be found from its id by hashing
    candidates, every IPv4 address in minutes. The command is a person's, at a terminal, since it rewrites the file
    that holds their decisions: it shows what it would do, asks for one typed confirmation, writes the list with
    `ids` saying which key names it, records each carried decision as theirs on this machine (the published list
    names it otherwise, so `check` would find decisions nobody is recorded as having taken), and commits the list.
    A decision that was not in order before is not made so by it. Anyone may run it with --dry-run, which writes
    nothing, or on a copy, which records and commits nothing. It refuses to write a list in which the approved
    entries are not exactly the ones it read."""
    dry, no_commit = "--dry-run" in args, "--no-commit" in args
    rest = [a for a in args if a not in ("--dry-run", "--no-commit")]
    copy = Path(rest[1]) if len(rest) == 2 and rest[0] == "--copy" else None
    if rest and copy is None:
        print("usage: sync.py allow rekey [--dry-run] [--no-commit] | sync.py allow rekey --copy PATH [--dry-run]", file=sys.stderr)
        return 2
    if copy is not None and copy.resolve() == ALLOWLIST.resolve():
        print("refused: --copy is for a copy of the allow list, and this is the list itself", file=sys.stderr)
        return 1
    if copy is None and not dry and not person_at_terminal():
        print("refused: a person re-keys the allow list, from their own terminal: it rewrites the file that holds their "
              "decisions. Ask them to run this command. Anyone may run it with --dry-run, or on a copy with --copy PATH.",
              file=sys.stderr)
        return 1
    path = copy or ALLOWLIST
    try:
        doc = json.loads(path.read_text())
        entries = doc["entries"]
        if doc.get("schema") != ALLOWLIST_SCHEMA or not isinstance(entries, dict):
            raise ValueError(f"unknown schema {doc.get('schema')}")
    except (OSError, ValueError, KeyError, AttributeError) as e:
        print(f"cannot read the allow list at {path}: {e}", file=sys.stderr)
        return 1
    if not finding_key_kept():
        print("refused: this machine's key of the finding ids could not be read or made (the hook log says why), and names given "
              "under a key that ends with this command would name nothing: nothing was written", file=sys.stderr)
        return 1
    new, report = rekeyed(entries, load_findings_cache())

    def decisions_of(found: dict[str, dict]) -> list[str]:
        return sorted(json.dumps(e, sort_keys=True, ensure_ascii=False) for e in found.values() if e.get("status") == "approved")

    if decisions_of(new) != decisions_of(entries):
        print("refused: re-keyed, the list would not hold exactly the approved entries it holds now (two of them name one "
              "value, or one has no value): nothing was written", file=sys.stderr)
        return 1
    print(f"{report['approved']} approved and {report['proposed']} proposed entr{'y' if report['approved'] + report['proposed'] == 1 else 'ies'} "
          f"named under this machine's key, {report['already']} already so; every approved entry keeps its decision as it is")
    for fid in report["merged"]:
        print(f"  {fid[:8]}  {entries[fid].get('kind')}  {entries[fid].get('status')}  left out: another entry of the list already names its value"
              + (" (its reason is not carried)" if entries[fid].get("status") == "proposed" else ""))
    for fid in report["not_held"]:
        print(f"  {fid[:8]}  {entries[fid].get('kind')}  could not be re-keyed: its value is no longer held on this machine, so it "
              "keeps its old name and names nothing a marker can be matched to (drop it with `allow drop`, or leave it)")
    if dry:
        print("dry run: nothing was written")
        return 0
    remember_findings(report["values"])  # this machine's own record of the proposals' values, under their new names
    if copy is not None:
        save_allowlist(new, {"scheme": "hmac-sha256", "key": finding_key_id()}, copy)
        print(f"wrote {copy}")
        return 0
    if new == entries and (doc.get("ids") or {}).get("key") == finding_key_id():
        print("the list is already named under this machine's key: nothing to do")
        return 0
    not_in_order = unrecorded_decisions().get(ALLOWLIST.name, {})  # of the list as it is: none of these is carried as a person's
    if input(f"Type \"{CONFIRMATION}\" to name the allow list's entries under this machine's key: ").strip() != CONFIRMATION:
        print("nothing written")
        return 1
    save_allowlist(new, {"scheme": "hmac-sha256", "key": finding_key_id()})
    record_decisions(ALLOWLIST.name, {finding_id(e["kind"], e["value"]): e for fid, e in entries.items()
                                      if e.get("status") == "approved" and isinstance(e.get("value"), str) and fid not in not_in_order})
    print(f"wrote {ALLOWLIST.relative_to(REPO)}, and recorded the decisions it carries as a person's on this machine")
    if no_commit or not has_jj():
        print("commit it to publish the new names")
        return 0
    who = _cmd("git", "config", "--get", "user.name") or "maintainer"
    return commit_allowlist_file(
        f"Allow list: {who} named its entries under this machine's key",
        f"{who} ran `sync.py allow rekey` at their terminal: {report['approved']} approved and {report['proposed']} proposed "
        f"entries are now named by a keyed id (HMAC-SHA256 under a key that stays on the machine) in place of the plain hash "
        f"of the kind and the value, which could be matched to a value by hashing candidates. {report['already']} were already "
        f"so, {len(report['not_held'])} proposal(s) could not be re-keyed because their value is no longer held, and "
        f"{len(report['merged'])} were left out as doubles of an approved entry. Every approved entry is the entry it was: "
        "the command refuses to write otherwise. It committed the list itself.")


def commit_allowlist(chosen: dict[str, dict], who: str, how: str = "at their terminal with sync.py allow",
                     verb: str = "approved") -> int:
    """Commit a decision just recorded in the allow list, so that it never waits in @ for someone to
    commit it (push refuses uncommitted work). With nothing else changed in @, as `sync.py commit`
    commits, with trace lines and the check after it. With other work in @, the allow list alone,
    by `jj commit PATH`, leaving that work where it was; the next `sync.py commit` adds the trace
    lines. A described @ is left alone: its message belongs to whoever wrote it."""
    path = str(ALLOWLIST.relative_to(REPO))
    # A message is published: an approved value's mask says nothing its entry does not, a proposal's would narrow a
    # value nobody has judged, so a proposal is named by its id and kind alone.
    lines = [f"{fid[:8]}  {e['kind']}" + (f"  {_mask(e['value'])}" if isinstance(e.get("value"), str) and verb == "approved" else "")
             + f": {e['reason']}" for fid, e in chosen.items()]
    # A message is one argument to jj, which the OS caps (128 KiB on Linux): 511 values at once overflowed it on
    # 2026-11-21. Name the first few in the summary and list the first 50 lines; the allow list holds them all.
    ids = [fid[:8] for fid in chosen]
    summary = f"Allow list: {who} {verb} {', '.join(ids[:8])}" + (f" and {len(ids) - 8} more" if len(ids) > 8 else "")
    shown = lines[:50] + ([f"... and {len(lines) - 50} more, each in {ALLOWLIST.name}"] if len(lines) > 50 else [])
    body = (f"{who} {verb} {len(chosen)} value(s) {how}; the command committed "
            + ("the decision itself." if verb == "approved" else
               "the proposal itself. A proposal waives nothing until a person approves it.") + "\n\n" + "\n".join(shown))
    return commit_allowlist_file(summary, body)


def commit_allowlist_file(summary: str, body: str) -> int:
    """Commit the allow list as it is in @ under this message: see commit_allowlist. The message is written without
    this machine's home whichever way the commit is made: a reason recorded before reasons were asked about it
    (reason_names_home) would have `sync.py commit` refuse a decision that is already in the file, and the
    `jj commit` below takes any message."""
    summary, body = without_home(summary), without_home(body)
    path = str(ALLOWLIST.relative_to(REPO))
    others = [p for p in uncommitted_work() if p != path]
    if jj_commits("@")[0]["description"].strip():
        print("@ has a description of its own, so the decision is left there: commit it with `sync.py commit`")
        return 0
    if not others:
        return cmd_commit(["-m", summary, "-m", body])
    r = jj("commit", path, "-m", f"{summary}\n\n{body}")
    if r.returncode:
        print(f"jj commit failed; the decision stays in @:\n{r.stderr}", file=sys.stderr)
        return 1
    print(f"committed {path} alone; {len(others)} other changed path(s) stay in @")
    return 0


def allowlist_problems(redact: Redactor) -> tuple[list[str], list[str]]:
    """(errors, warnings) about the allow list. A proposal must not hold its value, since nobody
    has judged it yet; an approved entry must name a value that its id and kind describe, and
    that the redactor would leave in a log."""
    if not ALLOWLIST.exists():
        return [], []
    doc = json.loads(ALLOWLIST.read_text())
    name = ALLOWLIST.name
    if doc.get("schema") != ALLOWLIST_SCHEMA:
        return [f"{name}: unknown schema {doc.get('schema')}"], []
    errors, waiting, plain, elsewhere = [], 0, 0, 0
    for fid, e in doc.get("entries", {}).items():
        if not re.fullmatch(r"[0-9a-f]{32}", fid):
            errors.append(f"{name}: bad id {fid[:12]}")
        status = e.get("status")
        required = ("kind", "reason", "proposed_by", "proposed_on") + (
            ("value", "authorized_by", "approved_on") if status == "approved" else ())
        errors += [f"{name}: {fid[:8]} has no {field}" for field in required if not str(e.get(field) or "").strip()]
        if status == "proposed":
            waiting += 1
            if "value" in e:
                errors.append(f"{name}: {fid[:8]} is only proposed but holds its value, which nobody has judged yet")
        elif status != "approved":
            errors.append(f"{name}: {fid[:8]} has unknown status {status}")
        elif e.get("value") and e.get("kind"):
            # The id names the kind and the value: under this machine's key, or as the plain hash every entry had
            # until policy 10 (`allow rekey` renames those). An entry named any other way was named under another
            # machine's key, which cannot be checked here and need not be: the name is a label, the value is what is
            # approved and is checked below, and a decision nobody took is found by its record (unrecorded_decisions),
            # not by its name. Until 2026-12-04 such a name was an error unless the whole list said another key
            # named it, so a list with approvals from two machines was an error on both.
            if fid == unkeyed_id(e["kind"], e["value"]) and e["kind"] in ALLOWABLE_KINDS:
                plain += 1
            elif finding_id(e["kind"], e["value"]) != fid:
                elsewhere += 1  # one list may hold approvals made on several machines, each named under its own key
            if problem := _value_problem(e["kind"], e["value"], redact):
                errors.append(f"{name}: {fid[:8]}: {problem}")
    notes = [f"{name}: {waiting} proposed entr{'y asks' if waiting == 1 else 'ies ask'} for a redacted value back, and nothing "
             f"waits for {'it' if waiting == 1 else 'them'}: a person approves with python3 llm-dlc/tools/sync.py allow approve"] if waiting else []
    if plain:
        notes.append(f"{name}: {plain} approved entr{'y is' if plain == 1 else 'ies are'} still named by the plain hash of "
                     "the kind and the value, as all were before redaction policy 10: a person names them under this "
                     "machine's key with python3 llm-dlc/tools/sync.py allow rekey")
    if elsewhere:
        notes.append(f"{name}: {elsewhere} approved entr{'y is' if elsewhere == 1 else 'ies are'} named neither under this "
                     "machine's key nor by the plain hash (another machine's key named them); each value is approved here all the same")
    return errors, notes


def commit_message(args: list[str]) -> str | None:
    """The message `commit -m SUMMARY [-m PARAGRAPH ...]` gives, or None when the arguments are anything else."""
    if not args or len(args) % 2 or any(a != "-m" for a in args[::2]) or not args[1].strip():
        return None
    return "\n\n".join(a.strip() for a in args[1::2] if a.strip())


def only_paths(args: list[str]) -> tuple[list[str] | None, list[str]]:
    """`commit --only PATH ... -m ...`: the paths, and the rest of the arguments. None without --only."""
    if args[:1] != ["--only"]:
        return None, args
    at = args.index("-m") if "-m" in args else len(args)
    return [repo_path(a) for a in args[1:at]], args[at:]


class Ambiguous(Exception):
    """A path of `--only` that names one file from the repository's root and another from the folder of the command."""


def repo_path(arg: str) -> str:
    """A path of `--only` as jj names it, from the repository's root, which is where the paths are read from wherever
    the command is run. An absolute path inside the repository is that file, and `./x` or `../x` is the one from the
    folder the command was run in. A plain path that is not there from the root and is there from that folder is
    taken from the folder; one that is there from both is not guessed at (Ambiguous): the root's file may be
    another session's. Until 2026-12-04 a path written any of those ways matched nothing: the file it meant was set
    aside as another session's and the commit held the trace manifests alone, with nothing said. Anything else is
    returned as given, and is then reported as not in the commit."""
    given = Path(arg)
    try:
        if given.is_absolute():
            return str(Path(os.path.normpath(given)).relative_to(REPO))
        plain = os.path.normpath(arg)
        here = Path(os.path.normpath(Path.cwd() / arg))
        if here.exists() and here.is_relative_to(REPO) and here != REPO / plain:
            if (REPO / plain).exists() and not arg.startswith(("./", "../")):
                # Both are there: the root's file may be another session's, and a guess would commit it under this
                # command's words while the file that was meant stayed uncommitted.
                raise Ambiguous(f"{arg} names two files: {plain} from the repository's root and {here.relative_to(REPO)} from "
                                f"the folder the command was run in. Give the path from the root, or ./{arg} for the one here")
            return str(here.relative_to(REPO))
        return plain
    except (ValueError, OSError):
        return arg.rstrip("/")


def fileset(paths: list[str]) -> str:
    """These repository paths as one jj fileset: each from the root, and quoted (a name may hold a space or a quote).
    A folder names everything under it."""
    return " | ".join('root:"' + p.replace("\\", "\\\\").replace('"', '\\"') + '"' for p in paths)


# The commit a `commit --only` is making beside the working copy, while it is made: {"change", "working", ...} as
# beside() returns it. The commit's sync reads it (link_commits): the trailer and the manifest are that change's, and
# the working copy, which holds other sessions' files or a merge in progress, is not this session's commit.
BESIDE: dict | None = None
FILESET_MOST = 300  # paths named in one jj command: one argument is capped by the OS (128 KiB on Linux)


def trace_roots(readme: bool = True) -> list[str]:
    """Where the trace tools write, as repository paths: what trace_owned says yes to, as three names. Without
    README, the two that nobody writes by hand."""
    return [str(p.relative_to(REPO)) for p in (TRACES, INDEX, *([CHANGES_README] if readme else []))]


def readme_edited_by_hand(line: str) -> bool:
    """Whether llm-dlc/README.md differs in the working copy from the commit LINE outside its generated session
    table. The page is trace output only for that table: the rest is written by people and sessions, and an
    uncommitted edit of it is theirs. Until 2026-12-04 every `commit --only` took the whole file with it as a trace
    file, an unfinished paragraph of another session included, and said nothing of it. A page that cannot be
    compared counts as edited: it is then left where it is."""
    outside = lambda text: (text[:a] + text[b:]) if 0 <= (a := text.find(INDEX_BEGIN)) < (b := text.rfind(INDEX_END)) else text
    path = str(CHANGES_README.relative_to(REPO))
    was = jj("file", "show", "-r", line, "--", fileset([path]))
    try:
        now = CHANGES_README.read_text()
    except FileNotFoundError:
        return was.returncode == 0 and bool(was.stdout)
    except OSError:
        return True
    return was.returncode != 0 or outside(was.stdout) != outside(now)


def beside(only: list[str], message: str) -> dict:
    """Make the commit of the `--only` paths beside the working copy, and leave the working copy as it is.

    A default checkout is shared: a loop, the result collector, the queue's commands, an advisor and the watcher's
    landings all write in one working copy, and @ may be a merge the watcher has made and not yet committed. Until
    2026-12-04 `--only` split the other files into a change below @ ("wip: another session's files"), committed @
    itself and put the files back. Where @ was a merge in progress, the merge became the commit, under the
    command's message (a commit of results on 2026-11-16, a queue `add` on 2026-12-04), and while the other files
    were set aside every reader of the line saw them in a commit.

    Now @ is never the commit. A new change is made on the line, which is @'s first parent (of a merge in progress:
    the side the merge was made onto); @ is moved on top of it, beside its other parents; and what @ changes in the
    named paths moves down into it. @ has the same tree before and after each step, so no file on disk is written,
    another session's files stay uncommitted in @ where they were, and a merge in progress stays the working copy's
    own, under its own change id, for the session that made it to commit. Nothing here waits for another session
    and nothing is refused because one has work in progress (the user, 2026-12-04).

    Returns {"change": the commit's change id, or None when no named path has a change that can be taken (nothing
    is made then), "working": @'s change id, "merge": whether @ is a merge, "own": the changed files the paths name,
    "theirs": the other changed files, "held": {file: why} for a named file whose change could not be taken}.

    A named file is taken whole: one that two sessions both changed goes into the commit as it is on disk. A change
    that cannot stand on the line alone, because the line being merged in changed the same part of that file, is
    held back with its reason and stays uncommitted in @."""
    named = lambda p: any(o == "." or p == o or p.startswith(o + "/") for o in only)
    changed = jj("diff", "--name-only").stdout.splitlines()  # snapshots; of a merge, against its parents as merged
    own = [p for p in changed if named(p)]
    at = jj("log", "--no-graph", "-r", "@", "-T", 'change_id ++ "\\t" ++ parents.map(|p| p.commit_id()).join(" ")')
    working, _, parents = at.stdout.strip().partition("\t")
    parents = parents.split()
    # llm-dlc/README.md goes with the trace files only while nothing but its session table differs from the line's.
    readme = str(CHANGES_README.relative_to(REPO))
    # Of a merge in progress the page is also what the other line wrote in it, changed here or not.
    by_hand = (not named(readme) and bool(parents) and (readme in changed or len(parents) > 1)
               and readme_edited_by_hand(parents[0]))
    theirs = [p for p in changed if not named(p) and (not trace_owned(p) or (p == readme and by_hand))]
    out = {"change": None, "working": working, "merge": len(parents) > 1, "own": own, "theirs": theirs, "held": {},
           "readme": not by_hand}
    if not own:
        return out
    if at.returncode or not working or not parents:
        raise RuntimeError(f"could not read the working copy's parents: {at.stderr.strip()}")
    line = parents[0]
    children = lambda: jj_commits(f"children({line})", must=True)
    before = {c["change_id"] for c in children()}
    made = jj("new", "--no-edit", line, "-m", message)
    new = [c["change_id"] for c in children() if c["change_id"] not in before and c["description"].strip() == message.strip()]
    if made.returncode or len(new) != 1:
        raise RuntimeError(f"could not start the commit on the line: {made.stderr.strip() or f'{len(new)} new changes found'}")
    change = new[0]
    moved = jj("rebase", "-s", working, "-d", change, *(arg for p in parents[1:] for arg in ("-d", p)))
    if moved.returncode:
        jj("abandon", change)
        raise RuntimeError(f"could not put the working copy on top of the commit: {moved.stderr.strip()}")
    # Uncommitted trace output goes with the commit, as it always did: the commit's sync writes it again. Not a
    # merge's: what its regeneration wrote is the merge's own.
    traces = [] if out["merge"] or not any(trace_owned(p) and not named(p) for p in changed) else trace_roots(out["readme"])
    taken = jj("squash", "--from", working, "--into", change, "--keep-emptied", "-u", "--", fileset([*only, *traces]))
    if taken.returncode:
        jj("abandon", change)  # empty still: the working copy goes back onto the line with its tree as it is
        raise RuntimeError(f"could not move the named paths into the commit: {taken.stderr.strip()}")
    said = jj("resolve", "--list", "-r", change)
    conflicted = [m[1] for row in said.stdout.splitlines() if (m := RESOLVE_LIST_RE.match(row))] if said.returncode == 0 else []
    if conflicted:
        # The change stands on the merge in progress, not on the line: the file goes back to what the line has, and
        # the working copy keeps its bytes (--restore-descendants), the change uncommitted in it as before.
        back = jj("restore", "--from", line, "--into", change, "--restore-descendants", "--", fileset(conflicted))
        if back.returncode:
            raise RuntimeError(f"the commit {change[:12]} holds a conflict in {listed(conflicted)} that could not be "
                               f"taken out of it: {back.stderr.strip()}")
        for p in conflicted:
            out["held"][p] = ("its change is made on top of the merge in progress in the working copy, whose other "
                              "side changes the same part of the file, so it does not stand on the line alone")
        if not jj("diff", "-r", change, "--name-only").stdout.strip():
            jj("abandon", change)
            return out
    out["change"] = change
    return out


def traces_into(made: dict, since: str) -> list[str]:
    """After the commit's sync: the trace files it wrote go into the commit, each exactly as written, and the working
    copy keeps its tree. SINCE is @'s commit id before the sync. Beside a merge in progress those are the trace files
    that changed on disk since then (what the merge's own regeneration wrote stays the merge's unless the sync wrote
    it again); otherwise every trace file @ still changes. A manifest is written from the session files and from
    every commit that carries a trailer, wherever @ is, so its bytes are right on the line as they are."""
    # The page with another session's edit outside its table stays where it is, the table the sync wrote in it too.
    mine = lambda p: trace_owned(p) and (made.get("readme", True) or p != str(CHANGES_README.relative_to(REPO)))
    if made["merge"]:
        now = jj_commits("@", must=True)[0]["commit_id"]  # snapshots
        wrote = [p for p in jj("diff", "--from", since, "--to", now, "--name-only").stdout.splitlines() if mine(p)]
        sets = [fileset(wrote[i:i + FILESET_MOST]) for i in range(0, len(wrote), FILESET_MOST)]
    else:
        wrote = [p for p in jj("diff", "--name-only").stdout.splitlines() if mine(p)]
        sets = [fileset(trace_roots(made.get("readme", True)))] if wrote else []
    for paths in sets:
        r = jj("restore", "--from", "@", "--into", made["change"], "--restore-descendants", "--", paths)
        if r.returncode:
            raise RuntimeError(f"could not put the trace files into the commit {made['change'][:12]}: {r.stderr.strip()}")
    return wrote


IN_COMMIT, NOT_IN_COMMIT = "in the commit: ", "NOT in the commit: "  # how each line of only_report begins


def only_report(only: list[str], made: dict) -> tuple[list[str], list[str]]:
    """What a `commit --only` says of each path it was given, read from the commit as it stands: a line that begins
    `in the commit: PATH`, or `NOT in the commit: PATH: WHY`. A caller reads those two beginnings. Returns the lines,
    and the paths that had a change the commit does not hold, which fails the command."""
    inside = jj("diff", "-r", made["change"], "--name-only").stdout.splitlines() if made["change"] else []
    still = set(jj("diff", "--name-only").stdout.splitlines())
    lines, missed = [], []
    for o in only:
        under = lambda p: o == "." or p == o or p.startswith(o + "/")
        files, held = [p for p in inside if under(p)], {p: why for p, why in made["held"].items() if under(p)}
        if files:
            later = [p for p in files if p in still]
            lines.append(f"{IN_COMMIT}{o}" + (f" ({len(files)} file(s))" if files != [o] else "")
                         + (f"; changed again since, and that later change is uncommitted: {listed(later, 5)}" if later else ""))
        if held:
            missed.append(o)
            lines += [f"{NOT_IN_COMMIT}{p}: {why}" for p, why in held.items()]
        elif not files and any(under(p) for p in made["own"]):
            missed.append(o)
            lines.append(f"{NOT_IN_COMMIT}{o}: it had a change when the command began, and the commit does not hold it")
        elif not files:
            # Where its change may have gone: one of the last few commits under the working copy, as on 2026-12-04,
            # when a landing's merge had taken the file a moment before the commit that named it.
            recent = "ancestors(@-, 4)" + (f" ~ {made['change']}" if made["change"] else "")
            last = jj("--ignore-working-copy", "log", "--no-graph", "-r", f"latest(({recent}) & files({fileset([o])}))", "-T",
                      'change_id.short(12) ++ " " ++ json(description.first_line())')
            where = f"; a commit just before changed that path: {last.stdout.strip()}" if last.returncode == 0 and last.stdout.strip() else ""
            lines.append(f"{NOT_IN_COMMIT}{o}: it has no change in the working copy{where}")
    return lines, missed


def listed(paths: list[str], most: int = 40) -> str:
    """Paths for a line of output: all of a few, the first of many with the count of the rest."""
    return " ".join(paths) if len(paths) <= most else f"{' '.join(paths[:most])} and {len(paths) - most:,} more"


QUEUE = ("verification/jobs", "verification/priorities.json")  # what a commit changes when it changes the queue


def nudge_queue(committed: str = "@-") -> None:
    """After a commit: if it changed the verification queue (a job, or the priorities), say so to the pipeline
    (jobs/pipeline.py nudge), so a runner at work takes the job into its run and a loop waiting for work
    looks at once. Whoever queues a job is the first to know, so nobody has to wait out an interval; the intervals
    are still there when this fails, so it never fails the commit. COMMITTED names the commit: `@-` after a plain
    commit, the change itself after one made beside the working copy, whose parents may be two."""
    try:
        pipeline = REPO / "jobs" / "pipeline.py"
        changed = jj("diff", "-r", committed, "--name-only", *QUEUE)
        if pipeline.exists() and changed.returncode == 0 and changed.stdout.strip():
            said = subprocess.run([sys.executable, str(pipeline), "nudge"], capture_output=True, text=True, timeout=30, cwd=REPO)
            if said.returncode == 0:
                print(f"the commit changed the verification queue: {said.stdout.strip()}")
    except Exception:
        log(traceback.format_exc())


def adopt_outside_view() -> None:
    """In the workspace of a case that a round's view narrowed (worker_view.py), jj does not look outside the view's
    patterns: what this session wrote there (a new folder, its own session's trace folder) would be in no commit, and
    nothing would say so. Before the commit is closed the patterns are widened by exactly those paths. A path the
    line holds and the view hides is not taken, and is named. Any other workspace has no marker, and nothing is asked."""
    marker = REPO / "verification/.state/assembly-worker"
    try:
        if not marker.is_file() or "view" not in json.loads(marker.read_text() or "{}"):
            return
        import worker_view
        done = worker_view.adopt(REPO)
    except Exception as e:   # the commit goes on: what could not be widened is found again at the run's next start
        print(f"warn: this workspace holds only a view, and what was written outside it could not be taken into the commit: {e}", file=sys.stderr)
        return
    for path in done.get("hidden") or []:
        print(f"NOT in the commit: {path} is not part of this run's view, and what was written there is left out", file=sys.stderr)


def cmd_commit(args: list[str]) -> int:
    """Finish @ with a message whose trailers match the manifest in its tree, then start a new change. With
    `--only PATH ...` before the message, the commit takes those files and folders alone and is made beside the
    working copy (beside): whatever else is changed there stays uncommitted where it is, a merge in progress
    included, and the command says of each path whether the commit holds it (only_report). It exits 1 when a
    named path had a change that the commit does not hold, and when no named path has a change, in which case no
    commit is made: until 2026-12-04 that made a commit of the trace manifests alone under the message given."""
    global BESIDE
    try:
        only, args = only_paths(args)
    except Ambiguous as unclear:
        print(f"no commit was made: {unclear}", file=sys.stderr)
        return 2
    message = commit_message(args)
    if message is None or only == []:
        print("usage: sync.py commit [--only PATH ...] -m SUMMARY [-m PARAGRAPH ...]", file=sys.stderr)
        return 2
    if times := home_named(message):
        # Before anything is described: the session's manifest copies a commit's message and is published, so the
        # check after the commit raised this as an error that only a rewrite of the commit settled, three times on
        # 2026-12-05/06 during a live run (the brief in-the-loop-round-workflow-fixes, item 8).
        others = home_in_other_names(message)
        print(f"no commit was made: the message names this machine's home directory ({times} time(s)), and a commit's "
              f"message is published with the session. {HOME_INSTEAD}, and give the command again"
              + (f". {others} of them {'is another name that holds' if others == 1 else 'are other names that hold'} the home's words (a "
                 f"folder whose name begins like it, an option that ends like its dashed form): the check after a commit reads the "
                 f"message with the redactor's two literals, which do not tell such a name from the home, so say it another way" if others else ""),
              file=sys.stderr)
        return 2
    made = beside(only, message) if only else None
    if made:
        if made["theirs"]:
            print(f"left uncommitted, as outside --only: {listed(made['theirs'])}")
        if made["merge"]:
            print("the working copy is a merge in progress: it stays the working copy's own, uncommitted, and the "
                  "commit is made on the line below it")
        if not made["change"]:
            print("\n".join(only_report(only, made)[0]))
            print("no commit was made: no path named after --only has a change that a commit could take", file=sys.stderr)
            return 1
    # Describe first: the sync then stamps the trailer onto this message and writes a manifest
    # that lists @ under its real summary, before `jj new` freezes both into the commit.
    with journaled("describe", summary=message.split("\n", 1)[0], **({"beside": made["change"]} if made else {})):
        if made:
            # Described already, where it was made. The sync stamps that change and lists it; the manifests it
            # writes land in the working copy, and go into the commit as written.
            since = jj_commits("@", must=True)[0]["commit_id"]
            BESIDE = made
            try:
                redact = cmd_sync([], render=False)
            finally:
                BESIDE = None
            traces_into(made, since)
            at = {"change_id": made["change"]}
            note_commit_made(at["change_id"], running_session())
        else:
            if jj("describe", "-r", "@", "-m", message).returncode:
                print("jj describe failed", file=sys.stderr)
                return 1
            redact = cmd_sync([], render=False)  # the manifest alone: the rest is rendered when it is published
            adopt_outside_view()
            at = jj_commits("@")[0]
            note_commit_made(at["change_id"], running_session())
            if jj("new").returncode:
                print("jj new failed", file=sys.stderr)
                return 1
    print(f"committed {at['change_id'][:12]}")
    missed = []
    if made:
        lines, missed = only_report(only, made)
        print("\n".join(lines))
        if missed:
            print(f"the commit {at['change_id'][:12]} does NOT hold {listed(missed)}, which had a change: it is still "
                  f"uncommitted in the working copy. Read the lines above for why", file=sys.stderr)
    nudge_queue(at["change_id"] if made else "@-")
    # The check that used to follow every commit, run here on what the commit left: the same one as
    # `sync.py check`, with its caches, so it rescans only what this commit added. The commit stands
    # either way; an error is fixed by a later commit, as before.
    with perf.phase("check"):
        failed = cmd_check([], redact=redact, notes_listed=False)  # LLM_TRACES_FULL=1: trusting no cache
    if failed:
        print(f"the check after commit {at['change_id'][:12]} found errors: fix them and commit the fix", file=sys.stderr)
    return failed or (1 if missed else 0)


def uncommitted_work() -> list[str]:
    """Paths changed in @ that the trace tools did not write."""
    return [p for p in jj("diff", "--name-only").stdout.splitlines() if not trace_owned(p)]


RECORD_MESSAGE = ("Record session traces\n\nBrings the published traces up to this point: conversation that came "
                  "after a session's last commit, and sessions with no commit of their own.")


def cmd_push(args: list[str]) -> int:
    """Publish everything and leave the repo clean. Whatever the trace tools have to say goes into
    one last commit, which needs no follow-up: nothing is written after the push."""
    if work := uncommitted_work():
        print("uncommitted work in @; commit it first with `sync.py commit`:\n  " + "\n  ".join(work), file=sys.stderr)
        return 1
    args, skipped = without_skip_tests(args)
    if not tests_gate(skipped):
        return 1
    with journaled("publish", stage="sync") as step:
        return publish(args, step)


def without_skip_tests(args: list[str]) -> tuple[list[str], str | None]:
    """ARGS without `--skip-tests REASON`, and the reason: the user's word that a push goes out without a passed
    default run covering it. An agent doesn't pass it."""
    out, reason, rest = [], None, iter(args)
    for a in rest:
        if a == "--skip-tests":
            reason = next(rest, "") or "no reason given"
        elif a.startswith("--skip-tests="):
            reason = a.split("=", 1)[1] or "no reason given"
        else:
            out.append(a)
    return out, reason


def tests_gate(skipped: str | None) -> bool:
    """A push needs a passed default test run covering the commit it pushes (lib/tools/default_run.py): a run of the
    same tree, or of one that differs from it only in files no test reads. When none is recorded, the gate runs it
    here, inline, and the push goes on once it passes. Any merge or change after the last run may have broken what
    the suite is there to catch."""
    tool = REPO / "lib/tools/default_run.py"
    if not tool.exists():
        return True
    if skipped is not None:
        print(f"pushing without a passed default test run, as asked: {skipped}", file=sys.stderr)
        return True
    # Not captured: when the gate runs the default run, its output is what a failure is read from.
    if subprocess.run([sys.executable, str(tool), "gate", "--rev", "@-", "--run"], cwd=REPO).returncode:
        print("not pushing: the default test run is required before a push (CLAUDE.md, Tests). "
              "`--skip-tests REASON` is for the user alone.", file=sys.stderr)
        return False
    return True


def publish(args: list[str], step: str | None) -> int:
    original = jj_commits("@")[0]["description"]
    described = commit_summary(original) is not None
    if not described:
        jj("describe", "-r", "@", "-m", RECORD_MESSAGE)
    uploads = lambda: {(sid, sha) for sid, m in all_manifests().items() for sha, i in m.get("logs", {}).items() if i.get("url")}
    uploaded = uploads()
    cmd_sync([], publishing=True)
    if cmd_check(["--rendered"]) != 0:  # before the upload: a log with a leak must not reach the CDN
        print("trace check failed; nothing uploaded", file=sys.stderr)
        return 1
    journal_update(step, stage="upload")
    if cmd_upload(include_at=True) != 0:
        print("log upload failed; not pushing", file=sys.stderr)
        return 1
    journal_update(step, stage="trace record")
    write_index()  # the overview counts uploads
    at = jj_commits("@")[0]["change_id"]
    if any(c["change_id"] == at for m in all_manifests().values() for c in m.get("commits", [])) or uploads() != uploaded:
        jj("new")
        print(f"recorded traces in {at[:12]}")
    else:  # only git SHAs changed: not worth a commit, which would have a new SHA of its own
        jj("restore")
        jj("describe", "-r", "@", "-m", original if described else "")
    journal_update(step, stage="bookmark and push")
    for flag, name in zip(args, args[1:]):
        if flag in ("--bookmark", "-b") and jj("bookmark", "set", name, "-r", "@-").returncode:
            print(f"could not move bookmark {name} to @-", file=sys.stderr)
            return 1
    if cmd_check(["--rendered"]) != 0:
        print("trace check failed; not pushing", file=sys.stderr)
        return 1
    # The check read the files on disk; what goes out is the revision the bookmarks point at.
    with perf.phase("publication gate"):
        problems = publication_gate(push_revisions(args))
    for p in problems:
        print("ERROR", p)
    if problems:
        print("the revision to push is not the one checked; not pushing", file=sys.stderr)
        return 1
    return subprocess.run([JJ, "--config", "snapshot.max-new-file-size=100MiB", "git", "push", *args], cwd=REPO).returncode


def push_revisions(args: list[str]) -> str:
    """A revset of the commits `jj git push ARGS` would move bookmarks to: the bookmarks, revisions
    and changes it names, all bookmarks for --all, and otherwise every bookmark not already among
    the remote ones' ancestors (more than jj pushes by default, never less)."""
    picked, rest = [], iter(args)
    for a in rest:
        flag, eq, value = a.partition("=")
        if flag in ("--bookmark", "-b", "--revisions", "-r", "--change", "-c") and not eq:
            value = next(rest, "")
        if flag in ("--bookmark", "-b"):
            kind, colon, name = value.partition(":")
            picked.append(f"bookmarks({kind}:{json.dumps(name)})" if colon and kind.isalpha()
                          else f"bookmarks(exact:{json.dumps(value)})")
        elif flag in ("--revisions", "-r", "--change", "-c"):
            picked.append(f"({value})")
        elif a == "--all":
            picked.append("bookmarks()")
    return " | ".join(picked) if picked else "bookmarks() ~ ::remote_bookmarks()"


# The commits whose logs an earlier push published: the ancestors of the remote's bookmarks, less those that are on
# `develop` alone. A checkpoint publishes code and never a log (checkpoint.py), so a commit that is on the remote's
# develop and not on its main still has to have its logs uploaded before main may hold it.
ONLY_ON_DEVELOP = "(::remote_bookmarks(exact:develop) ~ ::trunk())"
LOGS_PUBLISHED = f"(::remote_bookmarks() ~ {ONLY_ON_DEVELOP})"


def git_blob_id(data: bytes, length: int) -> str:
    """The id git gives a file with this content: SHA-1, or SHA-256 in a repository whose object
    ids have 64 digits."""
    return hashlib.new("sha1" if length == 40 else "sha256", b"blob %d\0" % len(data) + data).hexdigest()


def checked_files(manifests: dict[str, dict]) -> dict[str, Path]:
    """The tracked files that `check` reads and scans, by repo path: what a push may publish."""
    paths = [INDEX, TRACES_README, METRICS_ROLLUP, loops_data_path(), loops_page_path(), REVIEWED, ALLOWLIST]
    for sid in manifests:
        paths += [manifest_path(sid), summary_path(sid), metrics_path(sid), notes_path(sid), *run_copies(sid)]
    return {str(p.relative_to(REPO)): p for p in paths if p.exists()}


def publication_gate(revset: str) -> list[str]:
    """Errors that make the revisions in `revset` other than what `check` passed: read from git,
    each must hold exactly the trace files on disk, byte for byte, and no other file where trace
    files live; and every log a commit among them or their new ancestors points at must have the
    URL it is published at (or be withdrawn), so a pushed commit never points at a log nobody can
    fetch. Run after `check`, on the revision that is about to be pushed."""
    errors, manifests = [], all_manifests()
    listed = jj("log", "--no-graph", "-r", revset, "-T", 'commit_id ++ "\\n"')
    if listed.returncode:
        return [f"cannot tell what the push would publish from revset {revset}: {listed.stderr.strip()}"]
    targets = listed.stdout.split()
    checked = checked_files(manifests)
    scope = [str(TRACES.relative_to(REPO)), str(SESSION_NOTES.relative_to(REPO)),
             *(str(p.relative_to(REPO)) for p in (INDEX, REVIEWED, ALLOWLIST))]
    for commit in targets:
        r = subprocess.run(["git", "-C", str(REPO), "ls-tree", "-r", "-z", commit, "--", *scope],
                           capture_output=True, timeout=60)
        perf.count("subprocess git ls-tree")
        if r.returncode:
            errors.append(f"commit {commit[:12]}: git cannot list its tree: {r.stderr.decode(errors='replace').strip()}")
            continue
        tree = {}
        for row in filter(None, r.stdout.split(b"\0")):
            meta, path = row.split(b"\t", 1)
            mode, kind, oid = meta.decode().split()
            tree[path.decode()] = (mode, kind, oid)
        for path in sorted(tree.keys() | checked.keys()):
            mode, kind, oid = tree.get(path, (None, None, None))
            if path not in checked:
                errors.append(f"commit {commit[:12]}: {path} is in the revision but was not checked")
            elif oid is None:
                errors.append(f"commit {commit[:12]}: {path} was checked but is not in the revision")
            elif kind != "blob" or mode not in ("100644", "100755") or oid != git_blob_id(checked[path].read_bytes(), len(oid)):
                errors.append(f"commit {commit[:12]}: {path} differs from the copy that was checked")
    if targets:
        for c in jj_commits(f"::({revset}) ~ {LOGS_PUBLISHED}"):
            for sid, sha in TRAILER_RE.findall(c["description"]):
                info = manifests.get(sid, {}).get("logs", {}).get(sha) if sha else None
                again = sealed_again(manifests.get(sid, {}).get("logs"), sha)  # published under the name it was sealed again as
                if again and published_as(manifests[sid]["logs"], sha) == (again, log_url(sid, again)):
                    continue
                if sha and not (info and (info.get("url") == log_url(sid, sha) or info.get("withdrawn"))):
                    errors.append(f"change {c['change_id'][:12]}: points at log {sha[:12]} of {sid}, "
                                  f"which is not uploaded")
    return errors


def check_sessions(manifests: dict[str, dict], redact: Redactor, remote: bool,
                   scans: ScanCache | None = None, checks: CheckCache | None = None, rendered: bool = True) -> tuple[list, list, list, int]:
    """(errors, warnings, notes, logs left out as older than the stamp) for each session's logs,
    files and metrics. A log is scanned by `scans`, which holds only what its content gave before,
    and its .gz bytes, prefixes and metrics are looked up in `checks` by their content: without
    them, every log is decompressed, hashed and scanned in full."""
    errors, warnings, notes, left_out, sources = [], [], [], 0, None
    scans = scans or ScanCache(redact, path=None)
    checks = checks or CheckCache(redact, path=None)
    for sid, m in manifests.items():
        if m.get("schema") != SCHEMA:
            errors.append(f"{sid}: unknown schema {m.get('schema')}")
            continue
        logs, accepted = m.get("logs", {}), 0
        referenced = {m["log"]["sha256"]} | {s["log"]["sha256"] for s in m.get("subagents", [])}
        referenced |= {sha for c in m.get("commits", []) for sha in commit_logs(c)}
        for sha in sorted(referenced - logs.keys()):
            errors.append(f"{sid}: log {sha[:12]} is referenced but missing from logs")
        # Each stored log is read once and decompressed at most once: not at all when its .gz
        # bytes were verified before. Of the current one the .gz bytes are kept, for the metrics
        # and the prefix check; of the others only the length, once shown to match their name.
        current_sha, current_gz, verified, actual_of, loaded = m["log"]["sha256"], None, {}, {}, []
        as_found, unreviewed, approved_since = (set(), set()), (set(), set()), (set(), set())  # (values, logs) each
        for sha, info in logs.items():
            url = info.get("url")
            if url and url != log_url(sid, sha):
                errors.append(f"{sid}: URL of log {sha[:12]} does not match its sha256: {url}")
            elif url and remote and not remote_matches(url, sha):
                errors.append(f"{sid}: CDN does not serve log {sha[:12]} at {url}")
            if info.get("withdrawn") and info.get("withheldOccurrence") and not url:
                notes.append(f"{sid}: log {sha[:12]} was withdrawn; restricted occurrence {info['withheldOccurrence']}")
                continue
            if not url and (again := published_as(logs, sha))[1]:
                # Sealed again before its upload and published under that name: this one never goes out, is not looked
                # for when it is not here (the private archive holds it), and has nothing left to say about review.
                notes.append(f"{sid}: log {sha[:12]} was sealed again before its upload and is published as {again[0][:12]}")
                if (stored := checks.snapshot(log_path(sid, sha))) is not None:
                    actual_of[sha] = stored[0]
                    if stored[0] == sha:
                        verified[sha] = stored[1]
                    else:
                        errors.append(f"{sid}: log {sha[:12]} content does not match its name")
                    if sha == current_sha:
                        current_gz, loaded = stored[3], [stored[2]] if stored[2] is not None else []
                continue
            stored = checks.snapshot(log_path(sid, sha))
            if stored is None and not url and not info.get("withdrawn") and re.fullmatch(r"[0-9a-f]{64}", str(sha)):
                # Not here, and not public: taken by its digest from where a commit sealed it, before it is an error.
                sources = sources or LogSources()
                with perf.phase("logs taken from the archive"):
                    source = sources.take(sha, log_path(sid, sha))
                if source:
                    notes.append(f"{sid}: log {sha[:12]} was not stored here and was taken from {source}")
                    stored = checks.snapshot(log_path(sid, sha))
            if stored is None:
                if info.get("withdrawn"):
                    notes.append(f"{sid}: log {sha[:12]} was withdrawn ({info['withdrawn']})")
                elif not url:
                    errors.append(f"{sid}: log {sha[:12]} is neither stored locally nor uploaded")
                continue
            actual, size, data, gz = stored
            actual_of[sha] = actual
            if sha == current_sha:
                current_gz = gz
                loaded = [data] if data is not None else []  # decompressed already: kept
            if actual == sha:
                verified[sha] = size
            else:
                errors.append(f"{sid}: log {sha[:12]} content does not match its name")
            if older_than_stamp(log_path(sid, sha)):
                left_out += 1
                continue
            # by what it holds, not by its name; decompressed only if it is scanned
            found = scans.hits(sid, actual, data if data is not None else (lambda gz=gz: decompress(gz)), size)
            if leaks := redact.cached_leaks(found):
                # A log that is not public yet is an error. One that is cannot be fixed, only
                # withdrawn, and whether that is worth it is a person's call: a warning until
                # they have made it, then a note.
                if not url:
                    errors.append(f"{sid}: unredacted {leaks} in log {sha[:12]}")
                elif sha[:12] in ACCEPTED_LOGS:
                    accepted += 1
                else:
                    warnings.append(f"{sid}: published log {sha[:12]} has unredacted {leaks} and is not reviewed: "
                                    f"withdraw it with unpublish --reason, or add it to ACCEPTED_LOGS in sync.py")
            if not url:
                # Not public yet. Until policy 10 a value of a review kind in such a log was a warning for a person to
                # judge before a push. It now waits for no one: where the log was made it became a marker, and where
                # it still stands as found (a log made before) it becomes one when the log is sealed again before its
                # upload, as a marker whose value a person approved since is put back then (Uploader.resealed). Each
                # is said in a note, for the session and not for each of its snapshots, which repeat one another.
                redact.cached_review(found)  # counts what a decision left out, for the note at the end of the check
                waiting, back = redact.marked_ids(found)
                for ids, into in ((redact.open_review_ids(found), as_found), (waiting, unreviewed), (back, approved_since)):
                    if ids:
                        into[0].update(ids)
                        into[1].add(sha)
                if actual == sha:  # the decision is about the content the name stands for
                    scans.decided[sid, sha] = "refused" if leaks else "eligible"
            del data, gz  # one log in memory at a time, besides the current one's .gz bytes
        if unreviewed[0]:
            notes.append(f"{sid}: {len(unreviewed[0])} value(s) of review kinds ({_kinds_of(unreviewed[0])}) are redacted in "
                         f"{len(unreviewed[1])} log(s) not uploaded yet, and nobody has reviewed them: `sync.py review` lists "
                         "them, and an approval puts a value back")
        if approved_since[0]:
            notes.append(f"{sid}: {len(approved_since[0])} value(s) a person approved since stand redacted in "
                         f"{len(approved_since[1])} log(s) not uploaded yet: each log is sealed again with them before its upload")
        if as_found[0]:
            notes.append(f"{sid}: {len(as_found[0])} value(s) of review kinds ({_kinds_of(as_found[0])}) stand as found in "
                         f"{len(as_found[1])} log(s) made before redaction policy 10 and not uploaded yet, and nobody has "
                         "reviewed them: each is redacted when its log is sealed again before its upload")
        if not summary_path(sid).exists():
            errors.append(f"{sid}: summary.md is missing (run: python3 llm-dlc/tools/sync.py sync {sid})")
        for path in (summary_path(sid), manifest_path(sid), metrics_path(sid), notes_path(sid)):  # committed, so published
            if path.exists() and (leaks := redact.cached_leaks(scans.hits(None, sha256(content := path.read_bytes()), content))):
                errors.append(f"{sid}: unredacted {leaks} in {path.relative_to(REPO)}")
        for path in run_copies(sid):  # a loop's record, redacted: like a log not yet published
            found = scans.hits(None, sha256(content := path.read_bytes()), content)
            if leaks := redact.cached_leaks(found):
                errors.append(f"{sid}: unredacted {leaks} in {path.relative_to(REPO)}")
            warnings += [f"{sid}: {path.relative_to(REPO)}: {w}" for w in redact.cached_review(found)]
        def content() -> bytes:
            """The current log, decompressed once and only if something needs it."""
            if not loaded:
                loaded.append((decompress(current_gz) if current_gz is not None else load_log(sid, current_sha)) or b"")
            return loaded[0]

        present = current_gz is not None or (current_sha not in logs and log_path(sid, current_sha).exists())
        # The inputs of the metrics by content: known only when every log they read was verified here.
        inputs = [actual_of.get(current_sha)] + [actual_of.get(s["log"]["sha256"]) if s["log"]["sha256"] in logs
                                                 else "unverified" for s in m.get("subagents", [])]
        with perf.phase("metrics"):
            found_errors, found_warnings = metrics_problems(sid, m, content if present else None, redact, checks,
                                                            inputs if current_gz is not None and "unverified" not in inputs else None,
                                                            rendered)
        errors += found_errors
        warnings += found_warnings
        # Logs are append-only: every log a commit points at should be a prefix of the current one.
        # A verified log is one when the current log's first as many bytes have its hash.
        pointed = {sha for c in m.get("commits", []) for sha in commit_logs(c)}
        lengths = {verified[sha] for sha in pointed if sha in verified}
        if current_gz is not None:
            digests = checks.prefix_digests(actual_of[current_sha], content, lengths)
        else:
            with perf.phase("prefixes"):
                digests = prefix_digests(content(), lengths)
        rewritten = {sha for sha in pointed if sha in verified and verified[sha] and digests.get(verified[sha]) != sha}
        with perf.phase("prefixes"):
            rewritten |= {sha for sha in pointed - verified.keys()  # unlisted or not matching its name: compare bytes
                          if (old := load_log(sid, sha)) and not content().startswith(old)}
        if rewritten:
            notes.append(f"{sid}: {len(rewritten)} older log(s) are not a prefix of the current log, "
                         f"as after a redaction policy change")
        if accepted:
            notes.append(f"{sid}: {accepted} published log(s) have findings that were reviewed and accepted")
    return errors, warnings, notes, left_out


def check_trailers(manifests: dict[str, dict], full: bool = False) -> tuple[list, list]:
    """(errors, notes) for every commit with a trace trailer in the history of @: its session and log
    are known, and the manifest committed with it names the same log. Commits only another workspace's
    line holds are left to that workspace's own check (each `commit` runs one), and to this one once
    they are merged: until then their manifests are not in this tree, so every one would be reported
    missing (a feature loop's streams, each in its own workspace, made 26 such false errors at once).
    A commit both lines hold can still be stamped by the other: a session at work there stamps the
    changes made while it ran, rewriting them under this line, and only that line's copy of its
    manifest lists the new log. Such a trailer is a note when another workspace's working copy holds
    a manifest that lists the log, since the merge brings it here; otherwise it is an error. That holds as
    well for a session this tree has no manifest of at all, one that merged this line's change into its
    own and stamped it there (domain-advances' preservation stream did, 2026-11-17), unless the commit's
    own tree holds that session's manifest: then a merge lost it."""
    errors, notes = [], []
    if not has_jj():
        return errors, notes
    paths = lambda sid: (str(manifest_path(sid).relative_to(REPO)), *(f"{d}/{sid}/manifest.json" for d in LEGACY_TRACES))
    # A commit that is immutable was read once and is not read again: what its trailers say and which log the manifest
    # in its tree names never change (TrailerCursor). Only what `@` gained since, and the mutable commits, are asked.
    cursor = TrailerCursor(trusted=not (full or full_audit([])))
    below = " | ".join(cursor.heads)
    if below:
        moved = jj("log", "--no-graph", "-r", f"({below}) ~ (::@ & immutable())", "-T", 'commit_id ++ "\n"')
        if moved.returncode or moved.stdout.strip():  # another line, or a commit that is no longer published: read it all again
            cursor.reset()
            below = ""
    fresh = jj_commits(f'(::@ ~ ::({below})) & description(substring:"{TRAILER}:")' if below
                       else f'::@ & description(substring:"{TRAILER}:")')
    def named_log(data: bytes) -> str:
        """The log a manifest names, which is all that is kept of it; "" for one that names none."""
        try:
            sha = (json.loads(data).get("log") or {}).get("sha256")
        except (ValueError, AttributeError):
            sha = None
        return sha if isinstance(sha, str) else ""
    with perf.phase("read trees"):
        files = tree_files([(c["commit_id"], path) for c in fresh for sid, sha in TRAILER_RE.findall(c["description"])
                            if sha for path in paths(sid)], reduce=named_log)
    traced = []
    for c in fresh:
        rows = []
        for sid, sha in TRAILER_RE.findall(c["description"]):
            found = next((f for path in paths(sid) if (f := files.get((c["commit_id"], path))) is not None), None) if sha else None
            rows.append([sid, sha, found is not None, found or None])
        traced.append({"change_id": c["change_id"], "commit_id": c["commit_id"], "immutable": c["immutable"], "trailers": rows})
    perf.count("traced commits read", len(traced))
    perf.count("traced commits known from the cursor", len(cursor.commits))
    known = [{"commit_id": commit, **record} for commit, record in cursor.commits.items()]
    cursor.advance([c for c in traced if c["immutable"]])
    traced += known
    # a session this tree has no manifest of, though the commit's own tree had one: a merge lost it, an error
    lost = {(c["commit_id"], sid) for c in traced for sid, sha, had, _ in c["trailers"] if sha and sid not in manifests and had}
    unlisted = {(sid, sha) for c in traced for sid, sha, _, _ in c["trailers"]
                if sha and (sid not in manifests or sha not in manifests[sid].get("logs", {}))}
    elsewhere = listed_elsewhere(unlisted, paths) if unlisted else {}
    for c in traced:
        for sid, sha, _, in_tree in c["trailers"]:
            where = f"change {c['change_id'][:12]}"
            if not sha:
                notes.append(f"{where}: legacy trailer without sha256 for {sid}")
            elif (sid, sha) in elsewhere and (c["commit_id"], sid) not in lost:
                notes.append(f"{where}: points at log {sha[:12]} of {sid}, which "
                             + ("this tree's manifest predates" if sid in manifests else "this tree has no manifest of")
                             + f": workspace {elsewhere[sid, sha]}'s copy of it lists the log, and a merge brings that "
                             "here")
            elif sid not in manifests:
                errors.append(f"{where}: session {sid} has no manifest")
            elif sha not in manifests[sid].get("logs", {}):
                errors.append(f"{where}: points at log {sha[:12]} that the manifest does not list")
            elif in_tree != sha:  # the manifest committed in the same tree should name the same log
                notes.append(f"{where}: trailer log {sha[:12]} != manifest-in-tree log "
                             f"{(in_tree or 'none')[:12]} (committed without trace-commit)")
    return errors, notes


CURSOR_VERSION = 2  # what TrailerCursor records of a commit, and how it is read from the commit


class TrailerCursor:
    """What check_trailers read of this checkout's immutable commits, so that it reads each once: for every traced
    commit below `heads`, its change, and for each trailer the session, the log, whether the commit's own tree holds a
    manifest of that session and which log that manifest names. None of that can change while the commit is
    immutable, and a mutable commit is never recorded. The record is kept by the checkout's path and the version of
    what it records (CURSOR_VERSION: bump it when a trailer or a manifest is read another way); it is dropped, and
    everything read again, when one of its heads is no longer an immutable ancestor of `@` (another line was checked
    out, history was rewritten, a remote bookmark went away), and it is not read at all under --full or
    LLM_TRACES_FULL=1. Until 2026-12-03 it was kept by the digest of the tools, so every commit that changed
    sync.py, metrics.py or codex_rollout.py read every traced commit of the history again, which is minutes, and by
    then more memory than a run has (tree_files)."""

    def __init__(self, trusted: bool = True) -> None:
        key = hashlib.sha256(f"{REPO.resolve()}\0cursor/{CURSOR_VERSION}".encode()).hexdigest()[:16]
        self.path = STATE / "trailer-cursors" / f"{key}.json"  # one file a checkout and version of the record
        try:
            mine = json.loads(self.path.read_text()) if trusted else {}
        except (OSError, ValueError):
            mine = {}
        mine = mine if isinstance(mine, dict) else {}
        self.heads: list[str] = list(mine.get("heads") or [])
        self.commits: dict[str, dict] = dict(mine.get("commits") or {})

    def reset(self) -> None:
        self.heads, self.commits = [], {}
        perf.count("trailer cursor dropped")

    def advance(self, read: list[dict]) -> None:
        """Take in the immutable commits just read (newest first, as jj lists them) and the immutable heads of `@`."""
        heads = jj("log", "--no-graph", "-r", "heads(immutable() & ::@)", "-T", 'commit_id ++ "\n"')
        if heads.returncode:
            return
        new = {c["commit_id"]: {"change_id": c["change_id"], "trailers": c["trailers"]} for c in read}
        if heads.stdout.split() == self.heads and not new:
            return
        self.heads, self.commits = heads.stdout.split(), new | self.commits
        try:
            atomic_write(self.path, json.dumps({"heads": self.heads, "commits": self.commits}, separators=(",", ":")), private=True)
            kept = sorted(self.path.parent.glob("*.json"), key=lambda f: f.stat().st_mtime)[:-24]
            for old in kept:  # an earlier tools version's, or a checkout that is gone
                old.unlink(missing_ok=True)
        except OSError:
            pass  # a cache: the next check reads the commits again


def listed_elsewhere(wanted: set[tuple[str, str]], paths) -> dict[tuple[str, str], str]:
    """Of the (session, log) pairs in `wanted`, those whose session's manifest in another workspace's
    working-copy commit lists the log, with that workspace's name. Read from the commits jj recorded,
    without snapshotting any working copy."""
    r = jj("log", "--ignore-working-copy", "--no-graph", "-r", "working_copies() ~ @",
           "-T", 'commit_id ++ "\t" ++ working_copies ++ "\n"')
    if r.returncode:
        return {}
    others = [(commit, names.split()[0].removesuffix("@")) for line in r.stdout.splitlines()
              if len((parts := line.split("\t"))) == 2 and (commit := parts[0]) and (names := parts[1]).strip()]
    sessions = {sid for sid, _ in wanted}
    def listed(data: bytes) -> frozenset:
        try:
            return frozenset(json.loads(data).get("logs") or {})
        except (ValueError, AttributeError, TypeError):
            return frozenset()
    files = tree_files([(commit, path) for commit, _ in others for sid in sessions for path in paths(sid)], reduce=listed)
    found = {}
    for commit, name in others:
        for sid, sha in wanted:
            for path in paths(sid):
                if sha in (files.get((commit, path)) or ()):
                    found.setdefault((sid, sha), name)
    return found


CONFLICT_MARKER_RE = re.compile(r"^(?:<{7,}|>{7,})", re.M)  # a hunk's first and last line, in every marker style
RESOLVE_LIST_RE = re.compile(r"^(.+?)\s+\d+-sided conflict")  # a line of `jj resolve --list`


def conflicted_paths() -> list[str]:
    """The files in conflict at @, as repo paths: `jj resolve --list`, which snapshots first.
    Nothing without jj, and nothing when there is no conflict (jj then exits non-zero)."""
    if not has_jj():
        return []
    r = jj("resolve", "--list")
    return [m[1] for line in r.stdout.splitlines() if (m := RESOLVE_LIST_RE.match(line))] if r.returncode == 0 else []


def workspace_roots() -> list[Path]:
    """The folders of this repository's other jj workspaces. Read without a snapshot: a snapshot writes the
    repository's shared store, which a Codex worker's sandbox in a side workspace cannot, so `jj workspace list`
    failed there and adopt-logs found no workspace to take a log from (2026-11-20: the worker then asked to leave
    the sandbox, and the automatic reviewer refused)."""
    listed = jj("--ignore-working-copy", "workspace", "list", "-T", 'name ++ "\\n"')
    out = []
    for name in (listed.stdout.split() if listed.returncode == 0 else []):
        r = jj("--ignore-working-copy", "workspace", "root", "--name", name)
        if r.returncode == 0 and r.stdout.strip() and Path(r.stdout.strip()).resolve() != REPO.resolve():
            out.append(Path(r.stdout.strip()))
    return out


ADOPTION_SCHEMA = "itl-log-adoption/v1"


def stored_digest(checks: "CheckCache", path: Path) -> str | None:
    """The SHA-256 of what a stored snapshot decompresses to, or None when there is no file: from the check cache
    when the file is one it has seen (CheckCache.digest), else by reading it a piece at a time. Until 2026-12-03 a
    file not seen before was read and decompressed whole, which for a long session's log is hundreds of megabytes
    for each log an adoption looks at. A file that cannot be read as gzip has the digest of nothing it could be named."""
    try:
        found = checks.digest(path)
    except (EOFError, gzip.BadGzipFile, zlib.error):
        return "unreadable"
    except OSError:  # there, and not to be read just now (a permission, a device): nothing is known of what it holds
        return CANNOT_READ
    return found[0] if found else None


CANNOT_READ = "cannot be read"


def adoption(remote: bool = True) -> dict:
    """Every log this tree's manifests name, with a checked answer for each full digest, and every trace line of
    the commits not yet published whose log no manifest here lists. One answer a log:

      present    stored here, and its content is that of its name
      adopted    was not here (or was here damaged) and was taken, checked, from this machine's private archive
                 (the spool, by the digest), then the archive's store, then another workspace as recovery. Where
                 this machine has an archive journal, a log its spool lacks was not sealed here, so the store is
                 asked last, after the workspaces, and not once a log for every one sealed before 2026-12-02
      public     not stored here; published at its URL, which serves it
      withdrawn  withdrawn from publication: nothing to store
      missing    no verified copy in any of those places: the bytes are what is missing

    A file here whose content is not that of its name is never kept as the log: it is set aside beside it
    (`.damaged`) and the log is looked for again. A trace line whose log no manifest lists is a missing *binding*,
    whatever bytes exist: `unbound` names the commit, and the workspaces whose manifests do list the digest or that
    hold a verified copy, so its owner is known. Nothing already stored and sound is touched."""
    manifests, redact = all_manifests(), Redactor()
    checks = CheckCache(redact, STATE / CHECK_CACHE.name)  # the state folder as it is now: a test points it elsewhere
    before = len(checks.entries)
    out = {"schema": ADOPTION_SCHEMA, "workspace": str(REPO), "logs": [], "unbound": [],
           "counts": {"present": 0, "adopted": 0, "public": 0, "withdrawn": 0, "missing": 0, "damaged": 0}}
    sources = LogSources(remote)
    for sid, m in manifests.items():
        for sha, info in (m.get("logs") or {}).items():
            row, dest = {"session": sid, "sha256": sha}, log_path(sid, sha)
            if not re.fullmatch(r"[0-9a-f]{64}", str(sha)):
                # A name that is not a digest names no log, and as a path it could lead to any file: a manifest merged
                # from another line with `../../other-session/logs/...` for a key had that sound log set aside as damaged.
                row["state"], row["invalid"] = "missing", True
            elif info.get("withdrawn"):
                row["state"] = "withdrawn"
            else:
                actual = stored_digest(checks, dest)
                if actual == sha:
                    row["state"] = "present"
                else:
                    if actual == CANNOT_READ:  # left where it is: a sound log is not set aside for a slip in reading it
                        row["unreadable"] = str(dest.relative_to(REPO))
                    elif actual is not None:  # here, and not the log of its name
                        aside = dest.with_name(dest.name + ".damaged")
                        os.replace(dest, aside)
                        row["damaged"] = str(aside.relative_to(REPO))
                        out["counts"]["damaged"] += 1
                    source = sources.take(sha, dest, published=bool(info.get("url")))
                    if source:
                        row["state"], row["from"] = "adopted", source
                    elif info.get("url"):
                        row["state"] = "public"
                    elif (again := published_as(m.get("logs"), sha))[1]:
                        row["state"], row["resealed"] = "public", again[0]  # public under the name it was sealed again as
                    else:
                        row["state"] = "missing"
            out["counts"][row["state"]] += 1
            if row["state"] not in ("present", "withdrawn", "public") or row.get("damaged"):
                out["logs"].append(row)
    if len(checks.entries) != before:  # what was hashed here is kept for `check`; nothing it keeps is dropped
        checks.entries = LocalCache(checks.path, checks.fingerprint).entries | checks.entries
        checks.save(keep=set(checks.entries))
    if has_jj():
        try:
            listed = jj_commits(f'(::@ ~ {LOGS_PUBLISHED}) & description(substring:"{TRAILER}:")', must=True)
        except RuntimeError as e:  # no answer is not "none": a trace line with no binding would go unsaid
            listed, out["unknown"] = [], f"the commits not yet published could not be listed ({e}): which of their trace lines have no binding here is not known"
        unlisted = [(c, sid, sha) for c in listed
                    for sid, sha in TRAILER_RE.findall(c["description"])
                    if sha and sha not in (manifests.get(sid, {}).get("logs") or {})]
        if unlisted:
            import promote  # llm-dlc/tools/promote.py: where a missing reference's manifest and bytes are
            where = promote.WorkspaceLogs(sys.modules[__name__])
            for c, sid, sha in unlisted:
                listing, copies, rejected = where.holders(sid, sha)
                out["unbound"].append({"session": sid, "sha256": sha, "change": c["change_id"], "commit": c["commit_id"],
                                       "why": "its session's manifest in this tree does not list it" if sid in manifests
                                       else "this tree has no manifest of its session",
                                       "listed_in": listing, "verified_copies": copies, "rejected_copies": rejected})
    return out


class LogSources:
    """Where a log that is not stored in this checkout is taken from, each copy checked against its name before it
    is kept: this machine's private archive (the spool, by the digest), then another workspace as recovery, then
    the archive's store. Where this machine has an archive journal, a log its spool lacks was not sealed here, so
    the store is asked last, after the workspaces, and not once a log for every one sealed before 2026-12-02; a
    published log is served from its URL and is not fetched from the store to be kept here. `adopt-logs` and a
    landing ask it for every log a manifest names, and `check` for one it would otherwise report as stored
    nowhere: since a commit seals its logs, a log another workspace's line brought is on this machine by its
    digest, and until 2026-12-03 the check after a merge still listed it as an error until someone ran
    `adopt-logs` by hand."""

    def __init__(self, remote: bool = True) -> None:
        self.remote, self.roots = remote, None
        try:
            import artifacts
            self.archive = None if artifacts.off() else artifacts
            self.sealed_here = self.archive is not None and (artifacts.home() / "journal.sqlite").exists()
        except Exception:
            self.archive, self.sealed_here = None, False

    def archived(self, sha: str, dest: Path, store: bool) -> str | None:
        try:
            source = self.archive.log_from_archive(sha, dest, remote=store) if self.archive is not None else None
        except Exception:
            return None
        return source and {"spool": "the private archive on this machine", "store": "the private archive's store"}[source]

    def take(self, sha: str, dest: Path, published: bool = False) -> str | None:
        """Put the log of that digest at `dest` and say where it came from, or None when no verified copy is in
        any of those places."""
        ask_store = self.remote and not published
        source = self.archived(sha, dest, ask_store and not self.sealed_here)
        if source is None:
            self.roots = workspace_roots() if self.roots is None else self.roots
            source = _from_workspace(self.roots, dest, sha)
        if source is None and ask_store and self.sealed_here:
            source = self.archived(sha, dest, True)
        return source


def _from_workspace(roots: list[Path], dest: Path, sha: str) -> str | None:
    """Take a log from another workspace's folder, as recovery: checked against its name before it is kept. A hard
    link where the filesystem allows one (it costs no space; a hundred sessions' logs are over a gigabyte)."""
    for root in roots:
        src = root / dest.relative_to(REPO)
        if not src.is_file():
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".tmp")
        tmp.unlink(missing_ok=True)
        try:
            try:
                os.link(src, tmp)  # one file under two names: workspaces share a filesystem, and a log is
            except OSError:        # never rewritten in place (it is named by its content), so no copy is needed
                shutil.copyfile(src, tmp)
            # What was taken is what is checked, a piece at a time: the log is never whole in memory (it was read
            # and decompressed whole until 2026-12-03).
            if gz_digest(tmp)[0] != sha:
                tmp.unlink(missing_ok=True)
                continue
        except (OSError, EOFError, gzip.BadGzipFile, zlib.error):
            tmp.unlink(missing_ok=True)
            continue
        os.replace(tmp, dest)
        return str(root)
    return None


def adoption_problems(result: dict) -> list[str]:
    """What an adoption leaves for someone to act on, one line each, naming the exact item and where to look."""
    problems = [f"{r['session']}: log {r['sha256']} has no verified copy here, in the private archive or in any workspace of "
                "this machine: the bytes are missing" + (f" (a damaged file was set aside as {r['damaged']})" if r.get("damaged") else "")
                + (f" (a file is at {r['unreadable']} and could not be read: it was left as it is)" if r.get("unreadable") else "")
                for r in result["logs"] if r["state"] == "missing" and not r.get("invalid")]
    problems += [f"{r['session']}: its manifest names a log {r['sha256']!r}, which is not a SHA-256: it names no log, and no file was touched for it"
                 for r in result["logs"] if r.get("invalid")]
    if result.get("unknown"):
        problems.append(result["unknown"])
    for u in result["unbound"]:
        owner = (f"the manifest in {', '.join(u['listed_in'])} lists it: land that line" if u["listed_in"] else
                 "no workspace's manifest lists it: the session that made the commit syncs it (`sync.py sync SESSION`) and commits")
        problems.append(f"change {u['change'][:12]}: its trace line names log {u['sha256']} of {u['session']}, and {u['why']}: "
                        f"the binding is missing, {'and so are the bytes' if not u['verified_copies'] else 'the bytes are in ' + ', '.join(u['verified_copies'])}; {owner}")
    return problems


def adopt_logs() -> list[str]:
    """After a merge of another workspace's line: the logs its sessions' manifests name that aren't stored here, taken
    from where they are (`adoption`, which has the whole answer). One line a log taken, as before."""
    return [f"{r['session']}: log {r['sha256'][:12]}, from {r['from']}" for r in adoption()["logs"] if r["state"] == "adopted"]


def cmd_adopt_logs(args: list[str]) -> int:
    """`sync.py adopt-logs [--json]`: exit 0 when every log a manifest names has a checked answer and every unpublished
    trace line is bound, here or in a workspace it names; 1 when bytes or a binding are missing, each said."""
    if set(args) - {"--json", "--local"}:
        print("usage: sync.py adopt-logs [--json] [--local]", file=sys.stderr)
        return 2
    result = adoption(remote="--local" not in args)
    problems = adoption_problems(result)
    if "--json" in args:
        print(json.dumps({**result, "problems": problems}, indent=1))
    else:
        for r in result["logs"]:
            if r["state"] == "adopted":
                print(f"{r['session']}: log {r['sha256'][:12]}, from {r['from']}" + (f" (a damaged file was set aside as {r['damaged']})" if r.get("damaged") else ""))
            elif r.get("damaged") and r["state"] != "missing":  # a published log's copy here: said, since nothing else says it
                print(f"{r['session']}: log {r['sha256'][:12]} is {r['state']}, and a damaged file here was set aside as {r['damaged']}")
        c = result["counts"]
        print(f"{c['present']} log(s) stored and sound, {c['adopted']} taken, {c['public']} published and not stored here, "
              f"{c['withdrawn']} withdrawn, {c['missing']} missing; {len(result['unbound'])} trace line(s) with no binding here")
        for p in problems:
            print("MISSING", p, file=sys.stderr)
    pending = [u for u in result["unbound"] if u["listed_in"]]
    return 1 if any(r["state"] == "missing" for r in result["logs"]) or len(pending) != len(result["unbound"]) or result.get("unknown") else 0


def rendered_again(inputs: list[str]) -> tuple[list[str], list[str]]:
    """The session files still in conflict after a merge (`inputs`, as jj lists them) less each summary.md and
    metrics.json this renders again, and why any of those was left. The two are generated from a session's manifest
    and its logs, and a commit writes them only for a session that has none yet (RENDERING): two lines that both met
    a session after they parted (a session committing in a second workspace while the default checkout commits
    beside it) each rendered them, from two snapshots, and the merge has both. Neither is the merged session's.
    The manifest the merge holds is, once it is one text, and the pair is rendered from it and its current log as
    a sync of the session would, the log taken as adopt-logs takes it when it is not stored here.

    Nothing is rendered while anything else is in conflict under the traces (a manifest above all: that is read
    here), and a session whose log has no verified copy keeps its conflict, with the reason: a summary of some
    other log is not written in its place. Until 2026-12-03 such a pair stopped every landing of a line whose
    session had also committed elsewhere, though its manifest had just been united."""
    views: dict[str, list[str]] = {}
    for p in inputs:
        path = (REPO / p).resolve()
        if path.parent.parent == TRACES and path.name in (summary_path("s").name, metrics_path("s").name):
            views.setdefault(path.parent.name, []).append(p)
    if not views or sum(map(len, views.values())) != len(inputs):
        return inputs, []
    def logs_of(m: dict) -> list[str]:
        return [m["log"]["sha256"]] + [s["log"]["sha256"] for s in m.get("subagents", [])]
    manifests = {sid: load_manifest(sid) for sid in views}
    if any(not log_path(sid, sha).exists() for sid, m in manifests.items() if m.get("schema") == SCHEMA for sha in logs_of(m)):
        for line in adopt_logs():
            print(f"took {line}")
    redact, left, reasons = Redactor(), list(inputs), []
    for sid, paths in sorted(views.items()):
        m = manifests[sid]
        if m.get("schema") != SCHEMA:
            reasons.append(f"  ({sid}: its manifest is not one this version renders from)")
            continue
        if missing := [sha for sha in logs_of(m) if not log_path(sid, sha).exists()]:
            reasons.append(f"  ({sid}: its summary and metrics are rendered from log {', '.join(s[:12] for s in missing)}, which has no "
                           f"verified copy here, in the private archive or in a workspace of this machine: python3 "
                           f"llm-dlc/tools/sync.py adopt-logs says where it looked)")
            continue
        entries = log_entries(load_log(sid, m["log"]["sha256"]))
        render_summary(sid, m, entries, m.get("workspace") or redact.string(str(REPO)))
        write_if_changed(metrics_path(sid), session_metrics(sid, m, entries, redact))
        left = [p for p in left if p not in paths]
    return left, reasons


def cmd_regenerate(args: list[str]) -> int:
    """After a merge: rewrite the files generated from the per-session files (index.json,
    traces/README.md, traces/metrics.json, traces/loops.json, traces/loops.md, and README.md's
    index table), whether or not they conflict. Two lines that each committed a session conflict in
    the first four, and in the loops' two when either ran a loop, and a clean textual
    merge of them can still be wrong; every input (a session's manifest and metrics.json) is in a
    directory of its own, so it merges cleanly and regenerating is always the right resolution.
    The decision views (llm-dlc/decisions/*.md) are rewritten from their records the same way.
    One session that both lines committed for is one session still: its manifest is the union of the two
    (trace_publication.union), and its summary.md and metrics.json, which each line rendered from its own snapshot
    when both met the session after they parted, are rendered again from that manifest (rendered_again).
    A conflict anywhere else is left for a person or an agent and listed, and so is one in
    README.md outside its index table: nothing is regenerated then if a session file conflicts,
    since its outputs would be read from conflict markers. A decision record in conflict keeps its
    view as it is, and both are listed. Exits 0 when no conflict is left."""
    if args:
        print("usage: sync.py regenerate", file=sys.stderr)
        return 2
    rollups = {INDEX, TRACES_README, METRICS_ROLLUP, loops_data_path(), loops_page_path()}
    conflicted = conflicted_paths()
    inputs = [p for p in conflicted if (REPO / p).resolve() not in rollups and (REPO / p).resolve() != CHANGES_README
              and (REPO / p).resolve().is_relative_to(TRACES)]
    from trace_publication import merged_manifests
    for path, manifest in merged_manifests(REPO, jj, inputs, log_url):
        write_if_changed(REPO / path, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        if path in inputs:
            inputs.remove(path)
    inputs, reasons = rendered_again(inputs)
    if inputs:
        print("not regenerated: these session files are in conflict, and the generated files are read from them:",
              *(f"  {p}" for p in inputs), *reasons, sep="\n", file=sys.stderr)
        return 1
    readme_conflicted = any((REPO / p).resolve() == CHANGES_README for p in conflicted)
    if readme_conflicted:
        text = CHANGES_README.read_text()
        start, end = text.find(INDEX_BEGIN), text.rfind(INDEX_END)
        hunks = [m.start() for m in CONFLICT_MARKER_RE.finditer(text)]
        if 0 <= start < end and all(start < at < end for at in hunks):
            atomic_write(CHANGES_README, text[:start + len(INDEX_BEGIN)] + "\n" + text[end:])  # write_index fills it
    write_index()
    for line in adopt_logs():  # the merged sessions' logs, stored only in the workspace they ran in
        print(f"took {line}")
    left = conflicted_paths()
    resolved = [p for p in conflicted if p not in left]
    for p in resolved:
        print(f"regenerated: {p}")
    if left:
        print("still in conflict (not generated files, or README.md outside its index table):",
              *(f"  {p}" for p in left), sep="\n", file=sys.stderr)
        return 1
    print("no conflict left" if conflicted else "regenerated; there was no conflict")
    return 0


def tree_files(wanted: list[tuple[str, str]], reduce=None) -> dict[tuple[str, str], bytes | None]:
    """The content of each (commit SHA, path) in the repository, None where the commit has no such
    file: what `jj file show -r COMMIT PATH` prints, read for all of them by one `git cat-file
    --batch` from the colocated git store. A commit git does not have (or no git at all) is read
    with jj instead.

    The answers are read from git one at a time, and with `reduce` each file's content is replaced by
    `reduce(content)` as it is read, so a caller that needs one fact of each file holds one file at a time.
    Until 2026-12-03 the whole answer was held at once, and again in the slices taken from it: `check` asks for
    the manifest in the tree of every traced commit, a session's manifest grows with each of its commits, and the
    first check after a change to the tools, which read them all again, took over 14 GB on this repository and was
    killed in a run's 20 GB (it had been the 211 s of each such commit before that)."""
    wanted = list(dict.fromkeys(wanted))
    commits = list(dict.fromkeys(c for c, _ in wanted))
    out: dict[tuple[str, str], bytes | None] = {}
    names = [f"{c}^{{commit}}" for c in commits] + [f"{c}:{path}" for c, path in wanted]
    replies: list[tuple[str | None, object]] = []
    try:
        started = time.perf_counter()
        proc = subprocess.Popen(["git", "-C", str(REPO), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL)

        def feed() -> None:
            try:
                for name in names:
                    proc.stdin.write(name.encode() + b"\n")
                proc.stdin.close()
            except OSError:
                pass  # git ended: the reader below sees the answers stop
        threading.Thread(target=feed, daemon=True).start()
        try:
            for i in range(len(names)):  # "<oid> <type> <size>\n<content>\n", or "<name> missing\n" and the like
                header = proc.stdout.readline()
                if not header.endswith(b"\n"):
                    break
                parts = header.rstrip(b"\n").split(b" ")
                if len(parts) == 3 and re.fullmatch(rb"[0-9a-f]{40,64}", parts[0]) and parts[2].isdigit():
                    size = int(parts[2])
                    data = proc.stdout.read(size)
                    if len(data) != size or proc.stdout.read(1) != b"\n":
                        break
                    kind = parts[1].decode()
                    replies.append((kind, (reduce(data) if reduce is not None else data) if kind == "blob" and i >= len(commits) else None))
                    del data
                else:
                    replies.append((None, None))
        finally:
            proc.stdout.close()
            if proc.wait() != 0:
                replies = []
        perf.count("subprocess git cat-file")
        perf.count("subprocess git cat-file seconds", time.perf_counter() - started)
    except (OSError, ValueError, subprocess.SubprocessError):
        replies = []
    if len(replies) == len(names):
        present = {c for c, (kind, _) in zip(commits, replies) if kind == "commit"}
        for (c, path), (kind, data) in zip(wanted, replies[len(commits):]):
            if c in present:
                out[c, path] = data if kind == "blob" else None
    for c, path in wanted:
        if (c, path) not in out:
            r = jj("file", "show", "-r", c, path)
            out[c, path] = (r.stdout.encode() if reduce is None else reduce(r.stdout.encode())) if r.returncode == 0 else None
    return out


def check_global_files(manifests: dict[str, dict], redact: Redactor, rendered: bool = True) -> list[str]:
    """Errors in the files generated over all sessions, in the review lists, and in the decision records. The
    generated files are compared with what the manifests give only when `rendered`: between two renderings they
    describe the sessions as they were at the last one (RENDERING)."""
    errors = []
    if rendered:
        if INDEX.exists() and {r["session_id"] for r in json.loads(INDEX.read_text())["sessions"]} != set(manifests):
            errors.append("llm-dlc/index.json does not list exactly the sessions in llm-dlc/traces (run sync)")
        if not TRACES_README.exists() or TRACES_README.read_text() != render_traces_readme(manifests):
            errors.append("llm-dlc/traces/README.md does not match the manifests (run sync)")
        found = metrics_files(manifests)
        if not METRICS_ROLLUP.exists() or METRICS_ROLLUP.read_text() != render_rollup(found=found):
            errors.append("llm-dlc/traces/metrics.json does not match the session metrics (run sync)")
        for path, text in zip((loops_data_path(), loops_page_path()), render_loops(found=found)):
            if not path.exists() or path.read_text() != text:
                errors.append(f"{path.relative_to(REPO)} does not match the session metrics, the run records and "
                              "the verification jobs (run sync)")
    for listed in (REVIEWED, ALLOWLIST, *sorted(DECISIONS.glob("*.jsonl"))):
        if listed.exists() and (leaks := redact.leaks(listed.read_text())):
            errors.append(f"unredacted {leaks} in {listed.relative_to(REPO)}")
    errors += decisions.problems(DECISIONS, str(DECISIONS.relative_to(REPO)))
    return errors


HOME_INSTEAD = "Write the path relative to the repository's root, or with `~` in place of the home directory"
# What the queue writes and commits, and what is copied into it: its log, the rounds' records and results, the briefs
# and their setup records, the results pages; and a setup's record where `jobs/setup.py record` keeps it. A line there
# that names this machine's home is treated as a commit's message is: an error. The pipeline's own records (a job's
# log, a readiness receipt, an attempt) name the files a step read where they were, by design, and so does a setup's
# request, whose local mirror a resolution reads by its real address: none of them is held to this.
QUEUE_RECORDS = ("llm-dlc/loops", ":(glob)verification/setups/*/setup-record.json", ":(glob)verification/setups/*/setup-record.md")
RECORDS_SAID = "llm-dlc/loops, and each setup's setup-record"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # git's tree with nothing in it: what a line with nothing published is compared with


# How a commit's tree says the rule had arrived where it was made: this file holds this function. A tree without the
# file at all is not this repository's older code (a stand-in repository), and is held to the rule.
RULE_ARRIVED = ("llm-dlc/tools/sync.py", "def record_home_lines(")
# The queue's log, which is appended to and never edited, and how long after the rule arrived on a line a line of it
# may still be the old code's. A call of the queue that was running when the landing brought the rule goes on with
# the code it had loaded until its next step, where it hands over to the code on disk (brief_queue.hand_over), and
# what it wrote meanwhile is committed by the `sync.py` on disk, which has the rule: RULE_ARRIVED does not see it.
# An hour covers a step. The new code cannot write such a line into the log at all (brief_queue.log makes every
# field portable), so the window lets nothing of the new code's through; a line that is not dated as the log dates
# its lines is held to the rule whenever it was written.
QUEUE_LOG = "llm-dlc/loops/queue.jsonl"
CUT_OVER = 3600


def _unquoted(name: str) -> str:
    """A path as git prints it in a diff's header, without the quoting git gives one that holds a quote, a
    backslash or a control character."""
    if not (len(name) > 1 and name.startswith('"') and name.endswith('"')):
        return name
    body, out, at = name[1:-1].encode("utf-8", "surrogateescape"), bytearray(), 0
    simple = {ord("n"): 10, ord("t"): 9, ord("r"): 13, ord("a"): 7, ord("b"): 8, ord("f"): 12, ord("v"): 11}
    while at < len(body):
        if body[at] == 92 and at + 1 < len(body):
            if body[at + 1:at + 4].isdigit() and len(body[at + 1:at + 4]) == 3:
                out.append(int(body[at + 1:at + 4], 8) & 255)
                at += 4
            else:
                out.append(simple.get(body[at + 1], body[at + 1]))
                at += 2
        else:
            out.append(body[at])
            at += 1
    return out.decode("utf-8", "replace")


def added_lines(diff: str) -> dict[str, dict[int, str]]:
    """The lines a unified diff adds, by file and by the line's number in the new file: {path: {number: text}}.

    Read by each hunk's own count of lines, so that a line of a file is never taken for a header: until 2026-12-06
    any line beginning `+++ ` named the file, and a record whose text began `++ b/...` moved every line after it to
    another file's name. A file's name is the header's `+++ ` line, which follows its `--- ` line, with git's
    quoting undone (a diff made with `core.quotepath=off` quotes only what must be: until then a file with a letter
    outside ASCII in its name was never read at all)."""
    found: dict[str, dict[int, str]] = {}
    path, at, minus, plus, header = None, 0, 0, 0, False
    for line in diff.split("\n"):
        if minus or plus:
            if line.startswith("+") and plus:
                if path:
                    found.setdefault(path, {})[at] = line[1:]
                at, plus = at + 1, plus - 1
                continue
            if line.startswith("-") and minus:
                minus -= 1
                continue
            if line.startswith("\\"):        # `\ No newline at end of file` belongs to the line before it
                continue
            minus = plus = 0                 # not a line of the hunk: read on as a header
        if line.startswith("\\"):
            continue
        if line.startswith("@@ "):
            said = re.match(r"@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
            if said:
                minus, at, plus = int(said.group(1) or 1), int(said.group(2)), int(said.group(3) or 1)
        elif line.startswith("--- "):
            header = True
        elif line.startswith("+++ ") and header:
            name = _unquoted(line[4:].removesuffix("\t"))
            path = name[2:] if name.startswith("b/") else None        # `/dev/null`: the file is gone
            header = False
        else:
            header = False
    return found


def record_home_lines() -> tuple[list[str], list[str]]:
    """(errors, notes) for the queue's records (QUEUE_RECORDS) that name this machine's home directory.

    An error for each file with such a line that the published line (`develop` on the remote, `main`) does not
    hold: the same answer a commit's message gets, since both are published as written. The words a commit message
    is refused for before the commit exists (cmd_commit) are an error here once they are in a committed file, and
    a later commit that changes the line settles it: nothing is rewritten. A line the published line already holds
    is standing: it is counted in a note and left for a person to decide, and a copy of it elsewhere in the records
    (a setup record taken into its brief) is standing too, whether or not this line has merged the commit that
    published it. So is a line that was committed where this rule had not arrived (RULE_ARRIVED), and a line of the
    queue's log that the code before the rule wrote and a commit made with the rule carried (CUT_OVER): the queue's
    log is never edited, and a landing must not fail on what the code before it wrote. Says nothing where git or jj
    cannot be asked."""
    literals = [literal for literal, _ in home_literals()]
    published = "(remote_bookmarks(exact:develop) | trunk())"
    # One question: the line's tip, the published commits it stands on (what the diff is taken from), and the published
    # heads themselves (what stands). A commit may be more than one of the three.
    asked = jj("log", "--no-graph", "-r", f"heads(::@- & ::{published}) | @- | heads({published})",
               "-T", f'if(self.contained_in("@-"), "tip", "-") ++ " " ++ if(self.contained_in("heads(::@- & ::{published})"), "base", "-") ++ " " '
                     f'++ if(self.contained_in("heads({published})"), "published", "-") ++ " " ++ commit_id ++ "\\n"')
    rows = [line.split() for line in asked.stdout.splitlines() if len(line.split()) == 4] if not asked.returncode else []
    tip = next((commit for is_tip, _, _, commit in rows if is_tip == "tip"), None)
    if tip is None:
        return [], []
    # A line with nothing published below it (its only base is jj's root) is compared with an empty tree; a tip that
    # is itself published has nothing new.
    bases = [EMPTY_TREE if not commit.strip("0") else commit for is_tip, is_base, _, commit in rows if is_base == "base" and is_tip != "tip"] or [tip]
    heads = [commit for _, _, is_head, commit in rows if is_head == "published" and commit.strip("0")]

    def git(*args: str) -> str | None:
        r = subprocess.run(["git", "-C", str(REPO), "-c", "core.quotepath=off", *args], capture_output=True, text=True, errors="replace")
        return r.stdout if r.returncode in (0, 1) else None

    # What stands is every such line of the published heads themselves, not of the commit this line shares with them:
    # a line `develop` published after this line forked is as published as one from before, and a record that quotes
    # it is a copy of a standing line. Until 2026-12-06 it was read from the shared commit, and such a copy was an error.
    standing: set[str] = set()
    for head in heads:
        held = git("grep", "-h", "-I", "-F", *[a for literal in literals for a in ("-e", literal)], head, "--", *QUEUE_RECORDS)
        standing |= {line.strip() for line in (held or "").splitlines()}
    new: dict[str, dict[int, str]] | None = None
    for base in bases:
        diff = git("diff", "--no-ext-diff", "--no-color", "--no-renames", "-U0", base, tip, "--", *QUEUE_RECORDS)
        if diff is None:
            return [], []
        found = {path: {n: text.strip() for n, text in lines.items() if any(literal in text for literal in literals) and text.strip() not in standing}
                 for path, lines in added_lines(diff).items()}
        found = {path: lines for path, lines in found.items() if lines}
        # With several published heads below the line, a line is new only if it is new against each.
        new = found if new is None else {p: {n: text for n, text in rows.items() if n in found.get(p, {})} for p, rows in new.items()
                                         if set(rows) & set(found.get(p, {}))}
    # Which of them were committed where this rule had not arrived: asked only when there is such a line at all.
    earlier: set[str] = set()
    if new:
        commits: list[str] = []
        for base in bases:
            listed = git("rev-list", "--no-merges", tip if base == EMPTY_TREE else f"{base}..{tip}", "--", *sorted(new))
            commits += [c for c in (listed or "").split() if c not in commits]
        for commit in commits:
            held = (git("ls-tree", "--name-only", commit, "--", RULE_ARRIVED[0]) or "").strip()
            if not held or (git("grep", "-c", "-F", RULE_ARRIVED[1], commit, "--", RULE_ARRIVED[0]) or "").strip():
                continue   # a tree with the rule, or with no such tool at all (nothing there wrote by the old one)
            shown = git("show", "--format=", "--no-ext-diff", "--no-color", "--no-renames", "-U0", commit, "--", *sorted(new)) or ""
            earlier |= {text.strip() for lines in added_lines(shown).values() for text in lines.values() if any(literal in text for literal in literals)}
    # And which lines of the queue's log the code before the rule wrote, though a commit made with the rule carried
    # them (CUT_OVER): those the log itself dates no later than that long after the rule arrived on this line. Asked
    # only when a line of the log is still an error.
    carried = 0
    left = {text for text in (new or {}).get(QUEUE_LOG, {}).values() if text not in earlier}
    if left:
        arrived: int | None = None
        for base in bases:
            # The first commit of this line's own history whose tree gained the rule. By first parents: a landing's
            # merge is one commit of the line, made when the landing was, whenever the rule itself was written.
            listed = git("log", "--first-parent", "-m", "-S", RULE_ARRIVED[1], "--format=%ct", tip if base == EMPTY_TREE else f"{base}..{tip}",
                         "--", RULE_ARRIVED[0])
            arrived = min([int(t) for t in (listed or "").split() if t.isdigit()] + ([arrived] if arrived is not None else []), default=None)
        for text in left:
            try:
                written = datetime.fromisoformat(json.loads(text)["time"].replace("Z", "+00:00")).timestamp()
            except (ValueError, KeyError, AttributeError, TypeError):
                continue        # not a line as the queue's log dates one: held to the rule
            if arrived is not None and written <= arrived + CUT_OVER:
                earlier.add(text)
                carried += 1
    before = sum(1 for rows in (new or {}).values() for text in rows.values() if text in earlier) - carried
    new = {path: sorted(n for n, text in rows.items() if text not in earlier) for path, rows in (new or {}).items()}
    errors = [f"{path} names this machine's home directory in {len(rows)} line(s) the published line does not hold "
              f"(line {rows[0]}{' is the first' if len(rows) > 1 else ''}). {HOME_INSTEAD}: a commit that changes the line settles it"
              for path, rows in sorted(new.items()) if rows]
    notes = [f"{len(standing)} different line(s) of the queue's records ({RECORDS_SAID}) on the published line name this "
             f"machine's home directory: they stand as published, for a person to decide"] if standing else []
    if before:
        notes.append(f"{before} line(s) of the queue's records that name this machine's home directory were committed where the rule "
                     f"against it had not arrived (a workspace made before it, the queue's own code before the landing that brought it): "
                     f"they are not edited, and stand as published once a checkpoint has published them")
    if carried:
        notes.append(f"{carried} line(s) of the queue's log ({QUEUE_LOG}) that name this machine's home directory are dated no later "
                     f"than {CUT_OVER // 60} minutes after the rule against it arrived on this line: the code that was running when it "
                     f"landed wrote them, the log is never edited, and they stand as published once a checkpoint has published them")
    return errors, notes


UNPUBLISHED_MANY = 100


def unpublished_commits() -> list[str]:
    """A warning once the commits of this line that are on neither `develop` nor `main` pass UNPUBLISHED_MANY. A pile
    of them is what made each commit slow and a push a day's work (VF-053: 206 by 2026-11-21); a checkpoint publishes
    the code in seconds and asks for none of what a promotion does."""
    with perf.phase("check: unpublished commits"):
        r = jj("log", "--no-graph", "-r", "(::@ ~ ::(remote_bookmarks(exact:develop) | trunk())) ~ empty()", "-T", '"x"')
    count = len(r.stdout.strip()) if r.returncode == 0 else 0
    if count < UNPUBLISHED_MANY:
        return []
    return [f"{count} commits of this line are on neither develop nor main: a checkpoint publishes them without a test "
            "run or an upload (python3 llm-dlc/tools/sync.py checkpoint --rev REV, the watcher's in a run)"]


def records_budget() -> tuple[list[str], list[str]]:
    """(errors, warnings) for the examples' records against their budget (examples/tools/targets/case_pack.py).
    Per-case output left loose in thousands of files is an error, which one command settles; a record that is
    simply large is for a person to judge. A checkout without the tool has nothing to say."""
    tool = REPO / "examples/tools/targets/case_pack.py"
    if not tool.is_file():
        return [], []
    import importlib.util
    with perf.phase("check: records budget"):
        spec = importlib.util.spec_from_file_location("case_pack", tool)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.over_budget(REPO / "examples")


def cmd_check(args: list[str] = (), redact: Redactor | None = None, notes_listed: bool = True) -> int:
    """Everything published or about to be, checked. Logs already scanned with these rules and
    tools are not scanned again (ScanCache), and .gz bytes already verified are not decompressed
    again (CheckCache); --full does all of it again, trusting no earlier result. `commit` runs it
    with notes_listed off: the notes are only counted, since they need no action."""
    remote, full, rendered = "--remote" in args, full_audit(args), "--rendered" in args
    redact, errors, notes, warnings = redact or Redactor(), [], [], []
    scans, checks = ScanCache(redact, trusted=not full), CheckCache(redact, trusted=not full)
    errors += reviewed_problems()
    found_errors, found_notes = allowlist_problems(redact)
    errors += found_errors + decision_problems()
    notes += found_notes  # a proposal waits for no one since policy 10: it asks for a value back, for readability
    manifests = all_manifests()
    with perf.phase("sessions"):
        found_errors, found_warnings, found_notes, left_out = check_sessions(manifests, redact, remote, scans, checks, rendered)
    scans.save()
    checks.save()
    try:  # what was made of each log not yet public, as a fact with its time (promotion.py): it authorizes nothing
        import promotion
        promotion.record_decisions(sys.modules[__name__], scans.decided, scans.store.scanner[:16] if scans.store else scans.fingerprint[:16])
    except Exception as e:
        log(f"redaction decisions not recorded: {type(e).__name__}: {e}")
    errors += found_errors
    warnings += found_warnings
    notes += found_notes
    with perf.phase("trailers"):
        found_errors, found_notes = check_trailers(manifests, full)
        found_warnings, unbound_notes = unbound_commits()
    errors += found_errors
    warnings += found_warnings
    notes += found_notes + unbound_notes
    with perf.phase("global files"):
        errors += check_global_files(manifests, redact, rendered)
        warnings += loops_warnings()
        if not rendered:
            notes.append("the summaries, the metrics, the index and the overview are rendered at a promotion or by "
                         "`sync.py sync`, not at each commit: `check --rendered` compares them with the manifests and logs")
    with perf.phase("run records"):
        notes += run_notes(redact)
    if unsent := hook_unsent(older_than=HOOK_GRACE):
        # One warning and one command for them all: `sync.py langfuse` takes several sessions.
        since = ", ".join(f"{sid} since {when}" for sid, when in unsent)
        warnings.append(f"Langfuse may be missing turns of {len(unsent)} session(s) whose end-of-turn hook has not "
                        f"finished a send ({since}); with Langfuse up, run: python3 llm-dlc/tools/sync.py langfuse "
                        + " ".join(sid for sid, _ in unsent))
    import delegation
    warnings += delegation.open_escalations(sys.modules[__name__])
    with perf.phase("check: the queue's records"):
        found_errors, found_notes = record_home_lines()
    errors += found_errors
    notes += found_notes
    over, large = records_budget()
    errors += over
    warnings += large + unpublished_commits()
    with perf.phase("check: result receipts"):  # a new result whose receipt lists thousands of files (verification/layout.py)
        if (REPO / "verification").is_dir():
            warnings += verification_layout().heavy_receipts(REPO)
            notes += verification_layout().reviewed_heavy_receipts(REPO)
    with perf.phase("check: sources outside the list"):  # fetched with a warning, and proposed for the list (jobs/pipeline.py)
        for row in proposed_sources():
            warnings.append(f"source {row['folder']} is outside the sources this machine allows, and its jobs fetched from it "
                            f"({row['requests']} request(s), last {row['last']}; first {row['first']}): a person adds it with "
                            f"`python3 jobs/pipeline.py sources allow {row['folder']}`, or says why not")
    if redact.skipped:
        notes.append(f"left out as reviewed false positives: {_skipped(redact)}")
    if redaction_rules.RULES_HASH != redaction_rules.source_hash():
        notes.append("the redaction rules changed since their stamp, so every file was scanned; "
                     "run: python3 llm-dlc/tools/sync.py stamp")
    elif left_out:
        notes.append(f"{left_out} log(s) older than the rules' stamp of {redaction_rules.RULES_GENERATED} were not "
                     f"scanned: they count as checked, and any findings in them are not reported")
    for n in notes if notes_listed else ():
        print("note ", n)
    for w in warnings:
        print("warn ", w)
    for e in errors:
        print("ERROR", e)
    print(f"{len(manifests)} session(s): {len(errors)} error(s), {len(warnings)} warning(s) for a person to judge, "
          f"{len(notes)} note(s) needing no action{'' if notes_listed or not notes else ' (sync.py check lists them)'}")
    return 1 if errors else 0


def cmd_init() -> None:
    jj("config", "set", "--repo", "snapshot.max-new-file-size", "100MiB")
    # `jj trace-push [ARGS]` from anywhere in the workspace.
    jj("config", "set", "--repo", "aliases.trace-push", json.dumps(
        ["util", "exec", "--", "bash", "-c",
         'exec python3 "$JJ_WORKSPACE_ROOT/llm-dlc/tools/sync.py" push "$@"', "--"]))
    jj("config", "set", "--repo", "aliases.trace-commit", json.dumps(
        ["util", "exec", "--", "bash", "-c",
         'exec python3 "$JJ_WORKSPACE_ROOT/llm-dlc/tools/sync.py" commit "$@"', "--"]))
    print("jj repo config set: snapshot.max-new-file-size=100MiB, aliases trace-commit, trace-push")
    r = subprocess.run([shutil.which("npm") or "npm", "ci", "--no-fund", "--no-audit"], cwd=CDN_DIR)
    print("llm-dlc/infra/cdn: pinned wrangler installed" if r.returncode == 0 else "llm-dlc/infra/cdn: npm ci failed")


def log(msg: str) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    with open(STATE / "hook.log", "a") as f:
        f.write(f"{datetime.now().isoformat(timespec='seconds')} {msg}\n")


# --------------------------------------------------------------------------- changes contributed from a released copy

# Until 2026-11-27 a release of this repository could be installed on a user's machine as a "runtime" checkout,
# where `commit` wrote a plain message with this trailer and nothing was traced (llm-dlc/retired.md). The mode is
# gone, and the commits it contributed are in the history: they are still told by the trailer.
RUNTIME_TRAILER_RE = re.compile(r"^In-The-Loop-Runtime: ", re.M)


def runtime_made(desc: str) -> bool:
    """Whether a change was made in a released copy on a user's machine, by its trailer."""
    return bool(RUNTIME_TRAILER_RE.search(desc))


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else ""
    if cmd and (why := rehearsal_problem()):
        # A hook is no command of a person's: in a kept clone it runs as before, and with a rehearsal's state folder
        # set elsewhere it does nothing, quietly, since it is what would write the rehearsal's addresses into a manifest.
        if cmd in ("hook", "hook-commit", "perf"):
            if rehearsal_checkout():
                why = None
            else:
                return 0
        if why:
            print(f"sync.py: {why}", file=sys.stderr)
            return 2
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, _terminated)
    try:
        with perf.phase(cmd or "help"):
            if cmd not in LOCKING:
                return run(cmd, argv[1:])
            with Operation(cmd, exclusive=LOCKING[cmd] == "exclusive"):
                return run(cmd, argv[1:])
    finally:
        # The hooks run after every tool call and turn; only the runs that did something are kept.
        if cmd != "perf" and not (cmd.startswith("hook") and perf.phases.get(cmd, [0, 0])[1] < 0.5):
            save_perf(cmd)


def run(cmd: str, args: list[str]) -> int:
    if cmd == "hook":
        cmd_hook()
    elif cmd == "hook-commit":
        cmd_hook_commit()
    elif cmd in ("sync", "render"):  # `render` says what a sync by hand is for since commits stopped rendering
        cmd_sync(args)
    elif cmd == "commit":
        return cmd_commit(args)
    elif cmd == "push":
        return cmd_push(args)
    elif cmd == "checkpoint":
        import checkpoint  # llm-dlc/tools/checkpoint.py; it is handed this module, which runs as __main__
        return checkpoint.cmd_checkpoint(sys.modules[__name__], args)
    elif cmd == "promote":
        if args[:1] == ["--inventory"]:
            import promotion  # llm-dlc/tools/promotion.py: what a promotion is expected to account for, read-only
            return promotion.cmd_inventory(sys.modules[__name__], args[1:])
        import promote  # llm-dlc/tools/promote.py
        return promote.cmd_promote(sys.modules[__name__], args)
    elif cmd == "release":
        import promotion  # llm-dlc/tools/promotion.py: `main` moves forward to the commit itself, and a tag carries the record
        return promotion.cmd_release(sys.modules[__name__], args)
    elif cmd == "trace":
        return cmd_trace(args)
    elif cmd == "events":
        return cmd_events(args)
    elif cmd == "upload":
        return cmd_upload()
    elif cmd == "unpublish":
        return cmd_unpublish(args)
    elif cmd == "check":
        if set(args) - {"--remote", "--full", "--rendered"}:
            print("usage: sync.py check [--remote] [--full] [--rendered]", file=sys.stderr)
            return 2
        return cmd_check(args)
    elif cmd == "scan":
        return cmd_scan(args)
    elif cmd == "review":
        return cmd_review(args)
    elif cmd == "allow":
        return cmd_allow(args)
    elif cmd == "delegate":
        import delegation  # llm-dlc/tools/delegation.py
        return delegation.cmd_delegate(sys.modules[__name__], args)
    elif cmd == "stamp":
        return cmd_stamp(args)
    elif cmd == "regenerate":
        return cmd_regenerate(args)
    elif cmd == "decisions":
        return cmd_decisions(args)
    elif cmd == "adopt-logs":
        return cmd_adopt_logs(args)
    elif cmd == "standing":
        return cmd_standing(args)
    elif cmd == "langfuse":
        return cmd_langfuse(args)
    elif cmd == "perf":
        return cmd_perf(args)
    elif cmd == "init":
        cmd_init()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
