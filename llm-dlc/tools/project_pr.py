"""Immutable GitHub comparisons for the project Proof Workflow. Only public metadata is read here."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


PROJECTS = Path("verification/projects")
URL = re.compile(r"https://github\.com/([A-Za-z0-9][A-Za-z0-9-]*)/([A-Za-z0-9_.-]+)/pull/([1-9][0-9]*)/?", re.I)
SHA = re.compile(r"[0-9a-f]{40}")


class Problem(ValueError):
    """A public fact that could not be established."""


class Unreachable(Problem):
    """GitHub did not answer, or answered that it will not for now (no connection, a server's error, a rate limit):
    nothing is known about the pull request, and asking again later may well answer. A caller that would otherwise
    record a refusal for good asks again instead."""


PULL = re.compile(r"https?://github\.com/([\w.-]+)/([\w.-]+)/pull/(\d+)")


def atomic_text(path, content):
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(content)
    os.replace(temporary, path)


def public_reason(reason):
    """Runner diagnostics may include ephemeral signed query strings on repository redirects."""
    return re.sub(r"(https?://[^?\s]+)\?\S+", r"\1", reason or "")[:900]


def identity(url):
    match = URL.fullmatch(url.strip())
    if not match or match[2] in (".", ".."):
        raise Problem("expected a public https://github.com/OWNER/REPO/pull/NUMBER URL")
    return tuple(value.lower() for value in match.groups())


def canonical(url):
    owner, repo, number = identity(url)
    return f"https://github.com/{owner}/{repo}/pull/{number}"


def github(path):
    request = Request("https://api.github.com/repos/" + path, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "in-the-loop-pr-review"})
    try:
        with urlopen(request, timeout=20) as response:
            return json.load(response)
    except HTTPError as exc:
        # 403 is how the API says an address has used up its hour's requests; 429 and a server's error pass too.
        kind = Unreachable if exc.code in (403, 429) or exc.code >= 500 else Problem
        raise kind(f"GitHub metadata {path.split('?')[0]} returned HTTP {exc.code}") from None
    except (URLError, OSError) as exc:
        raise Unreachable(f"GitHub metadata {path.split('?')[0]} could not be read ({type(exc).__name__})") from None
    except ValueError as exc:
        raise Problem(f"GitHub metadata {path.split('?')[0]} could not be read ({type(exc).__name__})") from None


def sha(value, role):
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise Problem(f"missing full commit ID for {role}")
    return value


def file_changes(files):
    """Compare complete per-file edits, including moves, ignoring hunk offsets after a rebase."""
    changes = {}
    for item in files:
        patch = item.get("patch")
        if patch is None:
            raise Problem("the complete landed range needs a file patch GitHub omitted")
        edits = [line for line in patch.splitlines() if line.startswith(("+", "-"))]
        if (sum(line.startswith("+") for line in edits) != item.get("additions")
                or sum(line.startswith("-") for line in edits) != item.get("deletions")):
            raise Problem("the complete landed range needs an untruncated file patch")
        key = item["filename"], item["status"], item.get("previous_filename", "")
        if key in changes:
            raise Problem("GitHub returned a duplicate file in the landed comparison")
        changes[key] = (item.get("sha"), tuple(line for line in patch.splitlines() if not line.startswith("@@")))
    return changes


def comparison(url, get=github, *, changes=file_changes):
    url = canonical(url)
    owner, repo, number = identity(url)
    repository = f"{owner}/{repo}"
    resource = f"{repository}/pulls/{number}"
    pr = get(resource)
    if pr.get("number") != int(number) or pr.get("base", {}).get("repo", {}).get("full_name", "").lower() != repository:
        raise Problem("GitHub returned a different pull request or repository")
    head = sha(pr.get("head", {}).get("sha"), "submitted head")
    tip = sha(pr["base"].get("sha"), "target tip")
    if pr.get("merged") is True:
        after = sha(pr.get("merge_commit_sha"), "landed commit")
        commit = get(f"{repository}/commits/{after}")
        if commit.get("sha") != after:
            raise Problem("the landed commit response does not match the requested commit")
        parents = [sha(p.get("sha"), "landed parent") for p in commit["parents"]]
        if not parents:
            raise Problem("missing parent before the landed change")
        before = parents[0]
        count = pr.get("commits")
        if len(parents) == 2 and parents[1] == head:
            method = "first parent of merge with submitted head"
        elif len(parents) == 1 and count == 1:
            method = "first parent of single-commit landing"
        elif len(parents) == 1 and isinstance(count, int) and 1 < count <= 250:
            # A single-parent landing can be either one squash or a series of rebased commits.
            # Commit counts or matching subjects alone cannot distinguish these histories.
            size = pr.get("changed_files")
            if not isinstance(size, int) or not 0 < size < 300:
                raise Problem("missing complete file inventory to identify the parent before the landed change")
            files = []
            for page in range(1, (size + 99) // 100 + 1):
                files.extend(get(f"{resource}/files?per_page=100&page={page}"))
            if len(files) != size:
                raise Problem("missing files from the submitted PR aggregate")
            expected = changes(files)

            def covers(start):
                result = get(f"{repository}/compare/{start}...{after}")
                candidates = result.get("files", [])
                names = {(f["filename"], f["status"], f.get("previous_filename", "")) for f in candidates}
                return (result.get("merge_base_commit", {}).get("sha") == start and names == expected.keys()
                        and changes(candidates) == expected)

            direct = covers(before)
            start = before
            for _ in range(count - 1):
                previous = get(f"{repository}/commits/{start}")
                if previous.get("sha") != start:
                    raise Problem("missing first-parent history to identify the landed range")
                if len(previous["parents"]) != 1:
                    start = None
                    break
                start = sha(previous["parents"][0].get("sha"), "parent before rebased PR")
            series = start is not None and covers(start)
            if direct and series and head != after:
                raise Problem("the parent before the landed PR is ambiguous: both squash and rebase ranges match")
            if direct and not series:
                method = "single-parent landing matches complete PR patch"
            elif series:
                before = start
                method = f"complete PR patch matches {count} first-parent commits"
            else:
                raise Problem("the candidate rebased range does not match the complete submitted PR patch")
        else:
            raise Problem("missing evidence tying the full landed range to the submitted head")
        kind = "landed"
    elif pr.get("merged") is False and pr.get("state") == "open":
        compare = get(f"{repository}/compare/{tip}...{head}")
        before = sha(compare.get("merge_base_commit", {}).get("sha"), "merge base of target tip and submitted head")
        after, kind, method = head, "proposed", "merge base to submitted head"
    else:
        raise Problem("the pull request closed without a landed change")
    if before == after:
        raise Problem("the comparison contains no change between the selected revisions")
    return {"schema": "project-pr-comparison/v1", "url": url, "kind": kind, "title": pr["title"],
            "repository": pr["base"]["repo"]["full_name"],
            "before": before, "after": after, "submittedHead": head, "targetTip": tip, "method": method,
            "compare": f"https://github.com/{repository}/compare/{before}...{after}"}


RELEASE_URL = re.compile(r"https://github\.com/([A-Za-z0-9][A-Za-z0-9-]*)/([A-Za-z0-9_.-]+)/compare/([0-9a-f]{40})\.\.\.([0-9a-f]{40})")


def folder(record):
    if record.get("kind") == "release":
        m = RELEASE_URL.fullmatch(record["url"])
        if not m or m[2] in (".", "..") or (record["before"], record["after"]) != (m[3], m[4]):
            raise Problem("release comparison requires its two full original revisions in its URL")
        base = PROJECTS / m[1].lower() / m[2].lower() / "releases"
    else:
        base = PROJECTS.joinpath(*identity(record["url"]))
    if "before" in record:
        variant = record.get("variant", "")
        if variant and (variant != record["kind"] or variant not in ("proposed", "landed")):
            raise Problem("unrecognized project comparison variant")
        name = sha(record["before"], "before") + "-" + sha(record["after"], "after")
        path = base / (name + ("-" + variant if variant else ""))
        return path / "assessments" / assessment_key(record["assessment"]) if "assessment" in record else path
    path = base / "unresolved"
    if "assessment" in record:
        path = path / "assessments" / assessment_key(record["assessment"])
        requested = record.get("requestedRevisions")
        if requested:
            path /= sha(requested["parent"], "requested parent") + "-" + sha(requested["fix"], "requested fix")
    return path


def assessment_key(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", value):
        raise Problem("an assessment key needs 1–48 lowercase letters, digits or hyphens")
    return value


def run_name(record):
    """The entry's name. Its longest run is NAME-brief-setup, and a run's name has at most 48 characters
    (single_run.NAME), so NAME has at most 36: the repository's part gives way to a long PR number. A name that
    fitted before keeps its spelling."""
    owner, repo, number = identity(record["url"])
    key = hashlib.sha256(folder(record).as_posix().encode()).hexdigest()[:12]
    number = number[:8]
    room = min(15, 36 - len(f"pr--{number}-{key}"))
    return f"pr-{re.sub('[^a-z0-9-]', '-', repo)[:room]}-{number}-{key}"


def history(root, url):
    base = root / PROJECTS.joinpath(*identity(url))
    records = []
    for path in base.glob("*/comparison.json"):
        record = json.loads(path.read_text())
        if record.get("url") != canonical(url) or root / folder(record) != path.parent:
            raise Problem(f"comparison identity disagrees with {path.relative_to(root)}")
        records.append(record)
    return sorted(records, key=lambda row: row["submittedAt"], reverse=True)


def lookup(root, url, revision=None, assessment=None):
    if match := RELEASE_URL.fullmatch(url):
        if not assessment or (revision and (not re.fullmatch(r"[0-9a-f]{7,40}", revision) or not match[4].startswith(revision))):
            raise Problem("select a registered release assessment and its exact comparison")
        locator = {"url": url, "kind": "release", "before": match[3], "after": match[4], "assessment": assessment}
        path = root / folder(locator) / "comparison.json"
        if not path.is_file():
            raise Problem("no registered assessment at this release comparison")
        record = json.loads(path.read_bytes())
        if any(record.get(k) != v for k, v in locator.items()):
            raise Problem("registered release assessment differs from its lookup")
        return record
    records = history(root, url)
    unavailable = []
    if assessment is not None:
        base = root / folder({"url":url, "assessment":assessment})
        for path in [base / "comparison.json", *base.glob("*/comparison.json")]:
            if path.is_file():
                record = json.loads(path.read_bytes())
                if root / folder(record) != path.parent or record.get("url") != canonical(url):
                    raise Problem("the unresolved assessment belongs to another comparison")
                if not revision or (record.get("requestedRevisions") or {}).get("fix", "").startswith(revision):
                    unavailable.append(record)
    if revision:
        if not re.fullmatch(r"[0-9a-f]{7,40}", revision):
            raise Problem("give at least seven hexadecimal digits of the submitted or landed revision")
        records = [r for r in records if any((r.get(k) or "").startswith(revision) for k in ("after", "submittedHead"))]
        if len({(r["before"], r["after"]) for r in records}) > 1:
            raise Problem("the revision selects multiple comparisons; open the exact report path from status")
    if not records:
        if unavailable:
            return max(unavailable, key=lambda r: r["submittedAt"])
        raise Problem(f"no recorded comparison for {canonical(url)}" + (f" at {revision}" if revision else ""))
    pair = records[0]
    if assessment is not None:
        path = root / folder({**pair, "assessment": assessment_key(assessment)}) / "comparison.json"
        if not path.is_file():
            if unavailable:
                return max(unavailable, key=lambda r: r["submittedAt"])
            raise Problem(f"no assessment {assessment} at the selected pair")
        selected = json.loads(path.read_bytes())
        if any(selected.get(k) != pair.get(k) for k in ("url", "before", "after", "kind", "variant")) or selected.get("assessment") != assessment:
            raise Problem("the assessment record belongs to a different comparison")
        return selected
    return pair


def maven_test_input(path):
    parts = PurePosixPath(path).parts
    return any(parts[i:i+3] in (("src", "test", "java"), ("src", "test", "resources"))
               for i in range(len(parts) - 2))


def antora_descriptor(path):
    """An Antora pages or partials family is relative to its own component descriptor."""
    file = PurePosixPath(path)
    if file.suffix != ".adoc":
        return None
    for family in file.parents:
        if family.name in ("pages", "partials") and family.parent.parent.name == "modules":
            return str(family.parent.parent.parent / "antora.yml")
    return None
