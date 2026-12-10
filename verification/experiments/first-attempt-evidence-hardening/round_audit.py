"""Verify the commissioning round's worker inputs and original review identity."""
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import brief_queue
import project_pr
import round_handoff
import rounds
import worker_view


def require(condition, message):
    if not condition:
        raise ValueError(message)


def transfer(entry, row, view, inputs):
    here = HERE.relative_to(ROOT)
    handoff = here / "inputs" / (row["case"] + ".json")
    require(view["mode"] == "blind" and rounds.narrows(view), "transfer view must narrow")
    require(inputs["previousReport"] is False and set(inputs["projectHints"]) == {str(here / "transfer.md"), str(handoff)},
            "transfer received another hint or a previous report")
    hidden = worker_view.hidden(ROOT, entry)["hide"]

    def excluded(path):
        return any(Path(path).is_relative_to(parent) for parent in hidden)

    for folder in ("examples/320-collections-live-multiset-views", "examples/424-multiset-view-removal"):
        tracked = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", view["snapshot"], "--", folder], cwd=ROOT, text=True)
        require(tracked and all(excluded(p) for p in tracked.splitlines()), f"historical example visible: {folder}")
    for path in (here / "setup-audit.json", here / "intake.json", "llm-dlc/loops/05-first-attempt-evidence-hardening.md",
                 "llm-dlc/loops/05-first-attempt-evidence-hardening-results.md", "llm-dlc/loops/organic-java-merged-pr-links-l01-l20-brief.md"):
        require(excluded(path), f"evaluator material visible: {path}")
    setup = json.loads((ROOT / handoff).read_bytes())["setup"]
    needed = [*inputs["projectHints"], setup["request"], setup["record"], setup["inputLock"],
              "verification/readiness/receipts/" + row["readiness"] + ".json"]
    require(not any(excluded(path) for path in needed), "a neutral input or the family record was hidden")
    existed = subprocess.run(["git", "cat-file", "-e", f"{view['snapshot']}:{entry['project']}/review.json"],
                             cwd=ROOT, capture_output=True)
    require(existed.returncode != 0, "the proposed first assessment was already reported at intake")


def check(path):
    declaration = rounds.declared(json.loads(path.read_bytes()))
    data = brief_queue.read(brief_queue.watcher_root(ROOT))
    cases = {r["case"]: r for r in json.loads((HERE / "intake.json").read_bytes())["cases"]}
    require({p["position"] for p in declaration["positions"]} == set(cases), "commissioning roster changed")
    for member in rounds.memberships(declaration):
        row = cases[member["position"]]
        require(row["pins"] == member["revisions"] and row["resolver"]["url"] == member["url"], "wrong upstream pair")
        if member["operation"] == "observe":
            require(row["role"] == "archive-only" and member["review"] == row["priorReview"], "incorrect archive assignment")
            raw = subprocess.check_output(["git", "show", member["commit"] + ":" + member["review"]], cwd=ROOT)
            report = json.loads(raw)
            want = {"url": member["url"], "parent": row["pins"]["parent"], "landed": row["pins"]["fix"],
                    "assessment": member["assessment"]}
            require(report["state"] == "reported" and brief_queue.review_identity(report) == want, "wrong observed review")
            print(row["case"], "observed", member["commit"][:12])
            continue
        pair = {**row["resolver"], "assessment": member["assessment"]}
        child = {"name": project_pr.run_name(pair), "state": "queued", "kind": "pull-requests",
                 "settings": {"kind": "pull-requests"}, "project": project_pr.folder(pair).as_posix()}
        round_handoff.bind(brief_queue, data, child, declaration, member, declaration["parent"])
        domain = child["member"]["settings"]["domain"]
        require([domain[k] for k in ("client", "model", "effort", "session")] == ["codex", "gpt-6.2-astra", "max", "fresh"],
                "the effective worker settings differ from intake")
        view = child["view"]
        missing = worker_view.unavailable_assets(view, lambda p: (ROOT / p).read_bytes(), lambda p: (ROOT / p).is_file())
        require(not missing, str(missing))
        inputs = worker_view.inputs(view)
        if row["role"] == "independent-transfer":
            transfer(child, row, view, inputs)
        else:
            previous = str(Path(row["priorReview"]).with_suffix(".md"))
            require(row["role"] == "historical-reassessment" and inputs["previousReport"] == previous, "wrong jsoup history")
        print(row["case"], view["mode"], domain["session"])


if __name__ == "__main__":
    default = ROOT / "llm-dlc/loops/rounds/first-attempt-evidence-hardening/1/declaration.json"
    check(Path(sys.argv[1]) if len(sys.argv) > 1 else default)
