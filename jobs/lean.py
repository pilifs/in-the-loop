#!/usr/bin/env python3
"""Find a theorem by behavior and algorithm, submit its registered project plan, or reopen a receipt."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
sys.path.insert(0, str(ROOT / "lib/python"))
import lean_kernel as kernel


def catalog(root=ROOT):
    """Search the source checkout. An offline export already contains only its selected tree."""
    if not (root / ".git").exists():
        return kernel.registry(root)
    patterns = [":(glob)" + area + "/**/*.lean-recipe.json" for area in ("lib","examples","verification")]
    files = subprocess.check_output(["git","-C",root,"ls-files","-z","--cached","--others","--exclude-standard",
                                     "--exclude=.state/","--",*patterns])
    result = {}
    for raw in sorted(set(files.split(b"\0")) - {b""}):
        relative = Path(os.fsdecode(raw))
        if any(part.startswith(".") for part in relative.parts) or not (root/relative).is_file():
            continue
        path = kernel.inside(root,relative)
        identity = kernel.load(path)["id"]
        if identity in result:
            raise ValueError("ambiguous Lean recipe " + identity)
        result[identity] = path
    return result


def plan_at(path):
    import project_pr
    plan = kernel.load(path)
    pair = kernel.load(path.with_name("comparison.json"))
    revisions = {"parent":pair["before"],"fix":pair["after"]}
    if (plan.get("url") != pair["url"] or plan.get("revisions") != revisions or
            path.parent != ROOT / project_pr.folder(pair) or plan.get("entry", pair["entry"]) != pair["entry"]):
        raise ValueError("the Lean plan must identify its registered project and both original revisions")
    plan = {**plan, "entry":pair["entry"],
            "verificationBatch":plan.get("verificationBatch", {"name":pair["entry"]+"-proof","row":"review"})}
    route = plan["route"]
    if route["kind"] != "lean-kernel":
        raise ValueError("select a lean-kernel project plan")
    reg = route["lean"]
    recipe = kernel.load(kernel.checked(kernel.inside(ROOT, reg["recipe"]), reg["recipeSha256"]))
    kernel.validate(recipe)
    if recipe["id"] != reg["recipeId"]:
        raise ValueError("recipe identity differs from the plan")
    if reg["algorithm"] != recipe["algorithm"]:
        raise ValueError(f"inapplicable: {reg['algorithm']} requires its own registered model")
    claims = {r["id"]: r for r in plan["claims"]}
    if set(reg["sides"]) != set(plan["revisions"]) or any(
        s["side"] != name or s["revision"] != plan["revisions"][name] or s["claim"] not in claims
        or s["domain"] != claims[s["claim"]]["domain"] for name, s in reg["sides"].items()
    ):
        raise ValueError("register both Java bindings against their claim domains and revisions")
    return plan, reg, recipe


def work_digest(path):
    files = ["jobs/lean.py","lib/python/lean_kernel.py","lib/python/lean_application.py","lib/lean/Inspect.lean",
             "lib/lean/toolchain.json","lib/lean/foundational-v1.json"]
    if kernel.load(path)["route"]["lean"].get("reuseModel"):
        files.extend(["lib/python/lean_reuse.py","llm-dlc/tools/project_lean.py"])
    return kernel.key([kernel.sha(path), *[kernel.sha(ROOT / p) for p in files]])


def manifest(path, replica=False):
    plan, reg, _ = plan_at(path)
    selection = plan["verificationBatch"]
    label = "replica" if replica else selection["row"]
    out = (path.parent / "runs").relative_to(ROOT)
    command = shlex.join(["python3", "jobs/lean.py", "worker", str(path.relative_to(ROOT)), work_digest(path), label])
    job = {"title": plan["summary"], "description": plan["claims"][0]["statement"] + " Validate each named proposition, its dependencies, the negative control and both original Java bindings.",
           "purpose": "verify", "workload": "generic", "case": plan["entry"],
           "environment": {"network": "none"}, "needs": [{"readiness": reg["readiness"]}],
           "labels": {"capability": ["source:provenance"], "proof-case": [str(path.parent.relative_to(ROOT))]},
           "resources": {"cpus": 1, "memory": "2G", "memoryLimit": "4G", "duration": "3m", "timeout": "10m"},
           "steps": [{"name": "Check the registered model and original deployments", "phase": "proof", "run": command}],
           "outputs": [str(out)]}
    prior = reg.get("reuseModel") or {}
    if prior.get("stage"):
        job["resultInputs"] = [{"job": prior["job"], "canonicalCommit": prior["stage"]["canonicalCommit"],
                                "receiptSha256": prior["collectorSha256"], "review": prior}]
    # A private comparison can name an earlier arm that the watcher collected on another line.
    from records import layout
    missing = {}
    for side in reg["sides"].values():
        for record in side.get("receipts", {}).values():
            if "job" in record and "receiptSha256" in record and not layout.find_result(ROOT, record["job"]):
                if missing.setdefault(record["job"], record["receiptSha256"]) != record["receiptSha256"]:
                    raise ValueError("registered arms disagree about a collector")
    if missing:
        import result_inputs
        for pin in result_inputs.pins(ROOT, missing):
            if pin["receiptSha256"] != missing[pin["job"]]:
                raise ValueError(f"{pin['job']} canonical collector differs from the registered arm")
            job.setdefault("resultInputs", []).append(pin)
    return {"schema": "itl-job-batch/v1", "batch": selection["name"] + ("-replica" if replica else ""),
            "title": plan["summary"], "created": reg.get("registeredAt") or kernel.load(path.with_name("comparison.json"))["submittedAt"], "template": {}, "rows": [{"row": label, "override": job}]}


def worker(path, expected, row):
    from lean_application import apply
    plan, reg, recipe = plan_at(path)
    if work_digest(path) != expected or row not in {plan["verificationBatch"]["row"], "replica"}:
        raise ValueError("job registration or validator differs from the submitted work")
    job = os.environ.get("VERIFY_JOB_ID")
    if not job or Path(job).name != job:
        raise ValueError("run the kernel worker in the jobs pipeline")
    dest = path.parent / "runs" / job
    if dest.exists():
        raise ValueError("use a fresh attempt directory for proof work")
    if reg.get("reuseModel"):
        from lean_reuse import retain
        model = retain(ROOT, recipe, reg["reuseModel"], dest)
    else:
        model = kernel.check(recipe, dest)
    sides = {name: apply(ROOT, recipe, model, s) for name, s in reg["sides"].items()}
    out = {"schema": "lean-application-attempt/v1", "planSha256": kernel.sha(path), "work": expected,
           "job": os.environ.get("VERIFY_JOB_ID"), "attempt": os.environ.get("VERIFY_ATTEMPT_ID"),
           "modelSha256": kernel.sha(dest / "model.json"), "sides": sides}
    if recipe.get("application") == "threeten-floor-mod/v1" and reg["sides"]["fix"].get("divisor") == 86400:
        out["changedBinding"] = apply(ROOT, recipe, model, {**reg["sides"]["fix"], "divisor": 86401})
    (dest / "applications.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    return {"run": model["run"], "checked": sum(r["status"] == "checked" for r in model["declarations"]),
            "declarations": len(model["declarations"]), "sides": {s: r["status"] for s, r in sides.items()}}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    find = sub.add_parser("find")
    find.add_argument("--algorithm")
    find.add_argument("--property", default="")
    sub.add_parser("doctor").add_argument("--installation", type=Path)
    for name in ("plan", "submit", "worker", "show"):
        cmd = sub.add_parser(name)
        cmd.add_argument("path", type=Path)
        if name == "submit":
            cmd.add_argument("--replica", action="store_true")
        if name == "worker":
            cmd.add_argument("expected")
            cmd.add_argument("row")
        if name == "show":
            cmd.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.command == "doctor":
        candidate, tool = kernel.resolve(supplied=args.installation)
        print(tool["version"], candidate, tool["tree"]["sha256"])
        return
    if args.command == "find":
        rows = [dict(path=str(p.relative_to(ROOT)), **{k: r[k] for k in ("id","algorithm","property","parameters")})
                for p in catalog().values() if (r := kernel.load(p))
                and (not args.algorithm or r["algorithm"] == args.algorithm)
                and args.property.casefold() in r["property"].casefold()]
        result = {"recipes": rows, "next": "select a registered recipe" if rows else "continue on the caller's existing proof route"}
    elif args.command == "show":
        from project_lean import reopen, summary
        review = reopen(ROOT, args.path.resolve())
        if not args.json:
            print(summary(review))
            return
        result = review
    elif args.command == "submit":
        import batch
        import pipeline
        result = batch.submit(manifest(args.path.resolve(), args.replica), pipeline)
    elif args.command == "plan":
        _, reg, recipe = plan_at(args.path.resolve())
        result = {"recipe": recipe, "applications": reg["sides"]}
    else:
        result = worker(args.path.resolve(), args.expected, args.row)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError) as exc:
        raise SystemExit(str(exc))
