"""The release inventory: what a promotion of one commit of `develop` is expected to account for, and what holds it.

A promotion says of the commits between the remote's `main` (P) and a commit of `develop` (D) that their logs are
published or withdrawn, their originals are in the private archive, and a default run covers the tree. Until
2026-12-02 that was worked out during the promotion, from a candidate workspace and whatever workspaces still
stored the logs (promote.py). This module works the same answer out from records that exist before anyone
promotes, and writes nothing a person did not ask for:

  the expected set   comes from Git alone: every commit of `ancestors(D) - ancestors(P)`, merge parents included,
                     with each `LLM-Trace` line it carries (every pair, two for one session included, and a
                     trailer from before logs were named by their hash marked as legacy) and each job whose
                     result it added. That is the denominator: a member with no receipt is open, and is named.
  the facts          are small immutable records, written once by the command that saw the thing happen and
                     never rewritten: a *binding* of each commit to its trailers and jobs when a checkpoint
                     publishes it (`record_bindings`), and a *publication* of each log when its upload is
                     verified from the served URL, or a withdrawal (`record_publication`), and what the rules
                     and the decisions in force made of a log not yet public (`record_decisions`). They are lines in this
                     machine's state folder (`facts/`), an index that can be rebuilt, and each batch is sealed
                     into the private archive, which is the copy that survives the machine. A correction is a
                     later record; the latest for a key stands.
  the inventory      (`itl-release-inventory/v2`) reconciles the two with the archive's custody receipts. Digests
                     are algorithm-qualified and whole (`sha256:<64 hex>`), every member has an explicit kind,
                     the expected counts are stated, and each member says whether its bytes are verified, are
                     recorded as absent (a disclosed gap, a withdrawal), or are only claimed by an older record
                     (`basis: inferred`, with what it was inferred from). The inventory of 2026-11
                     (`itl-promotion-inventory/v1`) abbreviated a trace's hash to 12 digits; it stays readable as
                     written, and `compare` resolves each of its prefixes only through a unique full trailer.

`sync.py promote --inventory --rev REV [--base P] [--of PROMOTION] [--json]` prints it, and with `--of` compares
it with what that promotion recorded: per commit, per job, per trace and per original, every difference named.
It is the shadow of the writer that moves `main`: it changes nothing.

The module is given sync.py's own module object (`s`), since sync.py runs as __main__.
"""
from __future__ import annotations

import hashlib
import json
import os
import socket
import sys
from datetime import datetime, timezone
from pathlib import Path

import promote
from checkpoint import DEVELOP, MAIN, REMOTE, git, have, is_ancestor, remote_ref

INVENTORY_SCHEMA = "itl-release-inventory/v2"
BINDING_SCHEMA = "itl-commit-binding/v1"
PUBLICATION_SCHEMA = "itl-publication/v1"
DECISION_SCHEMA = "itl-redaction-decision/v1"
VERIFIED, ABSENT, CLAIMED, OPEN = "verified", "recorded-absent", "claimed", "open"


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def qualified(sha: str) -> str:
    return f"sha256:{sha}"


def canonical(doc) -> bytes:
    return (json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode()


# --------------------------------------------------------------------------- the facts

def facts_dir(s) -> Path:
    return s.STATE / "facts"


def _append(s, name: str, rows: list[dict]) -> None:
    if not rows:
        return
    path = facts_dir(s) / name
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(path, "a") as f:  # one write: lines of one batch stay together, whoever else appends
        f.write("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))


def _read(s, name: str) -> list[dict]:
    try:
        lines = (facts_dir(s) / name).read_text().splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue  # a line cut short by a kill: the record was never whole, and its batch is in the archive
    return out


def _seal(s, name: str, rows: list[dict], logical: str, source: dict | None = None) -> str | None:
    """The durable copy of a batch of facts: one ordinary occurrence in the private archive. None where capture is
    off, where this machine has no archive yet (a fact never starts one, as a checkpoint's receipt does not) or
    where it cannot be opened; the lines in the state folder are then the only copy, and say so. Facts kept
    somewhere other than this machine's state folder (a test points it at a folder of its own) go only into an
    archive that was named with them: on 2026-12-02 a test file run by hand, outside the runner that switches
    capture off, sealed 24 batches of made-up publications into this machine's archive."""
    try:
        import artifacts
        if artifacts.off() or not rows or not (artifacts.home() / "journal.sqlite").exists():
            return None
        machine = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "llm-traces"
        if Path(s.STATE) != machine and not os.environ.get("ITL_ORIGINALS_HOME"):
            return None
        folder = facts_dir(s) / "sealing"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{name}-{hashlib.sha256(canonical(rows)).hexdigest()[:16]}.json"
        path.write_bytes(canonical({"schema": "itl-release-facts/v1", "kind": name, "records": rows}))
        archive = artifacts.Archive()
        try:
            record = archive.capture(path, "release-facts", logical, source=source or {})
        finally:
            archive.close()
        path.unlink(missing_ok=True)
        artifacts.kick()
        return record["id"] if record else None
    except Exception:
        return None


def record_bindings(s, commits: list[str], tip: str) -> int:
    """Bind each commit a checkpoint just published to the trace lines it carries and the jobs whose results it
    added: written after the commit exists and is immutable, from the commit itself. Returns how many were bound."""
    known = {b["commit"] for b in _read(s, "bindings.jsonl")}
    todo = [c for c in commits if c not in known]
    if not todo:
        return 0
    rows = []
    for c in commit_rows(s, todo):
        rows.append({"schema": BINDING_SCHEMA, "repository": repository(s), "commit": c["commit"], "tree": c["tree"],
                     "parents": c["parents"], "trailers": c["trailers"], "legacy_trailers": c["legacy_trailers"], "jobs": c["jobs"],
                     "basis": "recorded", "bound_at": utc(), "by": f"checkpoint {tip}", "host": socket.gethostname()})
    _append(s, "bindings.jsonl", rows)
    _seal(s, "bindings", rows, f"facts/bindings/{tip}.json", {"commit": tip})
    return len(rows)


def record_publication(s, session: str, sha: str, disposition: str, **detail) -> dict:
    """One log's publication decision as it happened: `public` when its upload was verified from the served URL
    (`url`, `verified_how`), `withdrawn` with its reason and the restricted occurrence that holds the original."""
    row = {"schema": PUBLICATION_SCHEMA, "session": session, "digest": qualified(sha), "disposition": disposition,
           "basis": "recorded", "at": utc(), "host": socket.gethostname(), "policy": {"redaction": s.REDACTION_POLICY}, **detail}
    _append(s, "publications.jsonl", [row])
    return row


def record_decisions(s, decided: dict[tuple[str, str], str], scanner: str) -> int:
    """What the rules and the decisions in force made of each log that is not public yet, when `check` read it:
    `eligible` (nothing found, or everything found is waived by a recorded decision), `needs-a-person` (something
    no rule removes and nobody has decided on) or `refused` (something the redactor would still change). One line
    when a log is first judged under a version of the rules, and one when its state changes: a decision arriving
    is a later record, never an edit. It authorizes nothing: a publication reads the detection and the decisions
    again when it happens (sync.Uploader). Returns how many lines were written."""
    if not decided:
        return 0
    latest = {(r.get("session"), r.get("digest"), r.get("scanner")): r.get("state") for r in _read(s, "decisions.jsonl")}
    now, host = utc(), socket.gethostname()
    rows = [{"schema": DECISION_SCHEMA, "session": sid, "digest": qualified(sha), "state": state, "scanner": scanner,
             "policy": {"redaction": s.REDACTION_POLICY}, "at": now, "host": host}
            for (sid, sha), state in sorted(decided.items()) if latest.get((sid, qualified(sha), scanner)) != state]
    _append(s, "decisions.jsonl", rows)
    return len(rows)


def decision_lag(s, days: float = 7) -> dict | None:
    """From a log's sealing to its first redaction decision, for the logs sealed in the last `days`, and what waits
    for a person now. None on a machine with no archive journal: nothing is sealed there."""
    try:
        import artifacts
        if artifacts.off() or not (artifacts.home() / "journal.sqlite").exists():
            return None
        archive = artifacts.Archive()
        try:
            sealed = {}
            for r in archive.rows(kind="trace-log"):
                name = str(r.get("logical") or "").rsplit("/", 1)[-1].split(".", 1)[0]
                if r.get("session") and len(name) == 64:
                    sealed.setdefault((r["session"], qualified(name)), r.get("captured_at"))
        finally:
            archive.close()
    except Exception:
        return None
    parse = lambda text: datetime.strptime(text[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
    since = datetime.now(timezone.utc).timestamp() - days * 86400
    first, latest = {}, {}
    for r in _read(s, "decisions.jsonl"):
        if r.get("schema") == DECISION_SCHEMA:
            key = (r["session"], r["digest"])
            first.setdefault(key, r)
            latest[key] = r
    took = []
    for key, at in sealed.items():
        if at and parse(at) >= since and key in first:
            took.append(max(0.0, parse(first[key]["at"]) - parse(at)))  # judged before a commit named it: no wait at all
    took.sort()
    pick = lambda q: round(took[min(len(took) - 1, int(q * len(took)))], 1) if took else None
    recent = [key for key, at in sealed.items() if at and parse(at) >= since]
    states: dict[str, int] = {}
    for key in recent:
        state = latest[key]["state"] if key in latest else "not judged yet"
        states[state] = states.get(state, 0) + 1
    return {"sealed": len(recent), "decided": len(took), "seal_to_decision_seconds_p50": pick(0.5),
            "seal_to_decision_seconds_p95": pick(0.95),
            "within_a_minute": round(sum(1 for x in took if x <= 60) / len(took), 3) if took else None, "now": states}


def seal_publications(s, rows: list[dict]) -> str | None:
    return _seal(s, "publications", rows, f"facts/publications/{utc().replace(':', '')}.json")


def publications(s) -> dict[tuple[str, str], dict]:
    """The latest recorded decision for each (session, qualified digest)."""
    return {(r["session"], r["digest"]): r for r in _read(s, "publications.jsonl") if r.get("schema") == PUBLICATION_SCHEMA}


def bindings(s) -> dict[str, dict]:
    return {r["commit"]: r for r in _read(s, "bindings.jsonl") if r.get("schema") == BINDING_SCHEMA}


def repository(s) -> str:
    """The remote's address without anything a URL can carry of an account: host and path."""
    r = git(s, "remote", "get-url", REMOTE)
    url = r.stdout.decode().strip() if r.returncode == 0 else ""
    if "://" in url:
        url = url.split("://", 1)[1].rsplit("@", 1)[-1]
    elif "@" in url and ":" in url:
        url = url.split("@", 1)[1].replace(":", "/", 1)
    return url.removesuffix(".git") or "unknown"


# --------------------------------------------------------------------------- the expected set

def commit_rows(s, commits: list[str]) -> list[dict]:
    """Each commit named, from Git: tree, parents, every trace line (digest-qualified; a line with no digest apart)
    and the jobs whose result it added."""
    out = []
    for at in range(0, len(commits), 500):
        page = commits[at:at + 500]
        # As promote.frozen reads them: a merge lists no file of its own, since what it brought in is its parents'.
        r = git(s, "log", "--no-walk=unsorted", "--format=%x01%H%x00%T%x00%P%x00%B%x00", "--name-only", "--no-renames",
                "--stdin", data="\n".join(page).encode() + b"\n", timeout=600)
        if r.returncode:
            raise RuntimeError(f"git log: {r.stderr.decode(errors='replace').strip()[:300]}")
        for entry in r.stdout.decode(errors="replace").split("\x01")[1:]:
            sha, tree, parents, message, names = entry.split("\0", 4)
            jobs = sorted({found[0] for path in names.split() if (found := promote.layout.result_id_of(path)) and found[1] == "result.json"})
            pairs = s.TRAILER_RE.findall(message)
            out.append({"commit": sha, "tree": tree, "parents": parents.split(), "summary": message.strip().split("\n", 1)[0],
                        "trailers": [[sid, qualified(digest)] for sid, digest in pairs if digest],
                        "legacy_trailers": [sid for sid, digest in pairs if not digest], "jobs": jobs})
    return out


def frozen_range(s, base: str, head: str) -> list[str]:
    r = git(s, "rev-list", head, "--not", base, timeout=600)
    if r.returncode:
        raise RuntimeError(f"git rev-list: {r.stderr.decode(errors='replace').strip()[:300]}")
    return r.stdout.decode().split()


# --------------------------------------------------------------------------- the inventory

def inventory(s, base: str, head: str, manifests_at: str | None = None, archive: bool = True) -> dict:
    """The release inventory of `ancestors(head) - ancestors(base)`. `manifests_at` is the commit whose tree's
    session manifests are read for what older records claim (a log's URL, a withdrawal): the frozen commit itself,
    or for a promotion that already landed the record commit it put on top."""
    commits = promote.frozen(s, base, head)
    shas = [c["commit"] for c in commits]
    rows = {c["commit"]: c for c in commit_rows(s, shas)}
    bound, published = bindings(s), publications(s)
    sessions = {sid for c in rows.values() for sid, _ in c["trailers"]} | {sid for c in rows.values() for sid in c["legacy_trailers"]}
    manifests = promote.manifests_at(s, manifests_at or head, sessions)
    members, snapshots, open_items = [], {}, []
    for c in commits:
        row = rows[c["commit"]]
        members.append({"kind": "commit", "commit": c["commit"], "change": c["change"], "summary": c["summary"], "merge": c["merge"],
                        "parents": row["parents"], "trailers": row["trailers"], "legacy_trailers": row["legacy_trailers"], "jobs": row["jobs"],
                        "binding": {"basis": "recorded", "by": bound[c["commit"]]["by"], "at": bound[c["commit"]]["bound_at"]}
                        if c["commit"] in bound else {"basis": "inferred", "from": "the commit's message and tree, read at inventory time"}})
        for sid, digest in row["trailers"]:
            snapshots.setdefault((sid, digest), []).append(c["commit"])
    traces = []
    for (sid, digest), named_by in snapshots.items():
        sha = digest.split(":", 1)[1]
        info = ((manifests.get(sid) or {}).get("logs") or {}).get(sha)
        fact = published.get((sid, digest))
        row = {"kind": "trace-snapshot", "session": sid, "digest": digest, "commits": len(named_by), "first_commit": named_by[-1],
               "binding": "listed" if info is not None else ("no manifest of its session in the tree" if sid not in manifests
                                                               else "its session's manifest does not list it")}
        if fact and fact["disposition"] == "public":
            row.update(disposition="public", bytes=VERIFIED, url=fact.get("url"),
                       evidence={"basis": "recorded", "kind": "publication", "at": fact["at"], "how": fact.get("verified_how")})
        elif fact and fact["disposition"] == "withdrawn":
            row.update(disposition="withdrawn", bytes=ABSENT, evidence={"basis": "recorded", "kind": "publication", "at": fact["at"],
                                                                         "reason": fact.get("reason"), "occurrence": fact.get("occurrence")})
        elif info and info.get("withdrawn"):
            row.update(disposition="withdrawn", bytes=ABSENT, evidence={"basis": "inferred", "from": "the session's manifest in the tree",
                                                                         "reason": info["withdrawn"], "occurrence": info.get("withheldOccurrence")})
        elif info and info.get("url"):
            row.update(disposition="public", bytes=CLAIMED, url=info["url"],
                       evidence={"basis": "inferred", "from": "the URL in the session's manifest in the tree: an earlier promotion verified "
                                                               "it when it was uploaded, and no receipt of that was kept"})
        else:
            row.update(disposition="pending", bytes=OPEN, evidence=None)
            open_items.append(f"trace {sid}/{sha}: " + ("named by a commit and published nowhere on record" if info is not None else
                                                         f"the binding is missing ({row['binding']})"))
        traces.append(row)
    legacy = [{"kind": "legacy-trailer", "session": sid, "commit": c["commit"]} for c in rows.values() for sid in c["legacy_trailers"]]
    orig = promote.originals(s, commits, head) if archive else {"jobs": 0, "by_kind": {}, "occurrences": [], "unverified": [], "gaps": [], "note": "not asked"}
    originals = [{"kind": "original", "occurrence": o["id"], "of": o["kind"], "job": o["job"], "session": o["session"], "access": o["access"],
                  "custody": o["state"], "bytes": VERIFIED if o["state"] == "remote_verified" else ABSENT if o["state"] == "missing_input" else OPEN}
                 for o in orig["occurrences"]]
    gaps = [{"kind": "job-gap", "job": job, "bytes": ABSENT,
             "why": "no original in the archive: collected before capture began, or on a machine whose archive this one cannot see"} for job in orig["gaps"]]
    open_items += [f"original {u}" for u in orig["unverified"]]
    tree = promote.tree_of(s, head)
    test = promote.covering(s, tree)
    decisions = s.decision_problems(head)
    open_items += [f"decision {d}" for d in decisions]
    doc = {
        "schema": INVENTORY_SCHEMA, "repository": repository(s), "base": base, "frozen": head, "tree": tree, "built_at": utc(),
        "expected": {"commits": len(commits), "merges": sum(c["merge"] for c in commits), "trace_snapshots": len(traces),
                     "trailers": sum(len(r["trailers"]) for r in rows.values()), "legacy_trailers": len(legacy),
                     "jobs": len({j for r in rows.values() for j in r["jobs"]}), "sessions": len(sessions)},
        "held": {"traces": _count(traces, "disposition"), "trace_bytes": _count(traces, "bytes"), "originals": _count(originals, "bytes"),
                 "originals_by_kind": orig["by_kind"], "job_gaps": len(gaps), "bindings": _count([m["binding"] for m in members], "basis")},
        "test": {"covering_run": test, "tree": tree}, "policy": {"redaction": s.REDACTION_POLICY, "decisions_open": len(decisions)},
        "archive_note": orig.get("note"), "open": open_items, "closed": not open_items and test is not None,
        "members": {"commits": members, "traces": traces, "legacy_trailers": legacy, "originals": originals, "job_gaps": gaps},
    }
    doc["digest"] = qualified(hashlib.sha256(canonical({k: v for k, v in doc.items() if k != "built_at"})).hexdigest())
    return doc


def _count(rows: list[dict], key: str) -> dict:
    out: dict = {}
    for r in rows:
        out[r[key]] = out.get(r[key], 0) + 1
    return dict(sorted(out.items()))


# --------------------------------------------------------------------------- beside the receipt of an earlier writer

def compare(new: dict, old: dict) -> dict:
    """What the release inventory says beside what a promotion of the earlier writer recorded
    (`itl-promotion-inventory/v1`), member by member. A v1 trace is `SESSION/<12 hex>`: it is resolved to a full
    digest only when exactly one trailer of that session in the range begins with it, and an ambiguous or
    unmatched one is listed, never guessed."""
    out = {"schema": "itl-release-shadow/v1", "old": old.get("promotion"), "old_schema": old.get("schema")}
    mine, theirs = {m["commit"] for m in new["members"]["commits"]}, {c["commit"] for c in old["commits"]}
    out["commits"] = {"same": len(mine & theirs), "only_new": sorted(mine - theirs), "only_old": sorted(theirs - mine)}
    jobs_new = {j for m in new["members"]["commits"] for j in m["jobs"]}
    jobs_old = {j for c in old["commits"] for j in c["jobs"]}
    out["jobs"] = {"same": len(jobs_new & jobs_old), "only_new": sorted(jobs_new - jobs_old), "only_old": sorted(jobs_old - jobs_new)}
    by_session: dict[str, list[dict]] = {}
    for t in new["members"]["traces"]:
        by_session.setdefault(t["session"], []).append(t)
    matched, ambiguous, unmatched, differs = set(), [], [], []
    for disposition in ("public", "withdrawn"):
        for name in old["trace_logs"].get(disposition, []):
            sid, _, prefix = name.rpartition("/")
            found = [t for t in by_session.get(sid, []) if t["digest"].split(":", 1)[1].startswith(prefix)]
            if len(found) > 1:
                ambiguous.append(name)
            elif not found:
                unmatched.append(name)
            else:
                matched.add((sid, found[0]["digest"]))
                if found[0]["disposition"] != disposition:
                    differs.append(f"{sid}/{found[0]['digest']}: {disposition} then, {found[0]['disposition']} now")
    extra = sorted(f"{t['session']}/{t['digest']}" for t in new["members"]["traces"] if (t["session"], t["digest"]) not in matched)
    out["traces"] = {"same": len(matched), "only_new": extra, "only_old": sorted(unmatched), "ambiguous_prefixes": sorted(ambiguous),
                     "disposition_differs": differs}
    occ_new = {o["occurrence"]: o for o in new["members"]["originals"]}
    occ_old = {o["id"]: o for o in old["originals"]["occurrences"]}
    later = sorted(i for i in occ_new if i not in occ_old and i[:16] > (old.get("promotion") or "")[:16])
    out["originals"] = {"same": len(set(occ_new) & set(occ_old)), "only_old": sorted(set(occ_old) - set(occ_new)),
                        "only_new_sealed_since": len(later), "only_new_other": sorted(set(occ_new) - set(occ_old) - set(later)),
                        "state_differs": sorted(f"{i}: {occ_old[i]['state']} then, {occ_new[i]['custody']} now" for i in set(occ_new) & set(occ_old)
                                                if occ_old[i]["state"] != occ_new[i]["custody"])}
    gaps_new, gaps_old = {g["job"] for g in new["members"]["job_gaps"]}, set(old["originals"].get("gaps") or [])
    out["job_gaps"] = {"same": len(gaps_new & gaps_old), "only_new": sorted(gaps_new - gaps_old), "only_old": sorted(gaps_old - gaps_new)}
    out["unaccounted"] = (len(out["commits"]["only_new"]) + len(out["commits"]["only_old"]) + len(out["jobs"]["only_new"]) + len(out["jobs"]["only_old"])
                          + len(extra) + len(unmatched) + len(ambiguous) + len(differs) + len(out["originals"]["only_old"])
                          + len(out["originals"]["only_new_other"]) + len(out["job_gaps"]["only_new"]) + len(out["job_gaps"]["only_old"]))
    return out


def old_promotion(s, ident: str) -> tuple[dict, dict]:
    """(receipt, inventory) of a promotion the earlier writer made, from this machine's record of it."""
    folder = promote.promotions(s) / ident
    try:
        return json.loads((folder / "receipt.json").read_text()), json.loads((folder / "inventory.json").read_text())
    except (OSError, ValueError) as e:
        raise RuntimeError(f"this machine has no record of promotion {ident} ({folder}): {type(e).__name__}. Its inventory is an occurrence "
                           "in the private archive (`artifacts.py list --kind promotion-inventory`), which `fetch` restores") from None


def summary(doc: dict, shadow: dict | None = None) -> str:
    e, h = doc["expected"], doc["held"]
    test = doc["test"]["covering_run"]
    lines = [f"# Release inventory {doc['frozen'][:12]}", "",
             f"`{doc['repository']}`: {doc['base'][:12]} -> {doc['frozen'][:12]}, tree {doc['tree'][:12]}. Inventory {doc['digest'][:19]}…, {doc['schema']}.",
             "", "## Expected, from Git", "",
             f"{e['commits']} commit(s) ({e['merges']} merge(s)), {e['trailers']} trace line(s) naming {e['trace_snapshots']} snapshot(s) of {e['sessions']} "
             f"session(s), {e['legacy_trailers']} trace line(s) from before logs were named by their hash, {e['jobs']} job result(s).",
             "", "## Held", "",
             f"Traces by disposition: {h['traces'] or 'none'}; their bytes: {h['trace_bytes'] or 'none'}.",
             f"Originals by state of their bytes: {h['originals'] or 'none'}; {h['job_gaps']} job(s) are disclosed gaps. "
             + (f"Note: {doc['archive_note']}." if doc.get("archive_note") else ""),
             f"Commit bindings: {h['bindings']}.",
             f"Default run: " + (f"a passed run covers the tree (tree {test['tree'][:12]}, {test['when']})." if test else "no passed run covers the tree."),
             "", f"## Open: {len(doc['open'])}", ""]
    lines += [f"- {item}" for item in doc["open"][:40]] + ([f"- ... and {len(doc['open']) - 40} more"] if len(doc["open"]) > 40 else [])
    lines.append(f"\n{'CLOSED: every expected member has a receipt, and a run covers the tree.' if doc['closed'] else 'NOT CLOSED.'}")
    if shadow:
        lines += ["", f"## Beside promotion {shadow['old']} ({shadow['old_schema']})", ""]
        for part in ("commits", "jobs", "traces", "originals", "job_gaps"):
            row = shadow[part]
            lines.append(f"- {part}: {row['same']} the same; " + "; ".join(
                f"{key.replace('_', ' ')}: {len(value) if isinstance(value, list) else value}" for key, value in row.items() if key != "same"))
            for key, value in row.items():
                if isinstance(value, list) and value:
                    lines += [f"    - {key.replace('_', ' ')}: {v}" for v in value[:10]] + ([f"    - ... and {len(value) - 10} more"] if len(value) > 10 else [])
        lines.append(f"\n{shadow['unaccounted']} difference(s) not accounted for.")
    return "\n".join(lines) + "\n"


def cmd_inventory(s, args: list[str]) -> int:
    """`sync.py promote --inventory ...`: read-only, and it reads no working copy."""
    as_json = "--json" in args
    args = [a for a in args if a != "--json"]
    options = dict(zip(args[::2], args[1::2]))
    if len(args) % 2 or set(options) - {"--rev", "--base", "--of"} or not ({"--rev", "--of"} & set(options)):
        print("usage: sync.py promote --inventory (--rev REV [--base REV] | --of PROMOTION) [--json]", file=sys.stderr)
        return 2
    real = s.jj
    s.jj = lambda *a: real(*a) if "--ignore-working-copy" in a else real("--ignore-working-copy", *a)
    try:
        shadow = old = None
        if "--of" in options:
            receipt, old = old_promotion(s, options["--of"])
            base, head, manifests_at = receipt["base"], receipt["frozen"], receipt.get("candidate")
        else:
            import checkpoint
            head = checkpoint.resolve(s, options["--rev"])["commit"]
            base = checkpoint.resolve(s, options["--base"])["commit"] if "--base" in options else remote_ref(s, MAIN)
            manifests_at = None
            if base is None or not have(s, base) or not is_ancestor(s, base, head):
                print(f"no inventory: {(base or 'no ' + MAIN)[:12]} is not an ancestor of {head[:12]} in this repository", file=sys.stderr)
                return 1
        doc = inventory(s, base, head, manifests_at)
        if old is not None:
            shadow = compare(doc, old)
    except (RuntimeError, ValueError) as e:
        print(f"no inventory: {e}", file=sys.stderr)
        return 1
    finally:
        s.jj = real
    print(json.dumps({"inventory": doc, **({"shadow": shadow} if shadow else {})}, indent=1) if as_json else summary(doc, shadow))
    return 0
