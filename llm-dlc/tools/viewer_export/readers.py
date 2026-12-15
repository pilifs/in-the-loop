"""
Current-format pinned source readers for in-the-loop@2.

Documented reader interface (shared with Agent C):
    from viewer_export.readers import SourceInputs, read_pinned_rows, read_pinned_bundle

    inputs = SourceInputs(repo_root=Path("."), git_sha="<40-hex>", watcher_root=Path("."))
    for row in read_pinned_rows(inputs):
        # row == {"type": str, "key": str, "data": dict}
        ...
"""

from __future__ import annotations

import dataclasses
import hashlib
import functools
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterator, Sequence

from . import ledger_reader, coverage_policy, finding_records
from . import wire

TOOLS_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT_GUESS = TOOLS_DIR.parent.parent
for _p in (TOOLS_DIR, REPO_ROOT_GUESS / "jobs", REPO_ROOT_GUESS / "verification"):
    if _p.exists() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


def _one_line(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _commit_key(value: Any) -> str:
    """Matches commit_writer.key(): SHA-256 of compact ASCII sorted-key JSON."""
    raw = json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def trace_destination(session_id: str, digest: str) -> str:
    """Matches writer_publication.destination(session, digest)."""
    return _commit_key(["trace-cdn", session_id, digest])


def _cache_tmp_base() -> Path | None:
    """Prefer ~/.cache/in-the-loop/viewer-export-tmp (off /tmp per operating-notes.md)."""
    base = Path.home() / ".cache" / "in-the-loop" / "viewer-export-tmp"
    try:
        base.mkdir(parents=True, exist_ok=True)
        return base
    except OSError:
        return None


# ---- Pinned read-only Git reader --------------------------------------------


class GitPinned:
    """Read-only reader for Git objects at one pinned 40-hex commit SHA."""

    def __init__(self, repo_root: Path, rev: str) -> None:
        self.repo_root = Path(repo_root).resolve()
        self.sha = self._git_text("rev-parse", "--verify", f"{rev}^{{commit}}").strip()
        wire.validate_sha40(self.sha, label="git_sha")

    def _env(self) -> dict[str, str]:
        env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE")}
        env["GIT_OPTIONAL_LOCKS"] = "0"
        return env

    def _git_bytes(self, *args: str, input_bytes: bytes | None = None) -> bytes:
        proc = subprocess.run(
            ["git", "-C", str(self.repo_root), "--no-replace-objects", *args],
            input=input_bytes,
            capture_output=True,
            check=True,
            env=self._env(),
        )
        return proc.stdout

    def _git_text(self, *args: str, input_text: str | None = None) -> str:
        raw = self._git_bytes(
            *args,
            input_bytes=input_text.encode("utf-8") if input_text is not None else None,
        )
        return raw.decode("utf-8", errors="replace")

    def commit_at(self) -> str:
        raw = self._git_text("show", "-s", "--format=%cI", self.sha).strip()
        return wire.format_protocol_ts(raw)

    def list_paths(self, *prefixes: str) -> list[str]:
        args = ["ls-tree", "-r", "--name-only", self.sha]
        if prefixes:
            args.extend(["--", *prefixes])
        out = self._git_text(*args)
        return [line for line in out.split("\n") if line]

    def regular_paths(self, paths: Sequence[str]) -> set[str]:
        """Check mode and exact path in this pin without materializing large evidence files."""
        files = set()
        for offset in range(0, len(paths), 128):
            raw = self._git_bytes("--literal-pathspecs", "ls-tree", "-z", self.sha,
                                  "--", *paths[offset:offset + 128])
            for row in filter(None, raw.split(b"\0")):
                meta, path = row.split(b"\t", 1)
                if meta.startswith((b"100644 blob ", b"100755 blob ")):
                    files.add(path.decode("utf-8"))
        return files.intersection(paths)

    def read_many(self, paths: Sequence[str]) -> dict[str, bytes]:
        if not paths:
            return {}
        unique_paths = list(dict.fromkeys(paths))
        spec = "".join(f"{self.sha}:{p}\n" for p in unique_paths).encode("utf-8")
        buf = self._git_bytes("cat-file", "--batch", input_bytes=spec)
        result: dict[str, bytes] = {}
        pos = 0
        total = len(buf)
        for path in unique_paths:
            if pos >= total:
                break
            nl = buf.index(0x0A, pos)
            header = buf[pos:nl].decode("utf-8", errors="replace")
            pos = nl + 1
            if header.endswith(" missing"):
                continue
            parts = header.split(" ")
            size = int(parts[2])
            result[path] = buf[pos : pos + size]
            pos += size + 1
        return result

    def read_text(self, path: str) -> str | None:
        raw = self.read_many([path]).get(path)
        return raw.decode("utf-8", errors="replace") if raw is not None else None

    def read_json(self, path: str) -> Any | None:
        text = self.read_text(path)
        if text is None:
            return None
        try:
            return json.loads(text)
        except ValueError:
            return None

    def diff_paths(self, old_sha: str, new_sha: str | None = None) -> list[str]:
        target = new_sha or self.sha
        raw = self._git_bytes(
            "diff", "--no-ext-diff", "--name-only", "--no-renames", "-z", old_sha, target, "--"
        )
        return sorted(p.decode("utf-8") for p in raw.split(b"\x00") if p)

    def first_added(self, pathspecs: Sequence[str]) -> dict[str, str]:
        if not pathspecs:
            return {}
        out = self._git_text(
            "log",
            self.sha,
            "--first-parent",
            "--diff-merges=first-parent",
            "--diff-filter=A",
            "--no-renames",
            "--format=%x00%cI",
            "--name-only",
            "--",
            *pathspecs,
        )
        added: dict[str, str] = {}
        for block in out.split("\x00"):
            lines = [ln for ln in block.split("\n") if ln]
            if not lines:
                continue
            when = wire.format_protocol_ts(lines[0])
            for path in lines[1:]:
                # git log is newest-first; overwriting keeps oldest add
                added[path] = when
        return added

    def commits(self, *, since_sha: str | None = None) -> list[tuple[str, str, bool]]:
        """Return (commit_oid, utc_day, has_llm_trace_trailer) for each unique commit."""
        rev_range = f"{since_sha}..{self.sha}" if since_sha else self.sha
        out = self._git_text(
            "log",
            rev_range,
            "--format=%H%x09%cI%x09%(trailers:key=LLM-Trace,valueonly,separator=%x2C)",
        )
        rows: list[tuple[str, str, bool]] = []
        seen: set[str] = set()
        for line in out.split("\n"):
            if not line:
                continue
            parts = line.split("\t", 2)
            if len(parts) < 2:
                continue
            oid, raw_at = parts[0], parts[1]
            trailer = parts[2] if len(parts) > 2 else ""
            if oid in seen:
                continue
            seen.add(oid)
            utc_ts = wire.format_protocol_ts(raw_at)
            rows.append((oid, utc_ts[:10], bool(trailer.strip())))
        return rows


# ---- Upstream URL and Change identity (exact parity with viewer contract) ---


_GITHUB_URL_RE = re.compile(
    r"^https?://github\.com/([^/]+)/([^/#?]+)(?:/(pull|commit|blob|tree|compare)/([^/#?]+))?",
    re.IGNORECASE,
)


def parse_upstream(url: str | None) -> dict[str, Any] | None:
    if not url or not isinstance(url, str):
        return None
    m = _GITHUB_URL_RE.match(url.strip())
    if not m:
        return None
    org, repo, what, ref = m.group(1), m.group(2), m.group(3), m.group(4)
    repository = f"https://github.com/{org}/{repo}"
    kind_lower = (what or "").lower()
    if kind_lower == "pull" and ref and ref.isdigit():
        return {
            "url": f"{repository}/pull/{ref}",
            "repository": repository,
            "org": org,
            "repo": repo,
            "kind": "pull-request",
            "number": int(ref),
            "commit": None,
        }
    if kind_lower == "commit" and ref:
        return {
            "url": f"{repository}/commit/{ref}",
            "repository": repository,
            "org": org,
            "repo": repo,
            "kind": "commit",
            "number": None,
            "commit": ref,
        }
    return {
        "url": url.strip(),
        "repository": repository,
        "org": org,
        "repo": repo,
        "kind": "other",
        "number": None,
        "commit": None,
    }


def change_id(upstream: dict[str, Any]) -> str:
    base = f"github.com/{upstream['org'].lower()}/{upstream['repo'].lower()}"
    if upstream["kind"] == "pull-request":
        return f"pr:{base}#{upstream['number']}"
    if upstream["kind"] == "commit":
        return f"commit:{base}@{(upstream.get('commit') or '')[:12]}"
    return f"other:{str(upstream['url']).lower()}"


def _strip_ref_prefix(title: str) -> str:
    t = re.sub(r"^[\w.-]+/[\w.-]+#\d+:\s*", "", title)
    return re.sub(r"^[\w.-]+/[\w.-]+@[0-9a-f]+:\s*", "", t, flags=re.IGNORECASE)


# ---- Domain 1: Verified changes (reviews + examples) ------------------------


def read_changes(
    git: GitPinned,
    *,
    only_change_ids: set[str] | None = None,
    existing_verified_at: dict[str, str | None] | None = None,
    include_dev_only: bool = False,
    home_dir: str | None = None,
) -> tuple[list[tuple[str, dict[str, Any]]], str, list[str]]:
    """
    Build normalized v2 'change' rows from pinned review.json files and examples.
    When only_change_ids is given, rebuilds every affected change completely across
    all of its assessments and examples (preserving claim IDs, both sides, and identity).
    """
    notes: list[str] = []
    review_paths = [
        p
        for p in git.list_paths("verification/projects")
        if p.endswith("/review.json") and "/runs/" not in p
    ]
    example_paths = [
        p
        for p in git.list_paths("examples")
        if re.fullmatch(r"examples/[^/]+/(example|result)\.json", p)
    ]
    all_needed = [*review_paths, *example_paths, "examples/index.json"]
    blobs = git.read_many(all_needed)

    # First pass: collect candidate change IDs and keep all files belonging to selected changes.
    index_raw = blobs.get("examples/index.json")
    index_examples: list[dict[str, Any]] = []
    if index_raw is not None:
        try:
            idx_doc = json.loads(index_raw.decode("utf-8"))
            if isinstance(idx_doc, dict) and isinstance(idx_doc.get("examples"), list):
                index_examples = idx_doc["examples"]
        except ValueError as exc:
            notes.append(f"examples/index.json unreadable: {exc}")

    # Only run git first_added if we actually need dates not already known.
    added_dates: dict[str, str] = {}
    need_dates = any(
        (existing_verified_at is None) or (cid not in existing_verified_at)
        for cid in (only_change_ids or {"__all__"})
    )
    if need_dates and (review_paths or example_paths):
        added_dates = git.first_added(["verification/projects/*review.json", "examples/*/example.json"])

    by_id: dict[str, dict[str, Any]] = {}

    def ensure(cid: str, init_fn: Any) -> dict[str, Any]:
        c = by_id.get(cid)
        if c is None:
            c = init_fn()
            by_id[cid] = c
        return c

    for path in review_paths:
        raw = blobs.get(path)
        if raw is None:
            continue
        try:
            d = json.loads(raw.decode("utf-8"))
        except ValueError:
            notes.append(f"unreadable review.json skipped: {path}")
            continue
        if not isinstance(d, dict) or not isinstance(d.get("claims"), list):
            continue
        if d.get("state", "reported") != "reported":
            continue
        up = parse_upstream(d.get("url"))
        if not up:
            notes.append(f"review without GitHub URL skipped: {path}")
            continue
        cid = change_id(up)
        if only_change_ids is not None and cid not in only_change_ids:
            continue
        revs = d.get("revisions") if isinstance(d.get("revisions"), dict) else {}
        claims_out: list[dict[str, Any]] = []
        for cl in d["claims"]:
            if not isinstance(cl, dict):
                continue
            sides_in = cl.get("sides") if isinstance(cl.get("sides"), dict) else {}
            sides_out: dict[str, Any] = {}
            for side_name in ("parent", "fix"):
                srow = sides_in.get(side_name)
                if isinstance(srow, dict):
                    sides_out[side_name] = {
                        "kind": srow.get("kind"),
                        "conclusion": srow.get("conclusion"),
                    }
            claims_out.append(
                {
                    "id": str(cl.get("id") or ""),
                    "role": cl.get("role"),
                    "statement": _one_line(cl.get("statement") or ""),
                    "sides": sides_out,
                }
            )
        review_obj: dict[str, Any] = {
            "path": path[: -len("/review.json")],
            "summary": _one_line(d.get("summary") or ""),
            "revisions": {
                "parent": revs.get("parent"),
                "fix": revs.get("fix"),
            },
            "claims": claims_out,
        }
        review_added = added_dates.get(path)
        if include_dev_only:
            primary = d.get("primaryOutcome")
            review_obj["kind"] = str(d.get("kind") or "landed")
            review_obj["state"] = str(d.get("state") or "reported")
            review_obj["workflow"] = d.get("workflow")
            review_obj["primaryOutcome"] = (
                primary
                if isinstance(primary, str)
                else (primary.get("outcome") if isinstance(primary, dict) else None)
            )
            review_obj["addedAt"] = review_added

        c = ensure(
            cid,
            lambda _cid=cid, _up=up: {
                "id": _cid,
                "origin": "open-source",
                "upstream": _up,
                "system": None,
                "title": "",
                "verifiedAt": None,
                "reviews": [],
                "examples": [],
                "_dates": [],
                "_review_sort": [],
            },
        )
        c["reviews"].append((review_added or "", review_obj["path"], review_obj))
        if review_added:
            c["_dates"].append(review_added)

    for e in index_examples:
        if not isinstance(e, dict) or "id" not in e:
            continue
        folder = str(e.get("path") or "").removeprefix("examples/")
        ex_raw = blobs.get(f"examples/{folder}/example.json")
        res_raw = blobs.get(f"examples/{folder}/result.json")
        ex = json.loads(ex_raw.decode("utf-8")) if ex_raw else {}
        res = json.loads(res_raw.decode("utf-8")) if res_raw else {}
        origin = "real-world" if e.get("origin") == "real-world" else "constructed"
        ex_id = str(e["id"])
        ex_added = added_dates.get(f"examples/{folder}/example.json")
        ex_system = e.get("system") or (ex.get("subject") or {}).get("system")
        ex_obj: dict[str, Any] = {
            "id": ex_id,
            "path": f"examples/{folder}",
            "title": _one_line(e.get("title") or ex.get("title") or ""),
            "summary": _one_line(e.get("summary") or ex.get("summary") or ""),
            "origin": origin,
            "verdict": res.get("verdict") if res.get("verdict") is not None else e.get("verdict"),
            "verdictLabel": res.get("verdictLabel") if res.get("verdictLabel") is not None else e.get("verdictLabel"),
            "existingTestsPassed": (
                (res.get("existingTests") or {}).get("passed")
                if isinstance(res.get("existingTests"), dict) and "passed" in res["existingTests"]
                else e.get("existingTestsPassed")
            ),
        }
        if include_dev_only:
            ex_obj["system"] = ex_system
            ex_obj["changeKind"] = e.get("changeKind") or (ex.get("change") or {}).get("kind")
            ex_obj["expectedVerdict"] = (ex.get("expected") or {}).get("verdict")
            ex_obj["addedAt"] = ex_added

        if origin == "constructed":
            cid = f"example:{ex_id}"
            if only_change_ids is not None and cid not in only_change_ids:
                continue
            c = ensure(
                cid,
                lambda _cid=cid, _sys=ex_system, _title=ex_obj["title"]: {
                    "id": _cid,
                    "origin": "constructed",
                    "upstream": None,
                    "system": _sys,
                    "title": _title,
                    "verifiedAt": None,
                    "reviews": [],
                    "examples": [],
                    "_dates": [],
                },
            )
            c["examples"].append(ex_obj)
            if ex_added:
                c["_dates"].append(ex_added)
            continue

        src_url = e.get("source") if isinstance(e.get("source"), str) else (ex.get("source") or {}).get("url")
        up = parse_upstream(src_url)
        if not up:
            cid = f"example:{ex_id}"
            if only_change_ids is not None and cid not in only_change_ids:
                continue
            c = ensure(
                cid,
                lambda _cid=cid, _sys=ex_system, _title=ex_obj["title"]: {
                    "id": _cid,
                    "origin": "open-source",
                    "upstream": None,
                    "system": _sys,
                    "title": _title,
                    "verifiedAt": None,
                    "reviews": [],
                    "examples": [],
                    "_dates": [],
                },
            )
            c["examples"].append(ex_obj)
            if ex_added:
                c["_dates"].append(ex_added)
            continue

        cid = change_id(up)
        if only_change_ids is not None and cid not in only_change_ids:
            continue
        c = ensure(
            cid,
            lambda _cid=cid, _up=up, _sys=ex_system: {
                "id": _cid,
                "origin": "open-source",
                "upstream": _up,
                "system": _sys,
                "title": "",
                "verifiedAt": None,
                "reviews": [],
                "examples": [],
                "_dates": [],
            },
        )
        c["examples"].append(ex_obj)
        if not c["system"] and ex_system:
            c["system"] = ex_system
        if ex_added:
            c["_dates"].append(ex_added)

    rows: list[tuple[str, dict[str, Any]]] = []
    for cid in sorted(by_id.keys()):
        c = by_id[cid]
        review_tuples = sorted(c["reviews"], key=lambda t: (t[0], t[1]))
        c["reviews"] = [t[2] for t in review_tuples]
        c["examples"].sort(key=lambda x: x["id"])
        dates = sorted(d for d in c["_dates"] if d)
        prior_verified = existing_verified_at.get(cid) if existing_verified_at else None
        if prior_verified and dates:
            c["verifiedAt"] = min(prior_verified, dates[0])
        elif prior_verified:
            c["verifiedAt"] = prior_verified
        else:
            c["verifiedAt"] = dates[0] if dates else None

        if not c["title"]:
            ex_with_title = next((x for x in c["examples"] if x.get("title")), None)
            if ex_with_title:
                c["title"] = _strip_ref_prefix(ex_with_title["title"])
            elif review_tuples:
                newest = sorted(review_tuples, key=lambda t: (t[0], t[1]), reverse=True)[0][2]
                c["title"] = newest["summary"]
        c.pop("_dates", None)
        c.pop("_review_sort", None)
        redacted, _ = wire.redact_payload(c, home=home_dir)
        rows.append((cid, redacted))

    coverage = "complete" if (review_paths or index_raw is not None) else "partial"
    return rows, coverage, notes


def affected_change_ids_from_paths(git: GitPinned, paths: Sequence[str]) -> set[str]:
    """Identify all change IDs touched by changed review/example paths at git.sha."""
    review_paths: list[str] = []
    example_dirs: set[str] = set()
    all_examples = False
    for p in paths:
        if p.startswith("verification/projects/") and "/runs/" not in p:
            if p.endswith("/review.json"):
                review_paths.append(p)
            elif p.endswith(("/comparison.json", "/plan.json")):
                review_paths.append(str(Path(p).parent / "review.json"))
        elif p == "examples/index.json":
            all_examples = True
        elif p.startswith("examples/"):
            parts = p.split("/")
            if len(parts) >= 3 and parts[2] in ("example.json", "result.json"):
                example_dirs.add(parts[1])

    cids: set[str] = set()
    blobs = git.read_many(review_paths)
    for rp in review_paths:
        raw = blobs.get(rp)
        if raw:
            try:
                d = json.loads(raw.decode("utf-8"))
                up = parse_upstream(d.get("url"))
                if up:
                    cids.add(change_id(up))
                    continue
            except ValueError:
                pass
        # Fallback: extract owner/repo/number from path verification/projects/<org>/<repo>/<num>/...
        parts = rp.split("/")
        if len(parts) >= 5 and parts[4].isdigit():
            cids.add(f"pr:github.com/{parts[2].lower()}/{parts[3].lower()}#{int(parts[4])}")

    if all_examples or example_dirs:
        idx_raw = git.read_text("examples/index.json")
        if idx_raw:
            try:
                idx = json.loads(idx_raw)
                for e in idx.get("examples", []):
                    folder = str(e.get("path") or "").removeprefix("examples/")
                    if not all_examples and folder not in example_dirs:
                        continue
                    origin = "real-world" if e.get("origin") == "real-world" else "constructed"
                    if origin == "constructed":
                        cids.add(f"example:{e['id']}")
                    else:
                        up = parse_upstream(e.get("source") if isinstance(e.get("source"), str) else None)
                        cids.add(change_id(up) if up else f"example:{e['id']}")
            except ValueError:
                pass
    return cids


# ---- Domain 2: Review candidates & findings register (issue) ----------------


def _format_obs_value(val: Any) -> str:
    if isinstance(val, str):
        return _one_line(val)
    return wire.canonical_json(val)


def read_issues(
    git: GitPinned,
    *,
    include_dev_only: bool = False,
    home_dir: str | None = None,
    finding_assessments: bool = False,
    session_lookup=None,
    evidence_git=None,
    inputs: finding_records.Inputs | None = None,
) -> tuple[list[tuple[str, dict[str, Any]]], str, list[str]]:
    """Project authorized findings from a single pin, retaining dated history independently of eligibility."""
    import finding_confirmation as confirmation
    import review_candidates

    notes = []
    # The snapshot reader passes only validated review and comparison records in
    # git. Read referenced artifacts against the same underlying pinned tree.
    source = evidence_git or git
    inputs = inputs or finding_records.Inputs()
    project_paths = [p for p in git.list_paths("verification/projects")
                     if "/runs/" not in p and p.endswith(("/review.json", "/comparison.json"))]
    blobs = git.read_many([*project_paths, review_candidates.DECISIONS, review_candidates.REGISTER_PAGE])
    if not blobs:
        return [], "unavailable", ["no review-candidates inputs at pinned revision"]

    with tempfile.TemporaryDirectory(prefix="itl-rc-", dir=_cache_tmp_base()) as td:
        root = Path(td)

        def write(files):
            for rel, content in files.items():
                dest = wire.safe_relpath(root, rel)
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(content)

        write(blobs)
        try:
            bound = confirmation.references(root)
            inputs.paths.update(bound)
            if bound:
                # A new plan where none existed can change the predicate with identical output.
                plans = {p.removesuffix("review.json") + "plan.json"
                         for p in project_paths if p.endswith("/review.json")}
                present_plans = finding_records.regular_paths(source, plans - blobs.keys())
                inputs.paths.update(present_plans)
                bound.update(present_plans)
            extra = {p for p in bound if not (p.startswith("verification/projects/") and
                                              p.endswith(("/review.json", "/comparison.json")))}
            write(source.read_many(sorted(finding_records.regular_paths(source, extra - blobs.keys()))))
            view = review_candidates.joined(root)
        except (ValueError, TypeError, KeyError, OSError, review_candidates.Problem) as exc:
            return [], "unavailable", [f"review_candidates.joined failed: {exc}"]

    notes.extend(view.get("problems") or [])
    for orphan_id in sorted(view.get("orphans") or {}):
        notes.append(f"orphan decision {orphan_id} has no current candidate; omitted from public issues")

    candidates = view["candidates"]
    inputs.suppressed.update(r["id"] for r in candidates if not finding_records.authorized(r))
    visible = {r["id"] for r in candidates if r["id"] not in inputs.suppressed}
    links = {r["id"]: finding_records.receipt_links(r, notes) for r in candidates if r["id"] in visible}
    receipts = {p for sides in links.values() for p in sides.values() if p}
    available = finding_records.regular_paths(source, receipts)
    inputs.paths.update(receipts)

    rows = []
    for row in candidates:
        cid = row["id"]
        if cid not in visible:
            continue
        if cid in inputs.owners:
            raise wire.CollisionError(f"duplicate issue id from review_candidates.joined: {cid}")
        inputs.owners[cid] = row["review"]
        for side, path in links[cid].items():
            if path and path not in available:
                notes.append(f"{cid}: omitted missing {side} evidence")
                links[cid][side] = None
        decision = row.get("confirmation")
        public = (decision is not None or (cid in confirmation.PUBLIC_HISTORY and not row.get("stale")) or
                  (confirmation.legacy_positive(row) and row["kind"] != "question" and row["shape"] != "not-observed"))
        # A previously public URL must still be addressable on a stale pin.
        # Retain its public project identity without disclosing replacement evidence.
        up = parse_upstream(row.get("url")) if public or cid in confirmation.PUBLIC_HISTORY else None
        stale = row.get("needsReview", row.get("stale", False))
        if stale:
            public = False
            links[cid] = {"parent": None, "fix": None}
        pr_obj = (
            {
                "url": up["url"],
                "org": up["org"],
                "repo": up["repo"],
                "number": up["number"],
            }
            if up and up.get("number") is not None
            else None
        )
        revs = row.get("revisions") if isinstance(row.get("revisions"), dict) else {}
        obs_in = row.get("observed") if public and isinstance(row.get("observed"), dict) else {}
        obs_out: dict[str, Any] = {"parent": None, "fix": None}
        for side in ("parent", "fix"):
            if side in obs_in and obs_in[side] is not None:
                rev_val = str(revs.get(side) or "")
                obs_out[side] = {"rev": rev_val, "value": _format_obs_value(obs_in[side])}

        dec = row.get("decision") or {}
        entry_num = row.get("entry")
        if entry_num is not None:
            reg_obj: dict[str, Any] | None = (
                {"finding": review_candidates.REGISTER, "entry": int(entry_num)}
                if include_dev_only
                else {}
            )
        else:
            reg_obj = None

        # Keep unpublished candidate detail out of public display (dev-only fields omitted by default).
        statement = _one_line(row.get("statement") or row.get("question") or "")
        item: dict[str, Any] = {
            "id": cid,
            "pr": pr_obj,
            "change": change_id(up) if up and not stale else None,
            "section": finding_records.section(row),
            "statement": statement if public else "",
            "observed": obs_out,
            "links": {
                "review": None if stale else row.get("review"),
                "evidence": links[cid]["fix"] or links[cid]["parent"],
            },
            "classification": None if decision else dec.get("classification"),
            "classifiedAt": decision["date"] if decision else dec.get("at"),
            "why": _one_line(dec["why"]) if public and not decision and dec.get("why") else None,
            "register": reg_obj,
            "classifiedBySession": None,
            "current": bool(row.get("current")) if "current" in row else None,
            "publicStatus": finding_records.public_status(row),
        }
        if finding_assessments and decision:
            projected = finding_records.public_assessment(
                row, links[cid], visible, inputs, session_lookup)
            if projected is not None:
                item["assessment"] = projected
        if include_dev_only and not stale:
            item["claimId"] = row.get("claim")
            item["role"] = row.get("role")
            item["heading"] = _one_line(f"{row.get('kind', '')}: {row.get('shape', '')}")

        redacted, _ = wire.redact_payload(item, home=home_dir)
        rows.append((cid, redacted))

    rows.sort(key=lambda pair: pair[0])
    return rows, "complete", notes


# ---- Domain 3: Traces, sessions, usage-day, trace-archive, commit-day -------


@functools.lru_cache(maxsize=2)
def _release_facts(repo: Path, state: Path, main: str):
    """Use promotion's verified local tags, without updating its release cache."""
    import promotion
    import sync

    services = sync.services()
    services = dataclasses.replace(services, repo=dataclasses.replace(services.repo, REPO=repo),
                                   state=dataclasses.replace(services.state, STATE=state))
    return promotion.released(services, read_only=True)


@functools.lru_cache(maxsize=2)
def _publication_rows(path, stamp):
    import trace_publication

    rows = []
    for line in path.read_text("utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            if row.get("schema") == "itl-publication/v1":
                rows.append(row)
    return trace_publication.publication_facts(rows)


def _load_publication_facts(state_root: Path | None, repo: Path | None = None):
    """Apply the same publication and reseal decisions as promotion.published_urls."""
    import trace_publication

    path = state_root / "facts" / "publications.jsonl" if state_root else None
    facts = {}
    if path and path.is_file():
        st = path.stat()
        facts = dict(_publication_rows(path, (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)))
    tagged = {}
    if repo and state_root and (main := ledger_reader.git_ref(repo, "refs/remotes/origin/main")):
        tagged = _release_facts(repo, state_root, main)
    if tagged:
        import sync
        urls, successors = trace_publication.public_locations(facts, tagged, sync.log_url)
        for (sid, sha), decision in tagged.items():
            facts.setdefault((sid, "sha256:" + sha), {**decision, "url": urls.get((sid, sha))})
    else:
        _, successors = trace_publication.public_locations(facts, {}, None)
    return facts, successors


def _is_fenced(originals_home: Path | None, session_id: str, sha: str) -> tuple[bool, dict[str, Any] | None]:
    if originals_home is None or not sha:
        return False, None
    fdir = Path(originals_home) / "publication-fences"
    fpath = fdir / f"{trace_destination(session_id, sha)}.withdrawn"
    if not fpath.exists():
        return False, None
    try:
        return True, json.loads(fpath.read_text("utf-8"))
    except (OSError, ValueError):
        return True, {}


def _resolve_session_archive_state(
    *,
    session_id: str,
    manifest: dict[str, Any],
    pub_facts: dict[tuple[str, str], dict[str, Any]],
    resealed: dict[tuple[str, str], str],
    originals_home: Path | None,
    ledger_views: dict[str, dict[str, Any]],
    ledger_transfers: dict[str, dict[str, Any]],
) -> tuple[str, str | None]:
    """
    Resolve v2 (archiveState, publicUrl) using verified public trace resolution and withdrawal fences.
    Only a verified, unfenced available representation may supply publicUrl.
    Withdrawal fences take effect IMMEDIATELY, even before a final TraceWithdrawn event.
    """
    log = manifest.get("log")
    if not isinstance(log, dict) or not log.get("sha256"):
        return "unknown", None
    sha = str(log["sha256"])
    logs_map = manifest.get("logs") if isinstance(manifest.get("logs"), dict) else {}
    rep = resealed.get((session_id, sha), sha)
    target = pub_facts.get((session_id, "sha256:" + rep), {})
    # Either end of a reseal can be withdrawn independently. Never resurrect an older URL.
    pending = False
    verified = None
    for digest in dict.fromkeys((sha, rep)):
        dest = trace_destination(session_id, digest)
        fact = pub_facts.get((session_id, "sha256:" + digest), {})
        view = (ledger_views.get(dest) or {}).get("payload") or {}
        if (logs_map.get(digest, {}).get("withdrawn")
                or fact.get("disposition") in ("withdrawn", "unpublished", "withheld")
                or _is_fenced(originals_home, session_id, digest)[0]
                or view.get("kind") == "TraceWithdrawn"):
            return "withheld", None
        if view.get("kind") == "TracePublished" and view.get("readback") == "verified":
            represented = view.get("sha256", digest)
            if _is_fenced(originals_home, session_id, represented)[0]:
                return "withheld", None
            if rep == sha or represented == rep:
                verified = view.get("url")
        elif dest in ledger_transfers:
            pending = True
    if verified:
        return "available", verified
    if not pending and target.get("disposition") == "public" and target.get("url"):
        return "available", target["url"]
    return "pending", None


def compute_session_usage_contributions(metrics: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Compute per-session (date|model|effort) fractional usage rows for incremental bucket updates."""
    if not isinstance(metrics, dict):
        return []
    by_model = [m for m in (metrics.get("by_model") or []) if isinstance(m, dict)]
    by_effort = [e for e in (metrics.get("by_effort") or []) if isinstance(e, dict)]
    by_day = [d for d in (metrics.get("by_day") or []) if isinstance(d, dict) and d.get("date")]
    if not by_day:
        return []
    total_calls = sum(int(m.get("api_calls") or 0) for m in by_model) or 1
    total_effort_calls = sum(int(e.get("api_calls") or 0) for e in by_effort) or 1
    models = by_model if by_model else [{"model": "unknown", "api_calls": total_calls}]
    efforts = by_effort if by_effort else [{"effort": "unknown", "api_calls": total_effort_calls}]
    exact = len(models) == 1 and len(efforts) == 1

    merged: dict[str, dict[str, Any]] = {}
    for day in by_day:
        date = str(day["date"])
        for m in models:
            for e in efforts:
                share = (
                    1.0
                    if exact
                    else (float(m.get("api_calls") or 0) / total_calls)
                    * (float(e.get("api_calls") or 0) / total_effort_calls)
                )
                if share == 0.0:
                    continue
                model = str(m.get("model") or "unknown")
                effort = str(e.get("effort") or "unknown")
                if "|" in date or "|" in model or "|" in effort:
                    raise wire.CollisionError(
                        f"usage-day key part contains '|': {date!r}, {model!r}, {effort!r}"
                    )
                bk = f"{date}|{model}|{effort}"
                row = merged.get(bk)
                if row is None:
                    row = {
                        "bucket_key": bk,
                        "date": date,
                        "model": model,
                        "effort": effort,
                        "apiCalls": 0.0,
                        "toolCalls": 0.0,
                        "input": 0.0,
                        "output": 0.0,
                        "thinking": 0.0,
                        "cacheRead": 0.0,
                        "cacheWrite": 0.0,
                        "exact": exact,
                    }
                    merged[bk] = row
                row["apiCalls"] += float(day.get("api_calls") or 0) * share
                row["toolCalls"] += float(day.get("tool_calls") or 0) * share
                row["input"] += float(day.get("input_tokens") or 0) * share
                row["output"] += float(day.get("output_tokens") or 0) * share
                row["thinking"] += float(day.get("thinking_tokens") or 0) * share
                row["cacheRead"] += float(day.get("cache_read_tokens") or 0) * share
                row["cacheWrite"] += float(day.get("cache_write_tokens") or 0) * share
                if not exact:
                    row["exact"] = False
    return list(merged.values())


def read_sessions_bundle(
    git: GitPinned,
    *,
    queue_sessions: dict[str, Any] | None = None,
    state_root: Path | None = None,
    originals_home: Path | None = None,
    ledger_path: Path | None = None,
    only_session_ids: set[str] | None = None,
    include_dev_only: bool = False,
    home_dir: str | None = None,
) -> dict[str, Any]:
    """
    Read pinned session manifests/metrics, resolve public archiveState/publicUrl,
    and build session rows, per-session usage contributions, usage-day rows, and trace-archive.
    """
    if only_session_ids is None:
        selected_ids = sorted({
            path.split("/")[2] for path in git.list_paths("llm-dlc/traces")
            if re.fullmatch(r"llm-dlc/traces/[^/]+/(manifest|metrics)\.json", path)
        })
    else:
        selected_ids = sorted(only_session_ids)
    selected_paths = [f"llm-dlc/traces/{sid}/{file}.json"
                      for sid in selected_ids for file in ("manifest", "metrics")]
    blobs = git.read_many(selected_paths)

    pub_facts, resealed = _load_publication_facts(state_root, git.repo_root)
    locators = set()
    manifests = {}
    for sid in selected_ids:
        raw = blobs.get(f"llm-dlc/traces/{sid}/manifest.json")
        manifest = json.loads(raw) if raw else {}
        manifests[sid] = manifest
        if isinstance(manifest, dict) and (digest := (manifest.get("log") or {}).get("sha256")):
            locators.add(trace_destination(sid, digest))
            locators.add(trace_destination(sid, resealed.get((sid, digest), digest)))
    ledger_views = ledger_reader.read_ledger_views(ledger_path, aggregates=locators)
    ledger_transfers = ledger_reader.read_public_transfer_states(ledger_path, aggregates=locators)
    q_sessions = queue_sessions or {}

    sessions_out: list[tuple[str, dict[str, Any]]] = []
    contributions_by_session: dict[str, list[dict[str, Any]]] = {}
    destinations: dict[str, list[str]] = {}
    usage_accum: dict[str, dict[str, Any]] = {}
    latest_gzip = 0
    all_gzip = 0
    snapshots = 0
    pending = {}
    eligible = 0
    empty_sessions = 0
    public_base = "https://terminalvalue.net/raw-traces/"

    for sid in selected_ids:
        m_raw = blobs.get(f"llm-dlc/traces/{sid}/manifest.json")
        met_raw = blobs.get(f"llm-dlc/traces/{sid}/metrics.json")
        manifest = manifests[sid] if m_raw else None
        try:
            metrics = json.loads(met_raw) if met_raw else None
        except ValueError:
            metrics = None
        if not isinstance(manifest, dict) and not isinstance(metrics, dict):
            continue
        manifest = manifest if isinstance(manifest, dict) else {}
        eligible += 1
        reason = coverage_policy.metrics_gap(sid, manifest, metrics)
        if reason:
            metrics = {}

        totals = metrics.get("totals") if isinstance(metrics.get("totals"), dict) else {}
        by_model = [m for m in (metrics.get("by_model") or []) if isinstance(m, dict)]
        by_effort = [e for e in (metrics.get("by_effort") or []) if isinstance(e, dict)]
        time_obj = metrics.get("time") if isinstance(metrics.get("time"), dict) else {}
        log = manifest.get("log") if isinstance(manifest.get("log"), dict) else None
        logs = manifest.get("logs") if isinstance(manifest.get("logs"), dict) else {}

        if log and isinstance(log.get("gzip_bytes"), int):
            latest_gzip += int(log["gzip_bytes"])
        for entry in logs.values():
            if not isinstance(entry, dict):
                continue
            snapshots += 1
            all_gzip += int(entry.get("gzip_bytes") or 0)
            u = entry.get("url")
            if isinstance(u, str) and "/raw-traces/" in u:
                public_base = u[: u.index("/raw-traces/") + len("/raw-traces/")]

        stats = manifest.get("stats") if isinstance(manifest.get("stats"), dict) else {}
        api_calls = int(totals.get("api_calls") if totals.get("api_calls") is not None else (stats.get("api_calls") or 0))
        if api_calls == 0:
            empty_sessions += 1

        if log and (digest := log.get("sha256")):
            names = {digest, resealed.get((sid, digest), digest)}
            for name in list(names):
                view = (ledger_views.get(trace_destination(sid, name)) or {}).get("payload", {})
                if view.get("kind") == "TracePublished" and view.get("sha256"):
                    names.add(view["sha256"])
            destinations[sid] = [trace_destination(sid, name) for name in names]
        archive_state, public_url = _resolve_session_archive_state(
            session_id=sid,
            manifest=manifest,
            pub_facts=pub_facts,
            resealed=resealed,
            originals_home=originals_home,
            ledger_views=ledger_views,
            ledger_transfers=ledger_transfers,
        )

        if reason:
            pending[sid] = dict(reason=reason, state=archive_state, url=public_url,
                                digest=wire.sha256_hex(met_raw or b""),
                                log=(log or {}).get("sha256"))
            continue

        tokens_out: dict[str, Any] = {
            "input": int(totals.get("input_tokens") or 0),
            "output": int(totals.get("output_tokens") or 0),
            "cacheRead": int(totals.get("cache_read_tokens") or 0),
            "cacheWrite": int(totals.get("cache_write_tokens") or 0),
        }
        if include_dev_only:
            tokens_out["thinking"] = int(totals.get("thinking_tokens") or 0)

        time_out: dict[str, Any] = {}
        if include_dev_only:
            time_out = {
                "elapsedMs": int(time_obj.get("elapsed_ms") or 0),
                "agentMs": int(time_obj.get("agent_ms") or 0),
                "modelMs": int(time_obj.get("model_ms") or 0),
                "toolMs": int(time_obj.get("tool_ms") or 0),
            }

        log_out: dict[str, Any] | None = None
        if log is not None:
            log_out = {
                "lines": int(log.get("lines") or 0),
                "gzipBytes": int(log.get("gzip_bytes") or 0),
            }
            if include_dev_only:
                log_out["bytes"] = int(log.get("bytes") or 0)
                log_out["sha256"] = str(log.get("sha256") or "")

        q_info = q_sessions.get(sid) if isinstance(q_sessions.get(sid), dict) else None
        queue_out: dict[str, Any] | None = None
        if q_info is not None:
            worked_out = []
            for w in q_info.get("worked") or []:
                if not isinstance(w, dict) or not w.get("entry") or not w.get("phase") or not w.get("started"):
                    continue
                w_item: dict[str, Any] = {
                    "entry": str(w["entry"]),
                    "phase": str(w["phase"]),
                    "started": str(w["started"]),
                }
                if include_dev_only and w.get("run") is not None:
                    w_item["run"] = str(w["run"])
                worked_out.append(w_item)
            queue_out = {
                "parent": q_info.get("parent"),
                "worked": worked_out,
            }
            if include_dev_only:
                queue_out["kind"] = q_info.get("kind")
                queue_out["primary"] = q_info.get("primary")

        models_list = manifest.get("models")
        if not isinstance(models_list, list):
            models_list = [str(m["model"]) for m in by_model if m.get("model")]
        else:
            models_list = [str(x) for x in models_list]

        efforts_list = [
            str(e["effort"])
            for e in by_effort
            if isinstance(e.get("effort"), str) and e["effort"] != ""
        ]

        client_obj = manifest.get("client")
        client_tool = client_obj.get("tool") if isinstance(client_obj, dict) else None
        commits_count = int(
            totals.get("commits")
            if totals.get("commits") is not None
            else len(manifest.get("commits") or [])
        )
        peak_ctx = (
            totals.get("peak_context_tokens")
            if totals.get("peak_context_tokens") is not None
            else stats.get("peak_context_tokens")
        )

        sess_item: dict[str, Any] = {
            "id": sid,
            "title": manifest.get("title"),
            "client": client_tool,
            "models": models_list,
            "efforts": efforts_list,
            "started": manifest.get("started"),
            "ended": manifest.get("ended"),
            "status": manifest.get("status"),
            "apiCalls": api_calls,
            "toolCalls": int(totals.get("tool_calls") or 0),
            "commits": commits_count,
            "peakContextTokens": int(peak_ctx) if peak_ctx is not None else None,
            "tokens": tokens_out,
            "time": time_out,
            "log": log_out,
            "archiveState": archive_state,
            "publicUrl": public_url,
            "queue": queue_out,
        }
        if include_dev_only:
            sess_item["prompts"] = int(totals.get("prompts") or 0)
            sess_item["toolErrors"] = int(totals.get("tool_errors") or 0)
            sess_item["compactions"] = int(totals.get("compactions") or 0)
            sess_item["subagents"] = int(totals.get("subagents") or 0)

        redacted_sess, _ = wire.redact_payload(sess_item, home=home_dir)
        sessions_out.append((sid, redacted_sess))

        contribs = compute_session_usage_contributions(metrics)
        contributions_by_session[sid] = contribs
        for c in contribs:
            bk = c["bucket_key"]
            acc = usage_accum.get(bk)
            if acc is None:
                acc = {
                    "date": c["date"],
                    "model": c["model"],
                    "effort": c["effort"],
                    "apiCalls": 0.0,
                    "toolCalls": 0.0,
                    "input": 0.0,
                    "output": 0.0,
                    "thinking": 0.0,
                    "cacheRead": 0.0,
                    "cacheWrite": 0.0,
                    "sessions": 0,
                    "exact": True,
                }
                usage_accum[bk] = acc
            acc["apiCalls"] += c["apiCalls"]
            acc["toolCalls"] += c["toolCalls"]
            acc["input"] += c["input"]
            acc["output"] += c["output"]
            acc["thinking"] += c["thinking"]
            acc["cacheRead"] += c["cacheRead"]
            acc["cacheWrite"] += c["cacheWrite"]
            acc["sessions"] += 1
            if not c["exact"]:
                acc["exact"] = False

    usage_out: list[tuple[str, dict[str, Any]]] = []
    for bk in sorted(usage_accum.keys()):
        u = usage_accum[bk]
        tok: dict[str, Any] = {
            "input": int(round(u["input"])),
            "output": int(round(u["output"])),
            "cacheRead": int(round(u["cacheRead"])),
            "cacheWrite": int(round(u["cacheWrite"])),
        }
        if include_dev_only:
            tok["thinking"] = int(round(u["thinking"]))
        item = {
            "date": u["date"],
            "model": u["model"],
            "effort": u["effort"],
            "apiCalls": int(round(u["apiCalls"])),
            "toolCalls": int(round(u["toolCalls"])),
            "tokens": tok,
            "exact": bool(u["exact"]),
        }
        if include_dev_only:
            item["sessions"] = int(u["sessions"])
        usage_out.append((bk, item))

    archive_item: dict[str, Any] = {
        "sessions": eligible,
        "latestGzipBytes": latest_gzip,
        "publicBase": public_base,
    }
    if include_dev_only:
        archive_item["emptySessions"] = empty_sessions
        archive_item["allSnapshotsGzipBytes"] = all_gzip
        archive_item["snapshots"] = snapshots

    return {
        "sessions": sessions_out,
        "contributions": contributions_by_session,
        "destinations": destinations,
        "usageDays": usage_out,
        "archive": ("archive", archive_item),
        "pending": pending,
        "coverage": "complete" if only_session_ids is None and not pending else "partial",
    }


def read_commit_days(
    git: GitPinned,
    *,
    since_sha: str | None = None,
    existing_days: dict[str, dict[str, Any]] | None = None,
) -> list[tuple[str, dict[str, Any]]]:
    """Count commits per UTC day once per unique commit OID (full or incremental since_sha..sha)."""
    days: dict[str, dict[str, Any]] = {}
    if existing_days:
        for d, val in existing_days.items():
            days[d] = {
                "date": d,
                "commits": int(val["commits"]),
                "traced": int(val["traced"]),
            }
    touched: set[str] = set()
    for _oid, date, traced in git.commits(since_sha=since_sha):
        row = days.get(date)
        if row is None:
            row = {"date": date, "commits": 0, "traced": 0}
            days[date] = row
        row["commits"] += 1
        if traced:
            row["traced"] += 1
        touched.add(date)
    selected = sorted(touched) if since_sha is not None else sorted(days.keys())
    return [(d, days[d]) for d in selected]


# ---- Domain 4: Queue, families, cases, and briefs ---------------------------


def _flatten_settings(settings: Any, prefix: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    if not isinstance(settings, dict):
        return out
    for k, v in settings.items():
        key = f"{prefix}.{k}" if prefix else str(k)
        if isinstance(v, dict):
            out.update(_flatten_settings(v, key))
        elif wire.public_setting(key, v):
            out[key] = str(v)
    return out


def _family_of(entry: dict[str, Any]) -> str:
    fam = entry.get("family")
    if isinstance(fam, dict) and fam.get("key"):
        return str(fam["key"])
    if isinstance(fam, str) and fam:
        return fam
    return str(entry.get("name") or "")


def _is_unfinished(entry: dict[str, Any]) -> bool:
    return entry.get("state") not in ("done", "removed")


def _read_rounds_pinned(git: GitPinned, *, include_dev_only: bool = False) -> dict[str, list[dict[str, Any]]]:
    paths = [
        p
        for p in git.list_paths("llm-dlc/loops/rounds")
        if re.search(r"/members/[^/]+\.json$", p)
    ]
    blobs = git.read_many(paths)
    by_family: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for p in paths:
        parts = p.split("/")
        if len(parts) < 6:
            continue
        family, round_id = parts[3], parts[4]
        raw = blobs.get(p)
        if not raw:
            continue
        try:
            m = json.loads(raw.decode("utf-8"))
        except ValueError:
            continue
        if not isinstance(m, dict):
            continue
        member_obj: dict[str, Any] = {
            "position": str(m.get("position") or ""),
            "entry": m.get("entry"),
        }
        if include_dev_only:
            member_obj["slot"] = str(m.get("slot") or Path(p).stem)
            member_obj["case"] = m.get("case")
            member_obj["pr"] = m.get("pullRequest") or m.get("pr")
        by_family.setdefault(family, {}).setdefault(round_id, []).append(member_obj)

    def _nat_key(s: str) -> list[Any]:
        return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)]

    out: dict[str, list[dict[str, Any]]] = {}
    for fam, rounds_map in by_family.items():
        rlist: list[dict[str, Any]] = []
        for rname in sorted(rounds_map.keys(), key=_nat_key):
            members = sorted(rounds_map[rname], key=lambda x: _nat_key(x["position"]))
            rlist.append({"round": rname, "members": members})
        out[fam] = rlist
    return out


def resolve_watcher_root(repo_root: Path, override: Path | None = None) -> Path:
    if override is not None:
        return Path(override).resolve()
    try:
        import queue_state  # noqa: E402

        return queue_state.watcher_root(Path(repo_root))
    except Exception:
        return Path(repo_root).resolve()


def valid_queue(doc: Any) -> bool:
    if not isinstance(doc, dict) or "entries" not in doc:
        return False
    for field in ("entries", "deadLetter"):
        entries = doc.get(field, [])
        if not isinstance(entries, list) or not all(
            isinstance(e, dict) and isinstance(e.get("name"), str) and e["name"].strip()
            and isinstance(e.get("state"), str) and e["state"]
            for e in entries
        ):
            return False
        # Acceptance can replace an existing public document. Treat the
        # intermediate inventory as unavailable so it cannot erase older rows.
        if any(isinstance(e.get("intake"), dict) and e["intake"].get("pending") for e in entries):
            return False
    return all(isinstance(doc.get(field, {}), dict) for field in ("sessions", "families", "kinds"))


def public_brief_path(value):
    """Legacy paths and accepted documents only. No inbox, attachment or guidance."""
    if not isinstance(value, str) or not value or value.endswith(".intake.md"):
        return None
    if value.startswith("briefs/") and not re.fullmatch(r"briefs/accepted/[a-z0-9][a-z0-9-]*\.md", value):
        return None
    if Path(value).is_absolute() or str(Path(value)) != value or ".." in Path(value).parts or re.search(r"[\x00-\x1f]", value):
        return None
    return value


def journal_events(git):
    # Reuse the snapshot validator, including each append's path digest.
    from viewer_snapshot.watcher_history import _journal

    return _journal(git)[0] if git is not None else []


def read_queue_bundle(
    git: GitPinned | None,
    watcher_root: Path,
    *,
    history=None,
    include_dev_only: bool = False,
    home_dir: str | None = None,
) -> dict[str, Any]:
    """
    Check presence of queue.json BEFORE defaulting to empty; read queue, families, cases,
    and session table cleanly. If missing or corrupt, return available=False so no deletions occur.
    """
    q_path = Path(watcher_root) / "llm-dlc" / "loop-summaries" / "queue.json"
    if not q_path.is_file():
        return {
            "available": False,
            "queue": None,
            "families": [],
            "cases": [],
            "sessions": {},
            "notes": [f"queue.json absent at {q_path}; keeping queue/family/case unavailable"],
        }
    try:
        raw_text = q_path.read_text("utf-8")
        q = json.loads(raw_text)
        if not valid_queue(q):
            raise ValueError("expected an explicit inventory of named queue entries")
        import queue_state
        queue_state.expand_reviews(q)
    except (OSError, ValueError) as exc:
        return {
            "available": False,
            "queue": None,
            "families": [],
            "cases": [],
            "sessions": {},
            "notes": [f"queue.json unreadable ({exc}); keeping queue/family/case unavailable"],
        }

    # Only the pinned, public kinds can supply descriptions.
    kinds = git.read_json("llm-dlc/loops/brief-kinds.json") if git else None
    kinds_raw = kinds.get("kinds", kinds) if isinstance(kinds, dict) else {}

    entries: list[dict[str, Any]] = [e for e in (q.get("entries") or []) if isinstance(e, dict)]
    dead: list[dict[str, Any]] = [e for e in (q.get("deadLetter") or []) if isinstance(e, dict)]
    fam = q.get("families") if isinstance(q.get("families"), dict) else {}
    parks = fam.get("parks") if isinstance(fam.get("parks"), dict) else {}
    active = fam.get("active") if isinstance(fam.get("active"), str) else None

    order: list[str] = []
    if active:
        order.append(active)
    for e in entries:
        if _is_unfinished(e):
            f = _family_of(e)
            if f and f not in order:
                order.append(f)

    rounds_by_family = _read_rounds_pinned(git, include_dev_only=include_dev_only) if git else {}
    families_out: list[tuple[str, dict[str, Any]]] = []
    for idx, fname in enumerate(order, start=1):
        members = [e for e in entries if _family_of(e) == fname]
        unfinished = [e for e in members if _is_unfinished(e)]
        park = parks.get(fname) if isinstance(parks.get(fname), dict) else None
        if fname == active:
            state = "active"
            why = "active"
            since = fam.get("since")
        elif park is not None:
            state = "parked"
            until_obj = park.get("until") if isinstance(park.get("until"), dict) else {}
            until = until_obj.get("landed") or until_obj.get("done")
            why = f"parked until {until} is done" if until else "parked"
            since = park.get("at")
        elif unfinished:
            state = "ready"
            why = "waits for the family with the turn"
            since = None
        else:
            state = "done"
            why = "waits for the family with the turn"
            since = None
        f_item: dict[str, Any] = {
            "name": fname,
            "order": idx,
            "state": state,
            "since": since,
            "why": why,
            "entries": [str(e["name"]) for e in members if e.get("name")],
            "rounds": rounds_by_family.get(fname, []),
        }
        redacted_f, _ = wire.redact_payload(f_item, home=home_dir)
        families_out.append((fname, redacted_f))

    flagged_map = q.get("flaggedSessions") if isinstance(q.get("flaggedSessions"), dict) else {}
    flagged_by_entry: dict[str, str] = {}
    for fval in flagged_map.values():
        if isinstance(fval, dict) and fval.get("entry"):
            flagged_by_entry[str(fval["entry"])] = "flagged"

    if history is None:
        import brief_lifecycle
        journal = git
        cut = Path(watcher_root).parent / "cut.json"
        if git and cut.is_file() and (Path(watcher_root) / "lifecycle.json").is_file():
            line = wire.validate_sha40(json.loads(cut.read_bytes())["line"])
            journal = GitPinned(git.repo_root, line)
        history = brief_lifecycle.History(watcher_root, journal_events(journal))
    cases_out: list[tuple[str, dict[str, Any]]] = []
    seen_cases: set[str] = set()
    for is_dead, src_list in ((False, entries), (True, dead)):
        for e in src_list:
            name = str(e.get("name") or "")
            if not name:
                continue
            if name in seen_cases:
                raise wire.CollisionError(f"duplicate case name in queue.json: {name!r}")
            seen_cases.add(name)
            mem = e.get("member") if isinstance(e.get("member"), dict) else None
            mem_out: dict[str, Any] | None = None
            if mem is not None:
                mem_out = {
                    "parent": str(mem.get("parent") or ""),
                    "position": str(mem.get("position") or ""),
                }
                if include_dev_only:
                    if mem.get("round") is not None:
                        mem_out["round"] = str(mem["round"])
                    if mem.get("slot") is not None:
                        mem_out["slot"] = str(mem["slot"])

            stripped_name = re.sub(r"-(brief|generate|setup)$", "", name)
            flagged_val = flagged_by_entry.get(name) or flagged_by_entry.get(stripped_name)
            runs_raw = e.get("runs") if isinstance(e.get("runs"), dict) else {}
            runs_out = {str(k): str(v) for k, v in runs_raw.items() if v is not None}
            done_out = [str(x) for x in (e.get("done") or [])]

            mark = e.get("deadLetter")
            archived = is_dead and isinstance(mark, dict) and bool(mark.get("archive"))
            settings = _flatten_settings(e.get("settings"))
            # Preserve the original wire shape for briefs still using ordinary setup.
            if settings.get("earlySetup") == "no" and not e.get("preparation") and not q.get("earlySetup"):
                del settings["earlySetup"]
            c_item: dict[str, Any] = {
                "name": name,
                "kind": e.get("kind"),
                "state": "archived" if archived else str(e.get("state") or "queued"),
                "done": done_out,
                "runs": runs_out,
                "settings": settings,
                "added": e.get("added"),
                "ended": e.get("ended"),
                "family": _family_of(e),
                "member": mem_out,
                "brief": public_brief_path(e.get("copy") or e.get("brief")),
                "deadLetter": is_dead and not archived,
                "flagged": flagged_val,
            }
            if include_dev_only:
                c_item["generatedBy"] = e.get("generatedBy")
                landed_raw = e.get("landed") if isinstance(e.get("landed"), dict) else {}
                c_item["landed"] = {str(k): str(v) for k, v in landed_raw.items() if v is not None}

            if history:
                c_item["lifecycle"] = history.case(e)
            redacted_c, _ = wire.redact_payload(c_item, home=home_dir)
            cases_out.append((name, redacted_c))

    def _opt_int(val: Any) -> int | None:
        return int(val) if isinstance(val, int) and not isinstance(val, bool) else None

    asm = q.get("assembly") if isinstance(q.get("assembly"), dict) else {}
    kinds_out: dict[str, Any] = {}
    for k, v in kinds_raw.items():
        if isinstance(v, dict) and not str(k).startswith("_"):
            settings = _flatten_settings(v.get("settings"))
            settings.pop("earlySetup", None)  # never inherited from a kind
            kinds_out[str(k)] = {
                "for": str(v.get("for") or ""),
                "settings": settings,
            }

    hold_raw = q.get("hold") if isinstance(q.get("hold"), dict) else None
    hold_out = (
        {"since": str(hold_raw["since"]), "reason": "held"}
        if hold_raw and hold_raw.get("since")
        else None
    )
    landings_raw = q.get("landings") if isinstance(q.get("landings"), dict) else {}
    turn_obj: dict[str, Any] = {
        "family": active,
        "since": fam.get("since"),
        "why": "active" if active else None,
    }
    if include_dev_only:
        turn_obj["epoch"] = _opt_int(fam.get("epoch"))

    landings_obj: dict[str, Any] = {
        "n": int(landings_raw.get("n") or 0),
        "at": landings_raw.get("at"),
        "run": landings_raw.get("run"),
    }
    if include_dev_only:
        landings_obj["commit"] = landings_raw.get("commit")

    queue_item: dict[str, Any] = {
        "assembly": {
            "mode": asm.get("mode"),
            "generate": _opt_int(asm.get("generate")),
            "setup": _opt_int(asm.get("setup")),
            "domain": _opt_int(asm.get("domain")),
            "sessions": _opt_int(asm.get("sessions")),
            "cpus": _opt_int(asm.get("cpus")),
            "memoryGiB": _opt_int(asm.get("memoryGiB")),
            "sessionCPUs": _opt_int(asm.get("sessionCPUs")),
            "sessionGiB": _opt_int(asm.get("sessionGiB")),
            "autoLand": bool(asm.get("autoLand")),
        },
        "hold": hold_out,
        "turn": turn_obj,
        "landings": landings_obj,
        "kinds": kinds_out,
    }
    limits = q.get("earlySetup") or None
    if limits is None and any(e.get("preparation") or isinstance(e.get("settings"), dict)
                              and e["settings"].get("earlySetup") == "yes" for e in (*entries, *dead)):
        limits = {}
    if isinstance(limits, dict):
        slots, ahead = limits.get("maxEarlySetups", 1), limits.get("maxPreparedAhead", 2)
        paused = limits.get("paused", False)
        if all(type(v) is int and v > 0 for v in (slots, ahead)) and type(paused) is bool:
            queue_item["earlySetup"] = dict(maxEarlySetups=slots, maxPreparedAhead=ahead, paused=paused)
    if include_dev_only:
        queue_item["order"] = order

    redacted_q, _ = wire.redact_payload(queue_item, home=home_dir)
    return {
        "available": True,
        "queue": ("queue", redacted_q),
        "families": sorted(families_out, key=lambda pair: pair[0]),
        "cases": sorted(cases_out, key=lambda pair: pair[0]),
        "sessions": q.get("sessions") if isinstance(q.get("sessions"), dict) else {},
        "raw": q,
        "notes": [],
    }


def _strip_md(text: str) -> str:
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    s = re.sub(r"[*_`]+", "", s)
    return _one_line(s)


def _count_words(line: str) -> int:
    cleaned = re.sub(r"^\|.*\|$", lambda m: m.group(0).replace("|", " "), line)
    t = _strip_md(cleaned)
    return sum(1 for w in t.split() if re.search(r"\w", w)) if t else 0


def _strip_durable_envelope(text: str) -> str:
    """Strip YAML frontmatter and durable-brief definition/delivery JSON blocks before parsing prose."""
    body = text
    if body.startswith("---\n"):
        end = body.find("\n---\n", 4)
        if end != -1:
            body = body[end + 5 :]
    body = re.sub(
        r"<!--\s*durable-brief:(?:definition|delivery):start\s*-->.*?<!--\s*durable-brief:(?:definition|delivery):end\s*-->",
        "",
        body,
        flags=re.DOTALL,
    )
    return body


def parse_brief(name: str, path: str, text: str) -> dict[str, Any]:
    import brief_artifacts
    stripped = _strip_durable_envelope(text)
    try:
        body = brief_artifacts.strip_section(stripped)
    except brief_artifacts.Problem:
        # A marker quoted in prose is harmless. After a standalone opener
        # with no closing marker, keep the rest out of headings and lead text.
        visible = []
        depth = 0
        for line in stripped.splitlines():
            if line.strip() == brief_artifacts.START:
                depth += 1
            elif line.strip() == brief_artifacts.END:
                depth = max(0, depth - 1)
            elif not depth:
                visible.append(line)
        body = "\n".join(visible)
    lines = body.split("\n")
    title_line = next((ln for ln in lines if re.match(r"^#\s", ln)), f"# {name}")
    title = _strip_md(re.sub(r"^#\s+", "", title_line).strip())
    byline_line = next((ln.strip() for ln in lines if re.fullmatch(r"\*\*[^*]+\*\*", ln.strip())), None)
    byline = byline_line[2:-2] if byline_line else None

    lead: list[str] = []
    sections: list[dict[str, Any]] = []
    in_lead = True
    words = 0
    current: dict[str, Any] | None = None
    for raw in lines:
        l = raw.strip()
        hm = re.match(r"^(#{2,4})\s+(.*)$", l)
        if hm:
            in_lead = False
            current = {"level": len(hm.group(1)), "heading": _strip_md(hm.group(2)), "words": 0}
            sections.append(current)
            continue
        if re.match(r"^#\s", l):
            continue
        w = _count_words(l)
        words += w
        if current is not None:
            current["words"] += w
        if in_lead and l and not re.fullmatch(r"\*\*[^*]+\*\*", l) and not l.startswith("|"):
            lead.append(_strip_md(l))

    cohort: list[dict[str, Any]] = []
    header_idx = next(
        (i for i, ln in enumerate(lines) if re.match(r"^\|\s*Case\s*\|", ln.strip(), re.IGNORECASE)),
        -1,
    )
    if header_idx >= 0:
        cols = [c.strip().lower() for c in lines[header_idx].split("|")]
        pr_col = next(
            (i for i, c in enumerate(cols) if re.search(r"pull request|merged pr|\bpr\b", c)),
            2,
        )
        i = header_idx + 2
        while i < len(lines) and lines[i].strip().startswith("|"):
            cells = [c.strip() for c in lines[i].split("|")]
            pr_cell = cells[pr_col] if pr_col < len(cells) else ""
            link = re.search(r"\[([^\]]+)\]\((https?:[^)]+)\)", pr_cell)
            case_cell = cells[1] if len(cells) > 1 else ""
            cohort.append(
                {
                    "case": _strip_md(case_cell),
                    "prUrl": link.group(2) if link else None,
                    "prLabel": link.group(1) if link else _strip_md(pr_cell),
                    "title": _strip_md(
                        re.sub(r"^\s*·\s*", "", re.sub(r"\[[^\]]+\]\([^)]+\)", "", pr_cell))
                    ),
                }
            )
            i += 1

    return {
        "name": name,
        "path": path,
        "title": title,
        "byline": byline,
        "lead": lead[:6],
        "sections": sections,
        "words": words,
        "cohort": cohort,
    }


def read_briefs(
    git: GitPinned,
    cases: Sequence[tuple[str, dict[str, Any]]],
    *,
    home_dir: str | None = None,
) -> tuple[list[tuple[str, dict[str, Any]]], str, list[str]]:
    """
    Read pinned briefs. Chooses case-referenced brief paths over duplicate discovery.
    Detects name collisions across distinct paths and rejects ambiguous mappings.
    """
    notes: list[str] = []
    by_name: dict[str, str] = {}
    referenced_paths: set[str] = set()
    # 1. Case-referenced brief paths take precedence.
    for _cname, cdata in cases:
        bpath = public_brief_path(cdata.get("brief"))
        if not isinstance(bpath, str) or not bpath:
            continue
        cname = str(cdata["name"])
        if cname in by_name and by_name[cname] != bpath:
            raise wire.CollisionError(
                f"brief name {cname!r} maps to conflicting paths {by_name[cname]!r} and {bpath!r}"
            )
        by_name[cname] = bpath
        referenced_paths.add(bpath)

    # 2. Fallback discovery for unreferenced llm-dlc/loops/*-brief.md files.
    for p in git.list_paths("llm-dlc/loops"):
        if not re.fullmatch(r"llm-dlc/loops/[^/]+-brief\.md", p):
            continue
        if p in referenced_paths:
            continue
        stem = Path(p).stem
        if stem in by_name:
            # Case-referenced path wins over duplicate discovery!
            continue
        by_name[stem] = p

    blobs = git.read_many(list(by_name.values()))
    briefs_out: list[tuple[str, dict[str, Any]]] = []
    missing = 0
    for name in sorted(by_name.keys()):
        path = by_name[name]
        raw = blobs.get(path)
        if raw is None:
            missing += 1
            continue
        parsed = parse_brief(name, path, raw.decode("utf-8", errors="replace"))
        redacted, _ = wire.redact_payload(parsed, home=home_dir)
        briefs_out.append((name, redacted))

    if missing:
        notes.append(f"{missing} case-referenced briefs are not in git at pinned commit {git.sha[:12]}")
    coverage = "complete" if (by_name and missing == 0) else ("partial" if briefs_out else "unavailable")
    return briefs_out, coverage, notes


# ---- Domain 5: Layout-aware jobs (lifecycle facets) & incremental landings --


_JOB_ID_RE = re.compile(r"^\d{8}-\d{6}-.+$")


def _extract_job_id_from_job_path(path: str) -> str | None:
    parts = path.split("/")
    if len(parts) < 3 or parts[0] != "verification" or parts[1] != "jobs":
        return None
    if not path.endswith(".json") or "/schema/" in path:
        return None
    name = parts[-1][:-5]
    if len(parts) == 3:
        return name
    if len(parts) == 4 and parts[2] == "undated":
        return name
    if len(parts) == 6 and parts[2].isdigit() and parts[3].isdigit() and parts[4].isdigit():
        return name
    return None


def _extract_job_id_from_result_path(path: str) -> tuple[str, str] | None:
    parts = path.split("/")
    if len(parts) < 4 or parts[0] != "verification" or parts[1] != "results":
        return None
    # Sharded: verification/results/YYYY/MM/DD/<job_id>/<tail>
    if len(parts) >= 7 and len(parts[2]) == 4 and parts[2].isdigit() and parts[3].isdigit() and parts[4].isdigit():
        return parts[5], "/".join(parts[6:])
    # Undated shard: verification/results/undated/<job_id>/<tail>
    if len(parts) >= 5 and parts[2] == "undated":
        return parts[3], "/".join(parts[4:])
    # Flat: verification/results/<job_id>/<tail>
    if parts[2] not in ("undated",) and not (len(parts[2]) == 4 and parts[2].isdigit()):
        return parts[2], "/".join(parts[3:])
    return None


def _extract_conclusion(result: dict[str, Any] | None) -> str | None:
    if not isinstance(result, dict):
        return None
    c = result.get("conclusion")
    if isinstance(c, str):
        return c
    if isinstance(c, dict):
        for k in ("status", "outcome", "verdict", "state", "summary"):
            if isinstance(c.get(k), str) and c[k]:
                return c[k]
    return None


def _job_facets(job: dict[str, Any], result: dict[str, Any] | None) -> tuple[str | None, str | None, str | None, bool]:
    """Compute (executionStatus, fulfillmentStatus, conclusion, derived) using jobs/lifecycle.py."""
    if not isinstance(result, dict):
        return None, None, None, False
    conclusion = _extract_conclusion(result)
    native_exec = result.get("execution")
    native_ful = result.get("fulfillment")
    if isinstance(native_exec, dict) and isinstance(native_ful, dict):
        exec_status = native_exec.get("status")
        ful_status = native_ful.get("state")
        derived = bool(native_exec.get("derived") or native_ful.get("derived"))
        return (
            str(exec_status) if exec_status is not None else None,
            str(ful_status) if ful_status is not None else None,
            conclusion,
            derived,
        )
    # Reconstruct facets from result using jobs/lifecycle.py!
    import lifecycle as job_lifecycle  # noqa: E402

    fac = job_lifecycle.facets(job, result, derived=True)
    exec_status = (fac.get("execution") or {}).get("status")
    ful_status = (fac.get("fulfillment") or {}).get("state")
    return (
        str(exec_status) if exec_status is not None else None,
        str(ful_status) if ful_status is not None else None,
        conclusion,
        True,
    )


def affected_job_ids_from_paths(paths: Sequence[str]) -> set[str]:
    job_ids: set[str] = set()
    for p in paths:
        jid = _extract_job_id_from_job_path(p)
        if jid:
            job_ids.add(jid)
            continue
        res = _extract_job_id_from_result_path(p)
        if res:
            job_ids.add(res[0])
    return job_ids


def read_jobs(
    git: GitPinned,
    *,
    only_job_ids: set[str] | None = None,
    include_dev_only: bool = False,
    home_dir: str | None = None,
) -> tuple[list[tuple[str, dict[str, Any]]], str, list[str]]:
    """
    Layout-aware reader for verification jobs and results at git.sha, applying jobs/lifecycle.py facets.
    Supports both flat and date-sharded layouts, detecting byte conflicts between duplicates.
    A scoped read checks the layout and result indexes but reads only selected specs and receipts.
    """
    from viewer_snapshot import job_history
    from viewer_snapshot.snapshot_inventory import Audit
    audit = Audit()
    job_history.collect(git, audit, only=only_job_ids, include_dev_only=include_dev_only, home_dir=home_dir)
    rows = [(k, row["data"]) for (_, k), row in sorted(audit.rows.items())]
    coverage = audit.coverage["job"] if only_job_ids is None else "partial"
    return rows, coverage, audit.gaps.get("job", [])


def project_verified_jobs(verified, include_dev_only, home_dir):
    jobs_out = []
    for jid, (j, result_obj) in verified.items():
        exec_status, ful_status, conclusion, derived = _job_facets(j, result_obj)
        submitted = j.get("submitted") if isinstance(j.get("submitted"), dict) else {}
        labels = j.get("labels") if isinstance(j.get("labels"), dict) else {}
        caps = labels.get("capability") or j.get("capabilities") or []

        def _norm_ts(val: Any) -> str | None:
            if not isinstance(val, str) or not val:
                return None
            try:
                return wire.format_protocol_ts(val)
            except wire.ValidationError:
                return val

        job_item: dict[str, Any] = {
            "id": jid,
            "title": _one_line(j.get("title") or jid),
            "purpose": j.get("purpose") or j.get("kind"),
            "capabilities": [str(c) for c in caps],
            "submittedAt": _norm_ts(submitted.get("at")),
            "session": submitted.get("session"),
            "run": submitted.get("run"),
            "status": result_obj.get("status") if isinstance(result_obj, dict) else None,
            "startedAt": _norm_ts(result_obj.get("startedAt")) if isinstance(result_obj, dict) else None,
            "finishedAt": _norm_ts(result_obj.get("finishedAt")) if isinstance(result_obj, dict) else None,
            "executionStatus": exec_status,
            "fulfillmentStatus": ful_status,
            "conclusion": conclusion,
            "derived": derived,
        }
        if include_dev_only and isinstance(result_obj, dict):
            job_item["wallSeconds"] = result_obj.get("wallSeconds")
            job_item["summary"] = result_obj.get("summary")

        redacted_j, _ = wire.redact_payload(job_item, home=home_dir)
        jobs_out.append((jid, redacted_j))

    return jobs_out


def _fold_landing_rows(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Fold continuation rows exactly as landing_timing.read() does."""
    import landing_timing  # noqa: E402

    folded: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for raw in rows:
        if not landing_timing.whole(raw):
            continue
        row = json.loads(json.dumps(raw))
        attempt_id = row["attempt"]
        if row.get("continues") and attempt_id in folded:
            first = folded[attempt_id]
            first["continued"] = int(first.get("continued", 0)) + 1
            first["closed"] = row.get("closed") or first.get("closed")
            first["outsideWriterSeconds"] = round(
                float(first.get("outsideWriterSeconds", 0)) + float(row.get("outsideWriterSeconds", 0)),
                6,
            )
            first_ov = first.setdefault("overhead", {"outsideWriterSeconds": 0.0})
            row_ov = row.get("overhead") or {}
            first_ov["outsideWriterSeconds"] = round(
                float(first_ov.get("outsideWriterSeconds", 0)) + float(row_ov.get("outsideWriterSeconds", 0)),
                6,
            )
            first.setdefault("stages", []).extend(
                {**s, "where": "after"} for s in (row.get("stages") or [])
            )
            for kind, cell in (row.get("byKind") or {}).items():
                prior = (first.get("byKind") or {}).get(kind)
                if cell.get("state") == "measured":
                    stages = dict(prior.get("stages") or {}) if prior and prior.get("state") == "measured" else {}
                    for name, seconds in (cell.get("stages") or {}).items():
                        stages[name] = round(float(stages.get(name, 0.0)) + float(seconds), 6)
                    first.setdefault("byKind", {})[kind] = {
                        "state": "measured",
                        "seconds": round(sum(stages.values()), 6),
                        "stages": stages,
                    }
                elif cell.get("state") == "skipped" and (not prior or prior.get("state") != "measured"):
                    first.setdefault("byKind", {})[kind] = cell
            if row.get("stopped") and not first.get("stopped"):
                first["stopped"] = row["stopped"]
                first["after"] = "stopped"
            first["slowest"] = landing_timing.slowest(first)
        else:
            row["continued"] = 0
            folded[attempt_id] = row
            if attempt_id not in order:
                order.append(attempt_id)
    return [folded[a] for a in order]


def read_landings(
    watcher_root: Path,
    *,
    file_cursors: dict[str, dict[str, Any]] | None = None,
    include_dev_only: bool = False,
    home_dir: str | None = None,
) -> tuple[list[tuple[str, dict[str, Any]]], dict[str, dict[str, Any]], str, list[str]]:
    """
    Read loop-summaries/*/landings.jsonl incrementally with truncation/rotation detection,
    complete-line framing (incomplete trailing appends are buffered), and continuation folding.

    Returns (landing_rows, updated_cursors, coverage, notes).
    """
    base = Path(watcher_root) / "llm-dlc" / "loop-summaries"
    if not base.is_dir():
        return [], {}, "unavailable", [f"loop-summaries directory missing at {base}"]

    notes: list[str] = []
    out_rows: list[tuple[str, dict[str, Any]]] = []
    seen_keys: set[str] = set()
    updated_cursors: dict[str, dict[str, Any]] = {}
    cursors_in = file_cursors or {}

    for entry in sorted(base.iterdir()):
        if not entry.is_dir():
            continue
        lpath = entry / "landings.jsonl"
        if not lpath.is_file():
            continue
        rel = lpath.relative_to(watcher_root).as_posix()
        st = lpath.stat()
        prev = cursors_in.get(rel)

        # Detect rotation (inode changed) or truncation (size < saved offset).
        rotated_or_truncated = (
            prev is None
            or st.st_ino != prev["inode"]
            or st.st_size < prev["offset"]
        )
        if not rotated_or_truncated and st.st_size == prev["offset"]:
            # Unchanged file: no need to re-read, preserve existing cursor!
            continue

        if rotated_or_truncated:
            start_offset = 0
            raw_rows: list[dict[str, Any]] = []
            if prev is not None:
                notes.append(f"detected rotation/truncation in {rel}; re-reading from byte 0")
        else:
            start_offset = int(prev["offset"])
            raw_rows = list((prev.get("state") or {}).get("rawRows") or [])

        with lpath.open("rb") as fh:
            fh.seek(start_offset)
            chunk = fh.read()

        # Process ONLY complete LF-terminated lines; leave incomplete trailing append for next tick!
        last_nl = chunk.rfind(b"\n")
        if last_nl == -1:
            if rotated_or_truncated and st.st_size == 0:
                updated_cursors[rel] = {
                    "inode": st.st_ino,
                    "size": st.st_size,
                    "offset": 0,
                    "state": {"rawRows": []},
                }
            continue
        complete_bytes = chunk[: last_nl + 1]
        new_offset = start_offset + len(complete_bytes)

        for raw_line in complete_bytes.decode("utf-8", errors="replace").split("\n")[:-1]:
            if not raw_line.strip():
                continue
            try:
                parsed = json.loads(raw_line)
            except ValueError:
                notes.append(f"malformed JSON line skipped in {rel}")
                continue
            if isinstance(parsed, dict):
                raw_rows.append(parsed)

        folded = _fold_landing_rows(raw_rows)
        updated_cursors[rel] = {
            "inode": st.st_ino,
            "size": st.st_size,
            "offset": new_offset,
            "state": {"rawRows": raw_rows},
        }
        run_dir_name = entry.name
        for d in folded:
            run_name = str(d.get("run") or run_dir_name)
            att = str(d.get("attempt") or "")
            if not att:
                continue
            key = wire.derive_record_key("landing", {"run": run_name}, attempt=att)
            if key in seen_keys:
                raise wire.CollisionError(f"duplicate landing key {key!r} across files")
            seen_keys.add(key)
            phase = d.get("phase") if isinstance(d.get("phase"), dict) else {}
            l_item: dict[str, Any] = {
                "run": run_name,
                "stage": phase.get("stage"),
                "opened": d.get("opened"),
                "closed": d.get("closed"),
                "outcome": d.get("outcome"),
            }
            if include_dev_only:
                l_item["attempt"] = att
                l_item["entry"] = phase.get("entry")
            redacted_l, _ = wire.redact_payload(l_item, home=home_dir)
            out_rows.append((key, redacted_l))

    out_rows.sort(key=lambda pair: pair[0])
    return out_rows, updated_cursors, "complete", notes


# ---- Domain 6: Site copy ----------------------------------------------------


def read_site_copy(git, *, home_dir=None, lookup=None):
    """Only a fully validated replacement can displace previously verified text."""
    raw = git.read_text(coverage_policy.COPY)
    if raw is None:
        return [], "unavailable", ["site copy absent at pinned revision"]
    if lookup is None:
        cache = {}
        def lookup(kind, key):
            if kind not in cache:
                read = read_changes if kind == "change" else read_issues
                cache[kind] = dict(read(git)[0])
            return cache[kind].get(key)
    try:
        rows, notes = coverage_policy.editorial(json.loads(raw), lookup)
    except (ValueError, wire.ValidationError):
        return [], "unavailable", ["invalid or ambiguous site copy"]
    if notes:
        return [], "unavailable", notes
    return [(key, wire.redact_payload(data, home=home_dir)[0]) for key, data in rows], "complete", []


# ---- Documented public reader interface for Agent C -------------------------


@dataclasses.dataclass(frozen=True)
class SourceInputs:
    """Pinned source inputs accepted by the shared current-format reader interface."""

    repo_root: Path
    git_sha: str | None = None
    watcher_root: Path | None = None
    state_root: Path | None = None
    originals_home: Path | None = None
    ledger_path: Path | None = None
    include_dev_only: bool = False
    observed_at: str | None = None
    home_dir: str | None = None
    finding_assessments: bool = False


@dataclasses.dataclass(frozen=True)
class ReadBundle:
    """Result of reading all requested current-format record types from pinned inputs."""

    git_sha: str | None
    rows: tuple[dict[str, Any], ...]
    coverage: dict[str, str]
    diagnostics: tuple[str, ...]


def read_pinned_bundle(
    inputs: SourceInputs,
    types: Sequence[str] | None = None,
) -> ReadBundle:
    """
    Read current-format v2 rows from pinned source inputs.

    Every yielded row has exact shape {"type": str, "key": str, "data": dict},
    sorted by (type, key) in UTF-8 byte order, schema-validated and redacted.
    """
    from . import disclosure
    view = disclosure.selection(inputs.repo_root, inputs.git_sha)
    if view is not None:
        return disclosure.read(inputs, types, view)
    return _read_bundle(inputs, types)


def _read_bundle(inputs, types, *, projected=False):
    want = set(types) if types is not None else set(wire.RECORD_TYPES)
    unknown = want - wire.RECORD_TYPE_SET
    if unknown:
        raise wire.ValidationError(f"unknown record types requested: {sorted(unknown)}")

    git = GitPinned(inputs.repo_root, inputs.git_sha) if inputs.git_sha else None
    wroot = inputs.watcher_root if projected else resolve_watcher_root(inputs.repo_root, inputs.watcher_root)
    coverage = wire.default_coverage("unavailable")
    diagnostics: list[str] = []
    collected: list[tuple[str, str, dict[str, Any]]] = []

    q_bundle: dict[str, Any] | None = None
    if want & {"queue", "family", "case", "session", "brief"} and (
            not projected or (wroot / "llm-dlc/loop-summaries/queue.json").is_file()):
        q_bundle = read_queue_bundle(
            git, wroot, history=None if "case" in want and not projected else False,
            include_dev_only=inputs.include_dev_only, home_dir=inputs.home_dir
        )
        diagnostics.extend(q_bundle["notes"])
        if q_bundle["available"]:
            if "queue" in want and q_bundle["queue"] is not None:
                k, d = q_bundle["queue"]
                collected.append(("queue", k, d))
                coverage["queue"] = "complete"
            if "family" in want:
                for k, d in q_bundle["families"]:
                    collected.append(("family", k, d))
                coverage["family"] = "complete"
            if "case" in want:
                for k, d in q_bundle["cases"]:
                    collected.append(("case", k, d))
                coverage["case"] = "complete"

    if git is not None:
        if "change" in want:
            ch_rows, ch_cov, ch_notes = read_changes(
                git, include_dev_only=inputs.include_dev_only, home_dir=inputs.home_dir
            )
            diagnostics.extend(ch_notes)
            coverage["change"] = ch_cov
            for k, d in ch_rows:
                collected.append(("change", k, d))

        sessions = {}
        if want & {"session", "usage-day", "trace-archive"}:
            sb = read_sessions_bundle(
                git,
                queue_sessions=(q_bundle or {}).get("sessions", {}),
                state_root=inputs.state_root,
                originals_home=inputs.originals_home,
                ledger_path=inputs.ledger_path,
                include_dev_only=inputs.include_dev_only,
                home_dir=inputs.home_dir,
            )
            sessions = dict(sb["sessions"])
            if "session" in want:
                for k, d in sb["sessions"]:
                    collected.append(("session", k, d))
                coverage["session"] = sb["coverage"]
            if "usage-day" in want:
                for k, d in sb["usageDays"]:
                    collected.append(("usage-day", k, d))
                coverage["usage-day"] = sb["coverage"]
            if "trace-archive" in want:
                k, d = sb["archive"]
                collected.append(("trace-archive", k, d))
                coverage["trace-archive"] = "complete"

        if "issue" in want:
            def session_lookup(sid):
                if sid not in sessions and inputs.state_root and inputs.originals_home:
                    bundle = read_sessions_bundle(
                        git, only_session_ids={sid}, state_root=inputs.state_root,
                        originals_home=inputs.originals_home, ledger_path=inputs.ledger_path)
                    sessions.update(bundle["sessions"])
                return sessions.get(sid)

            iss_rows, iss_cov, iss_notes = read_issues(
                git, include_dev_only=inputs.include_dev_only, home_dir=inputs.home_dir,
                finding_assessments=inputs.finding_assessments, session_lookup=session_lookup
            )
            diagnostics.extend(iss_notes)
            coverage["issue"] = iss_cov
            for k, d in iss_rows:
                collected.append(("issue", k, d))

        if "commit-day" in want:
            for k, d in read_commit_days(git):
                collected.append(("commit-day", k, d))
            coverage["commit-day"] = "complete"

        if "brief" in want:
            br_rows, br_cov, br_notes = read_briefs(
                git,
                (q_bundle or {}).get("cases", []),
                home_dir=inputs.home_dir,
            )
            diagnostics.extend(br_notes)
            coverage["brief"] = br_cov
            for k, d in br_rows:
                collected.append(("brief", k, d))

        if "job" in want:
            j_rows, j_cov, j_notes = read_jobs(
                git, include_dev_only=inputs.include_dev_only, home_dir=inputs.home_dir
            )
            diagnostics.extend(j_notes)
            coverage["job"] = j_cov
            for k, d in j_rows:
                collected.append(("job", k, d))

        if "site-copy" in want:
            sc_rows, sc_cov, sc_notes = read_site_copy(git, home_dir=inputs.home_dir)
            diagnostics.extend(sc_notes)
            coverage["site-copy"] = sc_cov
            for k, d in sc_rows:
                collected.append(("site-copy", k, d))

    if "landing" in want and (not projected or (wroot / "llm-dlc/loop-summaries").is_dir()):
        l_rows, _cursors, l_cov, l_notes = read_landings(
            wroot, include_dev_only=inputs.include_dev_only, home_dir=inputs.home_dir
        )
        diagnostics.extend(l_notes)
        coverage["landing"] = l_cov
        for k, d in l_rows:
            collected.append(("landing", k, d))

    wire.assert_unique_keys((t, k) for t, k, _d in collected)
    collected.sort(key=lambda item: wire.utf8_row_sort_key(item[0], item[1]))
    v = wire.validator()
    rows_out: list[dict[str, Any]] = []
    for t, k, d in collected:
        wire.validate_record_key(t, k, d)
        v.validate_element(t, d, forbid_dev_only=not inputs.include_dev_only)
        wire.assert_no_secrets(d, label=f"reader row {t}/{k}")
        rows_out.append({"type": t, "key": k, "data": d})

    return ReadBundle(
        git_sha=git.sha if git else None,
        rows=tuple(rows_out),
        coverage=coverage,
        diagnostics=tuple(diagnostics),
    )


def read_pinned_rows(
    inputs: SourceInputs,
    types: Sequence[str] | None = None,
) -> Iterator[dict[str, Any]]:
    """Shared current-format reader interface: yields validated {type, key, data} rows."""
    bundle = read_pinned_bundle(inputs, types=types)
    yield from bundle.rows
