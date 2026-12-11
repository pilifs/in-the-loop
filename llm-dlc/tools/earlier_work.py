#!/usr/bin/env python3
"""What this repository already holds on the GitHub repositories a list of pull requests names, and which of the
list's own cases could share a fixture.

Until 2026-12-03 a brief author wrote each case alone (VF-097 item 6). The brief generated for a list chosen to
measure reuse within a project (llm-dlc/loops/java-pr-project-depth-brief.md) gave Commons IO #874 and #905 separate
fixtures, and Spring #37394 and #37401, whose landed tests are one class; it pointed at none of example 403's Lucene
index, the Proof Workflow's Commons IO control (#879) or the Log4j 2 class-path discovery results; and it asked the
run to record nothing of what it reused. The evidence was all committed. Nothing looked it up.

This is that lookup, as a command the generation prompt calls (llm-dlc/loops/brief-generation-template.md), so that
it can be tested without a generation run:

  python3 llm-dlc/tools/earlier_work.py INPUT [--pins PINS.json] [--output FILE] [--json] [--mirrors DIR]

INPUT is a list of pull request links (any file that names them) or one link. For each repository of the list, in
the list's order, it reports:

  examples        the catalog examples of the repository (examples/NNN-*/example.json, by `source.repository`), with
                  a mark on one whose pull request is in the list or whose symbol's source file a listed case changes
  projects        every pull request of the repository on record under verification/projects/, with its review,
                  hints, setup and runs, and the repository's hints.md files
  setups          the setup requests that have cases of it (verification/setups/*/request.json), each case ready
                  with its receipt or withheld with the reason, the judgment calls that name it, and the build
                  profile (jobs/profiles/OWNER/REPO.json) when there is one
  results         the results pages under llm-dlc/loops/ that name a case of it as owner/repo#N
  other           the entries of verification/projects/earlier-evidence.json, a small registry for evidence whose
                  files name no repository (the Log4j 2 class-path discovery results are its first entry)
  sharedFixtures  proposals: which of the list's own cases change the same file, the same test class or the same
                  package, and which earlier record a case could start from

and, once, the sentence the brief should carry so that the run records what it reused (`askTheRunToRecord`).

File-level proposals need each case's two revisions and a mirror that holds them. The revisions are the records of
--pins (the ordered url, before and after records the author already writes for `brief_queue.py classify`), or else
the one pair on record for that pull request in this checkout. The changed files are read from the machine's bare
mirror of the repository with `git diff --no-renames --name-only`: read-only, and with fetching switched off, so a
mirror that lacks a revision says so and nothing is fetched. Without them the proposal is the weak one (the cases
are of one repository) and it says which revision was missing where.

Nothing here is a verdict. A proposal is something for the author to read the code for, and a brief that takes
none of them is not refused. The same checkout and mirrors give the same output: no time is read and no network.
It reads only the stores named above, never the whole tree. Exit 0 also when nothing is found.

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from project_pr import PULL  # a pull request's link, as the queue reads a list of them

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "itl-earlier-work/v1"
REGISTRY = "verification/projects/earlier-evidence.json"
REGISTRY_SCHEMA = "itl-earlier-evidence/v1"
MIRRORS = "~/.cache/in-the-loop/git-mirrors"
MIRRORS_ENV = "ITL_EARLIER_WORK_MIRRORS"  # another folder of mirrors, for a test
SHA = re.compile(r"[0-9a-f]{40}")
REPOSITORY = re.compile(r"github\.com[/:]([\w.-]+)/([\w.-]+?)(?:\.git)?(?:[/#?]|$)")
# A case as a results page names it. A link's own text is enough: no page has to be parsed as Markdown.
RESULT_CASE = re.compile(r"(?<![\w./-])([A-Za-z0-9][\w.-]*)/([\w.-]+)#(\d+)")
# Only source files are compared: nearly every pull request of a project touches its change log or its build file,
# and two cases that share one of those share no fixture.
SOURCE = (".java", ".kt", ".groovy", ".scala")
TEST_FOLDERS = {"test", "tests", "testFixtures", "integrationTest", "it"}
# A class a symbol names, with its package when the symbol is qualified. A word in capitals alone (HTTP) is none.
CLASS = re.compile(r"(?<![\w.$])((?:[a-z_][a-z0-9_]*\.)+)?([A-Z][A-Za-z0-9_]*)")
STRENGTHS = ("same-file", "same-test-class", "same-package", "same-repository")
SUGGESTION = {
    "same-file": "One fixture for these cases: they change the same source file. Each case says what it adds to it.",
    "same-test-class": "One fixture for these cases: one landed test class covers them, so their observations build "
                       "the same objects. Each case says what it adds to it.",
    "same-package": "Weaker: the cases change files of one package, not one file. Share a fixture only where their "
                    "observations build the same objects, and say in each case what it adds or why it stands alone.",
    "same-repository": "No file-level comparison was made (see `why`). Compare what the cases change before writing "
                       "separate fixtures: where two change one class, or one test class covers both, write one "
                       "fixture and say in each case what it adds.",
    "earlier": "Start from the earlier record's fixture rather than a new one. Say in the case what it reuses, from "
               "which path and at which revision, and what it adds.",
}
PAGE_EXAMPLES = 8  # the examples the page lists beside those that bear on a case; the document has every one
ASK = ("For each case, record in the results page what earlier evidence or fixture the run reused, from which path "
       "and at which revision, or that it reused none.")


class Problem(ValueError):
    """An input that could not be read."""


def repository_key(text: str) -> str | None:
    """owner/repo in lower case, from any address of a GitHub repository or of something in it."""
    m = REPOSITORY.search(text or "")
    return f"{m[1]}/{m[2]}".lower() if m else None


def cases(text: str) -> list[dict]:
    """The pull requests a text names, in order and each once, with the repository's key."""
    out, seen = [], set()
    for owner, repo, number in PULL.findall(text):
        key = (owner.lower(), repo.lower(), int(number))
        if key not in seen:
            seen.add(key)
            out.append({"case": f"{owner}/{repo}#{number}", "repository": f"{key[0]}/{key[1]}", "number": int(number),
                        "url": f"https://github.com/{owner}/{repo}/pull/{number}"})
    return out


def given_pins(path: Path) -> dict[tuple[str, int], dict]:
    """The revisions of --pins by (repository, number). A record without both (one with a `blocker`) gives none."""
    try:
        rows = json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        raise Problem(f"--pins {path}: {e}") from None
    if not isinstance(rows, list):
        raise Problem(f"--pins {path}: expected the ordered list of url, before and after records")
    pins = {}
    for row in rows:
        found = cases(str(row.get("url", ""))) if isinstance(row, dict) else []
        before, after = (row.get("before"), row.get("after")) if found else (None, None)
        if found and isinstance(before, str) and isinstance(after, str) and SHA.fullmatch(before) and SHA.fullmatch(after):
            pins[(found[0]["repository"], found[0]["number"])] = {"before": before, "after": after, "from": "given"}
    return pins


def load(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def tidy(text, limit: int = 300) -> str | None:
    """A record's own words, short, and without this machine's home folder: the lookup is committed beside a brief."""
    if not isinstance(text, str):
        return None
    text = " ".join(text.replace(str(Path.home()), "~").split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


# ---- the stores -----------------------------------------------------------------------------------------------------


def catalog(root: Path, wanted: set[str]) -> dict[str, list[dict]]:
    """The catalog examples of the WANTED repositories. A constructed example has no source and is none's."""
    found = {key: [] for key in wanted}
    for path in sorted((root / "examples").glob("[0-9]*/example.json")):
        doc = load(path)
        source = doc.get("source") if isinstance(doc, dict) else None
        if not isinstance(source, dict):
            continue
        key = repository_key(str(source.get("repository") or "")) or repository_key(str(source.get("url") or ""))
        if key not in found:
            continue
        folder = path.parent
        comparison = load(folder / "comparison.json")
        revisions = comparison.get("revisions") if isinstance(comparison, dict) else None
        subject = doc.get("subject") if isinstance(doc.get("subject"), dict) else {}
        found[key].append({"example": str(doc.get("id") or folder.name.split("-")[0]), "folder": folder.relative_to(root).as_posix(),
                           "title": tidy(doc.get("title"), 160), "symbol": subject.get("symbol"), "url": source.get("url"),
                           "revisions": revisions if isinstance(revisions, dict) else None,
                           "tags": sorted(t for t in doc.get("tags") or [] if isinstance(t, str))})
    return found


def project_records(root: Path, key: str) -> list[dict]:
    """Every comparison on record for the repository under verification/projects/, by pull request."""
    rows = []
    for path in sorted((root / "verification/projects" / key).glob("*/*/comparison.json")):
        folder, number = path.parent, path.parent.parent.name
        if not number.isdigit():
            continue
        doc, plan = load(path) or {}, load(folder / "plan.json") or {}
        here = lambda name: (folder / name).relative_to(root).as_posix() if (folder / name).is_file() else None
        listed = lambda name: sorted(p.name for p in (folder / name).iterdir()) if (folder / name).is_dir() else []
        setup = doc.get("setup") if isinstance(doc.get("setup"), dict) else {}
        route = plan.get("route") if isinstance(plan.get("route"), dict) else {}
        rows.append({"pullRequest": f"{key}#{number}", "number": int(number), "folder": folder.relative_to(root).as_posix(),
                     "title": tidy(doc.get("title"), 160), "before": doc.get("before"), "after": doc.get("after"),
                     "stoppedAt": tidy(doc.get("blocker")), "review": here("review.md"), "hints": here("hints.md"),
                     "setup": {k: setup.get(k) for k in ("request", "case", "record") if setup.get(k)} or None,
                     "entry": plan.get("entry") if isinstance(plan.get("entry"), str) else None,
                     "asset": route.get("asset") if isinstance(route.get("asset"), str) else None,
                     "runs": listed("runs"), "assessments": listed("assessments")})
    return sorted(rows, key=lambda r: (r["number"], r["folder"]))


def comparison_index(root: Path, key: str, revision: str) -> list[dict]:
    """List prior comparisons and named assessments as the selected cutoff actually held them."""
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("the earlier-work cutoff requires its full Git revision")
    base = f"verification/projects/{key}/"
    listing = subprocess.run(["git", "-C", str(root), "ls-tree", "-rz", revision, "--", base],
                             capture_output=True, check=True).stdout
    rows = {}
    for line in listing.split(b"\0"):
        if not line:
            continue
        header, path = line.decode().split("\t", 1)
        parts = path.removeprefix(base).split("/")
        if parts[-1] != "comparison.json" or len(parts) not in (3, 5) or not parts[0].isdigit():
            continue
        folder = base + "/".join(parts[:2])
        row = rows.setdefault(folder, {"number": int(parts[0]), "folder": folder, "assessments": []})
        if len(parts) == 3:
            row["comparisonBlob"] = header.split()[-1]
        elif parts[2] == "assessments":
            row["assessments"].append(parts[3])
    return list(rows.values())


def catalog_at(root: Path, key: str, revision: str) -> list[dict]:
    """Catalog examples for repository KEY as held at Git REVISION (cutoff-bound)."""
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("the earlier-work cutoff requires its full Git revision")
    wanted = key.lower()
    grep = subprocess.run(
        ["git", "-C", str(root), "grep", "-l", "-i", "-F", wanted, revision, "--", ":(glob)examples/[0-9]*/example.json"],
        capture_output=True, text=True,
    )
    if grep.returncode != 0 or not grep.stdout.strip():
        return []
    out = []
    for line in sorted(grep.stdout.splitlines()):
        _, _, rel = line.partition(":")
        if not rel:
            continue
        blob = subprocess.run(["git", "-C", str(root), "show", f"{revision}:{rel}"], capture_output=True)
        if blob.returncode != 0:
            continue
        try:
            doc = json.loads(blob.stdout)
        except ValueError:
            continue
        source = doc.get("source") if isinstance(doc, dict) else None
        if not isinstance(source, dict):
            continue
        found_key = repository_key(str(source.get("repository") or "")) or repository_key(str(source.get("url") or ""))
        if found_key != wanted:
            continue
        folder = str(Path(rel).parent)
        subject = doc.get("subject") if isinstance(doc.get("subject"), dict) else {}
        out.append({
            "example": str(doc.get("id") or Path(folder).name.split("-")[0]),
            "folder": folder,
            "symbol": subject.get("symbol"),
            "url": source.get("url"),
        })
    return out


def profile_at(root: Path, key: str, revision: str) -> str | None:
    """Git blob SHA of jobs/profiles/OWNER/REPO.json at REVISION, or None."""
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("the earlier-work cutoff requires its full Git revision")
    path = f"jobs/profiles/{key.lower()}.json"
    found = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", f"{revision}:{path}"],
        capture_output=True, text=True,
    )
    return found.stdout.strip() if found.returncode == 0 and found.stdout.strip() else None


def matches_subject_file(record: dict, path: str) -> str | None:
    """How closely an indexed prior project record matches a changed source file path."""
    if path in (record.get("routingFiles") or ()):
        return "exact-file"
    stem, suffix = os.path.splitext(os.path.basename(path))
    if suffix not in SOURCE:
        return None
    provider = record.get("provider")
    if isinstance(provider, str) and "." in provider and names_file(provider, path):
        return "provider-class"
    entry = record.get("entry")
    if isinstance(entry, str):
        for package, name in symbol_classes(entry):
            if package and name == stem and ("/" + path).endswith("/" + package + name + suffix):
                return "entry-class"
    if stem in (record.get("components") or ()):
        return "component-name"
    return None


def setup_requests(root: Path) -> list[dict]:
    """Every setup request with its record, read once whatever the number of repositories asked about."""
    out = []
    for path in sorted((root / "verification/setups").glob("*/request.json")):
        request = load(path)
        if isinstance(request, dict):
            record = path.with_name("setup-record.json")
            out.append({"path": path.relative_to(root).as_posix(), "request": request,
                        "recordPath": record.relative_to(root).as_posix() if record.is_file() else None,
                        "record": load(record) if record.is_file() else None})
    return out


def squeezed(text: str) -> str:
    return re.sub(r"[\s_-]+", "", text.lower())


def setups_of(requests: list[dict], key: str, listed: set[int]) -> list[dict]:
    """The setups that have cases of the repository: each case as its record left it, and the judgment calls that
    name the case (by the record's own `case`, by the case's name, or by `#N` where one case of the setup has that
    number) or, naming no case, the repository."""
    out = []
    for setup in requests:
        request, record = setup["request"], setup["record"] if isinstance(setup["record"], dict) else {}
        sources = {s.get("name") for s in request.get("sources") or [] if isinstance(s, dict) and repository_key(str(s.get("url") or "")) == key}
        mine, numbers = [], {}
        for case in request.get("cases") or []:
            if not isinstance(case, dict):
                continue
            named = cases(str(case.get("pullRequest") or ""))
            number = named[0]["number"] if named else None
            if number is not None:
                numbers.setdefault(number, []).append(case.get("case"))
            if (named and named[0]["repository"] == key) or (not named and case.get("source") in sources):
                mine.append((case, number))
        if not mine:
            continue
        of = lambda rows, name: [r for r in record.get(rows) or [] if isinstance(r, dict) and r.get("case") == name]
        judgments, rows = {}, []
        names = {squeezed(n) for n in sources | {key.split("/")[1]} if n}
        for at, j in enumerate(record.get("judgments") or [], 1):
            if not isinstance(j, dict):
                continue
            j = {"n": at, **j} if j.get("n") is None else j  # an older record numbers none: its place in the list
            text = f"{j.get('what', '')} {j.get('why', '')}"
            about = [case.get("case") for case, number in mine if j.get("case") == case.get("case")
                     or (case.get("case") and re.search(r"(?<![\w-])" + re.escape(str(case["case"])) + r"(?![\w-])", text))
                     or (number is not None and len(numbers[number]) == 1 and re.search(rf"#{number}(?!\d)", text))]
            if about or (not j.get("case") and any(n in squeezed(text) for n in names)):
                judgments[j.get("n")] = {"n": j.get("n"), "what": tidy(j.get("what")), "cases": about}
        for case, number in mine:
            name = case.get("case")
            rows.append({"case": name, "pullRequest": f"{key}#{number}" if number is not None else None,
                         "inInput": number in listed, "revisions": case.get("revisions") if isinstance(case.get("revisions"), dict) else None,
                         "ready": [{"task": r.get("task"), "level": r.get("level"), "receipt": r.get("receipt")} for r in of("ready", name)],
                         "withheld": [{"task": r.get("task"), "stage": r.get("stage"), "outcome": r.get("outcome"), "why": tidy(r.get("why"))}
                                      for r in of("withheld", name)],
                         "judgments": [n for n, j in judgments.items() if name in j["cases"]]})
        out.append({"batch": request.get("batch") or Path(setup["path"]).parent.name, "request": setup["path"],
                    "record": setup["recordPath"], "title": tidy(request.get("title"), 200), "cases": rows,
                    "judgments": list(judgments.values())})
    return out


def results_pages(root: Path) -> dict[str, list[dict]]:
    """For each repository, the results pages that name a case of it, with the numbers named."""
    found = {}
    for path in sorted((root / "llm-dlc/loops").glob("*-results.md")):
        try:
            text = path.read_text(errors="replace")
        except OSError:
            continue
        named = {}
        for owner, repo, number in RESULT_CASE.findall(text) + PULL.findall(text):
            named.setdefault(f"{owner}/{repo}".lower(), set()).add(int(number))
        for key, numbers in named.items():
            found.setdefault(key, []).append({"page": path.relative_to(root).as_posix(), "pullRequests": sorted(numbers)})
    return found


def registry(root: Path) -> tuple[dict[str, list[dict]], list[str]]:
    """The registry's entries by repository, and what is wrong with it: an entry is only as good as its paths, so
    each one that is not there is named, in the entry and in the problems."""
    path, by, problems = root / REGISTRY, {}, []
    if not path.is_file():
        return by, problems
    doc = load(path)
    if not isinstance(doc, dict) or doc.get("schema") != REGISTRY_SCHEMA or not isinstance(doc.get("entries"), list):
        return by, [f"{REGISTRY} is not an {REGISTRY_SCHEMA} document with a list of entries"]
    for n, entry in enumerate(doc["entries"], 1):
        key = repository_key("github.com/" + str(entry.get("repository", "")) + "/") if isinstance(entry, dict) else None
        if not key:
            problems.append(f"{REGISTRY}: entry {n} names no owner/repo")
            continue
        paths = [p for p in entry.get("paths") or [] if isinstance(p, str)]
        named = paths + ([entry["page"]] if isinstance(entry.get("page"), str) else [])
        missing = [p for p in named if not (root / p).exists()]
        problems += [f"{REGISTRY}: entry {n} ({key}) names {p}, which is not in this checkout" for p in missing]
        by.setdefault(key, []).append({"what": entry.get("what"), "paths": paths, "page": entry.get("page"),
                                       "addedBy": entry.get("addedBy"), "at": entry.get("at"), "missing": missing})
    return by, problems


# ---- the mirrors ----------------------------------------------------------------------------------------------------


def git(mirror: Path, *args: str) -> subprocess.CompletedProcess:
    """git in a mirror, reading only: no transport is allowed and a missing object is never fetched."""
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0"}
    return subprocess.run(["git", "-c", "protocol.allow=never", "-C", str(mirror), *args], capture_output=True, text=True,
                          env=env, stdin=subprocess.DEVNULL)


class Mirrors:
    """The machine's bare mirrors, as far as the lookup reads them: which of them is of a repository (by its origin,
    since two owners can have a repository of one name), whether it holds a revision, and what two revisions change."""

    def __init__(self, base: Path | None):
        self.base = base
        self.asked: dict[str, list[Path]] = {}
        self.changes: dict[tuple, list[str] | None] = {}

    def of(self, key: str) -> list[Path]:
        if key not in self.asked:
            owner, name = key.split("/")
            found = []
            try:
                top = sorted(self.base.iterdir()) if self.base else []
            except OSError:
                top = []
            for entry in top:  # OWNER/REPO.git first, as the Proof Workflow's requests name a mirror
                if entry.name.lower() == owner and entry.is_dir():
                    found += [p for p in sorted(entry.iterdir()) if p.name.lower() == name + ".git"]
            for entry in top:  # then REPO.git, and a fuller copy beside it (REPO-full.git)
                low = entry.name.lower()
                if low == name + ".git" or (low.startswith(name + "-") and low.endswith(".git")):
                    found.append(entry)
            self.asked[key] = [m for m in found if m.is_dir() and repository_key(git(m, "config", "--get", "remote.origin.url").stdout.strip() + "/") == key]
        return self.asked[key]

    def changed(self, key: str, before: str, after: str) -> tuple[list[str] | None, str | None, str | None]:
        """(the files the two revisions differ in, the mirror they were read from, or why they were not read)."""
        mirrors = self.of(key)
        if not mirrors:
            return None, None, f"this machine has no mirror of {key}"
        why = None
        for mirror in mirrors:
            lacking = [f"{rev[:12]} ({side})" for side, rev in (("before", before), ("after", after))
                       if git(mirror, "cat-file", "-e", rev + "^{commit}").returncode != 0]
            if lacking:
                why = why or f"the mirror {mirror.name} lacks {' and '.join(lacking)}"
                continue
            if (mirror, before, after) not in self.changes:
                r = git(mirror, "diff", "--no-renames", "--name-only", before, after)
                self.changes[(mirror, before, after)] = sorted(r.stdout.splitlines()) if r.returncode == 0 else None
            files = self.changes[(mirror, before, after)]
            if files is not None:
                return files, mirror.name, None
            why = why or f"the mirror {mirror.name} holds both revisions, but git could not compare their trees there (a partial mirror)"
        return None, None, why


# ---- what two cases share -------------------------------------------------------------------------------------------


def is_test(path: str) -> bool:
    parts, stem = path.split("/"), Path(path).stem
    return bool(TEST_FOLDERS & set(parts[:-1])) or stem.endswith(("Test", "Tests", "TestCase")) or bool(re.search(r"^Test[A-Z]|[a-z0-9]IT$", stem))


def sorted_changes(files: list[str]) -> dict:
    """A case's changed files as the proposals read them: its source files, tests apart, and how many others."""
    source = [f for f in files if f.endswith(SOURCE)]
    tests = [f for f in source if is_test(f)]
    return {"production": [f for f in source if f not in tests], "tests": tests, "other": len(files) - len(source)}


def symbol_classes(symbol) -> list[tuple[str, str]]:
    """The classes a record's symbol names, each with its package as a path when the symbol gives one. A method's
    descriptor is left out: the types a method takes are not what the record is about."""
    if not isinstance(symbol, str):
        return []
    return [(package.replace(".", "/"), name) for package, name in CLASS.findall(symbol.split("(", 1)[0])
            if re.search(r"[a-z]", name)]


def names_file(symbol, path: str) -> bool:
    """Whether PATH is the source file of a class the symbol names."""
    stem, suffix = os.path.splitext(os.path.basename(path))
    return suffix in SOURCE and any(name == stem and ("/" + path).endswith("/" + package + name + suffix)
                                    for package, name in symbol_classes(symbol))


def among_the_list(listed: list[dict]) -> list[dict]:
    """Proposals across the list's own cases of one repository. Cases that change one source file are one proposal,
    as are cases one changed test class covers; a shared package is a weaker one, and is left out where every case
    of it is already in a stronger proposal. Cases that could not be compared make the weakest: one repository."""
    tables = {"productionFiles": {}, "testFiles": {}, "packages": {}}
    for case in listed:
        changed = case.get("changed")
        if not changed:
            continue
        for path in changed["production"]:
            tables["productionFiles"].setdefault(path, []).append(case["case"])
        for path in changed["tests"]:
            tables["testFiles"].setdefault(path, []).append(case["case"])
        for folder in sorted({os.path.dirname(p) for p in changed["production"]}):
            tables["packages"].setdefault(folder, []).append(case["case"])
    groups: dict[tuple, dict] = {}
    for kind, table in tables.items():
        for path, names in sorted(table.items()):
            if len(names) > 1:
                groups.setdefault(tuple(names), {}).setdefault(kind, []).append(path)
    strength = lambda shared: "same-file" if "productionFiles" in shared else "same-test-class" if "testFiles" in shared else "same-package"
    stronger = [set(names) for names, shared in groups.items() if strength(shared) != "same-package"]
    out = []
    for names, shared in groups.items():
        kind = strength(shared)
        if kind == "same-package" and any(set(names) <= other for other in stronger):
            continue
        if kind == "same-file":
            shared.pop("packages", None)  # the file says it
        out.append({"strength": kind, "cases": list(names), "shared": shared, "suggestion": SUGGESTION[kind]})
    order = {case["case"]: n for n, case in enumerate(listed)}
    out.sort(key=lambda p: (STRENGTHS.index(p["strength"]), [order[c] for c in p["cases"]]))
    apart = [case for case in listed if not case.get("changed")]
    if apart and len(listed) > 1:
        out.append({"strength": "same-repository", "cases": [case["case"] for case in listed], "shared": {},
                    "why": [f"{case['case']}: {case['notCompared']}" for case in apart], "suggestion": SUGGESTION["same-repository"]})
    return out


def from_earlier(listed: list[dict], examples: list[dict], records: list[dict], changed_by) -> list[dict]:
    """Proposals to start from an earlier record: a listed case changes the source file of the class an example's
    symbol or a project plan's entry names, or a file an earlier pull request's own revisions change (CHANGED_BY reads
    them from the mirror, and gives None where it cannot). Only what a committed record or a mirror says: a record
    that names no class and has no readable revisions proposes nothing. A pull request of the list is not earlier."""
    numbers = {case["number"] for case in listed}
    changing: dict[str, list[str]] = {}
    for case in listed:
        for path in (case.get("changed") or {}).get("production", []):
            changing.setdefault(path, []).append(case["case"])
    groups: dict[tuple, dict] = {}
    for path, names in changing.items():
        earlier = []
        for example in examples:
            if names_file(example["symbol"], path):
                earlier.append({"kind": "example", "example": example["example"], "path": example["folder"],
                                "revisions": example["revisions"], "basis": f"its symbol names the class ({example['symbol']})"})
        for record in records:
            if record["number"] in numbers:
                continue
            files = changed_by(record)
            basis = (f"its plan's entry names the class ({record['entry']})" if names_file(record["entry"], path) else
                     "its own revisions change this file, read from the mirror" if files and path in files else None)
            if basis:
                earlier.append({"kind": "project", "pullRequest": record["pullRequest"], "path": record["folder"],
                                "revisions": {"parent": record["before"], "fix": record["after"]}, "basis": basis})
        if earlier:  # the cases that change one file start from the same records: one proposal for them
            key = (tuple(names), tuple(e["path"] for e in earlier))
            groups.setdefault(key, {"strength": "same-file", "earlierRecord": True, "cases": list(names), "earlier": earlier,
                                    "shared": {"productionFiles": []}, "suggestion": SUGGESTION["earlier"]})["shared"]["productionFiles"].append(path)
    return list(groups.values())


# ---- the lookup -----------------------------------------------------------------------------------------------------


def recorded_pin(records: list[dict], setups: list[dict], number: int) -> tuple[dict | None, str | None]:
    """The one pair of revisions this checkout records for a pull request: its comparison's, or else a setup
    request's. Two different pairs are no answer: --pins says which is meant."""
    pairs = {}
    for record in records:
        if record["number"] == number and all(isinstance(record[k], str) and SHA.fullmatch(record[k]) for k in ("before", "after")):
            pairs.setdefault((record["before"], record["after"]), record["folder"] + "/comparison.json")
    if not pairs:
        for setup in setups:
            for case in setup["cases"]:
                revisions = case["revisions"] or {}
                pair = (revisions.get("parent"), revisions.get("fix"))
                if case["pullRequest"] and case["pullRequest"].endswith(f"#{number}") and all(isinstance(r, str) and SHA.fullmatch(r) for r in pair):
                    pairs.setdefault(pair, setup["request"])
    if len(pairs) == 1:
        (before, after), where = next(iter(pairs.items()))
        return {"before": before, "after": after, "from": where}, None
    return None, (f"{len(pairs)} different pairs of revisions are on record for it: --pins says which is meant" if pairs else
                  "no revisions were given for it (--pins) and none is on record")


def lookup(root: Path, text: str, pins: dict | None = None, mirrors: Path | None = None) -> dict:
    """The document: for each repository TEXT's pull requests name, what is on record and what is proposed."""
    listed = cases(text)
    keys = list(dict.fromkeys(case["repository"] for case in listed))
    examples, requests, pages = catalog(root, set(keys)), setup_requests(root), results_pages(root)
    other, problems = registry(root)
    reader, repositories, proposals = Mirrors(mirrors), [], 0
    for key in keys:
        mine = [dict(case) for case in listed if case["repository"] == key]
        numbers = {case["number"] for case in mine}
        records, setups = project_records(root, key), setups_of(requests, key, numbers)
        for case in mine:
            pin = (pins or {}).get((key, case["number"]))
            why = None
            if pin is None:
                pin, why = recorded_pin(records, setups, case["number"])
            files = mirror = None
            if pin:
                files, mirror, why = reader.changed(key, pin["before"], pin["after"])
            case.update(before=pin and pin["before"], after=pin and pin["after"], pinsFrom=pin and pin["from"], mirror=mirror,
                        changed=sorted_changes(files) if files is not None else None, notCompared=why)
        for record in records:
            record["inInput"] = record["number"] in numbers

        def changed_by(record):
            if not all(isinstance(record[k], str) and SHA.fullmatch(record[k]) for k in ("before", "after")):
                return None
            return reader.changed(key, record["before"], record["after"])[0]
        fixtures = among_the_list(mine) + from_earlier(mine, examples[key], records, changed_by)
        for proposal in fixtures:
            proposals += 1
            proposal["id"] = f"EW-{proposals}"
        for example in examples[key]:
            named = cases(str(example["url"] or ""))
            bears = [{"case": case["case"], "why": "it is this pull request"} for case in mine
                     if named and named[0]["repository"] == key and named[0]["number"] == case["number"]]
            bears += [{"case": case["case"], "why": f"the case changes its symbol's source file, {path}"} for case in mine
                      for path in (case.get("changed") or {}).get("production", []) if names_file(example["symbol"], path)]
            example["bearsOn"] = bears
        profile = root / "jobs/profiles" / f"{key}.json"
        results = [{**row, "inInput": sorted(numbers & set(row["pullRequests"]))} for row in pages.get(key, [])]
        entry = {"repository": key, "cases": mine, "examples": examples[key], "projects": records,
                 "hints": [r["hints"] for r in records if r["hints"]], "setups": setups,
                 "profile": profile.relative_to(root).as_posix() if profile.is_file() else None,
                 "results": results, "other": other.get(key, []), "sharedFixtures": fixtures}
        entry["found"] = bool(entry["examples"] or records or setups or entry["profile"] or results or entry["other"])
        repositories.append(entry)
    return {"schema": SCHEMA, "pullRequests": len(listed), "repositories": repositories,
            "registry": {"path": REGISTRY, "problems": problems}, "askTheRunToRecord": ASK}


def evidence_paths(document: dict) -> list[str]:
    """Every path of earlier evidence the document names, once: what a brief can point at."""
    paths = []
    for repo in document.get("repositories", []):
        paths += [e["folder"] for e in repo["examples"]] + [r["folder"] for r in repo["projects"]]
        paths += [s["request"] for s in repo["setups"]] + [p["page"] for p in repo["results"]]
        paths += [p for entry in repo["other"] for p in entry["paths"] + ([entry["page"]] if entry.get("page") else [])]
        paths += [repo["profile"]] if repo.get("profile") else []
    return list(dict.fromkeys(paths))


def named(document: dict, brief: str) -> dict:
    """How much of a lookup a written brief names: its proposals by their ids, its evidence by path, and the sentence
    that asks the run to record what it reused. A count for whoever compares the brief, as the count of the four case
    rules is: whether a case that names a proposal uses it well takes reading the case, and nothing is refused."""
    proposals = [p["id"] for repo in document.get("repositories", []) for p in repo["sharedFixtures"]]
    taken = [p for p in proposals if re.search(r"(?<![\w-])" + re.escape(p) + r"(?!\d)", brief)]
    paths = evidence_paths(document)
    bearing = list(dict.fromkeys(
        [e["folder"] for repo in document.get("repositories", []) for e in repo["examples"] if e.get("bearsOn")] +
        [e["path"] for repo in document.get("repositories", []) for p in repo["sharedFixtures"] for e in p.get("earlier", [])]))
    return {"proposals": len(proposals), "proposalsNamed": len(taken), "proposalsNotNamed": [p for p in proposals if p not in taken][:20],
            "evidencePaths": len(paths), "evidencePathsNamed": sum(p in brief for p in paths),
            "bearingOnACase": len(bearing), "bearingOnACaseNamed": sum(p in brief for p in bearing),
            "asksTheRunToRecord": " ".join(document.get("askTheRunToRecord", ASK).split()) in " ".join(brief.split())}


def named_note(count: dict) -> str:
    """`named` in a sentence, for a person."""
    return (f"it names {count['proposalsNamed']} of the lookup's {count['proposals']} shared-fixture proposals, "
            f"{count['bearingOnACaseNamed']} of the {count['bearingOnACase']} earlier records that bear on a case and "
            f"{count['evidencePathsNamed']} of its {count['evidencePaths']} evidence paths, and it "
            f"{'asks' if count['asksTheRunToRecord'] else 'does not ask'} the run to record what it reused")


# ---- the page -------------------------------------------------------------------------------------------------------


def page(document: dict) -> str:
    """The document as a short page for a reader."""
    some = lambda n, what, many=None: f"{n} {what if n == 1 else many or what + 's'}"
    out = [f"Earlier work on the repositories of {some(document['pullRequests'], 'pull request')} "
           f"({some(len(document['repositories']), 'repository', 'repositories')})", ""]
    for repo in document["repositories"]:
        listed = repo["cases"]
        out += [f"## {repo['repository']}: " + ", ".join(f"#{case['number']}" for case in listed), ""]
        compared = [case for case in listed if case["changed"]]
        out.append(f"Changed files read for {len(compared)} of {some(len(listed), 'case')}"
                   + (f" (mirror {', '.join(sorted({case['mirror'] for case in compared}))})" if compared else "") + ".")
        out += [f"  not compared, {case['case']}: {case['notCompared']}" for case in listed if not case["changed"]]
        if not repo["found"]:
            out.append("Nothing on record: no example, project record, setup, results page or registry entry names it.")
        out.append("Shared fixtures:" if repo["sharedFixtures"] else "Shared fixtures: none proposed"
                   + (" (no two cases share a source file, a test class or a package)." if len(listed) > 1 else " (one case)."))
        for p in repo["sharedFixtures"]:
            shared = [path for paths in p["shared"].values() for path in paths]
            with_ = "".join(f"; {e['kind']} {e.get('example') or e.get('pullRequest')} at {e['path']} ({e['basis']})" for e in p.get("earlier", []))
            out.append(f"  {p['id']} {'earlier record, ' if p.get('earlierRecord') else ''}{p['strength']}: {', '.join(p['cases'])}"
                       + (f": {', '.join(shared)}" if shared else "") + with_)
            out += [f"       {line}" for line in p.get("why", [])] + [f"       {p['suggestion']}"]
        if repo["examples"]:
            out.append(f"Examples ({len(repo['examples'])}):")
            # Those that bear on a case first, and all of them; of the others a few, since Spring has ninety.
            shown = [e for e in repo["examples"] if e["bearsOn"]] + [e for e in repo["examples"] if not e["bearsOn"]][:PAGE_EXAMPLES]
            for e in shown:
                mark = "".join(f"; bears on {b['case']}: {b['why']}" for b in e["bearsOn"])
                out.append(f"  {'*' if e['bearsOn'] else ' '} {e['folder']}: {e['symbol'] or e['title']} ({e['url']}){mark}")
            if len(shown) < len(repo["examples"]):
                out.append(f"    and {len(repo['examples']) - len(shown)} more, in the document (--json or --output)")
        if repo["projects"]:
            out.append(f"Project records ({len(repo['projects'])}):")
            for r in repo["projects"]:
                parts = [p for p in (r["review"] and "review.md", r["hints"] and "hints.md", r["setup"] and f"setup {r['setup'].get('request')} case {r['setup'].get('case')}",
                                     r["asset"] and not r["asset"].startswith(r["folder"]) and f"asset {r['asset']}",
                                     r["runs"] and some(len(r["runs"]), "run"),
                                     r["stoppedAt"] and f"stopped: {r['stoppedAt']}") if p]
                out.append(f"  {'=' if r['inInput'] else ' '} #{r['number']} {r['folder']}: {', '.join(parts) or 'the comparison alone'}")
            if any(r["inInput"] for r in repo["projects"]):
                out.append("  (= a pull request of the list itself)")
        for s in repo["setups"]:
            ready, withheld = sum(bool(c["ready"]) for c in s["cases"]), sum(bool(c["withheld"]) for c in s["cases"])
            out.append(f"Setup {s['batch']} ({s['request']}; record {s['record'] or 'none yet'}): {some(len(s['cases']), 'case')} of it, "
                       f"{ready} ready, {withheld} withheld, {some(len(s['judgments']), 'judgment call')} naming it")
            for c in s["cases"]:
                state = ", ".join([f"{r['task']} ready at {r['level']} ({r['receipt']})" for r in c["ready"]] +
                                  [f"{r['task']} withheld at {r['stage']}: {r['why']}" for r in c["withheld"]]) or "no task in the record"
                out.append(f"  {'=' if c['inInput'] else ' '} {c['case']}: {state}"
                           + (f"; judgments {', '.join(str(n) for n in c['judgments'])}" if c["judgments"] else ""))
            out += [f"    judgment {j['n']}: {j['what']}" for j in s["judgments"]]
        if repo["profile"]:
            out.append(f"Build profile: {repo['profile']}")
        for row in repo["results"]:
            out.append(f"Results page {row['page']}: " + ", ".join(f"#{n}" for n in row["pullRequests"]))
        for entry in repo["other"]:
            out.append(f"Other evidence: {entry['what']} ({', '.join(entry['paths'])}; page {entry['page']})"
                       + (f"; NOT IN THIS CHECKOUT: {', '.join(entry['missing'])}" if entry["missing"] else ""))
        out.append("")
    out += [f"Registry problem: {p}" for p in document["registry"]["problems"]]
    out += ["The brief carries this sentence, so that the run records what it reused:", f"  {document['askTheRunToRecord']}"]
    return "\n".join(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("input", help="a file that names pull requests by their links, or one link")
    parser.add_argument("--pins", type=Path, help="the ordered JSON records with url, before and after, as `brief_queue.py classify` takes them")
    parser.add_argument("--output", type=Path, help="write the document here (beside a brief: its .md replaced with .earlier-work.json)")
    parser.add_argument("--json", action="store_true", help="print the document, not the page")
    parser.add_argument("--mirrors", type=Path, help=f"the folder of bare mirrors (default {MIRRORS})")
    parser.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        if Path(args.input).is_file():
            text = Path(args.input).read_text(errors="replace")
        elif PULL.search(args.input):
            text = args.input
        else:
            raise Problem(f"{args.input} is neither a file nor a pull request's link")
        if not cases(text):
            raise Problem(f"{args.input} names no pull request (https://github.com/OWNER/REPO/pull/N)")
        pins = given_pins(args.pins) if args.pins else None
    except Problem as e:
        print(f"earlier_work.py: {e}", file=sys.stderr)
        return 2
    mirrors = args.mirrors or Path(os.environ.get(MIRRORS_ENV) or MIRRORS).expanduser()
    document = lookup(args.root.resolve(), text, pins, mirrors)
    if args.output:
        temporary = args.output.with_name(f".{args.output.name}.{os.getpid()}.tmp")
        temporary.write_text(json.dumps(document, indent=1) + "\n")
        os.replace(temporary, args.output)
    if args.json:
        print(json.dumps(document, indent=1))
    elif args.output:
        proposals = sum(len(repo["sharedFixtures"]) for repo in document["repositories"])
        print(f"{args.output}: {len(document['repositories'])} repositories of {document['pullRequests']} pull requests, "
              f"{proposals} shared-fixture proposals, {len(evidence_paths(document))} evidence paths")
    else:
        print(page(document))
    return 0


if __name__ == "__main__":
    sys.exit(main())
