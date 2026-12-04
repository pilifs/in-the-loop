#!/usr/bin/env python3
"""Replay the acceptance of `in-the-loop-review-defect-register` on the records already on this machine.

    python3 verification/experiments/review-defect-register/replay.py [--scratch DIR]

Reads the published reviews under verification/projects/ and writes nothing there: the batch
`ad6115c7…` (held-batch.json) is read and listed, never rewritten. Three replays, each written under results/:

  candidates.json   the candidates listed from the reviews of comparisons submitted since 2026-11-26, held against
                    what VF-113 counted by hand, with what is recognised as registered and what is still to classify
  headlines.json    the first lines of Jackson Core #1818, Jackson Core #1693 (a held review: its page is rendered
                    into scratch only) and Commons Codec #455, and of every other review whose outcome read "refuted"
  idempotence.json  the candidates of the real records against the same records published again, in a copy; a
                    classification kept across that; and what giving the earlier pages their first lines changes

Scratch pages go to DIR (default: a new folder under ~/.cache/in-the-loop/review-defect-register/scratch), never
into the checkout or /tmp.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "llm-dlc" / "tools"))
sys.path.insert(0, str(REPO / "jobs"))
import project_review  # noqa: E402
import review_candidates as register  # noqa: E402
import review_findings as found  # noqa: E402

SINCE = "2026-11-26"
BY_HAND = {"claims": 71, "pullRequests": 49, "changed": 29, "both": 36, "not-observed": 6}  # VF-113, counted on 2026-12-04
PROJECTS = "verification/projects"


def write(name, data):
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / name).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")


def held():
    return tuple(row["folder"] for row in json.loads((HERE / "held-batch.json").read_text())["comparisons"])


def held_as_published():
    """Whether each published review of the held batch has the bytes it had before this work: by the digests
    recorded in held-batch.json from the line's own commit."""
    recorded = json.loads((HERE / "held-batch.json").read_text())["published"]["sha256"]
    now = {path: hashlib.sha256((REPO / path).read_bytes()).hexdigest() if (REPO / path).is_file() else None for path in recorded}
    there = sorted(p.relative_to(REPO).as_posix() for folder in held() for p in (REPO / folder).glob("**/review.*")
                   if "runs" not in p.parts and p.name in ("review.md", "review.json"))
    return {"files": len(recorded), "changed": sorted(p for p in recorded if now[p] != recorded[p]), "notRecorded": sorted(set(there) - set(recorded))}


def review_at(pattern):
    path, = sorted((REPO / PROJECTS).glob(pattern))
    return path.relative_to(REPO).as_posix(), json.loads(path.read_bytes())


def candidates():
    view = register.joined(REPO, SINCE)
    rows, n = view["candidates"], register.counts(view)

    def named(pull, kind):
        return [{"id": r["id"], "claim": r.get("claim"), "question": r.get("question"), "shape": r["shape"], "state": r["state"],
                 "current": r["current"], "review": r["review"]} for r in rows if r["url"].endswith(pull) and r["kind"] == kind]
    counted = {k: n["remainingDefect"][k] for k in BY_HAND}
    registered = [{"id": r["id"], "pullRequest": r["url"], "claim": r["claim"], "entry": r["entry"],
                   "classification": (r["decision"] or {}).get("classification")} for r in rows if r["state"] == "registered"]
    out = {"since": SINCE, "counts": n, "remainingDefectClaims": {"listed": counted, "countedByHandInVF113": BY_HAND, "agree": counted == BY_HAND},
           "mavenQuestion": named("apache/maven/pull/12744", "question"),
           "commonsImagingQuestion": named("apache/commons-imaging/pull/551", "question"),
           "micronautFailureOnTheMergedRevision": named("micronaut-projects/micronaut-core/pull/14581", "unpredicted"),
           "otherQuestions": [r["url"] for r in rows if r["kind"] == "question"
                              and not r["url"].endswith(("apache/maven/pull/12744", "apache/commons-imaging/pull/551"))],
           "otherClaimsTheFixSideDidNotBearOut": [{"id": r["id"], "pullRequest": r["url"], "claim": r["claim"], "shape": r["shape"], "state": r["state"]}
                                                  for r in rows if r["kind"] == "unpredicted" and "micronaut" not in r["url"]],
           "recognisedAsRegistered": registered, "entriesRecognised": sorted({r["entry"] for r in registered}),
           "stillToClassify": {"all": n["toClassify"], "regressionCandidatesOnAMergedRevision": n["regressionCandidatesOnAMergedRevision"],
                               "byShape": {shape: sum(r["state"] == "to-classify" and r["shape"] == shape for r in rows)
                                           for shape in ("changed", "merge-only", "both", "question")}},
           "notObservedNothingToClassify": n["remainingDefect"]["not-observed"], "problems": view["problems"]}
    write("candidates.json", out)
    return out


def headlines(scratch):
    def first_lines(pattern):
        path, review = review_at(pattern)
        folder = str(Path(path).parent)
        published = (REPO / folder / "review.md").read_text()
        page = found.with_first_lines(published, review)
        if any(folder == h or folder.startswith(h + "/") for h in held()):
            (scratch / folder).mkdir(parents=True, exist_ok=True)
            (scratch / folder / "review.md").write_text(page)                 # a held review: scratch only
            where = "scratch (its published page is as it was)"
        else:
            where = "its published page" if page == published else "scratch"
        head = page.split("## Caller claims")[0].split("| Subject |")[0].rstrip().splitlines()
        return {"review": folder + "/review.md", "rendered": where, "outcomeWas": review.get("primaryOutcome"),
                "ownQuestion": found.own_question(review, review["claims"] if review.get("reuse") else None),
                "found": [(f["claim"], f["kind"], f["shape"]) for f in found.findings(review) if f["kind"] != "question"],
                "firstLines": head[:20]}
    jackson = first_lines("fasterxml/jackson-core/1818/*/review.json")
    recycler = first_lines("fasterxml/jackson-core/1693/*/review.json")
    codec = first_lines("apache/commons-codec/455/*/assessments/strict-hex-1/review.json")
    refuted = []
    for path, review, _ in register.reviews(REPO):
        if review.get("primaryOutcome") == "refuted":
            refuted.append({"review": path, "ownQuestion": found.own_question(review, review["claims"] if review.get("reuse") else None)})
    text = lambda row: "\n".join(row["firstLines"])
    untouched = held_as_published()
    out = {"jacksonCore1818": jackson, "jacksonCore1693": recycler, "commonsCodec455": codec, "everyReviewThatReadRefuted": refuted,
           "heldBatch": untouched,
           "checks": {
               "1818 heads with its two regressions and their values": text(jackson).index("Changed by the merge, and registered as a defect — 2.") < text(jackson).index("Primary intent")
               and all(v in text(jackson) for v in ("9007199254740993", "9007199254740992", "true,overflow", "9223372036854775807")),
               "1693 heads with the lost recycler": recycler["firstLines"][6].startswith("**Changed by the merge, and registered as a defect — 1.**")
               and all(part in recycler["firstLines"][8] for part in ("- `q8`", "loses the recycler return", "pool=1", "pool=0")),
               "the held batch's published reviews have the bytes they had": untouched["files"] > 0 and not untouched["changed"] and not untouched["notRecorded"],
               "455 no longer reads as the pull request failing": "refuted." not in text(codec).split("Primary intent")[1].split("**")[0]
               and "the bug reproduced on the parent, and the fix holds on the merge" in text(codec),
               "no review that read refuted still does": all("refuted" not in (r["ownQuestion"] or "") for r in refuted)}}
    write("headlines.json", out)
    return out


def idempotence(scratch):
    """The real records, copied, and each given its findings as a publication writes them, once and twice.

    The list is made from a record's claims, so storing the findings cannot by itself change it; what this checks is
    that the two agree and stay the same: the findings stored in each record are the ones the list takes from its
    claims, a second publication stores the same bytes, and the list read from the stored findings alone has the
    same candidates as the list read from the claims. A classification made in between is kept, and the decisions
    file is not touched by publication."""
    copy = Path(tempfile.mkdtemp(prefix="republished-", dir=scratch))
    try:
        for path, review, _ in register.reviews(REPO):
            for name in ("review.json", "comparison.json"):
                source = REPO / Path(path).with_name(name)
                if source.is_file():
                    (copy / Path(path).parent).mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, copy / Path(path).with_name(name))
        for name in (register.DECISIONS, register.REGISTER_PAGE):
            (copy / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / name, copy / name)

        def publish_again():
            for path, review, _ in register.reviews(copy):
                review["findings"] = found.findings(review)
                (copy / path).write_text(json.dumps(review, indent=2) + "\n")
            return {path: (copy / path).read_bytes() for path, _, _ in register.reviews(copy)}

        def stored():
            """The candidates as the records' own stored findings give them, newest review of a pair last."""
            ids = {}
            for path, review, _ in register.reviews(copy):
                for finding in review["findings"]:
                    ids[finding["id"]] = finding["observedSha256"]
            return ids

        before = register.joined(copy)
        once = publish_again()
        first = register.joined(copy)
        from_records = stored()
        agree = all(review["findings"] == found.findings({k: v for k, v in review.items() if k != "findings"})
                    for _, review, _ in register.reviews(copy))
        target = next(r for r in first["candidates"] if r["state"] == "to-classify" and r["shape"] == "changed")
        register.classify(copy, [target["id"]], "intended", "made up, for the replay: a classification to carry across", "the replay")
        decisions = (copy / register.DECISIONS).read_bytes()
        twice = publish_again()
        second = register.joined(copy)
        ids = lambda view: [r["id"] for r in view["candidates"]]
        states = lambda view: {r["id"]: r["state"] for r in view["candidates"]}
        kept = {r["id"]: (r["decision"] or {}).get("classification") for r in second["candidates"] if r["decision"]}
        out = {"reviews": len(once), "candidates": len(ids(first)),
               "sameCandidatesAfterPublishingOnce": ids(before) == ids(first), "sameCandidatesAfterPublishingTwice": ids(first) == ids(second),
               "recordsTheSameBytesTheSecondTime": once == twice,
               "storedFindingsAreTheOnesTheListTakesFromTheClaims": agree,
               "theListFromStoredFindingsAloneIsTheSame": from_records == {r["id"]: r["observedSha256"] for r in first["candidates"]},
               "classifiedInBetween": {"id": target["id"], "keptAcrossRepublication": kept.get(target["id"]) == "intended",
                                       "decisionsFileUntouchedByPublication": decisions == (copy / register.DECISIONS).read_bytes()},
               "everyEarlierDecisionKept": all(states(second)[i] == s for i, s in states(first).items() if i != target["id"]),
               "decisionsKept": len(kept)}
    finally:
        shutil.rmtree(copy, ignore_errors=True)
    # What giving the earlier pages their first lines would still change, and whether it is those lines alone.
    rows = register.rerender(REPO, held=held(), scratch=scratch / "pages")
    tally = {}
    for row in rows:
        key = row["state"] + ("" if row.get("sameAsRendering") is not False else ", its later lines worded by an earlier renderer and kept")
        tally[key] = tally.get(key, 0) + 1
    out["earlierPages"] = {"states": tally, "held": [r["review"] for r in rows if r["state"] == "held"],
                           "left": [r for r in rows if r["state"] == "left"],
                           "theSameBytesAsRenderingAgain": sum(r.get("sameAsRendering") is True for r in rows), "pages": len(rows)}
    write("idempotence.json", out)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", type=Path)
    a = ap.parse_args(argv)
    if a.scratch is None:
        home = Path.home() / ".cache/in-the-loop/review-defect-register/scratch"
        home.mkdir(parents=True, exist_ok=True)
    scratch = a.scratch or Path(tempfile.mkdtemp(prefix="replay-", dir=home))
    if REPO in scratch.resolve().parents or scratch.resolve() == REPO:
        raise SystemExit("scratch pages do not go into the checkout")
    scratch.mkdir(parents=True, exist_ok=True)
    listed, heads, again = candidates(), headlines(scratch), idempotence(scratch)
    ok = (listed["remainingDefectClaims"]["agree"] and len(listed["mavenQuestion"]) == 1 and len(listed["commonsImagingQuestion"]) == 1
          and listed["micronautFailureOnTheMergedRevision"] and listed["entriesRecognised"] == [30, 31, 32]
          and not listed["problems"]
          and all(heads["checks"].values()) and again["sameCandidatesAfterPublishingOnce"] and again["sameCandidatesAfterPublishingTwice"]
          and again["recordsTheSameBytesTheSecondTime"] and again["storedFindingsAreTheOnesTheListTakesFromTheClaims"]
          and again["theListFromStoredFindingsAloneIsTheSame"] and again["classifiedInBetween"]["keptAcrossRepublication"]
          and again["classifiedInBetween"]["decisionsFileUntouchedByPublication"]
          and again["everyEarlierDecisionKept"] and not again["earlierPages"]["left"])
    print(json.dumps({"ok": bool(ok), "remainingDefectClaims": listed["remainingDefectClaims"]["listed"],
                      "candidates": listed["counts"]["candidates"], "recognisedAsRegistered": len(listed["recognisedAsRegistered"]),
                      "stillToClassify": listed["stillToClassify"], "headlineChecks": heads["checks"],
                      "earlierPages": again["earlierPages"]["states"], "scratch": str(scratch)}, indent=1, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
