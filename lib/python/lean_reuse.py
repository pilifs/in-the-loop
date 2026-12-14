"""Reopen a qualified mathematical input without spawning a compiler for another Java binding."""
from pathlib import Path
import json
import os
import shutil

import lean_kernel as kernel
from project_lean import reopen, require


def retain(root, recipe, selection, destination):
    records = root
    if selection.get("stage"):
        records = kernel.inside(root, Path("verification/.state/staged-reviews") / selection["reviewSha256"])
    directory = kernel.inside(records, selection["case"])
    kernel.checked(directory / "review.json",selection["reviewSha256"])
    review = reopen(records, directory)
    matches = [a for a in review["attempts"] if a.get("job") == selection["job"]
               and a.get("collectorSha256") == selection["collectorSha256"]
               and a.get("receipts",{}).get("model",{}).get("sha256") == selection["modelReceiptSha256"]]
    require(len(matches) == 1, "the selected review lacks this validated model attempt")
    attempt = matches[0]
    if selection.get("stage"):
        from project_evidence import JobOutput
        collector = JobOutput(root, selection["job"])
        require(collector.receipt["sourceCommit"] == selection["stage"]["sourceCommit"] == attempt["source"]
                and kernel.immutable.digest(collector.raw) == selection["collectorSha256"],
                "staged model differs from the exported collector")
    model = kernel.load(kernel.inside(directory,attempt["raw"]))
    require(model["run"] == "completed" and model["control"]["status"] == "false proposition rejected"
            and any(d["status"] == "checked" for d in model["declarations"]), "retained attempt has no qualified mathematics")
    pin = kernel.load(kernel.PIN)
    lock = kernel.load(kernel.checked(root/pin["lock"],pin["lockSha256"]))
    tool, = [e for e in lock["entries"] if e["id"] == pin["id"]]
    identity = {"id":pin["id"],"version":pin["version"],"executableSha256":pin["executableSha256"],"tree":tool["tree"]}
    require(model["inputs"] == kernel.ident_inputs(recipe,identity) and model["modelId"] == kernel.key(model["inputs"]),
            "model sources, instantiation, control, compiler, validator or trust policy changed")
    for mod in recipe["modules"]:
        if "source" in mod:
            kernel.checked(kernel.inside(root,mod["source"]),mod["sha256"])
        else:
            for name, digest in mod["generator"]["inputs"].items():
                kernel.checked(kernel.inside(root,name),digest)
    previous = kernel.inside(directory,attempt["raw"]).parent
    destination.mkdir(parents=True, exist_ok=False)
    mathematical = {mod["name"] + ".lean" for mod in recipe["modules"]}
    mathematical.update(p.name for p in previous.glob("query-*.lean"))
    mathematical.update(ref[s]["file"] for ref in model["logs"].values() for s in ("stdout","stderr"))
    for name in mathematical:
        shutil.copyfile(kernel.inside(previous,name),destination/name)
    model = {**model,"job":os.environ["VERIFY_JOB_ID"],"attempt":os.environ["VERIFY_ATTEMPT_ID"],
             "reusedFrom":{**selection,"attempt":attempt["attempt"]},"kernelExecutions":0}
    (destination/"model.json").write_text(json.dumps(model,indent=2,ensure_ascii=False)+"\n")
    return model
