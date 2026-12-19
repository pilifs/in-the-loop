"""Project pinned public Java receipts in a trusted full checkout.

The cohort supplies the frozen review scope. Check its registrations, receipts
and qualified outputs before offering any of them to a hypothetical view.
Running this file emits an inventory on stdout and changes no factory records.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
COHORT = "loops/java-formal-verification/cohort.json"
EXPECTED = "156d075a0a5fd1aabdfeb8e7c5448d5a5a76fbb6febc3145f6fc6520213d55de"
sys.path[:0] = [str(ROOT / "engine/python"), str(ROOT / "loops/java-formal-verification")]
from itl_inference import Ledger, decode, pin, require
import protection
import review_order


def checked(path, expected):
    raw = path.read_bytes()
    require(pin(raw) == expected, f"changed source at {path}")
    return decode(raw)


def project(root=ROOT):
    cohort = checked(root / COHORT, EXPECTED)
    h = Ledger()
    readers = {Path(m.__file__).relative_to(ROOT).as_posix(): pin(Path(m.__file__).read_bytes())
               for m in (protection, review_order)}
    h.add("cohort", "projection", COHORT, mode="derived",
          facts=dict(sha256=EXPECTED, revision=cohort["commit"], readers=readers,
                     budget=cohort["budget"], attempt=cohort["attempt"]))

    # The top-level jobs table pins budget registrations only. An attempt
    # receipt is pinned by the review that cited its outputs.
    receipts, cases = {}, {}

    def receipt(attempt):
        job, digest = attempt["job"], attempt["receiptSha256"]
        record = review_order.receipt(root, attempt)
        require(record is not None, f"missing receipt {job}")
        require(receipts.setdefault(job, digest) == digest, f"different pins for {job}")
        return record

    for path, entry in cohort["reviews"].items():
        review = checked(root / path / "review.json", entry["sha256"])
        upstream, pr, parent, fix, assessment = protection.CASE.fullmatch(path).groups()
        require(review["revisions"] == dict(parent=parent, fix=fix)
                and review["url"] == f"https://github.com/{upstream}/pull/{pr}",
                f"different revision pair or PR at {path}")
        refuted = [q for q in review["qualifiedQuestions"] if q["verdict"] == "refuted"]
        require(sorted(q["id"] for q in refuted) == sorted(entry["questions"]),
                f"different historical refutations at {path}")

        groups = entry["questions"]
        for job in sorted({job for g in groups.values() for job in g["budget"]}):
            record = receipt(dict(job=job, receiptSha256=cohort["jobs"][job], status="passed"))
            require(record["fulfillment"]["state"] == "fulfilled", f"unfulfilled receipt {job}")
        needed = {job for g in groups.values() for job in g["attempt"]}
        records = {a["job"]: receipt(a) for a in review["attempts"] if a["job"] in needed}
        require(records.keys() == needed, f"unlisted attempt at {path}")
        citations = {}
        if needed:
            for name, refs, count in review_order.citations(root, root / path, review, records, path):
                key = name.removeprefix(path + "#")
                jobs = groups[key]["attempt"]
                if jobs:
                    require(len(refs) == count and list(dict.fromkeys(job for job, _, _ in refs)) == jobs,
                            f"incomplete qualified citation at {name}")
                    citations[key] = [dict(job=job, path=output, sha256=digest) for job, output, digest in refs]

        for question in refuted:
            key = question["id"]
            case = protection.identity(path, key)
            require(case not in cases, f"duplicate question {case}")
            required = groups[key]
            excluded = {}
            if not required["budget"]:
                excluded["budget"] = "no linked budget registration"
            if not required["attempt"]:
                excluded["attempt"] = "outside the multi-attempt review"
            else:
                require(key in citations, f"missing qualified citation at {case}")
            facts = dict(groups=required, excluded=excluded, project=upstream, pr=pr,
                         parent=parent, fix=fix, assessment=assessment, question=key,
                         historical_verdict=question["verdict"], control=question.get("control"),
                         sha256=entry["sha256"], citations=citations.get(key, []))
            cases[case] = (path + "/review.json", facts)

    for job, digest in sorted(receipts.items()):
        path = f"verification/results/{job[:4]}/{job[4:6]}/{job[6:8]}/{job}/result.json"
        h.add(job, "evidence", path, facts=dict(sha256=digest, value=True))
    for case, (path, facts) in sorted(cases.items()):
        links = [("from", "cohort", "frozen registration")]
        links.extend(("cites", job, group) for group in protection.VIEWS for job in facts["groups"][group])
        h.add(case, "case", path, mode="derived", facts=facts, links=links)
    return h


if __name__ == "__main__":
    project().write(sys.stdout.buffer)
