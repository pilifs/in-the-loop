#!/usr/bin/env python3
"""The one list of what the Proof Workflow's reviews found wrong: candidates for the register of upstream defects.

A review's findings (review_findings.py: a `Remaining defect` claim, a claim the fix side did not bear out, a
question for the maintainers) are in its own `review.json`, written by its publication. This tool reads every
published review under verification/projects/ and makes one page of them, verification/review-candidates.md, which
the register of upstream defects (VF-065 in verification/findings.md) points at. Nobody has to look for a finding:
a landing renders the page again (landing.py), and so does every command here that changes what it shows.

    python3 llm-dlc/tools/review_candidates.py list [--json] [--open] [--since DATE]
    python3 llm-dlc/tools/review_candidates.py show ID
    python3 llm-dlc/tools/review_candidates.py worklist [--case FOLDER [--prepare]] [--all] [--json]
    python3 llm-dlc/tools/review_candidates.py worklist --disclosure [--all]
    python3 llm-dlc/tools/review_candidates.py disclose --case FOLDER FILE [--confirmation REQUEST]
    python3 llm-dlc/tools/review_candidates.py inspect ID | --source FILE --rev SHA --claim CLAIM
    python3 llm-dlc/tools/review_candidates.py preview FILE [--drafts FILE] [--output DIR] [--prepare FOLDER]
    python3 llm-dlc/tools/review_candidates.py record REQUEST
    python3 llm-dlc/tools/review_candidates.py choice ID reported|declined|handled|pending --why TEXT [--issue URL]
    python3 llm-dlc/tools/review_candidates.py classify ID [ID ...] --as KIND --why TEXT [--evidence LINK] [--entry N]
    python3 llm-dlc/tools/review_candidates.py render [--check]
    python3 llm-dlc/tools/review_candidates.py rerender [--write] [--except FILE] [--scratch DIR]

A candidate is the same candidate however often its review is published, and in a later assessment of the same pair
of revisions that keeps the claim: its id is made from the pull request, the two revisions, the kind of finding and
the claim. The page is generated and never edited. What somebody decided about a candidate is kept apart, in
verification/review-candidates.json, which no publication writes: its classification (KIND is one of `regression`,
`left-in-place`, `artefact`, `intended`, `question`), who made it, why, the evidence, and the observations it was
made for. A candidate whose observations have changed since is asked again. A candidate the register already holds
is recognised, by `--entry N` or by an entry of VF-065 that cites its id, and listed with that entry, not again.

`classify` commits the decisions and the page itself (`--no-commit` leaves both for the caller's commit). Nothing
here goes outside the repository: an agent prepares, and the user files or decides not to.

`rerender` is for the reviews published before a review's first lines said what it found: it puts those lines into
each published page and changes nothing else of it. Without `--write` it only reports. The comparisons of a batch that is held
(llm-dlc/loops/dead-letter-holds.json) are never rewritten; `--except FILE` names further comparisons whose
records are not to be rewritten (a JSON list of their folders, or a batch's record with
`comparisons[].folder`); `--scratch DIR` writes every new page there, those included.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path

import review_findings
import finding_confirmation as confirmation
import queue_state
from review_findings import BOTH, CHANGED, CONTRADICTED, MERGE_ONLY, ONE_SIDE, QUESTION, REMAINING, SIDES, UNOBSERVED, UNPREDICTED

REPO = Path(__file__).resolve().parents[2]
PROJECTS = "verification/projects"
PAGE = "verification/" + review_findings.PAGE
DECISIONS = confirmation.DECISIONS
REGISTER_PAGE, REGISTER = "verification/findings.md", "VF-065"
SCHEMA = "review-candidates/v1"
CLASSES = {
    "regression": "a regression introduced by the change",
    "left-in-place": "a defect the pull request left in place",
    "artefact": "a harness or fixture artefact",
    "intended": "intended behaviour",
    "question": "a question for the maintainers",
}
ID = re.compile(r"RC-[0-9a-f]{10}")
SHAPES = {(REMAINING, CHANGED): "registered as a defect; the two revisions differ",
          (REMAINING, BOTH): "registered as a defect; the same on both revisions",
          (REMAINING, ONE_SIDE): "registered as a defect; one revision observed",
          (REMAINING, CONTRADICTED): "registered as a defect; not observed as predicted",
          (REMAINING, UNOBSERVED): "registered as a defect; not observed",
          (UNPREDICTED, MERGE_ONLY): "the fix side did not behave as predicted",
          (UNPREDICTED, BOTH): "neither revision behaved as predicted",
          (QUESTION, QUESTION): "a question the plan put to the maintainers"}


class Problem(ValueError):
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
    """The candidates with what was decided about each: `state` is `registered` (the register holds it), `classified`,
    `to-classify` (nobody has decided, or the observations changed since somebody did) or `not-observed` (a
    registered prediction nothing has observed: nothing to classify yet). Also the decisions no candidate answers
    to any more, and whatever is wrong with the record."""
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
        if decision.get("classification") is not None and (not isinstance(decision["classification"], str)
                                                           or decision["classification"] not in CLASSES):
            problems.append(f"{row['id']} is recorded as {decision['classification']!r}, which is no classification: it is asked again")
            decision = {k: v for k, v in decision.items() if k != "classification"}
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
            "classified": by("classification", [{"classification": r["decision"]["classification"]} for r in rows
                                                if r["state"] == "classified"]),
            "toClassify": sum(r["state"] == "to-classify" for r in rows),
            "regressionCandidatesOnAMergedRevision": len(called_out(rows))}


def called_out(rows: list[dict]) -> list[dict]:
    """The candidates said above the rest: on a merged revision, either classified a regression and not yet in the
    register, or changed by the merge with nobody having decided what it is."""
    def regression(row):
        if row["pullRequest"] != "landed" or row["state"] in ("registered", "not-observed"):
            return False
        if row["state"] == "classified":
            return row["decision"]["classification"] == "regression"
        return row["shape"] in (CHANGED, MERGE_ONLY)
    return [row for row in rows if regression(row)]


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
        # A reassessment's page has a table of claims and no section for each to point at.
        links = [f"[Review]({_here(folder + '/review.md')}{'' if row.get('reassessment') else review_findings.anchor(row)})"]
        receipts = sorted(set(filter(None, confirmation.resolved_receipts(row).values())))
        links += [f"[Evidence]({_here(r)})" for r in receipts]
    if not row["current"]:
        links.append(("revisited under a later claim" if row.get("supersededBy") else "not revisited") +
                     f", not in the [newest review]({_here(posixpath.dirname(row['newestReview']) + '/review.md')}) of this pair of revisions")
    lines.append("  " + " · ".join(links))
    decision = row.get("decision") or {}
    if decision.get("classification"):
        text = (f"  Classified **{CLASSES[decision['classification']]}** by {decision.get('by') or 'someone'}"
                f"{', ' + decision['at'] if decision.get('at') else ''}: {decision.get('why') or 'no reason recorded'}")
        if decision.get("evidence"):
            link = decision["evidence"]
            text += f" [Evidence]({link if re.match(r'[a-z]+://', link) else _here(link)})"
        if row.get("stale"):
            text += " **Its observations have changed since: classify it again.**"
        lines.append(text)
    if row.get("entry") is not None:
        lines.append(f"  In the register: [{REGISTER}]({_here(REGISTER_PAGE)}), entry {row['entry']}.")
    if d := row.get("confirmation"):
        disposition = confirmation.status(d, stale=row["needsReview"])
        lines.append(f"  **{disposition}** · {d['date']} · {d['summary']} ({d['scope']})"
                     if d["public"] and not d.get("withdrawn") else "  Decision withheld from display.")
    return lines


def render(root: Path, view: dict | None = None) -> str:
    view = view or joined(root)
    rows = view["candidates"]
    n = counts(view)
    assessed = [r for r in rows if r.get("confirmation")]
    legacy = [r for r in rows if not r.get("confirmation")]
    first = called_out(legacy)
    ahead = {row["id"] for row in first + assessed}
    todo = [r for r in rows if r["state"] == "to-classify" and r["id"] not in ahead]
    done = [r for r in rows if r["state"] == "classified" and r["id"] not in ahead]
    listed = [r for r in legacy if r["state"] == "registered"]
    unseen = [r for r in legacy if r["state"] == "not-observed"]
    lines = [
        "# Review candidates for the register of upstream defects", "",
        "Generated by `python3 llm-dlc/tools/review_candidates.py render` from every published Proof Workflow review "
        f"under `{PROJECTS}/`, and by every landing. Don't edit it: a change here is lost at the next rendering.", "",
        "A candidate is something a review found beyond the pull request's own question: a claim the plan registered as "
        "a `Remaining defect`, a claim the fix side did not bear out, or a question for the maintainers. Each is listed "
        "here whether or not anyone has looked at it, with what the original JVM observed on each revision. It is a "
        "candidate. "
        f"[{REGISTER}]({_here(REGISTER_PAGE)}#vf-065-real-world-bugs-the-runs-found-in-other-projects-to-confirm-and-report) "
        "preserves the history of the investigation. Registration alone establishes no defect. "
        "Use `review_candidates.py worklist` for confirmation coverage. The user decides whether to file.", "",
        "To record what a candidate is: `python3 llm-dlc/tools/review_candidates.py classify ID --as KIND --why TEXT "
        "[--evidence LINK] [--entry N]`, where KIND is one of " + ", ".join(f"`{k}` ({v})" for k, v in CLASSES.items())
        + f", and `--entry N` names the entry of {REGISTER} that holds it. An entry of {REGISTER} that cites a candidate's id is "
        "recognised without the command.", "",
        f"**{n['candidates']} candidates** from {n['reviews']} reviews of {n['pullRequests']} pull requests: "
        f"{len(first)} regression candidate(s) on a merged revision, {len(todo)} more to classify, {len(done)} classified, "
        f"{len(listed)} in the register, {len(unseen)} registered prediction(s) that nothing observed.", ""]
    lines += [confirmation.coverage_text(rows), ""]
    for problem in view["problems"]:
        lines += [f"**Needs attention:** {problem}.", ""]

    def section(title, note, among, groups=None):
        if not among:
            return
        lines.extend([f"## {title}", "", note, ""])
        for name, part in (groups(among) if groups else [(None, among)]):
            if not part:
                continue
            if name:
                lines.extend([f"### {name} ({len(part)})", ""])
            for row in part:
                lines.extend(_item(row))
            lines.append("")

    section("Assessed candidates", "Each decision names its scope. A review may leave impact open.", assessed)
    section("Regression candidates on a merged revision",
            "The merge changed each of these. One classified a regression is ready to be confirmed and written up for the "
            "register; one nobody has classified may be a regression or the change the pull request intended.", first,
            lambda among: [("Classified a regression, not yet in the register", [r for r in among if r["state"] == "classified"]),
                           ("Changed by the merge, not yet classified", [r for r in among if r["state"] != "classified"])])
    # Every candidate nobody has decided is in exactly one of these: the last takes what no other names.
    titles = {(REMAINING, BOTH): "The same on both revisions", (REMAINING, ONE_SIDE): "Registered as a defect, observed on one revision only",
              (REMAINING, CONTRADICTED): "Registered as a defect, not observed as predicted",
              (REMAINING, CHANGED): "Changed by a submitted revision that has not landed",
              (UNPREDICTED, MERGE_ONLY): "Changed by a submitted revision that has not landed",
              (UNPREDICTED, BOTH): "Neither revision behaved as predicted", (QUESTION, QUESTION): "Questions for the maintainers"}
    order = list(dict.fromkeys(titles.values())) + ["Of another shape"]
    section("To classify", "Nobody has decided what these are.", todo,
            lambda among: [(title, [r for r in among if titles.get((r["kind"], r["shape"]), "Of another shape") == title]) for title in order])
    section("Classified", "Somebody has decided what these are, and none is in the register.", done,
            lambda among: [(CLASSES[kind][0].upper() + CLASSES[kind][1:], [r for r in among if r["decision"]["classification"] == kind])
                           for kind in CLASSES])
    section("In the register", f"{REGISTER} holds these already.", sorted(listed, key=lambda r: r["entry"]))
    section("Registered predictions that nothing observed",
            "The plan registered each as a `Remaining defect` and no JVM observation was made: nothing to classify until one is.", unseen)
    if view["orphans"]:
        lines += ["## Decisions with no candidate", "",
                  "No published review holds these any more (a plan dropped the claim, or a review was withdrawn). The decisions are kept.", ""]
        lines += [f"- `{ident}` · {CLASSES.get(d.get('classification') if isinstance(d.get('classification'), str) else None, 'in the register')} · {d.get('why') or ''}".rstrip(" ·")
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


# -- decisions


def classify(root: Path, ids: list[str], kind: str | None, why: str | None, by: str, evidence: str | None = None,
             entry: int | None = None, at: str | None = None) -> list[dict]:
    """Record what the candidates IDS are: their classification, with who made it, why and the evidence, and the
    entry of the register that holds them, where one does. Each record names the observations it was made for."""
    if kind is not None and kind not in CLASSES:
        raise Problem(f"no classification {kind!r}: one of {', '.join(CLASSES)}")
    if kind is None and entry is None:
        raise Problem("say what it is (--as KIND), or which entry of the register holds it (--entry N), or both")
    if kind is None and ((why or "").strip() or evidence):
        raise Problem("a reason and its evidence go with a classification (--as KIND): an entry of the register alone "
                      "records neither")
    if kind is not None and not (why or "").strip():
        raise Problem("a classification says why (--why TEXT): the next reader has only that to judge it by")
    if entry is not None and entry not in register_entries(root):
        raise Problem(f"{REGISTER} in {REGISTER_PAGE} has no entry {entry}")
    if at is not None:
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", at):
                raise ValueError(at)
            datetime.date.fromisoformat(at)
        except ValueError:
            raise Problem(f"the day it was decided is a day of the calendar written YYYY-MM-DD, not {at!r}") from None
    why = " ".join((why or "").split())             # one line: the page puts it in a list item
    if evidence is not None:
        evidence = evidence.strip()
        there = (root / evidence.split("#", 1)[0]).resolve()
        if not re.match(r"https://", evidence) and not (there.exists() and root.resolve() in there.parents):
            raise Problem(f"the evidence is a link a reader can open: an https address, or a path in the repository, which "
                          f"{evidence.split('#', 1)[0]!r} is not")
    known = {row["id"]: row for row in candidates(root)}
    missing = [ident for ident in ids if ident not in known]
    if missing:
        raise Problem(f"no candidate {', '.join(missing)}: `list` shows the ids")
    unseen = [ident for ident in ids if known[ident]["shape"] == UNOBSERVED and kind is not None]
    if unseen:
        raise Problem(f"{', '.join(unseen)}: a prediction nothing observed has nothing to classify yet")
    made = decisions(root)
    at = at or datetime.date.today().isoformat()
    written = []
    for ident in ids:
        record = dict(made.get(ident) or {})
        if kind is not None:
            record.update(classification=kind, why=why, by=by, at=at, observedSha256=known[ident]["observedSha256"])
            if evidence:
                record["evidence"] = evidence
            else:
                record.pop("evidence", None)
        if entry is not None:
            record["register"] = {"finding": REGISTER, "entry": entry}
        made[ident] = record
        written.append({"id": ident, **record})
    write_text(root / DECISIONS, encoded(root, made))
    write_text(root / PAGE, render(root))
    return written


def who() -> str:
    if sys.stdin.isatty() and not any(os.environ.get(k) for k in ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID", "ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID")):
        return "a person, at their terminal"
    if os.environ.get("CLAUDE_CODE_SESSION_ID"):
        return f"Claude Code session {os.environ['CLAUDE_CODE_SESSION_ID']}"
    if os.environ.get("CODEX_THREAD_ID"):
        return f"Codex thread {os.environ['CODEX_THREAD_ID']}"
    if os.environ.get("ANTIGRAVITY_CONVERSATION_ID"):
        return f"Agy conversation {os.environ['ANTIGRAVITY_CONVERSATION_ID']}"
    return "a session"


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
    p.add_argument("--open", action="store_true", help="only those nobody has classified")
    p.add_argument("--since", help="only reviews of comparisons submitted on or after this date (YYYY-MM-DD)")
    sub.add_parser("show", help="one candidate, whole").add_argument("id")
    p = sub.add_parser("classify", help="record what candidates are, and which entry of the register holds them")
    p.add_argument("ids", nargs="+", metavar="ID")
    p.add_argument("--as", dest="kind", choices=sorted(CLASSES))
    p.add_argument("--why")
    p.add_argument("--evidence")
    p.add_argument("--entry", type=int)
    p.add_argument("--by", help="who decided (default: the session or person running the command)")
    p.add_argument("--at", help="the day it was decided, YYYY-MM-DD (default: today)")
    p.add_argument("--no-commit", action="store_true")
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
            rows = [r for r in view["candidates"] if not a.open or r["state"] == "to-classify"]
            if a.json:
                print(json.dumps({"counts": counts(view), "candidates": rows, "problems": view["problems"]}, indent=1, ensure_ascii=False))
                return 0
            for row in rows:
                what = row.get("claim") or "question"
                state = row["state"] + (f" ({row['decision']['classification']})" if row["state"] == "classified" else
                                        f" (entry {row['entry']})" if row["state"] == "registered" else "")
                print(f"{row['id']}  {_name(row)} {what}: {SHAPES[row['kind'], row['shape']]}; {state}")
            print(json.dumps(counts(view), indent=1))
            return 0
        if a.command == "show":
            row = next((r for r in joined(root)["candidates"] if r["id"] == a.id), None)
            if row is None:
                raise Problem(f"no candidate {a.id}")
            print(json.dumps(row, indent=1, ensure_ascii=False))
            return 0
        if a.command == "classify":
            from writer_workspace import configured
            if not a.no_commit and (authority := configured(root)):
                import sync
                import writer_projections
                rows = writer_projections.classify(sync.services(), authority, a)
                print(json.dumps({"written": rows, "commit": authority.ref("refs/itl/writer/v1/line")}, indent=1))
                return 0
            written = classify(root, a.ids, a.kind, a.why, a.by or who(), a.evidence, a.entry, a.at)
            said = None
            if not a.no_commit:
                said = commit(root, [DECISIONS, PAGE], f"Record what {len(written)} review candidate(s) are",
                              "; ".join(f"{w['id']}: {w.get('classification') or 'in the register'}"
                                        + (f", entry {w['register']['entry']} of {REGISTER}" if w.get("register") else "")
                                        for w in written) + f". Recorded with review_candidates.py classify, in {DECISIONS}; "
                              f"{PAGE} is rendered from it.")
            print(json.dumps({"recorded": written, "committed": not a.no_commit and said is None,
                              **({"problem": said} if said else {})}, indent=1, ensure_ascii=False))
            return 1 if said else 0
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
