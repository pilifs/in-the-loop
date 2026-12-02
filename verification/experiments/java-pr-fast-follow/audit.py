"""Audit the registered PR reviews without executing a project, and optionally render their index."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import project_evidence as evidence
import project_pr

BRIEF = ROOT / "llm-dlc/loops/java-pr-fast-follow-brief.md"
RESULTS = BRIEF.with_name("java-pr-fast-follow-brief-results.md")
SETUP = ROOT / "verification/setups/java-pr-fast-follow"
BATCH = ROOT / "verification/batches/java-pr-fast-follow-proofs.json"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def link(label, path):
    return f"[{label}]({os.path.relpath(path, RESULTS.parent)})"


def audit(collector=False):
    text = BRIEF.read_text().split("\n## Setup record\n")[0]
    rows = evidence.load(BATCH)["rows"]
    lock = evidence.load(SETUP / "input-lock.json")
    request = evidence.load(SETUP / "request.json")
    by_case = {c["case"]: c for c in request["cases"]}
    accepted = {(e["source"], c["case"], c["as"], e["commit"])
                for e in lock["entries"] if e["kind"] == "revision" for c in e["cases"]}
    by_job = {j["id"]: j for j in evidence.job_setup.queue_view()["jobs"]} if collector else {}
    totals = Counter()
    cases = []
    for section in text.split("\n## ")[2:]:
        heading = section.splitlines()[0].split(" · ")[0]
        project, pr = heading.split("#")
        url = project_pr.canonical(f"https://github.com/{project}/pull/{pr}")
        pins = re.search(r"Compare parent `([0-9a-f]{40})` with landed `([0-9a-f]{40})`", section)
        pair = project_pr.lookup(ROOT, url, pins[2])
        case = by_case[pair["setup"]["case"]]
        revisions = case["revisions"]
        require((revisions["parent"], revisions["fix"]) == pins.groups(), heading + " differs from the generated brief")
        directory = ROOT / project_pr.folder(pair)
        plan = evidence.load(directory / "plan.json")
        review = evidence.load(directory / "review.json")
        require(plan["revisions"] == review["revisions"] == revisions ==
                {"parent": pair["before"], "fix": pair["after"]}, heading + " comparison changed")
        require(all((case["source"], case["case"], s, sha) in accepted for s, sha in revisions.items()), heading + " unpinned")
        require(review["state"] == "reported" and (directory / "review.md").is_file(), heading + " report incomplete")
        frozen = []
        for line in section.splitlines():
            if re.match(r"^\| \S+?#\d+\.\d+ ·", line):
                identity, domain, statement, basis, falsifier = line[2:-2].split(" | ")
                ident, role = identity.split(" · ")
                frozen.append((ident, role, domain, statement, basis, falsifier))
        observed = [(c["briefId"], c["role"], c["domain"], c["statement"], c["basis"], c["falsifier"])
                    for c in review["claims"] if "briefId" in c]
        require(frozen == observed, heading + " original question, domain, or falsifier changed")
        require(all(c.get("control") for c in review["claims"]), heading + " missing independent control")
        spec = rows.get(case["case"])
        history = [h["job"] for h in spec["history"]] if spec else []
        require(history == [a["job"] for a in review["attempts"]], heading + " missing first attempt or retry")
        if not spec:
            require(review.get("setupLimitation", {}).get("receipts"), heading + " missing first setup stop")
        counts = Counter()
        for c in review["claims"]:
            if c["id"] == "general":
                require(all(s["kind"] == "open" for s in c["sides"].values()), heading + " generalized a finite claim")
                totals["general"] += 1
                continue
            cohort = "brief" if "briefId" in c else "additional"
            sides = c["sides"]
            status = c.get("paired", {}).get("status", "open")
            if status == "established":
                require(all(s["conclusion"] == "matched" for s in sides.values()), heading + " unconfirmed qualifier")
            if status == "refuted":
                require(any(s["conclusion"] == "unexpected difference" for s in sides.values()), heading + " lacks a falsifier")
            if c.get("paired"):
                require((directory / c["paired"]["receipt"]).is_file(), heading + " missing paired evidence")
            if c["role"] == "Control" and spec:
                require(status == "established", heading + " control did not qualify")
            finite = sum(s["kind"] == "finite original JVM" for s in sides.values())
            totals[cohort + "Sides"] += finite
            totals[cohort + "_" + status] += 1
            counts[status] += 1
        if collector:
            for attempt in review["attempts"]:
                job = attempt["job"]
                source = evidence.JobOutput(ROOT, job, by_job[job].get("result"))
                require(evidence.digest(source.raw) == attempt["receiptSha256"], "collector receipt changed: " + job)
                prefix = (directory.relative_to(ROOT) / "runs" / job).as_posix() + "/"
                for name, meta in source.outputs.items():
                    if name.startswith(prefix):
                        data = (ROOT / name).read_bytes()
                        require(len(data) == meta["bytes"] and evidence.digest(data) == meta["sha256"],
                                "committed output differs from its original receipt: " + name)
                        totals["verifiedOutputs"] += 1
        for attempt in review["attempts"]:
            totals["job_" + attempt["status"]] += 1
        cases.append((heading, directory, counts, len(history)))
    require(len(cases) == 50 and sum(totals["brief_" + s] for s in ("established", "refuted", "open")) == 233,
            "brief denominator changed")
    return totals, cases


def render(totals, cases):
    b = {s: totals["brief_" + s] for s in ("established", "refuted", "open")}
    extra = {s: totals["additional_" + s] for s in b}
    attempts = sum(v for k, v in totals.items() if k.startswith("job_"))
    cancellation_note = next(folder / "hints.md" for name, folder, _, _ in cases if name == "junit-team/junit-framework#6281")
    record = Path(__file__).with_name("validation.json")
    checked = evidence.load(record)
    outputs = checked["originalOutputs"]["files"]
    if "verifiedOutputs" in totals:
        require(totals["verifiedOutputs"] == outputs, "validation and collector output counts differ")
    lines = ["# Java fast-follow proof results", "",
             f"All 50 landed comparisons have a project review. Of the 233 questions in the generated brief, "
             f"the application change plan established **{b['established']}**, refuted **{b['refuted']}** "
             f"and left **{b['open']}** open. The original JVMs supplied {totals['briefSides']} side observations "
             f"for brief questions. The follow-up registrations contributed {sum(extra.values())} additional "
             f"questions, with {extra['established']} established. Every prepared PR passed its independent control. "
             f"The 50 broader public-input obligations remain open.", "",
             "Each established result covers the enumerated inputs, operation history, initial state, and observation in its registration. "
             "The two original deployments used the same compiled caller. The verifier checked its actual entry on both JVMs, "
             "repeated the observations and compared them with the separately executed public caller. The reviews retain the original source pins, JDK, "
             "ordered artifacts, controls, falsifiers, and each completed or interrupted attempt.", "",
             f"The 47 prepared PRs used {attempts} proof jobs including retries. Their case directories contain the collected outputs. "
             "The three Caffeine cases stopped in setup. "
             +link("Verification job history", BATCH)+" · "+link("Setup record",SETUP/"setup-record.md"), "",
             f"The final audit matched {outputs} retained files to their collector digests. "
             f"All {checked['publishedReviews']['reopenedByUrlAndLandedRevision']} reviews reopened by URL and landed revision, "
             f"all {checked['publishedReviews']['localFileLinks']:,} local review links resolved, and "
             f"all {checked['affectedTests']['suitesPassed']} affected test suites passed. "
             +link("Validation record",record), "",
             "## Results that changed the interpretation", "",
             "- JUnit #6281 accounts for both refuted brief predictions. Each expected an annotated `@AfterEach` after cancellation "
             "in a `BeforeEachCallback`, before the annotated lifecycle phase was entered. The q5 follow-up observed the extension's "
             "`AfterEachCallback`. Upstream's phase rules explain both refutations as claim errors. "
             +link("Contract check and corrected expectations", cancellation_note),
             "- Jackson Core #1838 emitted the expected benign JSON on both pins. The parent requested pre-quoted bytes for both fields and values "
             "and also consulted raw field-name text. The original exact callback prediction and the narrower positive request claim are both retained.",
             "- Vavr #3353 separates acquisition, iterator consumption and stream production. The first fixture counted stream production inside a probe. "
             "The replacement counts calls to the public iterator's next method itself.",
             "- Jackson Core #1818 preserved an exact decimal readback and then lost a unit converting the same token to a long on the landed revision. "
             "The positive 2⁶³ boundary also saturated in the registered decimal-first history.",
             "- Commons Lang #1733 qualified both signed-zero argument orders and the downstream float reciprocals. "
             "An earlier strict native check used the same revision pair and an independently compiled source slice for maximum on 84 arrays. "
             +link("Numbered target 313 and its original proof", ROOT / "examples/313-commons-lang-signed-zero-max/README.md"),
             "- HotSpot padded the class-load tag in some original runs. The earlier verifier rejected the correct JAR origin. "
             "The fix accepts padding in that tag and still requires the exact class and file. Each affected review links its first stop and its successors.", "",
             "## Scope and remaining inputs", "",
             "The Caffeine simulator comparisons #1982 and #1990 require the project's JDK 26 toolchain. No simulator release supplied either exact runtime. "
             "For #2028, two releases matched the parent's changed JCache source, while the proposed landed release artifacts were unavailable. "
             "The parent release alone cannot settle an exact before-and-after claim.", "",
             "JUnit #6046 covers left-to-right placeholder expansion, repeated use of one request and distinct draws across independent requests. "
             "The repeated-draw, cross-request isolation claim remains open. "
             "Jackson's snapshot runtime dependencies are the bytes pinned at setup time. Logback #1077 was measured on the classpath. "
             "These qualifications apply to the deployments named in the corresponding reviews.", "",
             "## Per-comparison reviews", "",
             "The counts below include independently registered follow-ups. Each PR also retains its broader open obligation.", "",
             "| PR | Established | Refuted | Open | Proof job attempts |", "|---|---:|---:|---:|---:|"]
    for name, folder, c, n in cases:
        lines.append(f"| {link(name,folder/'review.md')} | {c['established']} | {c['refuted']} | {c['open']} | {n} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collector", action="store_true", help="also check every copied output byte against the original job")
    parser.add_argument("--render", action="store_true", help="write the campaign index from the published reviews")
    args = parser.parse_args()
    counts, comparisons = audit(args.collector)
    document = render(counts, comparisons)
    if args.render:
        RESULTS.write_text(document)
    elif RESULTS.is_file():
        require(RESULTS.read_text() == document, "the index differs from its project evidence")
    print(json.dumps(dict(sorted(counts.items())), indent=2))
