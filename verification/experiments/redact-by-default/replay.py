#!/usr/bin/env python3
"""The acceptance replays of `llm-dlc/loops/in-the-loop-redact-by-default-brief.md`, on the logs of jsoup #2595's
generation (the sessions whose 105 HTML Standard section numbers were read as addresses on 2026-12-04, VF-109).

    python3 verification/experiments/redact-by-default/replay.py world --scratch DIR   # redaction and restore
    python3 verification/experiments/redact-by-default/replay.py keys --scratch DIR    # keyed ids and re-keying

`world` builds a scratch world and drives this checkout's own `sync.py` in it, as a subprocess, the way an agent and
a person would: a repository of its own (jj, with a bare git remote), a home folder of its own (so the tool reads no
literal, token or session of this machine), a state folder of its own (so the key of the finding ids is a made-up
one and no cache, record or fact of this machine is read or written), a folder that stands in for the CDN and one
for the private archive's store, all set up as a promotion's rehearsal sets them up (rehearsal.environment): the
writer itself refuses to run unless its remote, its CDN and its store are such folders (rehearsal.out_of_bounds).
Nothing real is promoted, pushed, uploaded or approved, and no default run is run: the stand-in line has no test,
and the writer is told so, as a rehearsal tells it.

  1. Redaction. A stand-in phase's session has, as its transcript, the published form of a jsoup generation log as
     it was sealed under redaction policy 9: the section numbers stand in it as found. `sync.py commit` seals it
     under policy 10. The replay counts the markers, asks `check` what it says, shows that the phase's line changes
     no allow list and that its decisions are in order, and checkpoints it to the stand-in remote.
  2. Restore. The phase is promoted on the stand-ins (`sync.py release`), which publishes its log in the folder. The
     session writes on and commits again: a second log, not uploaded. A copy of the allow list is given the
     approvals the real one got on 2026-12-04 (the entries as a person approved them, written by this script into
     the scratch repository and recorded as a person's in the scratch state: the stand-in for their approval). The
     second promotion then seals the second log again with the values put back and publishes that, and its
     receipt names both digests; the first log's bytes in the folder are what they were.

`keys` runs in this checkout, with this machine's own state:

  3. Keyed ids. The 105 proposal ids commit `rnxxpwrx` published are plain hashes: the replay counts how many it
     recovers by hashing dotted numbers, and how many marker ids of the same values it matches that way (none, under
     the machine's key and under a made-up one). Then `sync.py allow rekey --copy` on a copy of the real list:
     every approved entry's decision is the one it was, and each is named under this machine's key.

It prints counts and digests, and writes them to DIR/result-*.json: never a value that is not already public in the
allow list, and never a transcript. The section numbers themselves are approved, published values today.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import hmac
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
TOOLS = REPO / "llm-dlc" / "tools"
PROPOSED_AT = "rnxxpwrx"  # the generation's own proposal of its 105 findings, 2026-12-04 (VF-109)
STAND_IN = "5e55104e-0000-4000-8000-00000000d0c5"  # the stand-in phase's session
NAME = "redact-by-default-replay"  # the scratch world's name, as a rehearsal names its own
NO_TESTS = "a replay against stand-ins, on a made-up line that has no test"  # as a rehearsal tells its writer (rehearsal.SKIPPED)


def run(argv, cwd=None, env=None, check=True) -> subprocess.CompletedProcess:
    r = subprocess.run(list(map(str, argv)), cwd=cwd, env=env, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"{' '.join(map(str, argv))} failed ({r.returncode}):\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}")
    return r


def jj_here(*args) -> str:
    return run(["jj", "--ignore-working-copy", *args], cwd=REPO).stdout


def allowlist_at(rev: str) -> dict:
    return json.loads(jj_here("file", "show", "-r", rev, "llm-dlc/allowlist.json"))["entries"]


def proposed_then() -> dict[str, dict]:
    """The proposals the generation's commit added to the allow list: id -> entry, as published that day."""
    before, after = allowlist_at(PROPOSED_AT + "-"), allowlist_at(PROPOSED_AT)
    return {fid: e for fid, e in after.items() if fid not in before and e.get("status") == "proposed"}


def approved_since(proposals: dict[str, dict]) -> dict[str, dict]:
    """Those proposals as the allow list of this checkout holds them now: approved, with their values."""
    now = json.loads((REPO / "llm-dlc" / "allowlist.json").read_text())["entries"]
    return {fid: now[fid] for fid in proposals if now.get(fid, {}).get("status") == "approved" and isinstance(now[fid].get("value"), str)}


def trailers(rev: str) -> list[tuple[str, str]]:
    return re.findall(r"^LLM-Trace: (\S+) sha256:([0-9a-f]{64})\s*$", jj_here("log", "--no-graph", "-r", rev, "-T", "description"), re.M)


def stored_log(sid: str, sha: str) -> bytes | None:
    """The log's content from a workspace of this repository that stores it, when it holds the content of its name."""
    roots = [REPO]
    for name in jj_here("workspace", "list", "-T", 'name ++ "\\n"').split():
        r = run(["jj", "--ignore-working-copy", "workspace", "root", "--name", name], cwd=REPO, check=False)
        if r.returncode == 0 and r.stdout.strip():
            roots.append(Path(r.stdout.strip()))
    for root in roots:
        path = root / "llm-dlc" / "traces" / sid / "logs" / f"{sha}.jsonl.gz"
        try:
            data = gzip.decompress(path.read_bytes())
        except (OSError, EOFError, gzip.BadGzipFile):
            continue
        if hashlib.sha256(data).hexdigest() == sha:
            return data
    return None


def generation_log(values: list[str]) -> tuple[str, str, bytes]:
    """The log of the generation that holds the most of the section numbers as found: (session, log, content)."""
    best = None
    for sid, sha in trailers(PROPOSED_AT):
        data = stored_log(sid, sha)
        if data is None:
            continue
        held = sum(1 for v in values if v.encode() in data)
        if best is None or held > best[0]:
            best = (held, sid, sha, data)
    if best is None or not best[0]:
        raise SystemExit("no log of the generation is stored in a workspace of this machine with a section number in it")
    return best[1], best[2], best[3]


# --------------------------------------------------------------------------- the scratch world

class World:
    def __init__(self, scratch: Path) -> None:
        self.root = scratch / NAME
        if self.root.exists():
            shutil.rmtree(self.root)
        self.line, self.home, self.state = self.root / "line", self.root / "home", self.root / "state"
        self.cdn, self.remote = self.root / "cdn", self.root / "remote.git"
        for folder in (self.line, self.home, self.state, self.cdn, self.root / "store"):
            folder.mkdir(parents=True)
        (self.root / "rehearsal").write_text(NAME + "\n")  # the mark of a folder whose CDN is a stand-in (sync.REHEARSAL_MARK)
        (self.root / "jj.toml").write_text("")
        keep = {k: v for k, v in os.environ.items() if k in ("PATH", "LANG", "LC_ALL", "TMPDIR", "USER")}
        self.env = {**keep, "HOME": str(self.home), "XDG_STATE_HOME": str(self.state),
                    "ITL_ORIGINALS_HOME": str(self.root / "originals"), "ITL_ORIGINALS_STORE": f"dir:{self.root / 'store'}",
                    "ITL_ORIGINALS_CACHE": str(self.root / "originals-cache"), "ITL_ORIGINALS_UPLOAD": "manual",
                    "ITL_REHEARSAL": NAME, "LLM_TRACES_CDN": f"dir:{self.cdn}", "ITL_TRANSFERS_HOME": str(self.root / "transfers"),
                    "JJ_USER": "Made Up", "JJ_EMAIL": "made-up@example.com", "JJ_CONFIG": str(self.root / "jj.toml"),
                    "GIT_CONFIG_GLOBAL": str(self.root / "gitconfig"), "CLAUDE_CODE_SESSION_ID": STAND_IN, "CLAUDECODE": "1"}
        # The tools of this checkout, and the pages they render from; no trace, queue or decision of this repository.
        (self.line / "llm-dlc").mkdir()
        shutil.copytree(TOOLS, self.line / "llm-dlc" / "tools", ignore=shutil.ignore_patterns("__pycache__", "test_*"))
        for name in ("pricing.json", "summary-template.md", "traces-readme-template.md"):
            shutil.copy(REPO / "llm-dlc" / name, self.line / "llm-dlc" / name)
        shutil.copytree(REPO / "lib" / "tools", self.line / "lib" / "tools", ignore=shutil.ignore_patterns("__pycache__", "test_*"))
        (self.line / "verification").mkdir()
        shutil.copy(REPO / "verification" / "layout.py", self.line / "verification" / "layout.py")  # the writer reads where results live
        (self.line / ".gitignore").write_text("llm-dlc/traces/*/logs/\n__pycache__/\n")
        (self.line / "lib.txt").write_text("the line before the phase\n")
        run(["git", "init", "-q", "--bare", self.remote])
        self.jj("git", "init", "--colocate")
        (self.line / ".git" / "in-the-loop-rehearsal").write_text(NAME + "\n")  # this checkout is that world's (sync.rehearsal_checkout)
        run(["git", "-C", self.line, "remote", "add", "origin", self.remote])
        self.jj("commit", "-m", "The line before the phase")
        self.base = self.commit_id("@-")
        self.jj("bookmark", "set", "main", "-r", "@-")
        self.jj("git", "push", "--bookmark", "main", "--remote", "origin")
        self.transcript = self.home / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(self.line)) / f"{STAND_IN}.jsonl"
        self.transcript.parent.mkdir(parents=True)

    def jj(self, *args, check=True) -> subprocess.CompletedProcess:
        return run(["jj", "--quiet", *args], cwd=self.line, env=self.env, check=check)

    def sync(self, *args, check=True) -> subprocess.CompletedProcess:
        return run([sys.executable, "llm-dlc/tools/sync.py", *args], cwd=self.line, env=self.env, check=check)

    def promote(self, rev: str) -> subprocess.CompletedProcess:
        """Checkpoint the commit, have the archive's uploader verify what it holds (in the store's folder), and promote
        it on the stand-ins."""
        self.sync("checkpoint", "--rev", rev)
        run([sys.executable, "llm-dlc/tools/artifacts.py", "upload"], cwd=self.line, env=self.env, check=False)
        return self.sync("release", "--rev", rev, "--skip-tests", NO_TESTS, check=False)

    def served_logs(self) -> dict[str, bytes]:
        folder = self.cdn / "raw-traces" / STAND_IN
        return {p.name.split(".")[0]: gzip.decompress(p.read_bytes()) for p in sorted(folder.glob("*.jsonl.gz"))} if folder.is_dir() else {}

    def commit_id(self, rev: str) -> str:
        return self.jj("log", "--no-graph", "-r", rev, "-T", "commit_id").stdout.strip()

    def manifest(self) -> dict:
        return json.loads((self.line / "llm-dlc" / "traces" / STAND_IN / "manifest.json").read_text())

    def log(self, sha: str) -> bytes:
        return gzip.decompress((self.line / "llm-dlc" / "traces" / STAND_IN / "logs" / f"{sha}.jsonl.gz").read_bytes())

    def served(self, sha: str) -> bytes | None:
        path = self.cdn / "raw-traces" / STAND_IN / f"{sha}.jsonl.gz"
        return gzip.decompress(path.read_bytes()) if path.exists() else None

    def in_world(self, code: str) -> dict:
        """Run a few lines against this world's sync module (its key, its allow list), and take their JSON answer."""
        r = run([sys.executable, "-c", "import json, sys\nsys.path.insert(0, 'llm-dlc/tools')\nimport sync, redaction_rules\n" + code],
                cwd=self.line, env=self.env)
        return json.loads(r.stdout.splitlines()[-1])


MARKER = re.compile(rb"\[REDACTED:([a-z-]+)#([0-9a-f]{16})\]")


def markers(data: bytes) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for kind, mid in MARKER.findall(data):
        out.setdefault(kind.decode(), {}).setdefault(mid.decode(), 0)
        out[kind.decode()][mid.decode()] += 1
    return out


def check_summary(text: str) -> dict:
    last = [line for line in text.splitlines() if "error(s)" in line and "note(s)" in line][-1]
    errors, warnings, notes = map(int, re.search(r"(\d+) error\(s\), (\d+) warning\(s\).*?(\d+) note\(s\)", last).groups())
    return {"errors": errors, "warnings": warnings, "notes": notes,
            "error_lines": [line[:300] for line in text.splitlines() if line.startswith("ERROR")],
            "warning_lines": [line[:300] for line in text.splitlines() if line.startswith("warn")],
            "session_notes": [line[:400] for line in text.splitlines() if line.startswith("note") and STAND_IN in line]}


def world(scratch: Path) -> dict:
    started = time.time()
    proposals = proposed_then()
    approved = approved_since(proposals)
    values = sorted(e["value"] for e in approved.values())
    sid, sha, sealed_9 = generation_log(values)
    lines = sealed_9.splitlines(keepends=True)
    # The session's first commit, and what it writes afterwards: the cut is where half the section numbers have been
    # written, so that the published log holds some and the one sealed afterwards holds them all.
    seen, cut = set(), len(lines)
    for i, line in enumerate(lines):
        seen.update(v for v in values if v not in seen and v.encode() in line)
        if len(seen) * 2 >= len(values):
            cut = i + 1
            break
    w = World(scratch)
    result: dict = {"source": {"proposed_at": PROPOSED_AT, "proposals": len(proposals), "approved_since": len(approved),
                               "session": sid, "log": sha, "bytes": len(sealed_9), "lines": len(lines),
                               "values_in_it_as_found": sum(1 for v in values if v.encode() in sealed_9)}}

    # ----- 1. Redaction: the phase's session is sealed under policy 10, with no allow list at all.
    w.transcript.write_bytes(b"".join(lines[:cut]))
    (w.line / "phase.md").write_text("A stand-in phase's brief.\n")
    made = w.sync("commit", "-m", "A stand-in phase writes its brief", "-m", "Made by the replay of redaction by default: nothing here is real work.")
    first = w.manifest()["commits"][-1]["log_sha256"]
    log_1 = w.log(first)
    found = markers(log_1)
    ids = w.in_world("print(json.dumps({v: sync.finding_id('public-ip', v)[:16] for v in json.loads(sys.stdin.read())}))"
                     .replace("sys.stdin.read()", repr(json.dumps(values))))
    in_first = [v for v in values if v.encode() in b"".join(lines[:cut])]
    scan = w.in_world(f"r = sync.Redactor()\nleaks, review = r.raw_hits(sync.load_log({STAND_IN!r}, {first!r}).decode())\n"
                      "print(json.dumps({'leaks': sorted(leaks), 'review': {k: len(v) for k, v in review.items()}}))")
    check = check_summary(w.sync("check", check=False).stdout)
    phase = w.commit_id("@-")
    changed = w.jj("diff", "--from", w.base, "--to", phase, "--name-only").stdout.split()
    decisions = w.sync("decisions", "--at", phase, check=False)
    w.sync("checkpoint", "--bootstrap")
    landed = w.sync("checkpoint", "--rev", phase, check=False)
    develop = run(["git", "-C", w.remote, "rev-parse", "-q", "--verify", "refs/heads/develop"], check=False).stdout.strip()
    result["redaction"] = {
        "policy": w.manifest().get("redaction_policy"), "log": first, "bytes": len(log_1),
        "markers": {kind: {"values": len(rows), "occurrences": sum(rows.values())} for kind, rows in sorted(found.items())},
        "section_numbers_in_the_part_sealed": len(in_first),
        "section_numbers_marked": sum(1 for v in in_first if ids[v] in found.get("public-ip", {})),
        "section_numbers_still_found_by_the_rules": scan["review"].get("public-ip", 0), "leaks": scan["leaks"], "left_to_review": scan["review"],
        "commit_said": [line for line in made.stdout.splitlines() if "error(s)" in line][-1:],
        "check": check,
        "phase_changed": sorted(changed), "allow_list_changed": any("allowlist" in p for p in changed),
        "decisions_in_order": decisions.returncode == 0, "checkpoint": landed.returncode, "develop_is_the_phase": develop == phase,
    }

    # ----- 2. Restore: the phase is promoted on the stand-ins, which publishes its log; the session writes on; a
    # person approves, on this world's copy; the next promotion seals the log that was not uploaded again.
    first_promotion = w.promote(phase)
    published = w.served_logs()
    w.transcript.write_bytes(b"".join(lines))
    (w.line / "phase.md").write_text("A stand-in phase's brief.\nAnd its second part.\n")
    w.sync("commit", "-m", "The stand-in phase writes on", "-m", "Made by the replay of redaction by default.")
    second = w.manifest()["commits"][-1]["log_sha256"]
    log_2 = w.log(second)
    # The approvals, as the real list got them on 2026-12-04, on this world's copy: the entries a person approved,
    # under this world's key, recorded as theirs in this world's state. No command of a person's is run or imitated.
    w.in_world("entries = json.loads(" + repr(json.dumps(list(approved.values()))) + ")\n"
               "named = {sync.finding_id(e['kind'], e['value']): e for e in entries}\n"
               "sync.save_allowlist(named, {'scheme': 'hmac-sha256', 'key': sync.finding_key_id()})\n"
               "sync.record_decisions(sync.ALLOWLIST.name, named)\nprint(json.dumps(len(named)))")
    w.sync("commit", "-m", "The allow list, with the approvals of 2026-12-04 on this copy", "-m", "Made by the replay of redaction by default.")
    head = w.commit_id("@-")
    notes_after = check_summary(w.sync("check", check=False).stdout)
    second_promotion = w.promote(head)
    now = w.served_logs()
    new = sorted(set(now) - set(published))
    restored = now[new[0]] if len(new) == 1 else None
    in_second = [v for v in values if v.encode() in sealed_9]
    back = {v for v in in_second if restored is not None and ids[v] not in markers(restored).get("public-ip", {}) and v.encode() in restored}
    sealed_under_approval = w.in_world(f"print(json.dumps(sync.sha256(sync.Redactor()(open({str(w.transcript)!r}).read()))))")
    shown = w.sync("release", "show", head, check=False).stdout
    trace = w.sync("trace", head, check=False).stdout
    receipt = json.loads(w.sync("release", "show", head, "--json", check=False).stdout or "{}").get("record") or {}
    main = run(["git", "-C", w.remote, "rev-parse", "-q", "--verify", "refs/heads/main"], check=False).stdout.strip()
    said = lambda r: [line.strip()[:300] for line in (r.stdout + r.stderr).splitlines() if "sealed again" in line or line.startswith("not promoted")]
    result["restore"] = {
        "first_promotion": first_promotion.returncode, "first_promotion_said": said(first_promotion),
        "published": sorted(published), "published_is_the_phase_log": sorted(published) == [first],
        "section_numbers_marked_in_the_published_log": sum(1 for v in in_first if ids[v] in markers(published.get(first, b"")).get("public-ip", {})),
        "second_log": second, "markers_of_section_numbers_in_it": sum(1 for v in in_second if ids[v] in markers(log_2).get("public-ip", {})),
        "check_before_the_promotion": notes_after["session_notes"], "check_errors": notes_after["errors"], "check_warnings": notes_after["warnings"],
        "second_promotion": second_promotion.returncode, "second_promotion_said": said(second_promotion),
        "main_is_the_head": main == head,
        "sealed_again_as": new, "the_log_as_first_sealed_was_published": second in now,
        "section_numbers_put_back": len(back), "of": len(in_second),
        "markers_left_in_it": {kind: len(rows) for kind, rows in markers(restored or b"").items()},
        "its_name_is_its_content": restored is not None and hashlib.sha256(restored).hexdigest() == new[0],
        "equals_sealing_under_the_approval": new == [sealed_under_approval],
        "published_log_unchanged": first in published and now.get(first) == published[first] and hashlib.sha256(now[first]).hexdigest() == first,
        "published_log_still_holds_its_markers": sum(1 for v in in_first if ids[v] in markers(now.get(first, b"")).get("public-ip", {})),
        "record_says": [line.strip()[:300] for line in shown.splitlines() if "sealed again" in line],
        "receipt_names_both": receipt.get("resealed") == [f"{STAND_IN}/sha256:{second}=sha256:{new[0]}"] if new else False,
        "trace_says": [line.strip()[:300] for line in trace.splitlines() if "sealed again" in line or "published as" in line],
    }
    result["seconds"] = round(time.time() - started, 1)
    return result


# --------------------------------------------------------------------------- keyed ids, in this checkout

def keys(scratch: Path) -> dict:
    sys.path.insert(0, str(TOOLS))
    import redaction_rules
    import sync
    started = time.time()
    proposals = proposed_then()
    approved = approved_since(proposals)
    values = {e["value"] for e in approved.values()}
    # Dotted numbers of four parts, as a table of contents numbers its sections: the first three up to 31, the last to 99.
    candidates = (f"{a}.{b}.{c}.{d}" for a in range(32) for b in range(32) for c in range(32) for d in range(100))
    published = set(proposals)                                       # what the commit published: plain hashes
    keyed = {sync.finding_id("public-ip", v)[:16] for v in values}   # what a marker of the same value holds now
    made_up = os.urandom(32)
    other = {redaction_rules.finding_id("public-ip", v, made_up)[:16] for v in values}
    tried = recovered = by_plain = by_bare = 0
    for candidate in candidates:
        tried += 1
        plain = redaction_rules.unkeyed_id("public-ip", candidate)
        recovered += plain in published
        by_plain += plain[:16] in keyed or plain[:16] in other
        bare = hashlib.sha256(candidate.encode()).hexdigest()[:16]
        by_bare += bare in keyed or bare in other
    enumerated = round(time.time() - started, 1)
    # An attacker's own key is no better than none: the marker ids of the same values under two keys share nothing.
    copy = scratch / "allowlist-copy.json"
    scratch.mkdir(parents=True, exist_ok=True)
    shutil.copy(REPO / "llm-dlc" / "allowlist.json", copy)
    before = json.loads(copy.read_text())["entries"]
    said = run([sys.executable, str(TOOLS / "sync.py"), "allow", "rekey", "--copy", copy], cwd=REPO)
    doc = json.loads(copy.read_text())
    after = doc["entries"]
    decisions = lambda found: sorted(json.dumps(e, sort_keys=True, ensure_ascii=False) for e in found.values() if e.get("status") == "approved")
    named = sum(1 for fid, e in after.items() if e.get("status") == "approved" and fid == sync.finding_id(e["kind"], e["value"]))
    plain_after = sum(1 for fid, e in after.items() if e.get("status") == "approved" and fid == redaction_rules.unkeyed_id(e["kind"], e["value"]))
    return {
        "enumeration": {"candidates": tried, "seconds": enumerated, "proposal_ids_published": len(published),
                        "values_recovered_from_the_published_ids": recovered,
                        "marker_ids_of_the_same_values": len(keyed), "matched_by_the_plain_hash": by_plain, "matched_by_a_bare_hash": by_bare,
                        "shared_between_two_keys": len(keyed & other)},
        "rekey": {"entries": len(before), "approved": sum(1 for e in before.values() if e.get("status") == "approved"),
                  "proposed": sum(1 for e in before.values() if e.get("status") == "proposed"),
                  "said": [line[:300] for line in said.stdout.splitlines() if not line.startswith("wrote ")],  # that line names the scratch folder
                  "every_approved_decision_kept": decisions(after) == decisions(before),
                  "approved_named_under_the_key": named, "approved_still_named_by_the_plain_hash": plain_after,
                  "ids": doc.get("ids", {}).get("scheme")},
        "seconds": round(time.time() - started, 1),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("part", choices=("world", "keys"))
    parser.add_argument("--scratch", required=True, type=Path)
    args = parser.parse_args()
    scratch = args.scratch.expanduser().resolve()
    if REPO in scratch.parents or scratch == REPO:
        raise SystemExit("the scratch folder must be outside the checkout")
    real = hashlib.sha256((REPO / "llm-dlc" / "allowlist.json").read_bytes()).hexdigest()
    result = world(scratch) if args.part == "world" else keys(scratch)
    result["the_real_allow_list_is_unchanged"] = hashlib.sha256((REPO / "llm-dlc" / "allowlist.json").read_bytes()).hexdigest() == real
    out = scratch / f"result-{args.part}.json"
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
