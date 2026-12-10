"""Freeze dated, pair-checked reviews and known public exposures at the pilot's intake cutoff."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import project_pr
from merge_provider import save

BASELINE = "5777f68e1f87aaa4ee0c545dbc145d7b0054235b"
CUTOFF = "51cc0bb6ca34055ebfdea4a106982df3de7bc894"
STUDY = "llm-dlc/loops/in-the-loop-repository-selection-2026-12-04.json"
SURFACES = ["llm-dlc/loops", "llm-dlc/decisions", ".claude/skills", ".agents/skills", "verification/setups/*/request.json",
            "verification/experiments", "verification/blind-caller", "verification/merged-pr-links",
            "verification/project-submissions", "verification/organic-composition", "verification/change-verification",
            "verification/java-domain-proof", "verification/generated-observers", "verification/batches",
            "verification/jobs", "verification/projects/*/*/*/*/hints.md",
            "verification/projects/earlier-evidence.json", "lib/benchmark", "examples/*/example.json",
            ":(exclude)**/cases/**", ":(exclude)**/logs/**", ":(exclude)**/source/**",
            ":(exclude)**/transcripts/**", ":(exclude)**/queue-journal/**", ":(exclude)**/queue.jsonl"]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def build(ident, name, pinned):
    old_date = git("show", "-s", "--format=%cI", BASELINE).decode().strip()
    date = git("show", "-s", "--format=%cI", CUTOFF).decode().strip()
    study = json.loads(git("show", CUTOFF + ":" + STUDY))
    target = next(o for o in study["repositories"] if o["repository"].lower() == name.lower())
    entries = {str(n): {"reviews": [], "exposure": {"status": "cold-unestablished", "references": []}} for n in pinned}
    for r in target["november_pr_metadata"]:
        if str(r["number"]) in entries:
            entries[str(r["number"])]["study"] = {"source": STUDY, "observedAt": next(q["retrieved_at"] for q in target["queries"] if q["period"] == "2026-11"),
                                                  "mergedAt": r["merged_at"]}
    seen = {}
    for rev, cohort, asof in [(BASELINE, "selection-study import", old_date), (CUTOFF, "later review", date)]:
        root = "verification/projects/" + name.lower()
        paths = git("ls-tree", "-r", "--name-only", rev, "--", root).decode().splitlines()
        for path in paths:
            if not path.endswith("/review.json") or "/public/" in path:
                continue
            n = path[len(root)+1:].split("/")[0]
            if n not in entries:
                continue
            raw = git("show", f"{rev}:{path}")
            h = hashlib.sha256(raw).hexdigest()
            if seen.get(path) == h:
                continue
            doc = json.loads(raw)
            parent = str(Path(path).parent)
            record = json.loads(git("show", f"{rev}:{parent}/comparison.json"))
            revisions = doc.get("revisions") or {}
            actual = [revisions.get("parent"), revisions.get("fix")]
            if project_pr.identity(doc["url"]) != project_pr.identity(record["url"]) or project_pr.identity(record["url"]) != (*name.lower().split("/"), n):
                raise ValueError(f"review locator mismatch at {path}")
            registration = [record.get("before"), record.get("after")]
            if actual != registration or not all(isinstance(v, str) and project_pr.SHA.fullmatch(v) for v in actual):
                raise ValueError(f"review and registration disagree at {path}")
            entries[n]["reviews"].append({"cohort": cohort, "asOf": asof, "submittedAt": record.get("submittedAt"),
                                         "sourceRevision": rev, "path": path, "sha256": h, "pair": actual,
                                         "url": f"https://github.com/pilifs/in-the-loop/blob/{rev}/{parent}/review.md"})
            seen[path] = h

    short = name.split("/")[-1].split("-")[-1]
    numbers = "|".join(str(n) for n in sorted(pinned))
    repo_name = "jackson-" + short
    # Find both named pins and shorthand in commissioned prompts such as "Core #1846 and #1847".
    labels = rf"({repo_name}|{short}[[:space:]]+#)"
    pins = {sha.lower(): n for n, pair in pinned.items() for sha in (pair or [])}
    pattern = "|".join([labels, *pins])
    grep = subprocess.run(["git","grep","-I","-i","-l","-E",pattern,CUTOFF,"--",*SURFACES],cwd=ROOT,capture_output=True)
    if grep.returncode not in (0,1):
        raise ValueError("exposure scan failed")
    direct = re.compile(rf"{repo_name}(?:/pull/|/issues/|[/#-]|\s+#)({numbers})(?!\d)", re.I)
    shorthand = re.compile(rf"\b{short}\s+(#\d+(?:(?:,\s*|\s+and\s+|\s*/\s*)#\d+)*)", re.I)
    pin_re = re.compile("|".join(pins)) if pins else None
    surfaces = {}
    for result in grep.stdout.decode().splitlines():
        path = result.split(":",1)[1]
        if path == STUDY:
            continue
        text = git("show", f"{CUTOFF}:{path}")
        blob = hashlib.sha256(text).hexdigest()
        fragment = text.decode(errors="replace")
        hits = {int(n) for n in direct.findall(fragment)}
        for group in shorthand.findall(fragment):
            hits.update(int(n) for n in re.findall(r"#(\d+)", group))
        if pin_re:
            hits.update(pins[m.group()] for m in pin_re.finditer(fragment))
        for n in sorted(hits & pinned.keys()):
            category = ("brief or prompt" if path.startswith(("llm-dlc/loops", ".claude", ".agents")) else
                        "prepared input" if path.startswith("verification/setups/") else "campaign or shared fixture")
            surfaces[path] = {"sha256": blob, "kind": category}
            entries[str(n)]["exposure"]["references"].append(path)
    for e in entries.values():
        exp = e["exposure"]
        if e["reviews"] or exp["references"]:
            exp["status"] = "known prior review or exposure"
    return {"schema":"merged-pr-exposure-catalog/v1", "provider":"github","repositoryId":ident,"name":name,
            "cutoff":CUTOFF,"asOf":date,"baseline":BASELINE,"baselineAsOf":old_date,"study":STUDY,
            "searched":SURFACES,"files":surfaces,"entries":entries,
            "limits":"Public campaign, fixture and prompt references and exact review pairs. Absence of a reference does not establish independent or cold evaluation."}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("roster",type=Path); p.add_argument("out",type=Path)
    a=p.parse_args()
    doc=json.loads(a.roster.read_text())
    cat=build(doc["enrollment"]["numericId"],doc["currentName"],{r["number"]:r["comparison"] for r in doc["rows"]})
    save(a.out,cat)
    print(len(cat["entries"]), "entries,",len(cat["files"]),"matching exposure sources")
