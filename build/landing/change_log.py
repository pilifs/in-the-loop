"""Plain Git change notes. Only frozen public files and their Git parents identify an outcome."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import quote

import git_objects
from factory.landing import review_history

ROOT = "itl/changes/"
SCHEMA = "itl-change/v1"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
NAME = re.compile(ROOT + r"([0-9]{4}/(?:0[1-9]|1[0-2]))/([a-z0-9]+(?:-[a-z0-9]+)*)-([a-f0-9]{16})\.md")
CASE = re.compile(
    r"verification/projects/([a-z0-9-]+)/([a-z0-9_.-]+)/([1-9][0-9]*|releases)/"
    r"([a-f0-9]{40})-([a-f0-9]{40})(?:-landed|-proposed)?(?:/assessments/([a-z0-9-]+))?"
)
KINDS = ("capability", "finding", "decision", "assessment", "regression", "correction")
FENCE = "\n\n```json\n"

# The user accepted one frozen proof-03 note that cited an earlier page.
# Pin the introducing commit, both paths and both digests (recorded, actual).
_PROOF_03_EVIDENCE = (
    "4afa8eb0a445e046598e063ea9ef671a620fa7bb",
    "itl/changes/2026/12/arrays-of-any-length-86ec620941903064.md",
    "llm-dlc/loops/proof-03-stateful-io-results.md",
    "cbf6a92dbfe422dd7aea232db0006b1c64597b7b482ddcf3156d8c5ceb55dc81",
    "154537a4b9e8c4552e75a0f5dda69b13689dba6a7fda1f88e2cbc1632912947a",
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, why):
    if not condition:
        raise ValueError("change note: " + why)


def safe_path(path):
    return (isinstance(path, str) and re.fullmatch(r"[A-Za-z0-9_.+/ -]+", path)
            and all(part and not part.startswith(".") for part in path.split("/"))
            and not path.startswith(("itl/", "llm-dlc/traces/")))


def case_identity(case):
    found = CASE.fullmatch(case)
    require(found and safe_path(case), "invalid pinned case")
    owner, repo, pr, before, after, assessment = found.groups()
    return {"case": case, "repository": owner + "/" + repo, "pr": None if pr == "releases" else int(pr),
            "parent": before, "fix": after, "assessment": assessment}


def describe(kind, slug, title, scope, files, *, brief=None, case=None):
    doc = {"schema": SCHEMA, "kind": kind, "id": slug, "title": title, "scope": scope,
           "evidence": {p: digest(b) for p, b in files.items()}}
    if brief:
        doc["brief"] = brief
    if case:
        doc["comparison"] = case_identity(case)
    return doc


def render(doc, month):
    """Canonical Markdown keeps the machine record and the reader's links in agreement."""
    require(doc.get("schema") == SCHEMA and doc.get("kind") in KINDS, "unknown schema or kind")
    slug = doc.get("id")
    require(isinstance(slug, str) and len(slug) <= 96 and SLUG.fullmatch(slug), "use a short lowercase id")
    require(set(doc) <= {"schema", "kind", "id", "scope", "title", "evidence", "comparison", "brief", "previous"},
            "unknown field")
    for field, limit in (("title", 128), ("scope", 600), ("brief", 128)):
        text = doc.get(field, "" if field != "brief" else "-")
        require(isinstance(text, str) and text.strip() and len(text) <= limit and text.isprintable()
                and not any(x in text for x in ("[", "]", "<", ">", "`", "://")), "invalid " + field)
    files = doc.get("evidence")
    require(isinstance(files, dict) and 1 <= len(files) <= 16, "give one to sixteen evidence files")
    if "comparison" in doc:
        comparison = doc["comparison"]
        require(isinstance(comparison, dict) and comparison == case_identity(comparison.get("case", "")),
                "case identity differs from its pins")
        require(doc["kind"] == "assessment" and all(p.startswith(comparison["case"] + "/") for p in files),
                "evidence belongs to a different case")
    elif doc["kind"] == "assessment":
        raise ValueError("change note: assessment needs a case")
    lines = ["# " + doc["title"], "", doc["scope"], ""]
    for path, sha in sorted(files.items()):
        require(safe_path(path) and isinstance(sha, str) and re.fullmatch("[0-9a-f]{64}", sha), "invalid evidence")
        lines.append(f"- [{path.rsplit('/', 1)[-1]}](../../../../{quote(path)})")
    if "previous" in doc:
        prev = doc["previous"]
        require(isinstance(prev, str) and (prior := NAME.fullmatch(prev)) and prior[2] == slug, "invalid predecessor")
        lines.append("- [Previous change](../../" + prev[len(ROOT):] + ")")
    data = json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True)
    raw = ("\n".join(lines) + FENCE + data + "\n```\n").encode()
    path = f"{ROOT}{month}/{slug}-{digest(raw)[:16]}.md"
    require(NAME.fullmatch(path) and len(raw) <= 32768, "invalid month or oversized note")
    return path, raw


def parse(path, raw):
    match = NAME.fullmatch(path)
    require(match and len(raw) <= 32768, "invalid path or oversized note " + path)
    doc = json.loads(raw.decode().partition(FENCE)[2].removesuffix("\n```\n"))
    require(isinstance(doc, dict) and render(doc, match[1]) == (path, raw), "content differs from name or links")
    return doc


def review_doc(path, raw, old):
    case = path.removesuffix("/review.json")
    if case == path or not CASE.fullmatch(case):
        return None
    review = json.loads(raw)
    if not isinstance(review, dict) or review.get("schema") != "project-pr-review/v1" or review.get("state") != "reported":
        return None
    previous = json.loads(old) if old else None
    if review_history.material(review) == review_history.material(previous):
        return None
    comp = case_identity(case)
    require(review.get("revisions") == {"parent": comp["parent"], "fix": comp["fix"]}
            and review.get("assessment") == comp["assessment"], "assessment pins differ from path")
    variant = case.split("/")[5][81:]
    require(not variant or variant == "-" + str(review.get("kind")), "review kind differs from variant")
    if comp["pr"]:
        found = review_history.PR.fullmatch(review.get("url") or "")
        require(review.get("kind") != "release" and found and (found[1] + "/" + found[2]).lower() == comp["repository"] and int(found[3]) == comp["pr"],
                "review belongs to a different PR")
    else:
        url = f"https://github.com/{comp['repository']}/compare/{comp['parent']}...{comp['fix']}"
        require(review.get("kind") == "release" and (review.get("url") or "").lower() == url,
                "review belongs to a different release")
    slug = "assessment-" + digest(case.encode())[:24]
    label = comp["assessment"] or "original assessment"
    scope = f"{comp['repository']} · {label} · {comp['parent'][:12]} to {comp['fix'][:12]}."
    # Public question identifiers help readers find the exact registered scope without copying prose.
    questions = [q.get("id") for q in review_history.intents(review, "qualifiedQuestions")]
    if questions and all(isinstance(q, str) and re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", q) for q in questions):
        scope += " Intent · " + ", ".join(questions[:4]) + (" and others." if len(questions) > 4 else ".")
    return describe("assessment", slug, review_history.subject(review, previous), scope, {path: raw}, case=case)


def tree(git, rev):
    """Read names and object IDs, without opening unrelated evidence or a working tree."""
    result = {}
    for entry in git("ls-tree", "-rz", rev, "--", ROOT.rstrip("/")).split(b"\0"):
        if entry:
            meta, path = entry.split(b"\t", 1)
            mode, kind, oid = meta.decode().split()
            require((mode, kind) == ("100644", "blob") and NAME.fullmatch(path.decode()), "unexpected note path")
            result[path.decode()] = oid
    return result


def _entry_oid(git, rev, path, modes, why):
    item = git("--literal-pathspecs", "ls-tree", "-z", rev, "--", path)
    if not item:
        return None
    entries = [e for e in item.split(b"\0") if e]
    require(len(entries) == 1, why)
    meta, found = entries[0].split(b"\t", 1)
    mode, kind, oid = meta.decode().split()
    require(mode in modes and kind == "blob" and found.decode() == path, why)
    return oid


def blob(git, rev, path):
    oid = _entry_oid(git, rev, path, ("100644", "100755"), "expected regular file " + path)
    return None if oid is None else git("cat-file", "blob", oid)


def tip(git, names, slug):
    candidates = {name for name in names if NAME.fullmatch(name)[2] == slug}
    parents = set()
    for name in candidates:
        doc = parse(name, git("cat-file", "blob", names[name]))
        if "previous" in doc:
            require(doc["previous"] in candidates, "missing predecessor for " + name)
            parents.add(doc["previous"])
    heads = sorted(candidates - parents)
    require(len(heads) == int(bool(candidates)), "competing revisions for " + slug + ": " + ", ".join(heads))
    return heads[0] if heads else None


def next_note(git, names, doc, month):
    last = tip(git, names, doc["id"])
    if last:
        previous = parse(last, git("cat-file", "blob", names[last]))
        if doc == {k: v for k, v in previous.items() if k != "previous"}:
            return None
        doc = dict(doc, previous=last)
    return render(doc, month)


def utc_month(git, rev):
    return datetime.fromtimestamp(int(git("show", "-s", "--format=%ct", rev)), timezone.utc).strftime("%Y/%m")


def reviews(git, parent, source, files):
    """Return only new companions for actual selected reviews, before freezing a candidate."""
    names, month = None, None
    out = {}
    for path, raw in files.items():
        if raw is None or not CASE.fullmatch(path.removesuffix("/review.json")):
            continue
        doc = review_doc(path, raw, blob(git, parent, path))
        if not doc:
            continue
        if names is None:
            names, month = tree(git, parent), utc_month(git, source)
        note = next_note(git, names, doc, month)
        if note:
            out[note[0]] = note[1]
    return out


def validate(git, base, candidate):
    """Check each introduction, including side branches and notes added then dropped at a merge."""
    from functools import lru_cache

    @lru_cache(maxsize=32)
    def entries(commit):
        return tree(git, commit)

    # --parents retains merges which took just one parent's directory wholesale.
    # Git simplifies the displayed edges, so read the real parents from the commit below.
    affected = git("rev-list", "--full-history", "--parents", candidate, "^" + base,
                   "--", ROOT.rstrip("/")).decode().splitlines()
    introduced = set()
    for row in affected:
        rev = row.split()[0]
        parents = git("show", "-s", "--format=%P", rev).decode().split()
        before = {}
        for parent in parents:
            for name, oid in entries(parent).items():
                require(before.setdefault(name, oid) == oid, "conflicting parent copies of " + name)
        after = entries(rev)
        require(before.items() <= after.items(), "a published change was removed or rewritten at " + rev)
        new = after.keys() - before.keys()
        # Each subject must still have just one successor even if both sides added files.
        if len(parents) > 1:
            for slug in {NAME.fullmatch(p)[2] for p in before.keys() - entries(parents[0]).keys()}:
                tip(git, before, slug)
        seen = set()
        for name in sorted(new):
            doc = parse(name, git("cat-file", "blob", after[name]))
            slug = doc["id"]
            require(slug not in seen and tip(git, before, slug) == doc.get("previous"),
                    "stale or duplicate revision of " + slug)
            seen.add(slug)
            touched = False
            for path, expected in doc["evidence"].items():
                raw = blob(git, rev, path)
                actual = digest(raw) if raw is not None else None
                require(actual == expected or (rev, name, path, expected, actual) == _PROOF_03_EVIDENCE,
                        "evidence differs at " + path)
                old = blob(git, parents[0], path) if parents else None
                touched |= old != raw and all(blob(git, p, path) != raw for p in parents[1:])
                if slug.startswith("assessment-"):
                    require(len(parents) <= 1, "automatic assessment note cannot be introduced at a merge")
                    expected_doc = review_doc(path, raw, old)
                    require(expected_doc and expected_doc == {k: v for k, v in doc.items() if k != "previous"},
                            "automatic assessment differs from review")
            if doc.get("previous"):
                prior = parse(doc["previous"], git("cat-file", "blob", before[doc["previous"]]))
                require(prior.get("comparison") == doc.get("comparison"), "changed comparison for " + slug)
                require({k: v for k, v in prior.items() if k != "previous"} !=
                        {k: v for k, v in doc.items() if k != "previous"}, "duplicate outcome for " + slug)
            require(touched or (doc.get("previous") and doc["kind"] == "correction"),
                    "no supporting change in the producing commit for " + name)
            if touched:
                introduced.add(name)
    return introduced


def origins(git, rev, name):
    """Locate independent introductions. An unchanged second parent is not a new publication."""
    require(NAME.fullmatch(name), "invalid note name")
    require(git("rev-parse", "--is-shallow-repository").strip() == b"false",
            "origin lookup needs complete history. Fetch the full history or use a full clone")
    note_oid = lambda commit: _entry_oid(git, commit, name, ("100644",), "unexpected note path")
    oid = note_oid(rev)
    require(oid, "note missing at selected commit")
    changes = git("rev-list", "--full-history", rev, "--", name).decode().splitlines()
    for commit in changes:
        if note_oid(commit) == oid:
            parents = git("show", "-s", "--format=%P", commit).decode().split()
            if all(note_oid(p) != oid for p in parents):
                yield commit


def local(root, path):
    require(safe_path(path), "invalid evidence path")
    target = root / path
    require(target.resolve() == target and target.is_file(), "expected a regular file " + path)
    return target.read_bytes()


def repository(root, selected="HEAD"):
    """Read committed objects locally, including from a jj workspace with a shared Git store."""
    def git(*parts):
        return subprocess.check_output(
            [*git_objects.git_command(root), "--no-replace-objects", *parts],
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        )

    require(not git("rev-parse", "--show-prefix").strip(), "run at the repository root")
    if selected == "HEAD" and not (root / ".git").exists() and (root / ".jj").is_dir():
        # The shared Git HEAD can belong to a different workspace.
        from run_common import Problem, working_parents
        try:
            parents = working_parents(root)
        except Problem as exc:
            raise ValueError(str(exc)) from exc
        require(len(parents) == 1, "select one committed parent before preparing notes or use origin --rev")
        selected = parents[0]
    rev = git("rev-parse", "--verify", "--end-of-options", selected + "^{commit}").decode().strip()
    return git, rev


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    origin = commands.add_parser("origin", help="show every original Git commit for this exact note")
    origin.add_argument("note")
    origin.add_argument("--rev", default="HEAD")
    add = commands.add_parser("note", help="preview an authored change, or add it with --write")
    add.add_argument("--id", required=True)
    add.add_argument("--kind", choices=KINDS, required=True)
    add.add_argument("--title", required=True)
    add.add_argument("--scope", required=True)
    add.add_argument("--evidence", nargs="+", required=True)
    add.add_argument("--case")
    add.add_argument("--brief")
    review = commands.add_parser("review", help="preview the change for a completed review")
    review.add_argument("path")
    for command in (add, review):
        command.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    root = Path.cwd().resolve()

    try:
        git, rev = repository(root, getattr(args, "rev", "HEAD"))
        if args.command == "origin":
            found = list(origins(git, rev, args.note))
            for commit in found:
                print(commit)
            require(found, "no introduction found")
            require(len(found) == 1, "ambiguous introduction")
            return 0
        if args.command == "review":
            doc = review_doc(args.path, local(root, args.path), blob(git, rev, args.path))
            if not doc:
                print("No new reported assessment")
                return 0
        else:
            require(not args.id.startswith("assessment-"), "automatic id reserved for the review command")
            doc = describe(args.kind, args.id, args.title, args.scope,
                           {path: local(root, path) for path in args.evidence}, brief=args.brief, case=args.case)
        note = next_note(git, tree(git, rev), doc, datetime.now(timezone.utc).strftime("%Y/%m"))
        if not note:
            print("Already recorded")
            return 0
        name, raw = note
        print(name)
        if not args.write:
            print(raw.decode())
        else:
            path = root / name
            require(path.resolve() == path, "symlink in note path")
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                with path.open("xb") as f:
                    f.write(raw)
            require(path.read_bytes() == raw, "refusing to replace " + name)
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 1
