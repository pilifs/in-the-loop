"""Storage, validation and presentation of review decisions. Scanning, audit evidence and committing are supplied at the boundary."""
from __future__ import annotations

from collections import Counter
import json
import os
from pathlib import Path
import re
import sys

from measure import perf
from repo_context import CHANGES
from redactor import Redactor, _mask, finding_id as keyed_finding_id, markers_in
from redaction_rules import MARKER_ID

REVIEWED = CHANGES / "reviewed-findings.json"
REVIEWED_SCHEMA = "llm-trace-reviewed/v1"
ALLOWLIST = CHANGES / "allowlist.json"
ALLOWLIST_SCHEMA = "llm-trace-allowlist/v1"
NOT_HELD = "(its value is not held on this machine)"  # in place of a masked value, for a marker nothing here explains
NOT_SHOWN = "(redacted: its mask is shown at a person's terminal)"


def finding_id(kind: str, value: str, key) -> str:
    """A finding's id on this machine: keyed for a review kind, the plain hash for a kind the redactor removes."""
    return keyed_finding_id(kind, value, key)


def load_allowlist(path: Path) -> dict[str, dict]:
    return json.loads(path.read_text())["entries"] if path.exists() else {}


def load_reviewed(path: Path) -> dict[str, dict]:
    return json.loads(path.read_text())["findings"] if path.exists() else {}


def allowlist_ids(path: Path) -> dict | None:
    """What the allow list says its entries are named under (`ids`: the scheme, and which key by finding_key_id),
    once `allow rekey` has named them all under a key; None for a list that says nothing."""
    try:
        ids = json.loads(path.read_text()).get("ids")
    except (OSError, ValueError, AttributeError):
        return None
    return ids if isinstance(ids, dict) else None


def save_allowlist(entries: dict[str, dict], ids, path: Path) -> None:
    """Write the list. Its `ids` field is kept as it is unless the caller (`allow rekey`) gives one."""
    ids = allowlist_ids(path) if ids is ... else ids
    doc = {"schema": ALLOWLIST_SCHEMA, **({"ids": ids} if ids else {}), "entries": dict(sorted(entries.items()))}
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")


def save_reviewed(findings: dict[str, dict], path: Path) -> None:
    path.write_text(json.dumps({"schema": REVIEWED_SCHEMA, "findings": dict(sorted(findings.items()))},
                               indent=2, ensure_ascii=False) + "\n")


def shown_mask(row: dict, *, person_at_terminal) -> str:
    """What a listing prints of a finding's value. A value that stands in the logs is masked, as ever. A value the
    logs hold a marker for is in no log, and an agent's session is a log: no part of it is printed (three characters
    and a length of an address would be most of what the marker's keyed id keeps back) except to a person at a
    terminal, so a caller that is neither (a script, a pipe) gets none either. The words around the marker
    (`review show`) are what an agent judges it by."""
    return NOT_SHOWN if row.get("level") == "redacted" and row.get("masked") != NOT_HELD and not person_at_terminal() else row["masked"]


def in_agent_session() -> bool:
    """Whether this command was started by an agent's session, Claude Code's or Codex's."""
    return bool(os.environ.get("CLAUDECODE") or os.environ.get("CODEX_THREAD_ID") or os.environ.get("CODEX_SESSION_ID"))


def person_at_terminal(*, in_agent_session=in_agent_session) -> bool:
    """A check that an agent's shell fails: it has no terminal, and Claude Code and Codex each mark the environment
    of the commands they run (Codex may give a command a terminal, so the mark is what tells)."""
    return sys.stdin.isatty() and sys.stdout.isatty() and not in_agent_session()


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


def open_findings(redact: Redactor, everything: bool, values: bool, full: bool, *, preview_caches, scan_targets,
                  save_previewed, load_findings_cache, scanned_findings, remember_findings) -> dict[str, dict]:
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


def decision_problems(rev, errors, allowlist_name: str, *, unrecorded_decisions) -> list[str]:
    try:
        unrecorded = unrecorded_decisions(rev)
    except RuntimeError as e:
        return errors + [f"the decisions in the allow list and the reviewed findings could not be read ({e}): nothing says that "
                         "each is a person's"]
    for name, missing in unrecorded.items():
        how = "sync.py allow approve" if name == allowlist_name else "sync.py review accept"
        for fid, e in sorted(missing.items()):
            errors.append(f"{name}: {fid[:8]} ({e.get('kind')}) is a decision in the file that no person is recorded as having "
                          f"taken here, and it is in no published commit: only `{how}`, run by a person at their terminal "
                          f"(or by the watcher a person delegated to, with the entry unchanged since), writes one. If a person did decide it, they run `python3 llm-dlc/tools/sync.py allow vouch`; "
                          f"otherwise take it out of the file and propose it (`sync.py allow propose`)")
    return errors


def commit_allowlist(chosen, who, how, verb, allowlist: Path, repo: Path, *, commit_allowlist_file) -> int:
    """Commit a decision just recorded in the allow list, so that it never waits in @ for someone to
    commit it (push refuses uncommitted work). With nothing else changed in @, as `sync.py commit`
    commits, with trace lines and the check after it. With other work in @, the allow list alone,
    by `jj commit PATH`, leaving that work where it was; the next `sync.py commit` adds the trace
    lines. A described @ is left alone: its message belongs to whoever wrote it."""
    allowlist.relative_to(repo)  # Only a decision file inside this checkout may be committed.
    # A message is published: an approved value's mask says nothing its entry does not, a proposal's would narrow a
    # value nobody has judged, so a proposal is named by its id and kind alone.
    lines = [f"{fid[:8]}  {e['kind']}" + (f"  {_mask(e['value'])}" if isinstance(e.get("value"), str) and verb == "approved" else "")
             + f": {e['reason']}" for fid, e in chosen.items()]
    # A message is one argument to jj, which the OS caps (128 KiB on Linux): 511 values at once overflowed it on
    # 2026-11-21. Name the first few in the summary and list the first 50 lines; the allow list holds them all.
    ids = [fid[:8] for fid in chosen]
    summary = f"Allow list: {who} {verb} {', '.join(ids[:8])}" + (f" and {len(ids) - 8} more" if len(ids) > 8 else "")
    shown = lines[:50] + ([f"... and {len(lines) - 50} more, each in {allowlist.name}"] if len(lines) > 50 else [])
    body = (f"{who} {verb} {len(chosen)} value(s) {how}; the command committed "
            + ("the decision itself." if verb == "approved" else
               "the proposal itself. A proposal waives nothing until a person approves it.") + "\n\n" + "\n".join(shown))
    return commit_allowlist_file(summary, body)


def commit_allowlist_file(summary, body, path: str, *, without_home, uncommitted_work, jj_commits, cmd_commit, jj) -> int:
    """Commit the allow list as it is in @ under this message: see commit_allowlist. The message is written without
    this machine's home whichever way the commit is made: a reason recorded before reasons were asked about it
    (reason_names_home) would have `sync.py commit` refuse a decision that is already in the file, and the
    `jj commit` below takes any message."""
    summary, body = without_home(summary), without_home(body)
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


def scanned_findings(redact: Redactor, everything: bool, *, scan_targets, load_findings_cache, remember_findings) -> dict[str, dict]:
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
        for kind, rows in markers_in(content).items():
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
