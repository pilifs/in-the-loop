#!/usr/bin/env python3
"""The one list of what the Proof Workflow's reviews found beyond their own question.

A review's findings (review_findings.py: a `Remaining defect` claim, a claim the fix side did not bear out, a
question for the maintainers) are in its own `review.json`, written by its publication. This tool reads every
published review under verification/projects/ and makes one page of them, verification/review-candidates.md. Nobody
has to look for a finding: every landing renders the page again.

    python3 llm-dlc/tools/review_candidates.py list [--json] [--open] [--since DATE]
    python3 llm-dlc/tools/review_candidates.py show ID
    python3 llm-dlc/tools/review_candidates.py worklist [--case FOLDER [--prepare]] [--all] [--json]
    python3 llm-dlc/tools/review_candidates.py worklist --disclosure [--all]
    python3 llm-dlc/tools/review_candidates.py disclose --case FOLDER FILE [--confirmation REQUEST]
    python3 llm-dlc/tools/review_candidates.py inspect ID | --source FILE --rev SHA --claim CLAIM
    python3 llm-dlc/tools/review_candidates.py preview FILE [--drafts FILE] [--output DIR] [--prepare FOLDER]
    python3 llm-dlc/tools/review_candidates.py record REQUEST
    python3 llm-dlc/tools/review_candidates.py choice ID reported|declined|handled|pending --why TEXT [--issue URL]
    python3 llm-dlc/tools/review_candidates.py render [--check]
    python3 llm-dlc/tools/review_candidates.py rerender [--write] [--except FILE] [--scratch DIR]

A candidate is the same candidate however often its review is published, and in a later assessment of the same pair
of revisions that keeps the claim: its id is made from the pull request, the two revisions, the kind of finding and
the claim. What somebody decided about it is kept apart, in verification/review-candidates.json, which no publication
writes. The judgment of a case (`python3 factory result judge CASE`) gets there when the case lands, and
`python3 factory upstream` says what follows from it. Records from before that have a classification instead.
Nothing here goes outside the repository: an agent prepares, and the user files or decides not to.

`rerender` is for the reviews published before a review's first lines said what it found: it puts those lines into
each published page and changes nothing else of it. Without `--write` it only reports. The comparisons of a batch that is held
(llm-dlc/loops/dead-letter-holds.json) are never rewritten; `--except FILE` names further comparisons whose
records are not to be rewritten (a JSON list of their folders, or a batch's record with
`comparisons[].folder`); `--scratch DIR` writes every new page there, those included.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path

from factory.base import person, problem
import review_findings
import finding_confirmation as confirmation
from factory.briefs import queue_state
from review_findings import BOTH, CHANGED, CONTRADICTED, MERGE_ONLY, ONE_SIDE, QUESTION, REMAINING, SIDES, UNOBSERVED, UNPREDICTED

REPO = Path(__file__).resolve().parents[2]
PROJECTS = "verification/projects"
PAGE = "verification/" + review_findings.PAGE
DECISIONS = confirmation.DECISIONS
REGISTER_PAGE, REGISTER = "verification/findings.md", "VF-065"
SCHEMA = "review-candidates/v1"
# What became of a judged result (finding_confirmation.status), in the order of the page.
JUDGED = {"external": "A caller can see it go wrong", "question": "Only the maintainers can say what is right",
          "internal": "Wrong, but only inside the project", "fixed": "Repaired since", "proposal": "In a change that has not landed",
          "unresolved": "Not settled yet", "explained": "Nothing to report", "withdrawn": "Withheld from display"}
ID = re.compile(r"RC-[0-9a-f]{10}")
SHAPES = {(REMAINING, CHANGED): "registered as a defect; the two revisions differ",
          (REMAINING, BOTH): "registered as a defect; the same on both revisions",
          (REMAINING, ONE_SIDE): "registered as a defect; one revision observed",
          (REMAINING, CONTRADICTED): "registered as a defect; not observed as predicted",
          (REMAINING, UNOBSERVED): "registered as a defect; not observed",
          (UNPREDICTED, MERGE_ONLY): "the fix side did not behave as predicted",
          (UNPREDICTED, BOTH): "neither revision behaved as predicted",
          (QUESTION, QUESTION): "a question the plan put to the maintainers"}


class Problem(problem.Problem, ValueError):
    """Something this tool cannot do, said to whoever asked."""


def pair_reviews(root, folder):
    """Only the visible arms of this exact pair can affect currentness and reuse."""
    directory = Path(folder)
    base = directory.parent.parent if directory.parent.name == "assessments" else directory
    return [p for p in [root / base / "review.json", *sorted((root / base).glob("assessments/*/review.json"))]
            if p.is_file()]


def reviews(root: Path, unread: list | None = None, *, folder=None):
    """Every published review under verification/projects/ that reports on a pair of revisions: (its path in the
    repository, the review, the comparison recorded beside it), oldest submission first. A reported review whose
    revisions are no table is named in UNREAD and left out, and a comparison that is no table counts as none."""
    found = []
    if folder:
        paths = pair_reviews(root, folder)
    else:
        projects_root = root / PROJECTS
        paths = []
        if projects_root.is_dir():
            for dirpath, dirnames, filenames in os.walk(projects_root):
                dirnames[:] = sorted(d for d in dirnames if d != "runs")
                if "review.json" in filenames:
                    paths.append(Path(dirpath) / "review.json")
            paths.sort()
    for path in paths:
        if "runs" in path.relative_to(root / PROJECTS).parts:
            continue
        try:
            review = json.loads(path.read_bytes())
            beside = path.with_name("comparison.json")
            pair = json.loads(beside.read_bytes()) if beside.is_file() else {}
        except (OSError, ValueError):
            continue
        if not isinstance(review, dict) or review.get("state") != "reported" or not review.get("revisions"):
            continue
        if not isinstance(review["revisions"], dict):
            if unread is not None:
                unread.append(f"{path.relative_to(root).as_posix()} cannot be read as a review (its revisions are no table): "
                              f"its findings are not listed")
            continue
        if not review["revisions"].get("fix"):
            continue
        pair = pair if isinstance(pair, dict) else {}
        found.append((str(pair.get("submittedAt") or ""), path.relative_to(root).as_posix(), review, pair))
    return [(path, review, pair) for _, path, review, pair in sorted(found, key=lambda row: row[:2])]


def candidates(root: Path, since: str | None = None, unread: list | None = None, *, folder=None) -> list[dict]:
    """Every candidate, once: the findings of every published review, a finding that several reviews of one pair of
    revisions hold taken from the newest. `current` says whether the newest review of that pair still holds it: a
    finding of an earlier assessment that a later one no longer shows is kept, and says so. A record whose shape
    cannot be read as a review gives no candidate and stops nothing: it is named in UNREAD."""
    rows, newest, seen_claims = {}, {}, {}
    for path, review, pair in reviews(root, unread, folder=folder):
        if since and str(pair.get("submittedAt") or "")[:len(since)] < since:
            continue
        try:
            case = (str(review["url"]).lower(), review["revisions"]["parent"], review["revisions"]["fix"])
            found = review_findings.findings(review)
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            if unread is not None:
                unread.append(f"{path} cannot be read as a review ({type(exc).__name__}: {exc}): its findings are not listed")
            continue
        newest[case] = (path, {f["id"] for f in found})
        claims = {c["id"]: c for c in review.get("claims", []) if isinstance(c, dict) and isinstance(c.get("id"), str)}
        for claim_id, claim in claims.items():
            seen_claims[case, claim_id] = (path, claim)
        for position, finding in enumerate(found):
            earlier = rows.get(finding["id"])
            trigger = confirmation.polarity(claims.get(finding.get("claim"), {}))
            rows[finding["id"]] = {
                "polarity": trigger,
                "triggerReview": path if trigger != "other" else (earlier or {}).get("triggerReview"),
                "triggerReason": trigger if trigger != "other" else (earlier or {}).get("triggerReason"),
                "triggered": trigger != "other" or bool(earlier and earlier["triggered"]),
                **finding, "url": review["url"], "revisions": review["revisions"], "pullRequest": review.get("kind", "landed"),
                "title": pair.get("title") or review.get("summary"), "review": path, "assessment": review.get("assessment"),
                "submittedAt": pair.get("submittedAt"), "position": position, "case": case, "reassessment": bool(review.get("reuse")),
                "earlierReviews": [*(earlier["earlierReviews"] if earlier else []), *([earlier["review"]] if earlier else [])]}
    out = []
    for row in rows.values():
        case = row.pop("case")
        last, ids = newest[case]
        repeated, claim = seen_claims.get((case, row.get("claim")), (None, None))
        if repeated and repeated != row["review"]:
            row["supersededBy"] = {"review": repeated, "claimSha256": confirmation.digest(claim)}
        row["current"] = row["id"] in ids
        if not row["current"]:
            row["newestReview"] = last
        out.append(row)
    return sorted(out, key=lambda r: (str(r["url"]).lower(), r["review"], r["position"]))


def document(root: Path) -> dict:
    path = root / DECISIONS
    if not path.is_file():
        return {"schema": SCHEMA, "decisions": {}}
    try:
        data = json.loads(path.read_bytes())
        made = data["decisions"]
        if data.get("schema") != SCHEMA or not isinstance(made, dict):
            raise ValueError("not a record of review candidates")
    except (ValueError, KeyError, TypeError) as exc:
        raise Problem(f"{DECISIONS} cannot be read ({exc}): mend it before anything is classified") from None
    from finding_decisions import verify_history
    for ident, d in made.items():
        if isinstance(d, dict) and d.get("assessments"):
            verify_history(ident, d["assessments"])
    return data


def decisions(root: Path) -> dict:
    return document(root)["decisions"]


def encoded(root, made):
    doc = document(root)
    doc["decisions"] = dict(sorted(made.items()))
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def register_entries(root: Path) -> dict[int, str]:
    """The numbered entries of the register of upstream defects, each with its text."""
    page = root / REGISTER_PAGE
    if not page.is_file():
        return {}
    text = page.read_text()
    start = re.search(rf"^### {REGISTER}\b.*$", text, re.M)
    if not start:
        return {}
    body = text[start.end():]
    end = re.search(r"^### ", body, re.M)
    body = body[:end.start()] if end else body
    listed = re.search(r"^#### Entries\s*$", body, re.M)
    if listed:                                  # the entries are under their own heading: a numbered note elsewhere is none
        body = body[listed.end():]
        after = re.search(r"^#### ", body, re.M)
        body = body[:after.start()] if after else body
    marks = list(re.finditer(r"^\*\*(\d+)\. ", body, re.M))
    entries = {}
    for i, mark in enumerate(marks):
        stop = marks[i + 1].start() if i + 1 < len(marks) else len(body)
        heading = re.search(r"^#### ", body[mark.start():stop], re.M)
        entries[int(mark[1])] = body[mark.start():mark.start() + heading.start() if heading else stop]
    return entries


def joined(root: Path, since: str | None = None, *, folder=None) -> dict:
    """The candidates with what was decided about each. `confirmation` is the judgment. `state` is what the records from
    before the judgments say: `registered` (the register holds it), `classified`, `not-observed` or `to-classify`. Also the
    decisions no candidate answers to any more, and whatever is wrong with the record."""
    made, entries, problems = decisions(root), register_entries(root), []
    cited = {}
    for number, text in sorted(entries.items()):
        for ident in ID.findall(text):
            cited.setdefault(ident, number)
    rows = candidates(root, since, problems, folder=folder)
    cache = {}
    for row in rows:
        decision = made.get(row["id"]) if isinstance(made.get(row["id"]), dict) else {}
        entry = decision["register"].get("entry") if isinstance(decision.get("register"), dict) else None
        if decision.get("register") is not None and not isinstance(entry, int):
            problems.append(f"{row['id']}'s record of its register entry cannot be read: it is taken as none")
            entry = None
        if entry is not None and entry not in entries:
            problems.append(f"{row['id']} is recorded as entry {entry} of {REGISTER}, which has no such entry")
            entry = None
        if entry is None:
            entry = cited.get(row["id"])        # an entry that cites the id, whatever a record says
        stale = bool(decision.get("classification")) and decision.get("observedSha256") not in (None, row["observedSha256"])
        row["decision"] = decision or None
        row["entry"] = entry
        row["stale"] = stale
        row["state"] = ("registered" if entry is not None else "not-observed" if row["shape"] == UNOBSERVED else
                        "classified" if decision.get("classification") and not stale else "to-classify")
        confirmation.attach(root, row, cache=cache)
    confirmation.share_report_links(rows)
    known = {row["id"] for row in rows}
    orphans = {ident: decision for ident, decision in made.items() if ident not in known and not ident.startswith("proof-")} if not since and not folder else {}
    return {"candidates": rows, "orphans": orphans, "problems": problems}


def counts(view: dict) -> dict:
    rows = view["candidates"]
    remaining = [r for r in rows if r["kind"] == REMAINING]
    def by(key, among):
        tally = {}
        for row in among:
            tally[row[key]] = tally.get(row[key], 0) + 1
        return dict(sorted(tally.items()))
    return {"reviews": len({r["review"] for r in rows}), "pullRequests": len({str(r["url"]).lower() for r in rows}),
            "candidates": len(rows),
            "remainingDefect": {"claims": len(remaining), "pullRequests": len({str(r["url"]).lower() for r in remaining}),
                                **{shape: sum(r["shape"] == shape for r in remaining)
                                   for shape in (CHANGED, BOTH, ONE_SIDE, CONTRADICTED, UNOBSERVED)}},
            "unpredicted": {shape: sum(r["kind"] == UNPREDICTED and r["shape"] == shape for r in rows) for shape in (MERGE_ONLY, BOTH)},
            "questions": sum(r["kind"] == QUESTION for r in rows), "states": by("state", rows),
            "results": sum(r["triggered"] for r in rows), "toJudge": sum(map(to_judge, rows))}


def to_judge(row: dict) -> bool:
    """Whether a run showed this and nobody has said what it is worth, or only for other observations."""
    return row["triggered"] and (row.get("needsReview", False) or not row.get("confirmation"))


# -- the page


def _name(row):
    match = re.fullmatch(r"https://github\.com/([^/]+)/([^/]+)/pull/(\d+)", str(row["url"]))
    return f"{match[1]}/{match[2]} #{match[3]}" if match else str(row["url"])


def _here(path):
    """A repository path as a link from the page, which is in verification/."""
    return posixpath.relpath(path, posixpath.dirname(PAGE))


def _item(row: dict) -> list[str]:
    folder = posixpath.dirname(row["review"])
    head = f"- <a id=\"{row['id'].lower()}\"></a>**`{row['id']}`** · [{_name(row)}]({row['url']})"
    if row["kind"] == QUESTION:
        lines = [head + " · a question for the maintainers", f"  {row['question']}"]
        links = [f"[Review]({_here(folder + '/review.md')})"]
    else:
        lines = [head + f" · `{row['claim']}` ({row['role']}) · {SHAPES[row['kind'], row['shape']]}", f"  {row['statement']}"]
        names = {"parent": f"Parent `{row['revisions']['parent'][:12]}`",
                 "fix": ("Merge" if row["pullRequest"] == "landed" else "Submitted revision") + f" `{row['revisions']['fix'][:12]}`"}
        said = []
        for side in SIDES:
            if side in row["observed"]:
                text = f"{names[side]} {review_findings.value(row['observed'][side])}"
                expected = (row.get("expected") or {}).get(side)
                if row["standing"].get(side) == "failed" and expected is not None:
                    text += f", predicted {review_findings.value(expected, predicted=True)}"
                said.append(text + ".")
            elif row["shape"] != UNOBSERVED:
                said.append(f"{names[side]} {review_findings.unseen(row, side)}.")
        lines.append("  " + (" ".join(said) or "Neither revision was observed."))
        # Reassessments and fixtures list claims in a table, without a heading for each one.
        table = row.get("reassessment") or row["pullRequest"] == "fixture"
        links = [f"[Review]({_here(folder + '/review.md')}{'' if table else review_findings.anchor(row)})"]
        receipts = sorted(set(filter(None, confirmation.resolved_receipts(row).values())))
        links += [f"[Evidence]({_here(r)})" for r in receipts]
    if not row["current"]:
        links.append(("revisited under a later claim" if row.get("supersededBy") else "not revisited") +
                     f", not in the [newest review]({_here(posixpath.dirname(row['newestReview']) + '/review.md')}) of this pair of revisions")
    lines.append("  " + " · ".join(links))
    if row.get("entry") is not None:
        lines.append(f"  In the register: [{REGISTER}]({_here(REGISTER_PAGE)}), entry {row['entry']}.")
    if d := row.get("confirmation"):
        disposition = confirmation.status(d, stale=row["needsReview"])
        lines.append(f"  **{disposition}** · {d['date']} · {d['summary']} ({d['scope']})"
                     if d["public"] and not d.get("withdrawn") else "  Decision withheld from display.")
    return lines


def render(root: Path, view: dict | None = None) -> str:
    view = view or joined(root)
    rows, n = view["candidates"], counts(view)
    lines = [
        "# What the reviews found beyond their own question", "",
        "Generated by `python3 llm-dlc/tools/review_candidates.py render` from every published Proof Workflow review "
        f"under `{PROJECTS}/`, and by every landing. Don't edit it: a change here is lost at the next rendering.", "",
        "Here is each claim that a plan registered as a `Remaining defect`, and each one that the merged side did not bear out. "
        "Being listed says nothing yet. The session that ran the proof judges each result in its case "
        "(`python3 factory result judge CASE`), and `python3 factory upstream` says what is ready to be told. Only the user "
        f"files a report. [{REGISTER}]({_here(REGISTER_PAGE)}#vf-065-real-world-bugs-the-runs-found-in-other-projects-to-confirm-and-report) "
        "holds the older investigations.", "",
        f"**{n['results']} results** from {n['reviews']} reviews of {n['pullRequests']} pull requests: "
        f"{n['results'] - n['toJudge']} judged, {n['toJudge']} to judge.", ""]
    for problem in view["problems"]:
        lines += [f"**Needs attention:** {problem}.", ""]

    def section(title, note, among, groups=None):
        if not among:
            return
        lines.extend([f"## {title}", "", note, ""])
        for name, part in groups or [(None, among)]:
            if name:
                lines.extend([f"### {name} ({len(part)})", ""])
            for row in part:
                lines.extend(_item(row))
            lines.append("")

    judged, asked = defaultdict(list), [r for r in rows if r["kind"] == QUESTION and not r.get("confirmation")]
    for row in rows:
        if (d := row.get("confirmation")) and not to_judge(row):
            judged[confirmation.status(d) if d["public"] else "withdrawn"].append(row)
    section("Judged", "Each judgment names its scope.", judged, [(name, judged[key]) for key, name in JUDGED.items() if key in judged])
    section("To judge", "A run showed each of these, and nobody has said yet what it is worth.", [r for r in rows if to_judge(r)])
    section("Questions that plans raised", "The judgments of the same case say what became of them.", asked)
    section("Predicted and not seen", "The plan registered each as a `Remaining defect`, and no run showed it.",
            [r for r in rows if not (r["triggered"] or r.get("confirmation") or r in asked)])
    if view["orphans"]:
        lines += ["## Decisions with no candidate", "",
                  "No published review holds these any more (a plan dropped the claim, or a review was withdrawn). The decisions are kept.", ""]
        lines += [f"- `{ident}` · {d.get('why') or ''}".rstrip(" ·")
                  for ident, d in sorted(view["orphans"].items())]
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(text)
    os.replace(temporary, path)


def due(root: Path) -> str | None:
    """The page as it should be, when what is on file differs; None when it is up to date."""
    text = render(root)
    page = root / PAGE
    return None if page.is_file() and page.read_text() == text else text


def uncommitted(root: Path, paths: list[str]) -> list[str] | None:
    """Which of PATHS the working copy holds a change of beyond its last commit; None where jj cannot say."""
    try:
        asked = subprocess.run(["jj", "diff", "-r", "@", "--name-only", "--", *(f"root-file:{json.dumps(p)}" for p in paths)],
                               cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    except OSError:
        return None
    return asked.stdout.split() if asked.returncode == 0 else None


NOTHING_TO_COMMIT = "no commit was made: no path named after --only has a change that a commit could take"   # sync.cmd_commit's own words


def commit(root: Path, paths: list[str], summary: str, body: str, left=uncommitted) -> str | None:
    """Commit PATHS alone, beside whatever else the working copy holds. None when it went through. Otherwise what
    was said, beginning "committed" when the commit stands and only the check after it reported (sync.py exits 1
    then too) and "not committed" when the files are still uncommitted."""
    sync = root / "llm-dlc" / "tools" / "sync.py"
    if not sync.exists():
        return None
    made = subprocess.run([sys.executable, str(sync), "commit", "--only", *paths, "-m", summary, "-m", body],
                          cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if made.returncode == 0:
        return None
    said = (made.stderr or made.stdout).strip()[-500:]
    # sync.py's words where the named paths held no change: nothing was owed. The whole sentence: `commit` says "no
    # commit was made" for other refusals too (such as an unclear path), and
    # those are refusals of a commit that was owed.
    if NOTHING_TO_COMMIT in said:
        return None
    return (f"committed; the check after the commit reported: {said}" if left(root, paths) == []
            else f"not committed: {said}")


def at_landing(root: Path, record=commit, dirty=uncommitted) -> dict | None:
    """What a landing does for the list once its commit is made: render the page from the landed reviews and, where
    that changed it or the page on file was never committed, commit it as a commit of its own. None where the
    checkout has no reviews. The landing stands whatever this finds: a page that could not be rendered or recorded
    is said in the answer (`problem`), and the next landing, or `render`, brings it up to date."""
    if not (root / PROJECTS).is_dir():
        return None
    try:
        text = due(root)
        page = root / PAGE
        if text is None and not dirty(root, [PAGE]):
            return {"changed": False}
        if text is not None and not page.is_file() and not ID.search(text):
            return {"changed": False}  # no page yet and no candidate to put on one: a landing makes no commit for that
        before = page.read_text() if page.is_file() and text is not None else ""
        if text is not None:
            write_text(page, text)
        new = sorted(set(ID.findall(text)) - set(ID.findall(before))) if text is not None else []
        said = record(root, [PAGE], "Bring the review candidates up to the landed reviews",
                      f"The landing brought reviews whose findings {PAGE} did not list yet, or no longer lists as they "
                      f"are: review_candidates.py rendered it again from every published review ({len(new)} candidate(s) "
                      f"new to the page). The page is generated; what was decided about a candidate is in {DECISIONS}.")
        return {"changed": True, "new": new, **({"problem": f"the page is rendered and {said}"} if said else {})}
    except Exception as exc:  # whatever a record holds: the landing has landed, and says what is still due
        return {"changed": None, "problem": f"the list of review candidates is still due ({type(exc).__name__}: {exc}); "
                                            f"`review_candidates.py render` says what is wrong"}


def who() -> str:
    return "a person, at their terminal" if sys.stdin.isatty() and not person.in_agent_session() else person.session()


# -- reviews published before the first lines said what a review found


HOLDS, QUEUE_LOG = "llm-dlc/loops/dead-letter-holds.json", "the queue's log (llm-dlc/loops/queue-journal/, queue.jsonl)"


def held_batches(root: Path) -> list[str]:
    """The comparisons of the batches that are held (dead-letter-holds.json), as the queue's log names them: their
    records are read and listed, never rewritten, for as long as the hold stands. A checkout with no such file
    holds nothing. One whose file cannot be read as holds, or names a batch the log gives no comparison for, is
    refused: a hold that cannot be read would otherwise hold nothing, without a word."""
    path = root / HOLDS
    if not path.exists():
        return []
    try:
        said = json.loads(path.read_bytes())
        batches = said["batches"] if isinstance(said, dict) else None
        if not isinstance(batches, dict):
            raise ValueError("it has no `batches` table")
        lines = queue_state.journal_lines(root) if batches else []
    except (OSError, ValueError, KeyError) as e:
        raise Problem(f"which comparisons are held cannot be read ({HOLDS}, {QUEUE_LOG}: {e}): no page is rewritten "
                      f"until it can") from None
    folders = {batch: set() for batch in batches}
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        submission = event.get("submission") if isinstance(event, dict) else None
        batch = submission.get("batch") if isinstance(submission, dict) else None
        if isinstance(batch, str) and batch in folders and isinstance(event.get("project"), str):
            folders[batch].add(posixpath.normpath(event["project"]))
    if empty := sorted(batch for batch, found in folders.items() if not found):
        raise Problem(f"{HOLDS} holds the batch {empty[0][:12]}, and {QUEUE_LOG} names no comparison of it: no page is "
                      f"rewritten until its comparisons can be told")
    return sorted(set().union(*folders.values())) if folders else []


def held_folders(root: Path, named) -> tuple[str, ...]:
    """NAMED, the comparisons whose pages are not to be rewritten, each as its folder is spelled in the repository
    (a trailing slash, `./` and an absolute path are the same folder), with those of the held batches. A name that
    is no folder under verification/projects/ here is refused: a misspelt hold would hold nothing."""
    out = []
    for name in named:
        path = Path(name)
        path = path if path.is_absolute() else root / path
        try:
            folder = path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            raise Problem(f"{name} is not in this checkout: a held comparison is named by its folder under {PROJECTS}/") from None
        if not folder.startswith(PROJECTS + "/") or not (root / folder).is_dir():
            raise Problem(f"{name} is no comparison's folder under {PROJECTS}/ here: nothing would be held by it")
        out.append(folder)
    return tuple(sorted({*out, *held_batches(root)}))


def rerender(root: Path, write: bool = False, held: tuple[str, ...] = (), scratch: Path | None = None, whole=None) -> list[dict]:
    """Each published review with what giving it today's first lines would do (review_findings.with_first_lines:
    what the review found, and its own question worded as the comparison it is, put into the published page with
    nothing else of it changed): `rerendered`, `unchanged` (those lines add nothing, or the page has them), `left`
    (the page does not begin as its record says, so it stays as published) or `held` (its comparison is one of
    HELD or of a batch that is held, whose records are not rewritten). Only WRITE writes, and only the
    `rerendered`. SCRATCH, a folder outside the checkout, takes every new page, the held included, for a reader.

    `sameAsRendering` says, for each page, whether rendering the record whole with today's renderer gives the same
    bytes as the page with its new first lines: true wherever the renderer still words the rest of the page as it
    was published, which is the check that only the first lines differ. WHOLE is that renderer (project_review.render)."""
    if whole is None:
        import project_review
        whole = project_review.render
    if scratch is not None and (scratch.resolve() == root.resolve() or root.resolve() in scratch.resolve().parents):
        raise Problem(f"scratch pages do not go into the checkout ({scratch}): they would be the published pages themselves")
    held = held_folders(root, held)
    out = []
    for path, review, _ in reviews(root):
        folder = posixpath.dirname(path)
        page = root / folder / "review.md"
        row = {"review": folder + "/review.md", "url": review.get("url")}
        published = page.read_text() if page.is_file() else None
        try:
            row["findings"] = len(review_findings.findings(review))
            after = review_findings.with_first_lines(published, review) if published is not None else None
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            out.append({**row, "state": "left", "why": f"its record cannot be read as a review ({type(exc).__name__}: {exc})"})
            continue
        if after is None:
            out.append({**row, "state": "left", "why": "the published page does not begin, or word its outcome, as its record says"})
            continue
        try:
            row["sameAsRendering"] = whole(review) == after
        except Exception as exc:  # a record of a shape today's renderer does not take
            row["sameAsRendering"] = False
            row["renderer"] = f"{type(exc).__name__}: {exc}"
        if scratch is not None and after != published:
            write_text(scratch / folder / "review.md", after)
        if after == published:
            row["state"] = "unchanged"
        elif any(folder == h or folder.startswith(h + "/") for h in held):
            row.update(state="held", why="its records are not to be rewritten")
        else:
            row["state"] = "rerendered"
            if write:
                write_text(page, after)
        out.append(row)
    return out


def main(argv: list[str] | None = None, root: Path = REPO) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, help=argparse.SUPPRESS)
    sub = ap.add_subparsers(dest="command", required=True)
    import finding_workflow
    investigative = finding_workflow.commands(sub)
    p = sub.add_parser("list", help="the candidates and their counts")
    p.add_argument("--json", action="store_true")
    p.add_argument("--open", action="store_true", help="only those that nobody has judged")
    p.add_argument("--since", help="only reviews of comparisons submitted on or after this date (YYYY-MM-DD)")
    sub.add_parser("show", help="one candidate, whole").add_argument("id")
    sub.add_parser("render", help="write the page").add_argument("--check", action="store_true", help="exit 1 when the page is out of date; write nothing")
    p = sub.add_parser("rerender", help="give earlier reviews the first lines, where nothing else would change")
    p.add_argument("--write", action="store_true")
    p.add_argument("--except", dest="held", type=Path)
    p.add_argument("--scratch", type=Path)
    a = ap.parse_args(argv)
    root = a.root or root
    try:
        if a.command in investigative:
            return finding_workflow.run(root, a)
        if a.command == "list":
            view = joined(root, a.since)
            rows = [r for r in view["candidates"] if not a.open or to_judge(r)]
            if a.json:
                print(json.dumps({"counts": counts(view), "candidates": rows, "problems": view["problems"]}, indent=1, ensure_ascii=False))
                return 0
            for row in rows:
                what = row.get("claim") or "question"
                state = "to judge" if to_judge(row) else confirmation.status(row["confirmation"]) if row.get("confirmation") else row["state"]
                print(f"{row['id']}  {_name(row)} {what}: {SHAPES[row['kind'], row['shape']]}; {state}")
            print(json.dumps(counts(view), indent=1))
            return 0
        if a.command == "show":
            row = next((r for r in joined(root)["candidates"] if r["id"] == a.id), None)
            if row is None:
                raise Problem(f"no candidate {a.id}")
            print(json.dumps(row, indent=1, ensure_ascii=False))
            return 0
        if a.command == "render":
            text = due(root)
            if a.check:
                print("up to date" if text is None else f"{PAGE} is out of date: `review_candidates.py render` writes it")
                return 0 if text is None else 1
            if text is not None:
                write_text(root / PAGE, text)
            print(json.dumps({"page": PAGE, "changed": text is not None, "counts": counts(joined(root))}, indent=1))
            return 0
        if a.command == "rerender":
            named = json.loads(a.held.read_text()) if a.held else []
            # A list of folders, or a record of a batch with one comparison a row (`comparisons[].folder`).
            held = tuple(row["folder"] if isinstance(row, dict) else row for row in (named["comparisons"] if isinstance(named, dict) else named))
            rows = rerender(root, a.write, held, a.scratch)
            tally = {}
            for row in rows:
                tally[row["state"]] = tally.get(row["state"], 0) + 1
            print(json.dumps({"written": a.write, "states": tally, "reviews": rows}, indent=1, ensure_ascii=False))
            return 0
    except (Problem, ValueError, TypeError, KeyError, OSError) as exc:
        print(f"review_candidates: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
