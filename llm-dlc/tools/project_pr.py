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
    record a refusal for good asks again instead (round_handoff.release)."""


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


# -- what a submission wrote where a publication writes
#
# `prove` records a submission on the watcher's line, and the run that does the work publishes its review in a
# workspace of its own, at `review.md` and `review.json` of the same folder. Until 2026-12-04 `prove` also put a
# five-line placeholder at `review.md` for every entry it queued, and the landing of every campaign that submitted
# from inside its run then met its own reviews there and was taken back (three of three on 2026-12-03). A queued
# entry now gets no such file: its record is the comparison, the routing and the list, which no publication writes.
# The functions below say, exactly, what else a submission may have put at a review's path, so that a landing can
# take the run's side there and nowhere else (landing.py, `submission_sides`):
#   - the placeholder of an entry queued before that date, and of a comparison whose revisions could not be found,
#     rendered again from the comparison beside it and compared byte for byte;
#   - a review `prove` itself rendered at submission (a source disposition, reused evidence, a first stop), by the
#     digests the queue's log recorded as it wrote them (`wrote`, below).
# The queue's log (queue_state.JOURNAL_DIR, brief_queue.LOG): kept on the watcher's line, written by no run. A line is a
# file of its own there since 2026-12-07; the lines before that date are in the frozen FROZEN_SUBMISSION_LOG.
SUBMISSION_LOG = "llm-dlc/loops/queue-journal"
FROZEN_SUBMISSION_LOG = "llm-dlc/loops/queue.jsonl"
REVIEW_FILES = ("review.md", "review.json")


def queued_placeholder(record):
    """The review.md `prove` wrote, until 2026-12-04, for a comparison it queued for generation."""
    return (f"# Proof Workflow review\n\n{record['title']}\n\nQueued for brief generation. "
            f"[Pinned {record['kind']} comparison]({record['compare']})\n")


def open_placeholder(record):
    """The review.md `prove` writes for a comparison whose revisions it could not find."""
    return f"# Proof Workflow review\n\n{record['url']}\n\nOpen at revision discovery. {record['blocker']}.\n"


def wrote(directory):
    """The review files in a comparison's folder, each with its digest: what a submission records of its own."""
    return {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
            for name in REVIEW_FILES if (directory / name).is_file()}


def submission_wrote(read, path, journal=None):
    """Why the bytes of PATH that READ returns are exactly what a submission wrote there, or None. READ(path) gives a
    file's bytes on one line (the watcher's, at a landing), or None where the line has no such file. JOURNAL() gives
    the queue's log on that line (queue_state.journal_bytes_at); without it, READ is asked for the frozen file and for
    the folder's path. Only a review file in a comparison's folder is ever one; anything else, and any other content,
    is somebody's work."""
    parts = Path(path).parts
    if parts[:len(PROJECTS.parts)] != PROJECTS.parts or Path(path).name not in REVIEW_FILES:
        return None
    content = read(path)
    if content is None:
        return None
    directory = Path(path).parent
    if Path(path).name == "review.md":
        try:
            record = json.loads(read(str(directory / "comparison.json")) or b"null")
            texts = {"the placeholder `prove` wrote when it queued the entry": queued_placeholder,
                     "the placeholder `prove` wrote for a comparison without revisions": open_placeholder}
            for why, render in texts.items():
                try:
                    if render(record).encode() == content:
                        return why
                except (KeyError, TypeError):
                    continue
        except ValueError:
            pass
    digest = hashlib.sha256(content).hexdigest()
    log = journal() if journal else (read(FROZEN_SUBMISSION_LOG) or b"") + b"\n" + (read(SUBMISSION_LOG) or b"")
    for line in (log or b"").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if (isinstance(event, dict) and event.get("action") == "wrote" and event.get("project") == str(directory)
                and isinstance(event.get("files"), dict) and event["files"].get(Path(path).name) == digest):
            return f"the review `prove` rendered at submission ({event.get('time') or 'no time recorded'})"
    return None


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


def project_source(record):
    owner, repo, _ = identity(record["url"])
    full = record.get("repository") or "/".join(URL.fullmatch(record["url"].strip()).groups()[:2])
    if full.lower() != f"{owner}/{repo}":
        raise Problem("repository name does not match the registered pull request")
    base = Path.home() / ".cache/in-the-loop/git-mirrors"
    paths = [base / f"{repo}.git", base / f"{full.split('/')[1]}.git", base / f"{full}.git", base / owner / f"{repo}.git"]
    for path in dict.fromkeys(paths):
        if (path / "HEAD").is_file() and (path / "objects").is_dir():
            # Ignore a flat mirror of a namesake repository if its origin identifies another owner.
            import configparser
            config = configparser.RawConfigParser(strict=False)
            try:
                config.read(path / "config")
                origin = config.get('remote "origin"', 'url', fallback="")
            except (OSError, configparser.Error):
                continue
            remote = re.fullmatch(r"(?:https://github\.com/|git@github\.com:)([\w.-]+/[\w.-]+?)(?:\.git)?/?", origin, re.I)
            if remote and remote[1].lower() != full.lower():
                continue
            if remote and full == full.lower():
                full = remote[1]
            return {"name": repo, "url": f"https://github.com/{full}.git", "mirror": "~/" + str(path.relative_to(Path.home()))}
    return {"name": repo, "url": f"https://github.com/{full}.git", "mirror": f"~/.cache/in-the-loop/git-mirrors/{owner}/{repo}.git"}


def setup_request(root, record):
    """Reuse a prepared case only at the exact pair. Otherwise give setup both immutable revisions.

    Where several setups asked for the pair, one in which the task that was asked is itself ready is taken before
    one that has only another task of the case ready. Ratis #1617 was asked for twice (2026-12-07): the batch that
    sorts first held its build withheld beside the parent's released jars, and the second setup held both revisions
    built. A setup with only such a fallback ready is still reused when no other asked for the pair.

    Among equals, the one whose task was made ready by the later job is taken, and the first by name where the
    records name no job. A second setup of a pair is made because the first lacked something: RxJava #8405 was set
    up again (2026-12-08) to hold the exact JDK its plan pins for the observer, and the batch's setup, first by
    name, would have been reused and refused at the handoff a second time."""
    revisions = {"parent": record["before"], "fix": record["after"]}
    setups = root / "verification/setups"
    found = []
    for path in sorted(setups.glob("*/setup-record.json")):
        ready = json.loads(path.read_text())
        for asked in ready.get("asked", []):
            if str(asked.get("pullRequest", "")).lower() != record["url"] or asked.get("revisions") != revisions:
                continue
            rows = [row for row in ready.get("ready", []) if row["case"] == asked["case"]]
            if rows:
                own = [row for row in rows if row.get("task") == asked.get("task")]
                # a job's id starts with the time it was submitted, to the second
                jobs = [row["job"].get("id") if isinstance(row.get("job"), dict) else row.get("job") for row in own or rows]
                found.append((not own, max((str(job)[:15] for job in jobs if job), default=""), path, asked["case"]))
    if found:
        found.sort(key=lambda hit: hit[1], reverse=True)         # the later readiness first; the sort keeps names in order
        _, _, path, case = min(found, key=lambda hit: hit[0])    # the first found among equals
        return {"request": str(path.with_name("request.json").relative_to(root)), "case": case,
                "record": str(path.relative_to(root)), "created": False}
    owner, repo, number = identity(record["url"])
    name = record["entry"]
    request = {"schema": "itl-setup-request/v1", "batch": name, "created": record["submittedAt"],
               "title": record["title"], "askedBy": "Proof Workflow", "pinNetwork": "fetch",
               "sources": [project_source(record)],
               "cases": [{"case": f"pr-{number}", "source": repo, "pullRequest": record["url"],
                          "comparison": str(folder(record) / "comparison.json"), "revisions": revisions, "tasks": []}]}
    path = setups / name / "request.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        existing = json.loads(path.read_text())
        if not any(case.get("pullRequest") == record["url"] and case.get("revisions") == revisions
                   for case in existing.get("cases", [])):
            raise Problem(f"the existing setup at {path.relative_to(root)} belongs to a different comparison")
    else:
        atomic_text(path, json.dumps(request, indent=2) + "\n")
    return {"request": str(path.relative_to(root)), "case": f"pr-{number}", "created": True,
            "record": str(path.with_name("setup-record.json").relative_to(root))}


def project_hints(root, url):
    owner, repo, _ = identity(url)
    return [str(p.relative_to(root)) for p in sorted((root / PROJECTS / owner / repo).glob("*/*/hints.md"))]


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
