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
  sync.py writer                submit a pinned change, look up its receipt, reconcile local effects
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
  sync.py adopt-logs [--json] [--local] [--session SID ...] [--digest SHA ...] [--materialize]
                                a checked answer for every log a manifest names: stored here and sound, verified
                                in host archive custody (without copying into the workspace), materialized locally
                                (with --session SID, --digest SHA, or --materialize), published, resealed, withdrawn
                                or missing; a damaged file here is set aside; and each unpublished trace line whose
                                log no manifest lists, with who holds its binding and its bytes. Exits 1 when bytes
                                are missing, an explicitly requested digest is refused (withdrawn, resealed, closed),
                                or a binding is listed nowhere (does not add missing manifest bindings)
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
  sync.py release inventory (--rev REV [--base REV] | --of PROMOTION) [--json]
                                the release inventory of a range (promotion.py): what Git says a promotion of REV
                                must account for (commits, trace lines, jobs) and what holds each (a recorded
                                publication or binding, a custody receipt, or what an older record only claims);
                                --of compares it with what a promotion already made recorded. Changes nothing
  sync.py check [--remote] [--full]
                                verify hashes, trailers and redaction (--remote: re-download uploads);
                                a log already scanned under these rules is not scanned again, --full
                                scans every one (LLM_TRACES_FULL=1 does that for sync, check and push)
  sync.py check --trace-inputs --json
                                check trace references and their inputs at the integration parent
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
from functools import partial
from pathlib import Path

import decisions  # llm-dlc/tools/decisions.py
import detections  # llm-dlc/tools/detections.py: what a scan found, by the content's digest, for the whole machine
import codex_rollout  # llm-dlc/tools/codex_rollout.py: Codex sessions, read as Claude Code transcripts
import agy_transcript  # llm-dlc/tools/agy_transcript.py: Antigravity (agy) sessions, read as Claude Code transcripts
import loop_stats  # llm-dlc/tools/loop_stats.py
import sync_interfaces
import trace_literals
import trace_publisher
import trace_uploader
import decisions_store
from decisions_store import (ALLOWLIST, ALLOWLIST_SCHEMA, NOT_HELD, NOT_SHOWN, REVIEWED, REVIEWED_SCHEMA,
                             in_agent_session, masked_excerpt)
import trace_store
from trace_store import TraceInputError, published_as, sealed_again
import served_logs
from served_logs import CDN_BASE, NotInStandIn
import git_objects
from git_objects import git_blob_id
import repo_context
from repo_context import (CHANGES, CHANGES_README, DECISIONS, INDEX, JJ, LEGACY_TRACES, LOOP_SUMMARIES, METRICS_ROLLUP,
                         OWN_REPO, OWN_TRACES, PRICING, REPO, SESSION_NOTES, STANDING, STATE, SUMMARY_TEMPLATE, TRACES,
                         TRACES_README, TRACES_README_TEMPLATE, UNDER_TEST, TestWroteTraces, atomic_write, kept_from_tests)
import artifacts
import metrics  # llm-dlc/tools/metrics.py
import redaction_rules  # llm-dlc/tools/redaction_rules.py
import redactor  # llm-dlc/tools/redactor.py: what decides a cached result
import transfers  # llm-dlc/tools/transfers.py: the host's one transfer budget, which admits every request below
from measure import perf  # llm-dlc/tools/measure.py
from redactor import LocalCache, _mask, decoded, decompress, gz_digest, prefix_digests, sha256
from redaction_rules import MARKER_ID, NEVER_REVIEWED, REDACTION_POLICY, REVIEW_PATTERNS, older_than_stamp, unkeyed_id

INDEX_SCHEMA = trace_publisher.INDEX_SCHEMA
LANGFUSE_ENV = CHANGES / "infra" / "langfuse" / ".env"
EXTRA_REDACTIONS = Path.home() / ".config" / "llm-traces" / "redact.txt"
SCHEMA = "llm-trace-manifest/v1"
# Published logs (SHA-256 prefixes) whose findings a person reviewed and left up, so `check` does
# not raise them again. Listed by hash, not by policy: when a new policy flags other published
# logs, nobody has reviewed those yet, and they should warn. See the specification's history note.
ACCEPTED_LOGS = frozenset({
    "2315687ce7e9", "2ed48e0ccf0e", "3f9d33960b46", "4e5d02bfeb4c", "5026337d0f66", "5ec7a7c2be3b", "7fe45409baf7",
    "9aa1dc1182d6", "9b6989b99898", "ad2f8907be5d", "c57cac191c00", "d0d9da508c7a", "dbfac310a6e0",
    # 2026-12-08, the user: session 2e359813's two snapshots, whose GitHub release download link (an Azure SAS
    # signature, issued 2026-11-01 for a public jar and long expired) the signed-url rule flags since 2026-11-29.
    "4e63b53eff6e", "762be10c5e09",
})
# False positives a person has reviewed. An entry covers one kind and one exact value, so it survives
# new log snapshots and a different value still warns.
CONFIRMATION = "false positive"
# The allow list: false positives named by their value, so that a person can read the list and add
# to it without a scan. An agent proposes an entry by finding id, and the value stays out of the
# file until a person approves it at a terminal. Only kinds the redactor leaves in the logs can be
# listed: a value it removes would be published by the list itself.
ALLOWABLE_KINDS = frozenset(kind for kind, _, _ in REVIEW_PATTERNS)
# Real values of the findings the last scan saw, by id, so that proposing and approving need no
# rescan. Local to this machine and never printed to an agent.
FINDINGS_CACHE = STATE / "finding-values.json"
TRAILER = "LLM-Trace"
TRAILER_RE =re.compile(rf"^{TRAILER}: (\S+)(?: sha256:([0-9a-f]{{64}}))?\s*$", re.M)
LINK_TRAILERS = ("LLM-Trace-Summary", "LLM-Trace-Log")  # convenience links next to LLM-Trace
DEFAULT_BRANCH = "main"        # summary links point at the published copy on this branch
MAX_ATTR = 64 * 1024           # truncate large tool outputs sent to Langfuse
LIVE_SECONDS = 600             # a transcript written this recently may have an unfinished turn
EDIT_TOOLS = {"Edit", "Write", "NotebookEdit", "MultiEdit", "apply_patch",  # apply_patch: Codex
              "edit_file", "write_file", "replace_file_content", "multi_replace_file_content", "write_to_file"}  # agy
# Logs are served from R2 by the Worker in llm-dlc/infra/cdn; the URL path is the object key.
CDN_BUCKET = "llm-traces"
CDN_DIR = CHANGES / "infra" / "cdn"
NODE = shutil.which("node") or str(Path.home() / ".local" / "bin" / "node")
WRANGLER = CDN_DIR / "node_modules" / "wrangler" / "bin" / "wrangler.js"  # pinned in llm-dlc/infra/cdn/package.json
UPLOADS = STATE / "uploads.json"  # the upload record (UploadRecord)
UPLOAD_JOBS = trace_uploader.UPLOAD_JOBS                # logs a push handles at once (LLM_TRACES_UPLOAD_JOBS)
PUT_JOBS = trace_uploader.PUT_JOBS                   # of them, wrangler puts at once (LLM_TRACES_PUT_JOBS); see upload_jobs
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
    from sync_commands.perf import run as command
    return command(services(), args)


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


def _hostnames() -> set[str]:
    names = {socket.gethostname()}
    try:
        names.add(Path("/etc/hostname").read_text().strip())
    except OSError:
        pass
    names = {n.split(".")[0] for n in names if n}
    return {n for n in names if len(n) >= 4 and n.lower() not in ("localhost",)}


rotating_literals = trace_literals.rotating_literals


def home_literals() -> list[tuple[str, str]]:
    """This machine's home directory in the two forms a text holds it, each with what is written in its place: the
    path (`~`) and the path with every other character a dash, as a client names a project's folder
    (`-home-user`). Both are redacted in session logs and in the copies of commit text in trace manifests."""
    home = str(Path.home())
    return [(home, "~"), (re.sub(r"[^A-Za-z0-9]", "-", home), "-home-user")]


def without_home(text: str) -> str:
    """TEXT with each of the two forms written as the redactor writes it (`~`, `-home-user`)."""
    expression = getattr(redaction_rules, "home_pattern", re.escape)
    for literal, shown in home_literals():
        text = re.sub(expression(literal), lambda _: shown, text)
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
    secrets += trace_literals.storage_literals()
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
    return decisions_store.finding_id(kind, value, finding_key())


def load_reviewed() -> dict[str, dict]:
    return decisions_store.load_reviewed(REVIEWED)


def load_allowlist() -> dict[str, dict]:
    return decisions_store.load_allowlist(ALLOWLIST)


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


def sid_of(path: Path) -> str:
    """A transcript's session id: its name, or for a Codex rollout or Antigravity transcript the id in it."""
    return agy_transcript.session_id(path) or codex_rollout.session_id(path)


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
    """Every session of this checkout: its Claude Code transcripts, the rollouts of the Codex sessions
    started in the repo, and the Antigravity (agy) conversations whose workspace is this repo."""
    return sorted(claude_project_dir().glob("*.jsonl")) + codex_transcripts() + agy_transcript.conversations_in(REPO)


def transcript_of(sid: str) -> Path:
    """A session's transcript: Claude Code's if there is one, else the Antigravity (agy) transcript or Codex rollout
    with that id, else the transcript wherever it is on this machine (another workspace's project folder). The last is
    what lets `sync.py sync SESSION` re-render a session that ran in another workspace after a merge left its manifest
    in conflict (2026-11-27: the merge of a promotion's record with the line, on the Fable session's manifest)."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", sid):
        raise ValueError("invalid transcript session identifier")
    claude = claude_project_dir() / f"{sid}.jsonl"
    if claude.exists():
        return claude
    if (agy := agy_transcript.transcript_for(sid)) is not None:
        return agy
    if sid in asked_threads():
        return claude
    # Resolve the requested session by filename. Only matching rollouts can need their workspace header read.
    candidates = sorted(codex_rollout.SESSIONS.glob(f"*/*/*/rollout-*{sid}.jsonl"))
    here = next((p for p in candidates if codex_rollout.rollout_cwd(p) == str(REPO)), None)
    return here or transcript_anywhere(sid) or claude


def current_here(sid: str, live: bool, transcript: Path, me: str | None) -> bool:
    """Whether a sync gives a session this checkout's @ (link_commits): the session running the command, or a live
    one whose transcript is this checkout's own. A live session synced by name from another workspace's transcript
    is not: on 2026-11-27 a sync of the live Fable session in the workspace merge-fixes put its trace line on that
    workspace's working copy, and its own workspace's check failed until adopt-logs (VF-079)."""
    return sid == me or (live and own_transcript(transcript))


def own_transcript(transcript: Path) -> bool:
    """Whether a transcript is one of this checkout's own: in its project folder, a Codex rollout started in it,
    or an Antigravity (agy) conversation whose workspace is this checkout."""
    return transcript.parent == claude_project_dir() or transcript in codex_transcripts() or transcript in agy_transcript.conversations_in(REPO)


def log_entries(data: bytes) -> list[dict]:
    """A log's entries, a Codex rollout's (codex_rollout.claude_view) or Antigravity transcript's
    (agy_transcript.claude_view) as Claude Code transcript entries."""
    entries = read_jsonl(data)
    return (codex_rollout.claude_view(entries) if codex_rollout.looks_like_rollout(entries)
            else agy_transcript.claude_view(entries) if agy_transcript.looks_like_agy(entries) else entries)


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
        "client": {"tool": "codex" if codex_rollout.looks_like_view(entries) else "agy" if agy_transcript.looks_like_view(entries) else "claude-code", "version": version},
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
    return trace_store.session_dir(TRACES, sid)


def log_path(sid: str, sha: str) -> Path:
    return trace_store.log_path(TRACES, sid, sha)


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
# Redacted logs and scans use the loaded rule, scanner and literal identity. Verified workspace
# bytes use a separate store for each verifier. Session-level decisions also depend on the
# tool implementation. A full audit trusts no cached result and records fresh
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
    """SHA-256 of the trace CLI, its command, service and metrics sources, read once:
    for results that depend on more than the redactor and the rules (Redactor.fingerprint)."""
    global _tools_digest
    if _tools_digest is None:
        h = hashlib.sha256()
        commands = sorted(Path(__file__).with_name("sync_commands").glob("*.py"))
        services = (metrics, codex_rollout, agy_transcript, repo_context, git_objects, served_logs, trace_store, decisions_store, sync_interfaces,
                    trace_literals, trace_publisher, trace_uploader)
        for source in (Path(__file__), *(Path(module.__file__) for module in services), *commands):
            h.update(source.name.encode() + b"\0" + source.read_bytes() + b"\0")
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
                           and isinstance(e.get("bytes"), int) and isinstance(e.get("queryHashes"), bool))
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
                                        "plain": entry.get("plain") or {}, "queryHashes": bool(entry.get("queryHashes"))}, entry["bytes"], sid)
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
                           "marked": self.entries[sha].get("marked") or {}, "plain": self.entries[sha].get("plain") or {},
                           "queryHashes": bool(self.entries[sha].get("queryHashes"))}, self.entries[sha]["bytes"],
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
    """The invocation's policy checks and verified workspace bytes."""

    def __init__(self, redact: Redactor, path: Path | None = ..., trusted: bool = True) -> None:
        super().__init__(redact, CHECK_CACHE if path is ... else path, trusted)

    changed_input = TraceInputError


# --------------------------------------------------------------------------- manifest


def manifest_path(sid: str) -> Path:
    return trace_store.manifest_path(TRACES, sid)


def load_manifest(sid: str) -> dict:
    return trace_store.load_manifest(sid, manifest_path(sid), with_publications=with_publications)


def publication_maps():
    import promotion
    bound = services()
    return promotion.published_urls(bound), promotion.resealed(bound)


def with_publications(sid: str, m: dict) -> dict:
    return trace_store.with_publications(sid, m, publications=publication_maps)


def save_manifest(sid: str, m: dict) -> None:
    return trace_store.save_manifest(manifest_path(sid), m, write_if_changed=write_if_changed)


def all_manifests() -> dict[str, dict]:
    return trace_store.all_manifests(TRACES, with_publications=with_publications)


def transcript_anywhere(sid: str) -> Path | None:
    """A session's transcript wherever it is on this machine: in any Claude Code project folder (every workspace
    has its own), Codex's rollout of that thread, or Antigravity's transcript of that conversation. None when this
    machine has none (it ran on another)."""
    found = sorted((Path.home() / ".claude" / "projects").glob(f"*/{sid}.jsonl"))
    if not found:
        home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        found = sorted((home / "sessions").glob(f"*/*/*/rollout-*{sid}.jsonl"))
    if not found and (agy := agy_transcript.transcript_for(sid)) is not None:
        found = [agy]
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
    from sync_commands.standing import run as command
    return command(services(), args)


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


# `empty` is asked only of a change with no description, the one case in which link_commits reads it
# (`~(empty() & description(exact:""))`). To say it jj compares a change's tree with its parents', and asked of every
# row of the index (8,720 on 2026-12-20, three of them empty, all three described) that was 7.9 of the call's 8.1 s.
INDEX_TEMPLATE = ('change_id ++ "\\t" ++ commit_id ++ "\\t" ++ immutable ++ "\\t" ++ if(description, false, empty) ++ "\\t" ++ '
                  'current_working_copy ++ "\\t" ++ author.timestamp().utc().format("%s") ++ "\\t" ++ '
                  'json(description) ++ "\\n"')


def commit_index() -> list[dict] | None:
    """In one jj call, every change link_commits could stamp or list for any session: those that
    carry a session trailer and the mutable ancestors of @. A row's `empty` says the change is empty and has no
    description; a described change is never said to be empty. None without jj, or if the call fails."""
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

    sources = [[name, stat(p)] for name, p in [(transcript.name, transcript), *agy_transcript.subagent_files(transcript, sid)]]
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
    """The session that runs this command, as Antigravity, Codex, or Claude Code tells its tools. Antigravity and
    Codex first: a session started from a Claude Code session passes the Claude session's variables on to its
    commands."""
    return os.environ.get("ANTIGRAVITY_CONVERSATION_ID") or os.environ.get("CODEX_THREAD_ID") or os.environ.get("CLAUDE_CODE_SESSION_ID") or None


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


def commits_made_by(sid: str) -> set[str]:
    """Change IDs explicitly recorded as made by `sid` in `commits-made.jsonl` (`note_commit_made`).
    Used by `link_commits` so earlier mutable ancestors are stamped only with explicit producer evidence,
    never by author-date overlap alone."""
    try:
        rows = [json.loads(line) for line in (STATE / COMMITS_MADE).read_text().splitlines() if line.strip()]
    except (OSError, ValueError):
        return set()
    return {row["change"] for row in rows
            if isinstance(row, dict) and row.get("session") == sid and isinstance(row.get("change"), str) and row["change"]}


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
                 cache: LocalCache | None = None, *, prior=None, save=True, capture=None) -> tuple[str, dict, list[dict], list[tuple]]:
    """Snapshot one session's log (and subagent logs) and rewrite its manifest. Returns the session
    id, the manifest, the log's entries, and (agent, entries) of each subagent log."""
    sid = sid_of(transcript)
    old = load_manifest(sid) if prior is None else prior
    # A session that ran in another workspace keeps that workspace, which its log's paths name: rendered here, it is
    # rendered as its own workspace would render it.
    workspace = (old["workspace"] if old.get("workspace") and (prior is not None or not own_transcript(transcript))
                 else redact.string(str(REPO)))
    def snapshot(path, stream, known):
        result = capture(path, sid, stream, redact) if capture else redacted(path, sid, known, redact, stream, cache)
        return result if isinstance(result, tuple) else (result, store_log(sid, result))
    data, log = snapshot(transcript, sid, old.get("log", {}).get("sha256"))
    entries = log_entries(data)
    known_subagents = {s["agent"]: s["log"]["sha256"] for s in old.get("subagents", [])}
    subagents, subagent_entries = [], []
    for sub_name, sub in agy_transcript.subagent_files(transcript, sid):
        sub_data, sub_log = snapshot(sub, f"{sid}/{sub_name}", known_subagents.get(sub_name))
        sub_entries = log_entries(sub_data)
        s = summarize(sub_entries, workspace)
        subagents.append({"agent": sub_name, "models": s["models"], "stats": s["stats"],
                          "log": sub_log})
        subagent_entries.append((sub_name, sub_entries))
    m = {
        "schema": SCHEMA,
        "session_id": sid,
        "status": status,
        **summarize(entries, workspace),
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
    if save:
        save_manifest(sid, m)
    return sid, m, entries, subagent_entries


# --------------------------------------------------------------------------- jj

_describes = 0  # how many `jj describe` calls this process made: cmd_sync re-reads the commit index only after one


def jj(*args: str) -> subprocess.CompletedProcess:
    # Snapshotting must not skip files; the default limit for new files is 1 MiB.
    global _describes
    if args and args[0] == "describe":
        _describes += 1
    return repo_context.jj(REPO, JJ, *args)


@contextlib.contextmanager
def read_only_jj():
    """Give every nested helper the same no-snapshot jj, including helpers called from worker threads."""
    global jj
    original = jj
    jj = lambda *args: original(*args) if "--ignore-working-copy" in args else original("--ignore-working-copy", *args)
    try:
        yield
    finally:
        jj = original


def describe_count() -> int:
    return _describes


def workflow_jj(*args):
    # A release may enter or leave the no-snapshot scope after its services have been bound.
    return jj(*args)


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
    from sync_commands.trace import run as command
    return command(services(), args)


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
    """Stamp this session's trailer on the mutable change(s) it actually produced, then record every
    change that carries its trailer (mutable or not) in the manifest.

    A session stamps `@` (or `BESIDE["change"]` for `commit --only`) when it is the session running now
    (`current`), together with the manifest in its tree so trailer and binding always agree. Earlier
    mutable ancestors of that change are stamped only when explicit producer evidence in
    `commits-made.jsonl` (`note_commit_made`) records them for this session and they do not already carry
    a trailer for it — never by author-date overlap alone, which rewrote shared ancestors and caused
    sibling workspaces to inherit unbound trailers before receiving the manifest. Changes carrying the
    runtime trailer (llm-dlc/retired.md) and immutable changes are never touched. Historical trailers are
    still read into `m["commits"]` as before. When publishing, every change below `@` is about to be
    pushed unchanged, so its git SHA is recorded now rather than by a later commit.

    A `commit --only` makes its commit beside the working copy (BESIDE): that change stands where `@`
    does above, and `@` itself (which holds other sessions' files or a merge in progress) is stamped
    for nobody."""
    at = BESIDE["change"] if BESIDE else jj_commits("@")[0]["change_id"]
    sha = (m.get("log") or {}).get("sha256")
    explicit = commits_made_by(sid) if sha else set()
    if sha and (current or explicit):
        target = at if BESIDE else "@"
        if explicit:
            made = f'mutable() & ::{target} & ~(empty() & description(exact:""))'
            if BESIDE:
                made = f"({made}) ~ {BESIDE['working']}"
            if current:
                made = f"({made}) | {target}"
        else:
            made = f"mutable() & {target}"
        for c in jj_commits(made):
            is_at = current and c["change_id"] == at
            if not (is_at or c["change_id"] in explicit):
                continue
            if runtime_made(c["description"]):
                continue  # contributed from a released copy: no session here made it, whenever it is dated
            stamped = any(s_id == sid and s for s_id, s in session_trailers(c["description"]))
            if not is_at and stamped:
                continue
            new = set_trailer(c["description"], sid, sha)
            if new != c["description"]:
                jj("describe", "-r", c["change_id"], "-m", new)
    commits = []
    # jj lists children first; the manifest lists commits oldest first.
    for c in reversed(jj_commits(f'description(substring:"{TRAILER}: {sid}")')):
        shas = [s for s_id, s in TRAILER_RE.findall(c["description"]) if s_id == sid]
        description = without_home(c["description"])  # the trace copy; Git retains the original wording
        commits.append({"change_id": c["change_id"],
                        "commit_id": c["commit_id"] if c["immutable"] or (publishing and c["change_id"] != at) else None,
                        "immutable": c["immutable"],
                        "summary": commit_summary(description),
                        "body": commit_body(description),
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
        sha = path.name.split(".")[0]
        if sha not in keep and re.fullmatch(r"[0-9a-f]{64}", sha):
            # Another reachable tree can still name this snapshot. Only retire a
            # workspace copy after verifying a surviving host object.
            if not artifacts.off() and any(p.is_file() and artifacts.verified_trace(p, sha, meter=perf) is not None
                                           for p in artifacts.ordinary_log_paths(sha)):
                path.unlink()
    save_manifest(sid, m)


# --------------------------------------------------------------------------- summary and index

def notes_path(sid: str) -> Path:
    return trace_publisher.notes_path(services(), sid)


def summary_path(sid: str) -> Path:
    return trace_publisher.summary_path(services(), sid)


_when = trace_publisher._when


_clip = trace_publisher._clip


_escape_html = trace_publisher._escape_html


def _prompt_text(e: dict) -> str:
    return trace_publisher._prompt_text(services(), e)


def _turn_md(n: int, turn: list[dict], repo_prefix: str) -> str | None:
    return trace_publisher._turn_md(services(), n, turn, repo_prefix)


def render_summary(sid: str, m: dict, entries: list[dict], repo_prefix: str) -> None:
    return trace_publisher.render_summary(services(), sid, m, entries, repo_prefix)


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

RUN_HEADER = trace_publisher.RUN_HEADER
RUN_END = trace_publisher.RUN_END
RUN_CYCLE = trace_publisher.RUN_CYCLE
RUNS_BEGIN = trace_publisher.RUNS_BEGIN
RUNS_END = trace_publisher.RUNS_END


def runs_dir(sid: str) -> Path:
    return trace_publisher.runs_dir(services(), sid)


def run_copies(sid: str) -> list[Path]:
    return trace_publisher.run_copies(services(), sid)


def publishes_runs() -> bool:
    return trace_publisher.publishes_runs(services())


def run_records() -> list[tuple[Path, str | None]]:
    return trace_publisher.run_records(services())


redacted_record = trace_publisher.redacted_record


def publish_runs(redact: Redactor) -> None:
    return trace_publisher.publish_runs(services(), redact)  # a value of a review kind is a marker in the copy, as in a log


def run_notes(redact: Redactor | None = None) -> list[str]:
    return trace_publisher.run_notes(services(), redact)


run_line = trace_publisher.run_line


def runs_section(sid: str) -> str:
    return trace_publisher.runs_section(services(), sid)


def splice_runs(sid: str) -> bool:
    return trace_publisher.splice_runs(services(), sid)


INDEX_BEGIN = trace_publisher.INDEX_BEGIN
INDEX_END = trace_publisher.INDEX_END


def metrics_path(sid: str) -> Path:
    return trace_publisher.metrics_path(services(), sid)


def session_metrics(sid: str, m: dict, entries: list[dict], redact: Redactor,
                    subagents: list[tuple[str, list[dict]]] | None = None) -> str:
    return trace_publisher.session_metrics(services(), sid, m, entries, redact, subagents)


def whole_metrics(sid: str, m: dict, entries: list[dict], redact: Redactor,
                  subagents: list[tuple[str, list[dict]]] | None = None) -> dict:
    return trace_publisher.whole_metrics(services(), sid, m, entries, redact, subagents)


def metrics_files(manifests: dict[str, dict] | None = None) -> list[tuple[dict, dict]]:
    return trace_publisher.metrics_files(services(), manifests)


def render_rollup(manifests: dict[str, dict] | None = None, found: list[tuple[dict, dict]] | None = None) -> str:
    return trace_publisher.render_rollup(services(), manifests, found)


# The loops added up (loop_stats.py): which prompts of which session were a loop's, by the published
# run records, and what the verification jobs a cycle submitted came to. Paths by function, not by
# constant, so that a test that points TRACES and REPO elsewhere points these there too.

def loops_data_path() -> Path:
    return trace_publisher.loops_data_path(services())


def loops_page_path() -> Path:
    return trace_publisher.loops_page_path(services())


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
    return trace_publisher.render_loops(services(), manifests, found)


def loops_warnings() -> list[str]:
    return trace_publisher.loops_warnings(services())


def metrics_problems(sid: str, m: dict, data, redact: Redactor, checks: CheckCache | None = None,
                     logs: list[str | None] | None = None, rendered: bool = True, view=None, reader=None) -> tuple[list[str], list[str]]:
    return trace_publisher.metrics_problems(services(), sid, m, data, redact, checks, logs, rendered, view, reader=reader)


def promotion_watermark() -> list[tuple[str, str]]:
    """The row of the overview that says which promotion was on record when the page was rendered: the one that made
    the remote's `main` what this repository last saw it to be (promotion.latest). A page is rendered when it is
    asked for, not when `main` moves, and a promotion writes no page: a reader of `main` tells from this row that
    the page is of an earlier promotion, and that the logs a later one published are not counted as uploaded in it
    yet (`sync.py release render` brings it up). No row where the repository knows of no promotion."""
    try:
        import promotion  # llm-dlc/tools/promotion.py
        found = promotion.latest(services())
    except Exception:
        return []
    if not found or not found["record"].get("id"):
        return []
    return [("Rendered when `main` was", f"`{found['commit'][:12]}`, promotion `{found['record']['id']}`")]


def write_index() -> None:
    return trace_publisher.write_index(services())


_table = trace_publisher._table


_elapsed = trace_publisher._elapsed


_cached_share = trace_publisher._cached_share


def render_traces_readme(manifests: dict[str, dict] | None = None) -> str:
    return trace_publisher.render_traces_readme(services(), manifests)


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
    return served_logs.log_url(sid, sha, CDN_BASE)


def cdn_folder() -> Path | None:
    return trace_uploader.cdn_folder(STATE)


REHEARSAL_MARK = trace_uploader.REHEARSAL_MARK                 # a file in the folder a rehearsal made, which holds its stand-ins
REHEARSAL_CHECKOUT = trace_uploader.REHEARSAL_CHECKOUT  # a file in the .git of a rehearsal's clean clone, naming the rehearsal


def rehearsal_checkout() -> str | None:
    return trace_uploader.rehearsal_checkout(services())


def rehearsal_state() -> str | None:
    return trace_uploader.rehearsal_state(services())


def rehearsal_problem() -> str | None:
    return trace_uploader.rehearsal_problem(services())


def real_cdn(what: str) -> None:
    return trace_uploader.real_cdn(what, STATE)


def fetch_log(url: str) -> bytes:
    return trace_uploader.fetch_log(services(), url)


def remote_matches(url: str, sha: str) -> bool:
    return trace_uploader.remote_matches(services(), url, sha)


def served(url: str, sha: str) -> str:
    return trace_uploader.served(services(), url, sha)


class UploadRecord(trace_store.UploadRecord):
    def __init__(self, path: Path | None = None) -> None:
        super().__init__(path or UPLOADS, write=atomic_write)


def upload_jobs() -> tuple[int, int]:
    return trace_uploader.upload_jobs(client=R2Client)


class R2Client(trace_uploader.R2Client):
    @staticmethod
    def state_root() -> Path:
        return STATE


def put_log(key: str, path: Path) -> None:
    return trace_uploader.put_log(services(), key, path, client=R2Client)


def wrangler_get(key: str, dest: Path) -> subprocess.CompletedProcess:
    return trace_uploader.wrangler_get(services(), key, dest)


# What wrangler says of a key the bucket does not hold (R2's NoSuchKey). Any other failure is no answer.
WRANGLER_ABSENT = trace_uploader.WRANGLER_ABSENT


def wrangler_holds(key: str, path: Path) -> str:
    return trace_uploader.wrangler_holds(services(), key, path)


def wrangler_put(key: str, path: Path) -> subprocess.CompletedProcess:
    return trace_uploader.wrangler_put(services(), key, path)


def withdrawn_logs() -> set[tuple[str, str]]:
    """(session, log) of every log this machine has on record as withdrawn (promotion.py's publication facts): a log
    withheld in one workspace is then sent from none, whichever command asks and whatever its own manifest says."""
    import promotion
    return {(sid, digest.split(":", 1)[1]) for (sid, digest), fact in promotion.publications(services()).items()
            if fact.get("disposition") == "withdrawn"}


UploadStopped = trace_uploader.UploadStopped


class Uploader(trace_uploader.Uploader):
    def __init__(self, redact: Redactor, scans: ScanCache | None = None, checks: CheckCache | None = None,
                     record: UploadRecord | None = None, puts: int = 1, where=None, place=None) -> None:
        super().__init__(services(), redact, scans, checks, record, puts, where, place)


def upload_log(sid: str, sha: str, redact: Redactor) -> str:
    return trace_uploader.upload_log(services(), sid, sha, redact)


def cmd_upload(include_at: bool = False, full: bool = False) -> int:
    """Upload every log a commit points at (and subagent logs), then record the URLs: each in its
    manifest as soon as the CDN serves it, so an interrupted push keeps what it verified."""
    from sync_commands.upload import run as command
    return command(services(), include_at, full)


def cloudflare(method: str, path: str, token: str, body: dict | None = None) -> dict:
    return trace_uploader.cloudflare(method, path, token, body, guard=real_cdn)


def delete_log(sid: str, sha: str) -> None:
    trace_uploader.delete_log(services(), sid, sha, client=R2Client)


def purge_url(url: str) -> None:
    return trace_uploader.purge_url(url, request=cloudflare)


def withdrawal_occurrence(sid: str, sha: str) -> str:
    return trace_uploader.withdrawal_occurrence(services(), sid, sha)


def cmd_unpublish(args: list[str]) -> int:
    """Take one log off the CDN: delete the R2 object, purge the edge caches, forget the URL.
    With --reason, require a verified restore first and record the reason and occurrence in the manifest.
    The local snapshot stays in place."""
    from sync_commands.unpublish import run as command
    return command(services(), args)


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
# published or asked for: by `sync.py release render`, by `sync.py push`, and on demand by `sync.py sync`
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
    from sync_commands.langfuse import run as command
    return command(services(), args)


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
    if codex_rollout.is_rollout(transcript) or agy_transcript.is_agy_transcript(transcript):
        # A Codex or agy log is read whole: a line means what it means only among the others (which response an item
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
    from sync_commands.hook import run as command
    return command(services())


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
    from sync_commands.hook_commit import run as command
    return command(services())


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
    from sync_commands.sync import run as command
    return command(services(), args, publishing, redact, render)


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
    promotion.record_decisions(services(), decided, scans.store.scanner[:16] if scans.store else scans.fingerprint[:16])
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
            fresh = []
            for sha, path in todo:
                dest = archive.object_path("ordinary", sha, "gzip")
                row = archive.db.execute("SELECT 1 FROM objects WHERE access='ordinary' AND digest=? AND encoding='gzip'", (sha,)).fetchone()
                if row and dest.is_file() and artifacts.verified_trace(dest, sha, meter=perf) is not None:
                    continue
                fresh.append((sha, path))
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
    return trace_publisher.refresh_metrics(services(), here, redact, states)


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
    from sync_commands.events import run as command
    return command(services(), args)


def render_elsewhere(here: set[str], redact: Redactor, states: LocalCache) -> int:
    return trace_publisher.render_elsewhere(services(), here, redact, states)


def transcripts_of(p: Path) -> list[tuple[str, Path]]:
    """A session's transcript and its subagents', each with its key in the transcript cache."""
    sid = sid_of(p)
    return [(sid, p)] + [(f"{sid}/{name}", s) for name, s in agy_transcript.subagent_files(p, sid)]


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
    from sync_commands.scan import run as command
    return command(services(), args)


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
                yield sid, sid, actual, data if data is not None else (lambda gz=gz: gz() if callable(gz) else decompress(gz)), size
        for path in (summary_path(sid), manifest_path(sid), metrics_path(sid), notes_path(sid), *run_copies(sid)):
            if path.exists():
                yield sid, None, sha256(content := path.read_bytes()), content, len(content)


def open_findings(redact: Redactor, everything: bool = False, values: bool = False,
                  full: bool = False) -> dict[str, dict]:
    return decisions_store.open_findings(redact, everything, values, full, preview_caches=preview_caches, scan_targets=scan_targets,
                                         save_previewed=save_previewed, load_findings_cache=load_findings_cache,
                                         scanned_findings=scanned_findings, remember_findings=remember_findings)


def scanned_findings(redact: Redactor, everything: bool = False) -> dict[str, dict]:
    return decisions_store.scanned_findings(redact, everything, scan_targets=scan_targets, load_findings_cache=load_findings_cache,
                                            remember_findings=remember_findings)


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


def shown_mask(row: dict) -> str:
    return decisions_store.shown_mask(row, person_at_terminal=person_at_terminal)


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
    return decisions_store.person_at_terminal(in_agent_session=in_agent_session)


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
    state.update(delegation.fingerprint(services()))  # the watcher's record, and whether it counts
    doc = load_decided()
    if state.hexdigest() in _in_order() or state.hexdigest() in doc.get("in order", []):
        return {}
    watcher = delegation.recorded(services())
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
    from sync_commands.decisions import run as command
    return command(services(), args)


def delegation_errors():
    import delegation
    return delegation.problems(services())


def decision_problems(rev: str | None = None) -> list[str]:
    return decisions_store.decision_problems(rev, delegation_errors(), ALLOWLIST.name, unrecorded_decisions=unrecorded_decisions)


def save_reviewed(findings: dict[str, dict]) -> None:
    return decisions_store.save_reviewed(findings, REVIEWED)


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
    from sync_commands.stamp import run as command
    return command(services(), args)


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
    from sync_commands.review import run as command
    return command(services(), args)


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
    return decisions_store.allowlist_ids(path or ALLOWLIST)


def save_allowlist(entries: dict[str, dict], ids=..., path: Path | None = None) -> None:
    return decisions_store.save_allowlist(entries, ids, path or ALLOWLIST)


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
    from sync_commands.allow import run as command
    return command(services(), args)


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
    return decisions_store.commit_allowlist(chosen, who, how, verb, ALLOWLIST, REPO, commit_allowlist_file=commit_allowlist_file)


def commit_allowlist_file(summary: str, body: str) -> int:
    return decisions_store.commit_allowlist_file(summary, body, str(ALLOWLIST.relative_to(REPO)),
                                                  uncommitted_work=uncommitted_work, jj_commits=jj_commits, cmd_commit=cmd_commit, jj=jj)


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


def sync_beside(made: dict):
    """Stamp the change made by commit --only while cmd_sync runs its nested trace operations."""
    global BESIDE
    BESIDE = made
    try:
        return cmd_sync([], render=False)
    finally:
        BESIDE = None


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
    from sync_commands.commit import run as command
    return command(services(), args)


def uncommitted_work() -> list[str]:
    """Paths changed in @ that the trace tools did not write."""
    return [p for p in jj("diff", "--name-only").stdout.splitlines() if not trace_owned(p)]


RECORD_MESSAGE = ("Record session traces\n\nBrings the published traces up to this point: conversation that came "
                  "after a session's last commit, and sessions with no commit of their own.")


def cmd_push(args: list[str]) -> int:
    """Publish everything and leave the repo clean. Whatever the trace tools have to say goes into
    one last commit, which needs no follow-up: nothing is written after the push."""
    from sync_commands.push import run as command
    return command(services(), args)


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
    return trace_publisher.publish(services(), args, step)


def push_revisions(args: list[str]) -> str:
    """A revset of the commits `jj git push ARGS` would move bookmarks to: the bookmarks, revisions
    and changes it names, all bookmarks for --all, and otherwise every bookmark not already among
    the remote ones' ancestors (more than jj pushes by default, never less)."""
    picked, rest = [], iter(args)
    bookmark_flags = ("--bookmark", "--branch", "-b")
    revision_flags = ("--revision", "--revisions", "-r", "--change", "-c")
    for a in rest:
        flag, eq, value = a.partition("=")
        if not eq and (flag in bookmark_flags or flag in revision_flags):
            value = next(rest, "")
        if flag in bookmark_flags:
            kind, colon, name = value.partition(":")
            picked.append(f"bookmarks({kind}:{json.dumps(name)})" if colon and kind.isalpha()
                          else f"bookmarks(exact:{json.dumps(value)})")
        elif flag in revision_flags:
            picked.append(f"({value})")
        elif a == "--all":
            picked.append("bookmarks()")
    return " | ".join(picked) if picked else "bookmarks() ~ ::remote_bookmarks()"


# The commits whose logs an earlier push published: the ancestors of the remote's bookmarks, less those that are on
# `develop` alone. A checkpoint publishes code and never a log (checkpoint.py), so a commit that is on the remote's
# develop and not on its main still has to have its logs uploaded before main may hold it.
ONLY_ON_DEVELOP = "(::remote_bookmarks(exact:develop) ~ ::trunk())"
LOGS_PUBLISHED = f"(::remote_bookmarks() ~ {ONLY_ON_DEVELOP})"


def checked_files(manifests: dict[str, dict]) -> dict[str, Path]:
    """The tracked files that `check` reads and scans, by repo path: what a push may publish."""
    paths = [INDEX, TRACES_README, METRICS_ROLLUP, loops_data_path(), loops_page_path(), REVIEWED, ALLOWLIST]
    for sid in manifests:
        paths += [manifest_path(sid), summary_path(sid), metrics_path(sid), notes_path(sid), *run_copies(sid)]
    return {str(p.relative_to(REPO)): p for p in paths if p.exists()}


def publication_gate(revset: str) -> list[str]:
    return trace_publisher.publication_gate(services(), revset)


def session_check_key(sid, manifest, reader, policy, view):
    """Identity of the checked manifest, generated files, effective policy and available bytes."""
    files = [manifest_path(sid), metrics_path(sid), summary_path(sid), notes_path(sid), *view.run_files(runs_dir(sid))]
    contents = [[p.name, view.identity(p)] for p in files]
    objects = []
    for sha in manifest.get("logs") or {}:
        if reader.blocked(sid, sha, manifest["logs"]):
            objects.append("closed")
            continue
        local, *host = reader.paths(sid, sha)
        # A workspace may also have its own verified encoding. If the checker will
        # read the host object, the verdict transfers to a workspace without that copy.
        if host and host[-1].is_file():
            host = [host[-1]]  # the retained inode is independent of links to the legacy spool
        paths = host if any(p.is_file() for p in host) and reader.sound_local(local, sha) else [local, *host]
        for path in paths:
            try:
                st = path.lstat()
                objects.append([str(path), st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns])
            except FileNotFoundError:
                continue
    dependencies = json.dumps([policy, sid, manifest, contents, objects], sort_keys=True).encode()
    return f"session:{sid}:" + sha256(dependencies)


def check_sessions(manifests: dict[str, dict], redact: Redactor, remote: bool,
                   scans: ScanCache | None = None, checks: CheckCache | None = None, rendered: bool = True, view=None, bound=None, *, inputs_only=False):
    """Reuse a session verdict only for its checked inputs and the objects still in custody."""
    bound = bound or services()
    for counter in (redactor.WORKSPACE_VERIFICATIONS, redactor.WORKSPACE_INFLATED, "archive snapshot byte verifications"):
        perf.count(counter, 0)
    scans = scans or bound.state.ScanCache(redact, path=None)
    checks = checks or bound.state.CheckCache(redact, path=None)
    reader = bound.traces.trace_reader(checks, scans, bound=bound)
    view = view or bound.traces.session_files()
    errors, warnings, notes, left_out = [], [], [], 0
    use_receipts = checks.path is not None and not remote
    if use_receipts:
        verdicts = trace_store.SessionChecks(checks.path.parent / "session-verdicts", bound.state.atomic_write)
        policy = sha256(json.dumps([bound.state.tools_digest(), artifacts.LOADED_CODE, checks.byte_cache.fingerprint,
                                    checks.fingerprint, redact.reviewed, redact.marking,
                                    bound.traces.PRICING.read_text(), rendered, inputs_only], sort_keys=True).encode())
    from writer_checks import prepared_cuts
    pending = prepared_cuts(bound) if not (rendered or remote or getattr(view, "blobs", None) is not None) else {}
    for sid, manifest in manifests.items():
        perf.count("trace manifests examined")
        if manifest.get("session_id", sid) != sid:
            errors.append(f"{sid}: manifest belongs to another session")
            continue
        try:
            key = session_check_key(sid, manifest, reader, policy, view) if use_receipts and sid not in pending else None
        except (TraceInputError, OSError) as exc:
            errors.append(f"{sid}: trace input lookup failed: {exc}")
            continue
        previous = verdicts.get(key) if key and checks.trusted else None
        if isinstance(previous, list) and len(previous) == 6 and reader.peer_evidence_available(sid, previous[5]):
            perf.count("trace session checks reused")
            ws, ns, skipped, left, decisions, _ = previous
            scans.decided.update({(sid, sha): state for sha, state in decisions.items()})
            warnings.extend(ws)
            notes.extend(ns)
            redact.skipped.update(skipped)
            left_out += left
            continue
        skipped = redact.skipped.copy()
        try:
            es, ws, ns, left = _check_session(sid, manifest, redact, remote, scans, checks, rendered, reader, view,
                                              pending.get(sid), inputs_only=inputs_only)
        except (ValueError, OSError, EOFError, zlib.error) as exc:
            errors.append(f"{sid}: trace check failed: {exc}")
            continue
        errors.extend(es)
        warnings.extend(ws)
        notes.extend(ns)
        left_out += left
        if not key or es or reader.archive is None or sid in reader.peer_reads:
            continue
        try:
            stable = key == session_check_key(sid, manifest, reader, policy, view)
        except (TraceInputError, OSError) as exc:
            errors.append(f"{sid}: trace input recheck failed: {exc}")
            continue
        peers = reader.audit_peers.get(sid, {})
        if stable and reader.peer_evidence_available(sid, peers):
            decisions = {sha: scans.decided[sid, sha] for sha in manifest.get("logs", {}) if (sid, sha) in scans.decided}
            verdicts.put(key, [ws, ns, dict(redact.skipped - skipped), left, decisions, peers])
    return errors, warnings, notes, left_out


def _check_session(sid, m, redact, remote, scans, checks, rendered, reader, view, prepared=None, *, inputs_only=False):
    from writer_checks import verified_cut
    errors, warnings, notes, left_out = [], [], [], 0
    if m.get("schema") != SCHEMA:
        errors.append(f"{sid}: unknown schema {m.get('schema')}")
        return errors, warnings, notes, left_out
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
    pointed = {digest for c in m.get("commits", []) for digest in commit_logs(c)}
    metric_inputs = {current_sha, *(s["log"]["sha256"] for s in m.get("subagents", []))}
    known_prefixes = checks.get("prefixes:" + current_sha) or {}
    missing_prefixes = {sha for sha in pointed - {current_sha}
                        if known_prefixes.get(str(logs.get(sha, {}).get("bytes"))) != sha}
    pending_projection = False
    for sha, info in logs.items():
        url = info.get("url")
        if url and url != log_url(sid, sha):
            errors.append(f"{sid}: URL of log {sha[:12]} does not match its sha256: {url}")
            continue
        if reader.blocked(sid, sha, logs):
            if not re.fullmatch(r"[0-9a-f]{64}", str(sha)):
                errors.append(f"{sid}: invalid log digest {sha!r}")
            elif (again := published_as(logs, sha))[0] not in (None, sha):
                notes.append(f"{sid}: log {sha[:12]} was sealed again before its upload and is published as {again[0][:12]}")
            elif info.get("withdrawn") or (sid, sha) in reader.withdrawn:
                notes.append(f"{sid}: log {sha[:12]} was withdrawn")
            else:
                errors.append(f"{sid}: trace check cannot read closed log {sha}")
            continue
        if url and remote and not remote_matches(url, sha):
            errors.append(f"{sid}: CDN does not serve log {sha[:12]} at {url}")
        # A previously verified prefix binds the length and digest to the current
        # snapshot. Otherwise both inputs have to be available to recompute it.
        required = (not url or (rendered and sha in metric_inputs) or sha in missing_prefixes
                    or (sha == current_sha and bool(missing_prefixes)))
        if prepared and sha in prepared and not url:
            if info != prepared[sha]:
                errors.append(f"{sid}: prepared cut binding changed for {sha}")
                continue
            data = verified_cut(sid, sha, info)
            stored = (sha256(data), len(data), data, lambda data=data: data)
            notes.append(f"{sid}: verified prepared cut {sha[:12]} awaits canonical admission")
            pending_projection |= sha == current_sha
            path = None
        else:
            try:
                path = reader.resolve(sid, sha, logs, "trace check", required=required)
            except TraceInputError as exc:
                errors.append(str(exc))
                continue
            try:
                if path in reader.verified:
                    actual, size = reader.verified[path]
                    stored = (actual, size, None, lambda sha=sha: reader.read(sid, sha, logs, "trace content")[0])
                else:
                    stored = checks.for_check(path) if path else None
            except (OSError, EOFError, zlib.error):
                errors.append(f"{sid}: trace check cannot verify log {sha}")
                continue
        if stored is None:
            if url and sha in pointed and isinstance(info.get("bytes"), int):
                verified[sha] = info["bytes"]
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
        if path is not None and older_than_stamp(path):
            left_out += 1
            continue
        # by what it holds, not by its name; decompressed only if it is scanned
        found = scans.hits(sid, actual, data if data is not None else (lambda gz=gz: gz() if callable(gz) else decompress(gz)), size)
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
    if not inputs_only and not pending_projection and view.identity(summary_path(sid)) is None:
        errors.append(f"{sid}: summary.md is missing (run: python3 llm-dlc/tools/sync.py sync {sid})")
    checked_files = [manifest_path(sid), notes_path(sid)]
    if not inputs_only:
        checked_files.extend((summary_path(sid), metrics_path(sid)))
    for path in checked_files:
        if (content := view.read(path)) is not None and (leaks := redact.cached_leaks(scans.hits(None, sha256(content), content))):
            errors.append(f"{sid}: unredacted {leaks} in {path.relative_to(REPO)}")
    for path in view.run_files(runs_dir(sid)):  # a loop's record, redacted: like a log not yet published
        found = scans.hits(None, sha256(content := view.read(path)), content)
        if leaks := redact.cached_leaks(found):
            errors.append(f"{sid}: unredacted {leaks} in {path.relative_to(REPO)}")
        warnings += [f"{sid}: {path.relative_to(REPO)}: {w}" for w in redact.cached_review(found)]
    def content() -> bytes:
        """The current log, decompressed once and only if something needs it."""
        if not loaded:
            loaded.append(current_gz() if callable(current_gz) else decompress(current_gz))
        return loaded[0]

    present = current_gz is not None
    # The inputs of the metrics by content: known only when every log they read was verified here.
    inputs = [actual_of.get(current_sha)] + [actual_of.get(s["log"]["sha256"]) if s["log"]["sha256"] in logs
                                             else "unverified" for s in m.get("subagents", [])]
    if not inputs_only and not (pending_projection and view.identity(metrics_path(sid)) is None):
        with perf.phase("metrics"):
            found_errors, found_warnings = metrics_problems(
                sid, m, content if present else None, redact, checks,
                inputs if current_gz is not None and "unverified" not in inputs else None,
                rendered, view=view, reader=reader)
        errors += found_errors
        warnings += found_warnings
    # Logs are append-only: every log a commit points at should be a prefix of the current one.
    # A verified log is one when the current log's first as many bytes have its hash.
    pointed = {sha for c in m.get("commits", []) for sha in commit_logs(c)}
    lengths = {verified[sha] for sha in pointed if sha in verified}
    if current_gz is not None:
        digests = checks.prefix_digests(actual_of[current_sha], content, lengths)
    else:
        digests = {}
    rewritten = {sha for sha in pointed if present and sha in verified and verified[sha] and digests.get(verified[sha]) != sha}
    rewritten.update(sha for sha in pointed if sha in actual_of and actual_of[sha] != sha)
    if rewritten:
        notes.append(f"{sid}: {len(rewritten)} older log(s) are not a prefix of the current log, "
                     f"as after a redaction policy change")
    if accepted:
        notes.append(f"{sid}: {accepted} published log(s) have findings that were reviewed and accepted")
    return errors, warnings, notes, left_out


def check_trailers(manifests: dict[str, dict], full: bool = False, revision: str = "@",
                   *, strict_elsewhere: bool = True) -> tuple[list, list]:
    """(errors, notes) for every commit with a trace trailer in the history of @: its session and log
    are known, and the manifest committed with it names the same log. Commits only another workspace's
    line holds are left to that workspace's own check (each `commit` runs one), and to this one once
    they are merged: until then their manifests are not in this tree, so every one would be reported
    missing (a feature loop's streams, each in its own workspace, made 26 such false errors at once).
    A sibling can identify the owner of a missing binding. With `strict_elsewhere=True` (the default,
    used by integration/landing `--trace-inputs`, `--rendered`, `--full`, and `push`), the reachable
    tree must list the log. With `strict_elsewhere=False` (ordinary side-workspace `commit` / `check`),
    a shared ancestor stamped by another workspace whose working copy lists the log (and not lost in a
    merge) is reported as a note so workers do not fail commits or run bulk `adopt-logs`."""
    errors, notes = [], []
    if not has_jj():
        return errors, notes
    if revision == "@":
        tip, = jj_commits("@", must=True)
        revision = tip["commit_id"]
    paths = lambda sid: (str(manifest_path(sid).relative_to(REPO)), *(f"{d}/{sid}/manifest.json" for d in LEGACY_TRACES))
    # A commit that is immutable was read once and is not read again: what its trailers say and which log the manifest
    # in its tree names never change (TrailerCursor). Only what `@` gained since, and the mutable commits, are asked.
    cursor = TrailerCursor(trusted=not (full or full_audit([])))
    below = " | ".join(cursor.heads)
    if below:
        moved = jj("log", "--no-graph", "-r", f"({below}) ~ (::{revision} & immutable())", "-T", 'commit_id ++ "\n"')
        if moved.returncode or moved.stdout.strip():  # another line, or a commit that is no longer published: read it all again
            cursor.reset()
            below = ""
    fresh = jj_commits(f'(::{revision} ~ ::({below})) & description(substring:"{TRAILER}:")' if below
                       else f'::{revision} & description(substring:"{TRAILER}:")', must=True)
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
    cursor.advance([c for c in traced if c["immutable"]], revision)
    traced += known
    unlisted = {(sid, sha) for c in traced for sid, sha, _, _ in c["trailers"]
                if sha and (sid not in manifests or sha not in manifests[sid].get("logs", {}))}
    # A manifest or single digest that was previously bound (in the commit's own tree or a parent of
    # `revision`) and disappeared is always a lost binding, never inherited lag — even if another workspace
    # still lists it.
    lost: set[tuple[str, str, str]] = set()
    need_commit_logs: list[tuple[str, str]] = []
    for c in traced:
        for sid, sha, had, in_tree in c["trailers"]:
            if not sha or (sid, sha) not in unlisted:
                continue
            if (sid not in manifests and had) or in_tree == sha:
                lost.add((c["commit_id"], sid, sha))
            elif had:
                need_commit_logs.append((c["commit_id"], sid))
    def listed_logs(data: bytes) -> frozenset:
        try:
            return frozenset(json.loads(data).get("logs") or {})
        except (ValueError, AttributeError, TypeError):
            return frozenset()
    if need_commit_logs:
        commit_manifests = tree_files(
            [(cid, path) for cid, sid in set(need_commit_logs) for path in paths(sid)],
            reduce=listed_logs,
        )
        for c in traced:
            for sid, sha, had, _ in c["trailers"]:
                if sha and had and (sid, sha) in unlisted and (c["commit_id"], sid, sha) not in lost:
                    if any(sha in (commit_manifests.get((c["commit_id"], path)) or ()) for path in paths(sid)):
                        lost.add((c["commit_id"], sid, sha))
    if unlisted:
        parents_r = jj("log", "--ignore-working-copy", "--no-graph", "-r", f"parents({revision})", "-T", 'commit_id ++ "\n"')
        parent_ids = parents_r.stdout.split() if parents_r.returncode == 0 else []
        if parent_ids:
            parent_sids = {sid for sid, _ in unlisted}
            parent_manifests = tree_files(
                [(pid, path) for pid in parent_ids for sid in parent_sids for path in paths(sid)],
                reduce=listed_logs,
            )
            parent_bound = {(sid, sha) for pid in parent_ids for sid, sha in unlisted
                            if any(sha in (parent_manifests.get((pid, path)) or ()) for path in paths(sid))}
            for c in traced:
                for sid, sha, _, _ in c["trailers"]:
                    if sha and (sid, sha) in parent_bound:
                        lost.add((c["commit_id"], sid, sha))
    elsewhere, ambiguous = listed_elsewhere(unlisted, paths) if unlisted else ({}, {})
    # Establish inherited lag only when the commit is a shared ancestor of the specific producer revision
    # (not a local change introduced here). Strict callers always emit errors and skip this lookup.
    shared_with: dict[str, set[str]] = {}
    if not strict_elsewhere and elsewhere:
        for producer_rev in {rev for _, rev in elsewhere.values()}:
            r = jj("log", "--ignore-working-copy", "--no-graph",
                   "-r", f"::({revision}) & ::({producer_rev})", "-T", 'commit_id ++ "\n"')
            shared_with[producer_rev] = set(r.stdout.split()) if r.returncode == 0 else set()
    for c in traced:
        for sid, sha, _, in_tree in c["trailers"]:
            where = f"change {c['change_id'][:12]}"
            if not sha:
                notes.append(f"{where}: legacy trailer without sha256 for {sid}")
            elif (c["commit_id"], sid, sha) in lost:
                if sid not in manifests:
                    errors.append(f"{where}: session {sid} has no manifest")
                else:
                    errors.append(f"{where}: points at log {sha[:12]} that the manifest does not list")
            elif (sid, sha) in elsewhere:
                ws, rev = elsewhere[sid, sha]
                if not strict_elsewhere and c["commit_id"] != revision and c["commit_id"] in shared_with.get(rev, ()):
                    notes.append(
                        f"{where}: points at log {sha[:12]} of {sid}, which "
                        + ("this tree's manifest predates" if sid in manifests else "this tree has no manifest of")
                        + f": workspace {ws}'s copy of it lists the log at rev {rev[:12]}, and a merge brings that "
                        f"here; land {ws}'s manifest and recheck (do not run adopt-logs)"
                    )
                elif strict_elsewhere:
                    errors.append(
                        f"{where}: points at log {sha[:12]} of {sid}, which "
                        + ("this tree's manifest predates" if sid in manifests else "this tree has no manifest of")
                        + f": workspace {ws}'s copy of it lists the log at rev {rev[:12]}, and a merge brings that "
                        f"here; land {ws}'s manifest and recheck (do not run adopt-logs)"
                    )
                else:
                    errors.append(
                        f"{where}: introduces unbound trailer for log {sha[:12]} of {sid}, which "
                        + ("this tree's manifest does not list" if sid in manifests else "this tree has no manifest of")
                        + f" (not inherited from workspace {ws} at rev {rev[:12]}; bind it in this tree's manifest)"
                    )
            elif (sid, sha) in ambiguous:
                who = ", ".join(f"{name} ({rev[:12]})" for rev, name in ambiguous[sid, sha])
                errors.append(
                    f"{where}: points at log {sha[:12]} of {sid}, which "
                    + ("this tree's manifest predates" if sid in manifests else "this tree has no manifest of")
                    + f", and its producer origin is ambiguous across workspaces: {who}"
                )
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
    immutable, and a mutable commit is never recorded. The record is kept by the shared Git directory and the version of
    what it records (CURSOR_VERSION: bump it when a trailer or a manifest is read another way); it is dropped, and
    everything read again, when one of its heads is no longer an immutable ancestor of `@` (another line was checked
    out, history was rewritten, a remote bookmark went away), and it is not read at all under --full or
    LLM_TRACES_FULL=1. Until 2026-12-03 it was kept by the digest of the tools, so every commit that changed
    sync.py, metrics.py or codex_rollout.py read every traced commit of the history again, which is minutes, and by
    then more memory than a run has (tree_files)."""

    def __init__(self, trusted: bool = True) -> None:
        common = git_objects.git(REPO, "rev-parse", "--path-format=absolute", "--git-common-dir")
        repo = common.stdout.decode().strip() if common.returncode == 0 else str(REPO.resolve())
        def cursor_for(location):
            key = hashlib.sha256(f"{location}\0cursor/{CURSOR_VERSION}".encode()).hexdigest()[:16]
            return STATE / "trailer-cursors" / f"{key}.json"
        self.path = cursor_for(repo)
        # The previous format keyed the same facts by checkout. Import a donor
        # cursor only under the same version and normal immutable-ancestry check.
        mine = {}
        if trusted:
            for candidate in (self.path, cursor_for(REPO.resolve()), cursor_for(Path(repo).parent)):
                try:
                    mine = json.loads(candidate.read_text())
                    break
                except (OSError, ValueError):
                    continue
        mine = mine if isinstance(mine, dict) else {}
        self.heads: list[str] = list(mine.get("heads") or [])
        self.commits: dict[str, dict] = dict(mine.get("commits") or {})

    def reset(self) -> None:
        self.heads, self.commits = [], {}
        perf.count("trailer cursor dropped")

    def advance(self, read: list[dict], revision: str) -> None:
        """Take in the immutable commits just read (newest first, as jj lists them) and the immutable heads of `@`."""
        heads = jj("log", "--no-graph", "-r", f"heads(immutable() & ::{revision})", "-T", 'commit_id ++ "\n"')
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


def listed_elsewhere(wanted: set[tuple[str, str]], paths) -> tuple[dict[tuple[str, str], tuple[str, str]], dict[tuple[str, str], list[tuple[str, str]]]]:
    """Of the (session, log) pairs in `wanted`, find other workspaces whose recorded working-copy commit
    lists the log, without snapshotting any working copy.

    Returns `(resolved, ambiguous)`:
    - `resolved[(sid, sha)] = (workspace_name, commit_id)` when a single producer revision is established
      (unique holder, `default`, same commit, or unique earliest root among non-default holders).
    - `ambiguous[(sid, sha)] = [(commit_id, workspace_name), ...]` when multiple divergent non-default
      workspaces list the log."""
    r = jj("log", "--ignore-working-copy", "--no-graph", "-r", "working_copies() ~ @",
           "-T", 'commit_id ++ "\t" ++ working_copies ++ "\n"')
    if r.returncode:
        return {}, {}
    others = [(commit, name.removesuffix("@"))
              for line in r.stdout.splitlines()
              if len((parts := line.split("\t"))) == 2 and (commit := parts[0]) and (names := parts[1]).strip()
              for name in names.split()]
    if not others:
        return {}, {}
    sessions = {sid for sid, _ in wanted}
    def listed(data: bytes) -> frozenset:
        try:
            return frozenset(json.loads(data).get("logs") or {})
        except (ValueError, AttributeError, TypeError):
            return frozenset()
    commits = list(dict.fromkeys(commit for commit, _ in others))
    files = tree_files([(commit, path) for commit in commits for sid in sessions for path in paths(sid)], reduce=listed)
    holders: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for commit, name in sorted(set(others), key=lambda item: (item[1] != "default", item[1], item[0])):
        for sid, sha in wanted:
            if any(sha in (files.get((commit, path)) or ()) for path in paths(sid)):
                holders.setdefault((sid, sha), []).append((commit, name))
    resolved: dict[tuple[str, str], tuple[str, str]] = {}
    ambiguous: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for key, group in holders.items():
        if len(group) == 1 or group[0][1] == "default":
            resolved[key] = (group[0][1], group[0][0])
            continue
        distinct_commits = sorted({commit for commit, _ in group})
        if len(distinct_commits) == 1:
            resolved[key] = (group[0][1], group[0][0])
            continue
        roots_r = jj("log", "--ignore-working-copy", "--no-graph",
                     "-r", f"roots({' | '.join(distinct_commits)})", "-T", 'commit_id ++ "\n"')
        roots = set(roots_r.stdout.split()) if roots_r.returncode == 0 else set()
        root_holders = [(commit, name) for commit, name in group if commit in roots]
        if len(roots) == 1 and len(root_holders) == 1:
            resolved[key] = (root_holders[0][1], root_holders[0][0])
        else:
            ambiguous[key] = group
    return resolved, ambiguous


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
    the sandbox, and the automatic reviewer refused).

    One call lists the names with their folders (`root`, empty when jj has none recorded). Asking for each folder in
    a call of its own, as this did, took half a second for this repository's three dozen workspaces where the one
    call takes 30 ms. A jj whose listing cannot name the folder refuses the template, and only then is each asked."""
    listed = jj("--ignore-working-copy", "workspace", "list", "-T", 'name ++ "\\0" ++ root ++ "\\0"')
    if listed.returncode == 0:
        fields = listed.stdout.split("\0")
        folders = [folder.strip() for name, folder in zip(fields[::2], fields[1::2]) if name and not re.search(r"\s", name)]
    else:
        named = jj("--ignore-working-copy", "workspace", "list", "-T", 'name ++ "\\n"')
        folders = []
        for name in (named.stdout.split() if named.returncode == 0 else []):
            r = jj("--ignore-working-copy", "workspace", "root", "--name", name)
            folders.append(r.stdout.strip() if r.returncode == 0 else "")
    here = REPO.resolve()
    return [Path(folder) for folder in folders if folder and Path(folder).resolve() != here]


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


def adoption(remote: bool = True, *, materialize: bool = False, sessions: set[str] | None = None,
             digests: set[str] | None = None) -> dict:
    """Every log this tree's manifests name (or only `sessions`/`digests` when scoped), with a checked answer
    for each full digest, and every trace line of the commits not yet published whose log no manifest here lists.
    One answer a log:

      present    stored here, and its content is that of its name
      archived   verified in this machine's shared private archive custody (spool or retained), without copying
                 bytes into this workspace (default when `materialize=False`)
      adopted    materialized into this workspace (with `--session SID`, `--digest SHA`, `--materialize`, or
                 when no host archive is active) and checked against its digest
      public     not stored here; published at its URL (or superseded by a published resealed copy)
      resealed   superseded by a newer resealed digest in this manifest and never materialized locally
      withdrawn  withdrawn from publication: nothing to store and never materialized locally
      missing    no verified copy in any of those places: the bytes are what is missing

    A file here whose content is not that of its name is never kept as the log: it is set aside beside it
    (`.damaged`) and the log is looked for again. Explicitly requesting a withdrawn, resealed, or closed digest
    via `digests` refuses materialization and reports the refusal. A trace line whose log no manifest lists is a
    missing *binding*, whatever bytes exist: `unbound` names the commit, and the workspaces whose manifests do
    list the digest or that hold a verified copy, so its owner is known. Nothing already stored and sound is
    touched."""
    manifests, redact = all_manifests(), Redactor()
    selected = {sid: manifests[sid] for sid in sorted(sessions) if sid in manifests} if sessions is not None else manifests
    checks = CheckCache(redact, STATE / CHECK_CACHE.name, trusted=not full_audit([]))
    out = {"schema": ADOPTION_SCHEMA, "workspace": str(REPO), "logs": [], "unbound": [],
           "counts": {"present": 0, "archived": 0, "adopted": 0, "public": 0, "resealed": 0, "withdrawn": 0, "missing": 0, "damaged": 0}}
    if sessions is not None:
        out["sessions"] = sorted(selected)
    if digests is not None:
        out["digests"] = sorted(digests)
    sources = LogSources(remote)
    withdrawn = withdrawn_logs()
    for sid, m in selected.items():
        logs_map = m.get("logs") or {}
        for sha, info in logs_map.items():
            if digests is not None and sha not in digests:
                continue
            row, dest = {"session": sid, "sha256": sha}, log_path(sid, sha)
            if not re.fullmatch(r"[0-9a-f]{64}", str(sha)):
                # A name that is not a digest names no log, and as a path it could lead to any file: a manifest merged
                # from another line with `../../other-session/logs/...` for a key had that sound log set aside as damaged.
                row["state"], row["invalid"] = "missing", True
            elif info.get("withdrawn") or (sid, sha) in withdrawn:
                row["state"] = "withdrawn"
                if digests is not None:
                    row["refused"] = "withdrawn"
            elif (again := sealed_again(logs_map, sha)):
                row["resealed"] = again
                again_info = logs_map.get(again) if isinstance(logs_map.get(again), dict) else {}
                if again_info.get("withdrawn") or (sid, again) in withdrawn:
                    row["state"] = "withdrawn"
                elif published_as(logs_map, sha)[1]:
                    row["state"] = "public"
                else:
                    row["state"] = "resealed"
                if digests is not None:
                    row["refused"] = "resealed"
            elif digests is not None and sources.is_closed(sha):
                row["state"], row["refused"] = "missing", "closed"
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
                    if materialize:
                        source = sources.take(sha, dest, published=bool(info.get("url")) and digests is None)
                        if source:
                            row["state"], row["from"] = "adopted", source
                        elif info.get("url"):
                            row["state"] = "public"
                        else:
                            row["state"] = "missing"
                    elif info.get("url"):
                        row["state"] = "public"
                    elif sources.has_host_archive(sha, checks):
                        row["state"] = "archived"
                    elif sources.archive is not None:
                        source = sources.recover_to_archive(sha, dest)
                        if source:
                            row["state"], row["from"] = "archived", source
                        else:
                            row["state"] = "missing"
                    else:
                        source = sources.take(sha, dest, published=False)
                        if source:
                            row["state"], row["from"] = "adopted", source
                        else:
                            row["state"] = "missing"
            out["counts"][row["state"]] += 1
            if (row["state"] not in ("present", "archived", "withdrawn", "public")
                    or row.get("damaged") or row.get("from") or row.get("refused") or digests is not None):
                out["logs"].append(row)
    if checks.byte_cache.verified:
        checks.byte_cache.save_verified()
    if has_jj():
        try:
            listed = jj_commits(f'(::@ ~ {LOGS_PUBLISHED}) & description(substring:"{TRAILER}:")', must=True)
        except RuntimeError as e:  # no answer is not "none": a trace line with no binding would go unsaid
            listed, out["unknown"] = [], f"the commits not yet published could not be listed ({e}): which of their trace lines have no binding here is not known"
        unlisted = [(c, sid, sha) for c in listed
                    for sid, sha in TRAILER_RE.findall(c["description"])
                    if sha and (sessions is None or sid in sessions) and (digests is None or sha in digests)
                    and sha not in (manifests.get(sid, {}).get("logs") or {})]
        if unlisted:
            import promotion_records  # where a missing reference's manifest and bytes are
            where = promotion_records.WorkspaceLogs(services())
            for c, sid, sha in unlisted:
                listing, copies, rejected = where.holders(sid, sha)
                out["unbound"].append({"session": sid, "sha256": sha, "change": c["change_id"], "commit": c["commit_id"],
                                       "why": "its session's manifest in this tree does not list it" if sid in manifests
                                       else "this tree has no manifest of its session",
                                       "listed_in": listing, "verified_copies": copies, "rejected_copies": rejected})
    return out


class IngressRefused(TraceInputError):
    """Verified bytes that current policy excludes from ordinary custody."""


class TraceReader:
    """Resolve only references in the caller's manifest. Never populate a worker checkout."""

    def __init__(self, checks=None, scans=None, *, bound=None):
        self.bound = bound or services()
        self.archive = None if artifacts.off() else artifacts
        self.checks = checks
        self.roots = None
        self.facts_stamp = object()
        self.withdrawn = set()
        self.closures = artifacts.TraceClosures() if self.archive else None
        self.verified = {}
        self.peer_reads = set()
        self.audit_peers = {}
        self.scratch = None
        self.scans = scans

    def gzip_size(self, sid, sha, logs):
        if self.closures is not None and not self.blocked(sid, sha, logs):
            return self.closures.gzip_size(sha)
        return None

    def admit_peer(self, sid, sha, path, size):
        """A peer cannot introduce a refused snapshot into the ordinary host archive."""
        if self.scans is None:
            self.scans = self.bound.state.ScanCache(self.bound.state.Redactor(), path=None)
        def checked_content():
            gz = path.read_bytes()
            perf.count("trace compressed bytes read", len(gz))
            data = decompress(gz)
            if len(data) != size or sha256(data) != sha:
                raise TraceInputError(f"{sid}: log {sha} changed during archive admission")
            return data
        found = self.scans.hits(sid, sha, checked_content, size)
        skipped = self.scans.redact.skipped.copy()
        try:
            leaks = self.scans.redact.cached_leaks(found)
        finally:
            self.scans.redact.skipped = skipped
        if leaks:
            raise IngressRefused(f"{sid}: archive ingress refused log {sha} under the current policy")

    def blocked(self, sid, sha, logs):
        info = logs.get(sha)
        if (not re.fullmatch(r"[A-Za-z0-9_-]+", sid) or not isinstance(info, dict)
                or not re.fullmatch("[a-f0-9]{64}", str(sha))):
            return True
        try:
            st = (self.bound.state.STATE / "facts" / "publications.jsonl").stat()
            stamp = st.st_ino, st.st_size, st.st_ctime_ns
        except FileNotFoundError:
            stamp = None
        if stamp != self.facts_stamp:
            self.withdrawn = self.bound.traces.withdrawn_logs()
            self.facts_stamp = stamp
        if info.get("withdrawn") or (sid, sha) in self.withdrawn or self.bound.traces.sealed_again(logs, sha):
            return True
        try:
            return self.closures is not None and self.closures.closed(sha, refresh=True)
        except self.archive.Unavailable as exc:
            raise TraceInputError(str(exc)) from exc

    def paths(self, sid, sha):
        local = self.bound.traces.log_path(sid, sha)
        if self.archive:
            return [local, *self.archive.ordinary_log_paths(sha)]
        return [local]

    def peer_evidence_available(self, sid, evidence):
        """A published input refused at ingress may be audited at a permitted peer.
        Reuse that audit only while the verified peer object is still available."""
        if not evidence:
            return True
        if self.roots is None:
            self.roots = self.bound.repo.workspace_roots()
        for sha, (filename, identity) in evidence.items():
            path = Path(filename)
            relative = self.bound.traces.log_path(sid, sha).relative_to(self.bound.repo.REPO)
            if not any(root / relative == path for root in self.roots):
                return False
            try:
                if path.resolve() != path or artifacts.trace_identity(path.stat()) != identity:
                    return False
            except OSError:
                return False
        return True

    def sound_local(self, path, sha):
        if self.checks is None or path.is_symlink():
            return False
        try:
            return path.resolve() == path and (self.checks.digest(path) or (None,))[0] == sha
        except (OSError, EOFError, zlib.error):
            return False

    def resolve(self, sid, sha, logs, operation, *, required=True):
        """Find a local or canonical path. Recover a required object before returning it."""
        perf.count("trace resolutions")
        if self.blocked(sid, sha, logs):
            if required:
                raise TraceInputError(f"{sid}: {operation} cannot read withdrawn, resealed or unbound log {sha}")
            return None
        paths = self.paths(sid, sha)
        local = paths[0]
        # A damaged checkout file must be reported by its own check.
        if local.is_file():
            if local.resolve() != local:
                raise TraceInputError(f"{sid}: {operation} cannot use a symlink for log {sha}")
            if not self.archive or (self.checks is not None and not self.sound_local(local, sha)):
                return local
        damaged = False
        for path in reversed(paths[1:]):
            try:
                st = path.lstat()
                if path.is_symlink():
                    damaged = True
                    continue
                legacy = path != paths[-1] and not self.archive.sealed_inode(self.archive.home(), sha, st)
                if legacy or st.st_nlink != 1 or st.st_mode & 0o222 or (damaged and path != paths[-1]):
                    # Old tools hard-link the spool into every workspace. Keep the
                    # consumer inode outside that namespace, so later links cannot
                    # invalidate its receipt or require a replacement on every run.
                    dest = paths[-1]
                    with self.archive.trace_lock(self.archive.home(), sha):
                        if dest != path and dest.is_file() and self.archive.verified_trace(dest, sha, meter=perf) is not None:
                            path = dest
                        else:
                            self.archive.retain_log(path, dest, sha, meter=perf, encoding=self.closures.encoding(sha))
                            path = dest
                size = self.archive.verified_trace(path, sha, trust=self.checks is None or self.checks.trusted, meter=perf)
                if size is not None:
                    self.verified[path] = (sha, size)
                    return path
                damaged = True
            except FileNotFoundError:
                continue
            except (OSError, EOFError, zlib.error, self.archive.ManifestError):
                damaged = True
        if local.is_file():
            try:
                size = self.archive.retain_log(local, paths[-1], sha, meter=perf,
                                        admit=lambda path, size: self.admit_peer(sid, sha, path, size))
            except TraceInputError:
                if self.checks is None:
                    raise
                return local  # the checker reports what the local bytes hold
            except PermissionError:
                if self.sound_local(local, sha) or gz_digest(local)[0] == sha:
                    return local
                damaged = True
            except (OSError, self.archive.ManifestError):
                damaged = True
            else:
                self.verified[paths[-1]] = (sha, size)
                return paths[-1]
        if not required and not damaged:
            return None
        perf.count("trace source lookups")
        if self.roots is None:
            self.roots = self.bound.repo.workspace_roots()
        for root in self.roots:
            perf.count("trace peer probes")
            peer = root / local.relative_to(self.bound.repo.REPO)
            try:
                if not peer.is_file() or peer.resolve() != peer:
                    continue
                if not self.archive:
                    if gz_digest(peer)[0] == sha:
                        return peer
                    continue
                # Current rules decide what may enter the ordinary archive. For a
                # published input, the audit still judges the existing peer object
                # under the published-log rules (accepted, warning, or pre-stamp).
                # Do that without creating an ordinary copy of refused bytes.
                if self.checks is not None and logs[sha].get("url") == self.bound.traces.log_url(sid, sha):
                    before = self.archive.trace_identity(peer.stat())
                    actual = self.checks.digest(peer)
                    if not actual or actual[0] != sha:
                        continue
                    try:
                        self.admit_peer(sid, sha, peer, actual[1])
                    except IngressRefused:
                        if before != self.archive.trace_identity(peer.stat()):
                            continue
                        self.audit_peers.setdefault(sid, {})[sha] = [str(peer), before]
                        return peer
                    # The digest admitted above must also match the private copy.
                    size = self.archive.retain_log(peer, paths[-1], sha, meter=perf)
                else:
                    size = self.archive.retain_log(peer, paths[-1], sha, meter=perf,
                                                   admit=lambda path, size: self.admit_peer(sid, sha, path, size))
                self.verified[paths[-1]] = (sha, size)
                return paths[-1]
            except PermissionError:
                try:
                    digest, size = gz_digest(peer)
                    if digest == sha:
                        self.admit_peer(sid, sha, peer, size)
                        self.peer_reads.add(sid)
                        return peer
                except (OSError, EOFError, zlib.error):
                    pass
            except (OSError, EOFError, zlib.error):
                continue
            except self.archive.ManifestError:
                continue
        url = logs[sha].get("url")
        if url and url == self.bound.traces.log_url(sid, sha):
            try:
                gz = trace_uploader.fetch_gzip(self.bound, url)
                if sha256(decompress(gz)) == sha:
                    if self.archive:
                        dest = paths[-1]
                    else:
                        from writer_workspace import scratch
                        self.scratch = self.scratch or scratch("trace-read-")
                        dest = Path(self.scratch.name) / (sha + ".gz")
                    self.bound.state.atomic_write(dest, gz, private=True)
                    dest.chmod(0o400)
                    return dest
            except (OSError, EOFError, zlib.error):
                pass
        if self.archive and self.archive.log_from_archive(sha, paths[-1], remote=True):
            return paths[-1]
        raise TraceInputError(f"{sid}: {operation} requires log {sha}, which has no verified copy")

    def read(self, sid, sha, logs, operation):
        path = self.resolve(sid, sha, logs, operation)
        try:
            gz = path.read_bytes()
            perf.count("trace compressed bytes read", len(gz))
            data = decompress(gz)
            if sha256(data) == sha:
                return data, len(gz)
        except (OSError, EOFError, zlib.error):
            pass
        raise TraceInputError(f"{sid}: {operation} cannot verify log {sha}")


class LogSources:
    """Where a log that is not stored in this checkout is taken from, each copy checked against its name before it
    is kept: this machine's private archive (the spool, by the digest), then another workspace as recovery, then
    the archive's store. Where this machine has an archive journal, a log its spool lacks was not sealed here, so
    the store is asked last, after the workspaces, and not once a log for every one sealed before 2026-12-02; a
    published log is served from its URL and is not fetched from the store for bulk adoption."""

    def __init__(self, remote: bool = True) -> None:
        self.remote, self.roots = remote, None
        try:
            import artifacts
            self.archive = None if artifacts.off() else artifacts
            self.sealed_here = self.archive is not None and (artifacts.home() / "journal.sqlite").exists()
            self.closures = self.archive.TraceClosures() if self.archive is not None else None
            self._refreshed_closures = False
        except Exception:
            self.archive, self.sealed_here, self.closures, self._refreshed_closures = None, False, None, False

    def is_closed(self, sha: str) -> bool:
        if self.closures is None:
            return False
        refresh = self.remote and not self._refreshed_closures
        self._refreshed_closures = True
        return self.closures.closed(sha, refresh=refresh)

    def has_host_archive(self, sha: str, checks: "CheckCache") -> bool:
        """Whether this machine's private archive already holds a verified ordinary copy of `sha`
        (spool or retained), without copying bytes into the calling workspace."""
        if self.archive is None or self.is_closed(sha):
            return False
        for path in reversed(self.archive.ordinary_log_paths(sha)):
            try:
                if not path.is_file() or path.is_symlink():
                    continue
                if self.archive.verified_trace(path, sha, trust=checks.trusted) is not None:
                    return True
                found = checks.digest(path)
                if found and found[0] == sha:
                    return True
            except (OSError, EOFError, gzip.BadGzipFile, zlib.error):
                continue
        return False

    def recover_to_archive(self, sha: str, dest: Path) -> str | None:
        """Recover a missing ordinary log into shared host archive custody rather than duplicating into workspaces."""
        if self.archive is None or self.is_closed(sha):
            return None
        retained = self.archive.ordinary_log_paths(sha)[-1]
        if not self.sealed_here and self.remote:
            source = self.archived(sha, retained, True)
            if source:
                return source
        self.roots = workspace_roots() if self.roots is None else self.roots
        rel = dest.relative_to(REPO)
        for root in self.roots:
            src = root / rel
            if not src.is_file() or src.is_symlink():
                continue
            try:
                self.archive.retain_log(src, retained, sha)
                return str(root)
            except Exception:
                continue
        if self.sealed_here and self.remote:
            return self.archived(sha, retained, True)
        return None

    def archived(self, sha: str, dest: Path, store: bool) -> str | None:
        try:
            source = self.archive.log_from_archive(sha, dest, remote=store) if self.archive is not None else None
        except Exception:
            return None
        return source and {"spool": "the private archive on this machine", "store": "the private archive's store"}[source]

    def take(self, sha: str, dest: Path, published: bool = False) -> str | None:
        """Put the log of that digest at `dest` and say where it came from, or None when no verified copy is in
        any of those places."""
        if self.is_closed(sha):
            return None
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
                for r in result["logs"] if r["state"] == "missing" and not r.get("invalid") and not r.get("refused")]
    problems += [f"{r['session']}: its manifest names a log {r['sha256']!r}, which is not a SHA-256: it names no log, and no file was touched for it"
                 for r in result["logs"] if r.get("invalid")]
    problems += [f"{r['session']}: log {r['sha256']} is withdrawn and cannot be materialized"
                 for r in result["logs"] if r.get("refused") == "withdrawn"]
    problems += [f"{r['session']}: log {r['sha256']} was resealed as {r['resealed']} and cannot be materialized; request {r['resealed']} instead"
                 for r in result["logs"] if r.get("refused") == "resealed"]
    problems += [f"{r['session']}: log {r['sha256']} is closed in archive custody and cannot be materialized"
                 for r in result["logs"] if r.get("refused") == "closed"]
    if result.get("unknown"):
        problems.append(result["unknown"])
    for u in result["unbound"]:
        owner = (f"the manifest in {', '.join(u['listed_in'])} lists it: land that line (adopt-logs cannot add a manifest binding)" if u["listed_in"] else
                 "no workspace's manifest lists it: the session that made the commit syncs it (`sync.py sync SESSION`) and commits")
        problems.append(f"change {u['change'][:12]}: its trace line names log {u['sha256']} of {u['session']}, and {u['why']}: "
                        f"the binding is missing, {'and so are the bytes' if not u['verified_copies'] else 'the bytes are in ' + ', '.join(u['verified_copies'])}; {owner}")
    return problems


def adopt_logs() -> list[str]:
    """After a merge of another workspace's line: the logs its sessions' manifests name that aren't stored here, taken
    from where they are (`adoption`, which has the whole answer). One line a log taken, as before."""
    return [f"{r['session']}: log {r['sha256'][:12]}, from {r['from']}"
            for r in adoption(materialize=True)["logs"] if r["state"] == "adopted"]


def cmd_adopt_logs(args: list[str]) -> int:
    """`sync.py adopt-logs [--json]`: exit 0 when every log a manifest names has a checked answer and every unpublished
    trace line is bound in this tree; 1 when bytes or a binding are missing, each said."""
    from sync_commands.adopt_logs import run as command
    return command(services(), args)


def rendered_again(inputs: list[str]) -> tuple[list[str], list[str]]:
    return trace_publisher.rendered_again(services(), inputs)


def regenerate_projections() -> int:
    return trace_publisher.regenerate(services())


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
    from sync_commands.regenerate import run as command
    return command(services(), args)


def tree_files(wanted: list[tuple[str, str]], reduce=None) -> dict[tuple[str, str], bytes | None]:
    return git_objects.tree_files(REPO, jj, wanted, reduce)


def decision_file_leaks(text: str, redact: Redactor) -> list[str]:
    """Decision text is published verbatim. Only the machine's home and identity matches inside it are permitted."""
    portable = without_home(text)
    if portable == text:
        return redact.leaks(text)
    # A home path can also match the username, hostname or the local part of a configured email.
    # Check the original for credentials, including values that span the path, and the rest for bare identities.
    original = redact.leak_hits(text)
    outside, _ = redact.raw_hits(portable)
    homes = [path.casefold() for path, _ in home_literals()]
    identity = {"home", "username", "hostname", "email"}
    kinds = original.keys() - identity
    for kind in original.keys() & identity:
        for value in original[kind]:
            inside_home = any(value.casefold() in home for home in homes)
            if not inside_home or value in outside.get(kind, {}):
                kinds.add(kind)
                break
    return sorted(kinds)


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
        if listed.exists() and (leaks := decision_file_leaks(listed.read_text(), redact)):
            errors.append(f"unredacted {leaks} in {listed.relative_to(REPO)}")
    errors += decisions.problems(DECISIONS, str(DECISIONS.relative_to(REPO)))
    return errors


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
    from sync_commands.check import run as command
    return command(services(), args, redact, notes_listed)


def cmd_init() -> None:
    from sync_commands.init import run as command
    return command(services())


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
    if cmd == "push":
        from sync_commands.push import usage
        if (answer := usage(argv[1:])) is not None:
            return answer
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
            if cmd == "commit":
                from writer_workspace import configured
                if configured(REPO):
                    return run(cmd, argv[1:])
            if cmd not in LOCKING:
                return run(cmd, argv[1:])
            with Operation(cmd, exclusive=LOCKING[cmd] == "exclusive"):
                return run(cmd, argv[1:])
    except TraceInputError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        # The hooks run after every tool call and turn; only the runs that did something are kept.
        if (argv[:2] != ["writer", "upcoming"] and argv[:3] != ["writer", "verification", "status"]
                and cmd not in ("perf", "_policy")
                and not (cmd.startswith("hook") and perf.phases.get(cmd, [0, 0])[1] < 0.5)):
            save_perf(cmd)


def services() -> sync_interfaces.Services:
    """Bind this invocation’s paths, overrides and guarded jj dispatcher."""
    return sync_interfaces.Services(
        repo=sync_interfaces.Repository(
            push_revisions=push_revisions, repo_web_url=repo_web_url,
            COMMIT_TEMPLATE=COMMIT_TEMPLATE, JJ=JJ, REPO=REPO, TRAILER_RE=TRAILER_RE, commit_index=commit_index,
            commit_message=commit_message, commit_summary=commit_summary, conflicted_paths=conflicted_paths,
            describe_count=describe_count, has_jj=has_jj, jj=workflow_jj, jj_commits=jj_commits,
            only_paths=only_paths, read_only_jj=read_only_jj, session_trailers=session_trailers, sha256=sha256,
            trace_owned=trace_owned, tree_files=tree_files, unbound_commits=unbound_commits,
            uncommitted_work=uncommitted_work, unpublished_commits=unpublished_commits,
            workspace_roots=workspace_roots,
        ),
        state=sync_interfaces.LocalState(
            remember_marked=remember_marked, tools_digest=tools_digest,
            Ambiguous=Ambiguous, Busy=Busy, CHECK_CACHE=CHECK_CACHE, CONFIRMATION=CONFIRMATION, CheckCache=CheckCache,
            EXTRA_REDACTIONS=EXTRA_REDACTIONS, HOOK_GRACE=HOOK_GRACE, HOOK_LOCK_WAIT=HOOK_LOCK_WAIT,
            LIVE_SECONDS=LIVE_SECONDS, Operation=Operation, PERF_LOG=PERF_LOG, PLAIN_COMMIT=PLAIN_COMMIT,
            REDACTION_POLICY=REDACTION_POLICY, Redactor=Redactor, SCAN_CACHE=SCAN_CACHE, STANDING=STANDING,
            STATE=STATE, ScanCache=ScanCache, run_command=_cmd, kinds_of=_kinds_of, mask=_mask, skipped=_skipped,
            who=_who, atomic_write=atomic_write, current_here=current_here, finding_id=finding_id,
            finding_key_kept=finding_key_kept, format_perf=format_perf, full_audit=full_audit,
            in_agent_session=in_agent_session, journaled=journaled, literals_note=literals_note, log=log,
            older_than_stamp=older_than_stamp, person_at_terminal=person_at_terminal, preview_caches=preview_caches,
            running_session=running_session, save_previewed=save_previewed, sync_cache=sync_cache,
            transcript_cache=transcript_cache, unkeyed_id=unkeyed_id, without_home=without_home,
            write_if_changed=write_if_changed,
        ),
        decisions=sync_interfaces.Decisions(
            ALLOWABLE_KINDS=ALLOWABLE_KINDS, ALLOWLIST=ALLOWLIST, NEVER_REVIEWED=NEVER_REVIEWED, REVIEWED=REVIEWED,
            decision_digest=_decision_digest, resolve=_resolve, split_reason=_split_reason,
            value_problem=_value_problem, allowlist_problems=allowlist_problems, approve_delegated=approve_delegated,
            checkpoint_review=checkpoint_review, commit_allowlist=commit_allowlist,
            decision_problems=decision_problems, decisions_at=decisions_at, delegated_review=delegated_review,
            load_allowlist=load_allowlist, load_findings_cache=load_findings_cache, load_reviewed=load_reviewed,
            open_escalations=open_escalations, open_findings=open_findings, record_decisions=record_decisions,
            record_scan_decisions=record_scan_decisions, rekey_allowlist=rekey_allowlist,
            reviewed_problems=reviewed_problems, save_allowlist=save_allowlist, save_reviewed=save_reviewed,
            show_finding=show_finding, shown_mask=shown_mask, stamp_equivalent=stamp_equivalent,
            unrecorded_decisions=unrecorded_decisions,
        ),
        traces=sync_interfaces.Traces(
            delete_log=delete_log, regenerate_projections=regenerate_projections,
            CHANGES=CHANGES, DECISIONS=DECISIONS, LOGS_PUBLISHED=LOGS_PUBLISHED, LOOP_SUMMARIES=LOOP_SUMMARIES,
            PRICING=PRICING, RECORD_MESSAGE=RECORD_MESSAGE, SESSION_NOTES=SESSION_NOTES,
            SUMMARY_TEMPLATE=SUMMARY_TEMPLATE, TRACES_README_TEMPLATE=TRACES_README_TEMPLATE, blocks=blocks,
            cmd_upload=cmd_upload, edited_paths=edited_paths, metrics_files=metrics_files,
            promotion_watermark=promotion_watermark, publication_gate=publication_gate, publishes_runs=publishes_runs,
            put_log=put_log, remote_matches=remote_matches, render_loops=render_loops, render_rollup=render_rollup,
            render_traces_readme=render_traces_readme, served=served, session_dir=session_dir,
            session_metrics=session_metrics, store_log=store_log, text_of=text_of, turns_of=turns_of,
            verification_jobs=verification_jobs, wrangler_get=wrangler_get, wrangler_holds=wrangler_holds,
            wrangler_put=wrangler_put,
            CDN_BUCKET=CDN_BUCKET, CDN_DIR=CDN_DIR, CHANGES_README=CHANGES_README,
            CONFLICT_MARKER_RE=CONFLICT_MARKER_RE, GZIP_LEVEL=GZIP_LEVEL, INDEX=INDEX, INDEX_BEGIN=INDEX_BEGIN,
            INDEX_END=INDEX_END, METRICS_ROLLUP=METRICS_ROLLUP, NODE=NODE,
            REHEARSAL_CHECKOUT=REHEARSAL_CHECKOUT, REHEARSAL_MARK=REHEARSAL_MARK, SCHEMA=SCHEMA, TRACES=TRACES,
            TRACES_README=TRACES_README, UPLOADS=UPLOADS, UploadRecord=UploadRecord, UploadStopped=UploadStopped,
            Uploader=Uploader, WRANGLER=WRANGLER, adoption=adoption, adoption_problems=adoption_problems,
            all_manifests=all_manifests, bound_metrics=bound_metrics, cdn_folder=cdn_folder,
            trace_reader=TraceReader, session_files=partial(trace_store.SessionFiles, git_objects, REPO, TRACES, SESSION_NOTES),
            with_publications=with_publications,
            claude_project_dir=claude_project_dir, commit_logs=commit_logs, end_idle_elsewhere=end_idle_elsewhere,
            fetch_log=fetch_log, hook_unsent=hook_unsent, langfuse_config=langfuse_config,
            langfuse_send=langfuse_send, langfuse_todo=langfuse_todo, load_log=load_log, load_manifest=load_manifest,
            log_entries=log_entries, log_path=log_path, log_url=log_url, loops_data_path=loops_data_path,
            loops_page_path=loops_page_path, loops_warnings=loops_warnings, manifest_path=manifest_path,
            mark_hook_unsent=mark_hook_unsent, metrics_path=metrics_path, process=process, publish=publish,
            publish_runs=publish_runs, published_as=published_as, purge_url=purge_url, real_cdn=real_cdn,
            record_publication=record_publication, redacted_now=redacted_now, refresh_metrics=refresh_metrics,
            rehearsal_checkout=rehearsal_checkout, rehearsal_state=rehearsal_state, render_elsewhere=render_elsewhere,
            rendered_again=rendered_again, run_notes=run_notes, running_transcript=running_transcript,
            save_manifest=save_manifest, seal_publications=seal_publications, seal_run_records=seal_run_records,
            seal_transcripts=seal_transcripts, sealed_again=sealed_again, session_state=session_state,
            session_transcripts=session_transcripts, sid_of=sid_of, splice_runs=splice_runs,
            standing_sessions=standing_sessions, summary_path=summary_path, transcript_of=transcript_of,
            transcripts_of=transcripts_of, upload_jobs=upload_jobs, whole_metrics=whole_metrics,
            withdrawal_occurrence=withdrawal_occurrence, withdrawn_logs=withdrawn_logs, write_index=write_index,
        ),
        operations=sync_interfaces.Operations(
            checked_files=checked_files, journal_update=journal_update,
            adopt_logs=adopt_logs, adopt_outside_view=adopt_outside_view, beside=beside,
            check_global_files=check_global_files, check_sessions=check_sessions, check_trailers=check_trailers,
            cmd_check=cmd_check, cmd_sync=cmd_sync, hook_commit=hook_commit, hook_export=hook_export, listed=listed,
            note_commit_made=note_commit_made, nudge_queue=nudge_queue, only_report=only_report,
            pilot_release=pilot_release, proposed_sources=proposed_sources, publish_pending_logs=publish_pending_logs,
            record_bindings=record_bindings, records_budget=records_budget, rehearse_release=rehearse_release,
            release_facts=release_facts, release_inventory=release_inventory, release_revision=release_revision,
            render_release=render_release, show_release=show_release, sync_beside=sync_beside, tests_gate=tests_gate,
            traces_into=traces_into, usage_text=__doc__, verification_layout=verification_layout,
            without_skip_tests=without_skip_tests,
        ),
    )


def rehearse_release(args):
    import rehearsal
    return rehearsal.cmd_rehearse(services(), args)


def checkpoint_revision(args):
    import checkpoint
    return checkpoint.cmd_checkpoint(services(), args)


def record_bindings(commits, tip):
    import promotion
    return promotion.record_bindings(services(), commits, tip)


def record_scan_decisions(decided: dict[tuple[str, str], str], scanner: str):
    import promotion
    return promotion.record_decisions(services(), decided, scanner)


def record_publication(session: str, sha: str, disposition: str, **detail):
    import promotion
    return promotion.record_publication(services(), session, sha, disposition, **detail)


def seal_publications(rows: list[dict]):
    import promotion
    return promotion.seal_publications(services(), rows)


def checkpoint_review(redact, rev: str):
    import checkpoint
    return checkpoint.reviewable(services(), redact, rev)


def delegated_review(args: list[str]):
    import delegation
    return delegation.cmd_review(services(), args)


def open_escalations():
    import delegation
    return delegation.open_escalations(services())


def release_inventory(args: list[str]):
    import promotion
    return promotion.cmd_inventory(services(), args)


def show_release(args: list[str]):
    import promotion
    return promotion.cmd_show(services(), args)


def pilot_release(args: list[str]):
    import promotion
    return promotion.cmd_pilot(services(), args)


def render_release(args: list[str]):
    import promotion
    return promotion.cmd_render(services(), args)


def release_facts(args: list[str]):
    import promotion
    return promotion.cmd_facts(services(), args)


def release_revision(rev: str, dry: bool, skipped: str | None):
    import promotion
    return promotion._release(services(), rev, dry, skipped)


def publish_pending_logs(state: dict, doc: dict, folder: Path):
    import promotion
    return promotion.publish_pending(services(), state, doc, folder)


def approve_delegated(who: dict, args: list[str]):
    import delegation
    return delegation.approve(services(), who, args)


def run(cmd: str, args: list[str]) -> int:
    if cmd == "writer":
        from sync_commands.writer import run as writer_command
        return writer_command(services(), args)
    if cmd == "_policy":
        # Standalone diagnostics can request a verdict; the machine's private policy inputs stay here.
        if args == ["findings"]:
            redact = Redactor()
            text = sys.stdin.buffer.read().decode()
            print(json.dumps([*redact.leaks(text), *redact.review(text)]))
            return 0
        if args[:1] == ["detections"]:
            return detections.main(args[1:], redact=Redactor(), state=STATE)
        if args[:1] == ["profile"]:
            import profile_rules
            return profile_rules.main(args[1:], policy=Redactor())
        return 2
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
        import checkpoint  # llm-dlc/tools/checkpoint.py
        return checkpoint.cmd_checkpoint(services(), args)
    elif cmd == "release":
        import promotion  # llm-dlc/tools/promotion.py: `main` moves forward to the commit itself, and a tag carries the record
        return promotion.cmd_release(services(), args)
    elif cmd == "trace":
        return cmd_trace(args)
    elif cmd == "events":
        return cmd_events(args)
    elif cmd == "upload":
        return cmd_upload()
    elif cmd == "unpublish":
        return cmd_unpublish(args)
    elif cmd == "check":
        if args != ["--trace-inputs", "--json"] and set(args) - {"--remote", "--full", "--rendered"}:
            print("usage: sync.py check [--remote] [--full] [--rendered] | --trace-inputs --json", file=sys.stderr)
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
        return delegation.cmd_delegate(services(), args)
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
