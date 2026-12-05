"""Join the original twelve URL-only registrations to their independent grades and first receipts."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FIRST = HERE.parent / "java-pr-proof-transfer-20/first"
LEDGER = "2b1221e09a636684f6e7fa2d352b5583ef75b05f3d374fd7b1b34a92cfd934ec"

# These are descriptions of the ordinary worker's registered predictions and controls, including
# the source dispositions. The evaluator's requirement and grade are read separately below.
ROWS = [
    ("Spring JDK HTTP client caller", "A timeout cleared to zero cancels the delayed GET.", "The delayed GET returns its status and body.", "Default succeeds and a positive finite timeout fires on both.", "observation readiness withheld"),
    ("Spring MVC test-source reader", "The stray test TODO is present.", "Only the comment is removed.", "Compare the surrounding test and executable tokens.", "justified source scope"),
    ("Jackson DataInput parser caller", "Ordinary short diagnostic spelling and parser compatibility hold.", "The same spelling and compatibility hold.", "Compare ordinary parsing and unchanged input modes.", "nondiscriminating observation"),
    ("Jackson parser caller and input owner", "The original failure is observable and factory-owned cleanup is missing in the registered case.", "The same failure is observable and the owned source is closed.", "The caller-owned source stays open on both.", "useful runtime"),
    ("Commons Collections bulk-map caller", "Bulk insertion with an absent value transformer stops.", "Insertion preserves the transformed values and their order.", "Independent scalar insertions retain the registered sequence.", "useful runtime"),
    ("Commons Collections producer test classpath", "The test JVM loads Commons Lang 3.20.0.", "It loads Commons Lang 3.21.0.", "The single Commons Codec provider is unchanged.", "missing original deployment"),
    ("jsoup HTML and XML caller", "The registered case-distinct attribute names collapse.", "The names remain distinct in the DOM.", "The ordinary ASCII lookup returns the same attribute.", "observation readiness withheld"),
    ("jsoup template-fragment caller", "The observed fragment has the outer form alone.", "It also retains the nested form.", "The ordinary document returns the same outer form.", "wrong class origin at execution"),
    ("Resilience4j derived bulkhead builder client", "Changing the derived builder also changes the base configuration.", "The base and sibling retain their original settings.", "Constructing a fresh independent builder leaves the reference configuration unchanged.", "useful runtime"),
    ("Resilience4j Prometheus consumer", "After mixed recordings only the first registered outcome remains visible.", "The consumer reads both outcome series.", "Repeated same-kind recordings increment the same series.", "compile and observation readiness withheld"),
    ("Commons Imaging allocator caller", "The caller observes the parent's original accounting and admission decisions.", "The registered changed allocation policy is visible to the caller.", "Ordinary small allocations preserve the requested size and list behavior.", "useful runtime"),
    ("Downstream Maven consumer of Commons Imaging", "StringUtils is loaded from Commons Lang 3.20.0.", "The default runtime loads 3.21.0.", "One unchanged Commons IO provider loads on both.", "missing original deployment"),
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def row_sha(value):
    return sha(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode())


def account():
    read = lambda name: json.loads((FIRST / (name + ".json")).read_bytes())
    score, grades = read("measured"), read("grades")
    assert sha((FIRST / "measured.json").read_bytes()) == LEDGER
    assert score["choiceFileSha256"] == sha((FIRST / "grades.json").read_bytes())
    assert grades["evaluator"]["sha256"] == sha((FIRST / "evaluator.json").read_bytes())
    ordinary = [r for r in grades["rows"] if r["arm"] == "ordinary"]
    sources = [read("evaluator"), read("ordinary-proposals"), ordinary, score["positions"],
               read("ordinary")["rows"], read("ordinary-executions")]
    rows = []
    for pos, (e, p, grade, measured, first, run, notes) in enumerate(zip(*sources, ROWS, strict=True), 1):
        assert all(r["position"] == pos for r in (e, p, grade, measured, first, run))
        original_proposal = p.get("originalAdjudicationRowSha256", row_sha(p))
        assert grade["proposal_row_sha256"] == original_proposal and grade["evaluator_row_sha256"] == row_sha(e)
        assert p["url"].lower() == e["url"].lower() == first["url"].lower()
        assert (first["parent"], first["merge"]) == (e["parent"], e["merge"])
        plan = (subprocess.check_output(["git", "show", p["source"] + ":" + p["plan"]], cwd=ROOT)
                if p["source"] else (ROOT / p["plan"]).read_bytes())
        assert sha(plan) == p["planSha256"]
        result = measured["arms"]["ordinary"]
        attempt = next(iter(run["attempts"]), {})
        if result["job"]:
            assert attempt["job"] == result["job"] and sha((ROOT / attempt["collector"]).read_bytes()) == result["receipt"]
        consumer, parent, fix, control, stop = notes
        rows.append({"position": pos, "url": p["url"], "pins": {"parent": e["parent"], "fix": e["merge"]},
                     "consumer": consumer, "independentRequirement": e["central_requirement"], "grade": grade["grade"],
                     "choiceReason": grade["reason"], "observation": p["summary"], "predictions": {"parent": parent, "fix": fix},
                     "control": control, "earliestStop": stop, "firstReason": result.get("why"), "runtimeEligible": pos not in (2, 6, 12),
                     "centralReached": result["centralReached"], "usefulRuntime": result["usefulRuntime"],
                     "sourcePlan": p["plan"], "planCommit": p["source"], "planSha256": p["planSha256"],
                     "proposalRowSha256": original_proposal, "publicProposalRowSha256": row_sha(p), "expectationRowSha256": row_sha(e),
                     "firstCollector": attempt.get("collector"), "collectorSha256": attempt.get("collectorSha256"),
                     "firstHandoff": first.get("blockerEvidence"), "firstReport": first["report"]})
    assert len(rows) == 12 and sum(r["usefulRuntime"] for r in rows) == 4
    return {"sealedLedgerSha256": LEDGER, "positions": rows, "counts": {"positions": 12, "runtimeEligible": 9,
        "usefulRuntime": 4, "centralReached": 5, "justifiedSourceOnly": 1, "dependencyDispositions": 2,
        "wrongConsumerInFinalWorkerPlan": 0, "nondiscriminating": 1, "executionBlocked": 6, "missingRecords": 0,
        "grades": dict(Counter(r["grade"] for r in rows))}}


def render(data):
    def link(label, path):
        return f"[{label}]({os.path.relpath(path, HERE)})"
    files = [link(title, FIRST / (file + ".json")) for title, file in
             [("Sealed first attempts", "measured"), ("Original worker proposals", "ordinary-proposals"),
              ("Independent expectations", "evaluator"), ("Independent grades", "grades")]]
    lines = ["# Twelve unaided first attempts", "", " · ".join(files), "",
             "All twelve positions have a verified frozen plan and independent grade. Nine were runtime-eligible "
             "(1, 3, 4, 5, 7, 8, 9, 10, 11). One justified source-only disposition and two dependency changes complete the denominator. "
             "Five reached the changed runtime path. Four yielded useful evidence on the first attempt (4/12 overall, 4/9 eligible).",
             "", "The independent reviewer graded ten plans as covering the requirement, one as partial and one as justified scope. "
             "Zero frozen caller plans selected an unrelated consumer. Position 3 chose a readback compatible with either side of the central policy. "
             "Six sound choices stopped during readiness or execution (1, 6, 7, 8, 10, 12). Three lacked readiness and three first jobs stopped. "
             "No first record is missing. A POM-only intake could initially name build users even when its later worker selected a downstream runtime caller.",
             ""]
    for r in data["positions"]:
        n = r["position"]
        lines += [f"## {n}. {r['consumer']}", "", f"Independent expectation — {r['independentRequirement']}",
                  "", f"Worker observation — {r['observation']}", "", f"- Parent prediction — {r['predictions']['parent']}",
                  f"- Landed prediction — {r['predictions']['fix']}", f"- Independent control — {r['control']}",
                  f"- First outcome — {r['earliestStop']}. {r['choiceReason']}", ""]
        ref = r["firstCollector"] or r["firstHandoff"] or r["firstReport"]
        if first := r["firstReason"]:
            detail = " / ".join(first.values()) if isinstance(first, dict) else first.strip()
            detail = re.sub(r"/tmp/[^' ]*/([^/' ]+)", r"\1", detail)
            lines += ["Recorded stop — " + detail, ""]
        refs = []
        for filename, label in (("ordinary-proposals.json", "Frozen worker proposal"), ("evaluator.json", "Sealed independent expectation")):
            path = FIRST / filename
            line = next(i for i, s in enumerate(path.read_text().splitlines(), 1) if s.strip() == f'"position": {n},')
            refs.append(f"[{label}]({os.path.relpath(path, HERE)}#L{line})")
        lines += [" · ".join(refs + [link("First collector or recorded disposition", ROOT / ref),
                  link("Frozen study row", FIRST.parent / "reviews" / f"{n:02}.md")]) +
                  f" · Frozen plan `{r['planSha256'][:12]}` · Independent judgment `{r['expectationRowSha256'][:12]}`", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    data = account()
    (HERE / "first-attempts.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    (HERE / "first-attempts.md").write_text(render(data))
