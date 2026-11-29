"""Select external effects from original bytecode before opening either historical observer or oracle."""
import argparse
import json
import os
from pathlib import Path
import re
import tempfile

from campaign import ROOT
from controls import JDK, shop, shop_deployments
from targets import change_evidence, change_inventory, preservation_boundaries, preservation_experiment, public_comparison


def nominate(files,jdk,owners,entry):
    views={s:preservation_experiment.public_view(cp,[change_inventory.file_digest(p) for p in cp],jdk,owners)
           for s,cp in files.items()}
    found=preservation_boundaries.nominate(views,[entry])
    if len(found)!=1:
        raise ValueError(f"expected a single supported public boundary, got {len(found)} for {entry}")
    return found[0]


def measure(root,fresh):
    folder=next((ROOT/"examples").glob("457-*"))
    runtime=json.loads((folder/"runtime.json").read_bytes())
    cache=(Path.home()/".cache/in-the-loop"/runtime["cache"]).resolve()
    jdk=Path.home()/".sdkman/candidates/java"/runtime["jdk"]
    if change_inventory.file_digest(jdk/"release")!=runtime["jdkReleaseSha256"]:
        raise ValueError("the original MySQL consumer JDK differs")
    cp={s:[Path(f) for f in public_comparison.classpath(cache,runtime,runtime["deployments"]["pins"],pin,root).split(os.pathsep)]
        for s,pin in (("old","parent"),("new","fix"))}
    pkg="org/springframework/jdbc/support/incrementer/"
    owner=pkg+"MySQLMaxValueIncrementer"
    owners={owner,pkg+"AbstractColumnMaxValueIncrementer",pkg+"AbstractDataFieldMaxValueIncrementer"}
    requests={"reservation":nominate(cp,jdk,owners,owner.replace("/",".")+"#nextLongValue()J")}
    variants=shop_deployments(root)
    for name,files in variants.items():
        if name!="base":
            requests[name]=nominate({"old":variants["base"],"new":files},JDK,{"shop/QuotesController"},"shop.QuotesController#quote(JI)J")
    frozen=root/"predictions.json"
    change_evidence.write_json(frozen,requests)
    frozen_hash=change_inventory.file_digest(frozen)
    # Open the independently authored readback only after all three nominations have been frozen.
    report=public_comparison.replay(folder,authored=True) if fresh else json.loads((folder/"observations.json").read_bytes())
    if (report["runtimeSha256"]!=change_inventory.file_digest(folder/"runtime.json") or
            report["comparisonSha256"]!=change_inventory.file_digest(folder/"comparison.json")):
        raise ValueError("deployed MySQL caller differs from its registration")
    database=report["deployments"]["pins"]
    outcomes={}
    for row in database["observations"]:
        text=row["outcome"]["return"]
        fault=re.search(r" fault=(\w+)$",text)[1]
        first=re.search(r" first=(\w+) afterFirst=(\d+)/\[\]",text)
        outcomes.setdefault(row["side"],{})[fault]={"exception":first[1],"committedAfterFirst":int(first[2]),
                                                   "retryAndDurableRows":text.split(" steps=",1)[1].split(" reservations=",1)[0]}
    if len(database["observations"])!=6 or database["mysqlVersion"]!="9.1.0":
        raise ValueError("missing independently observed original database histories")
    for runs in outcomes.values():
        if (runs["restore"]["exception"] != runs["rollback"]["exception"] or
                runs["restore"]["committedAfterFirst"]!=100 or runs["rollback"]["committedAfterFirst"]!=98):
            raise ValueError("separate physical readback disagrees")
    if outcomes["parent"]["none"]!=outcomes["fix"]["none"]:
        raise ValueError("ordinary committed row control changed")
    sends=shop(root,variants)
    if change_inventory.file_digest(frozen)!=frozen_hash:
        raise ValueError("selection changed during independent evaluation")
    return {"policy":preservation_boundaries.POLICY,"frozenSha256":frozen_hash,"nominations":requests,
            "reservation":{"historySource":"fresh original sidecar" if fresh else "committed original measurements",
                           "imageVersion":database["mysqlVersion"],"outcomes":outcomes,
                           "receipt":change_inventory.file_digest(folder/"observations.json")},
            "shop":sends,"falseFindingsOnOrdinaryControls":0}


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--replay",action="store_true")
    ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="external-readbacks-") as tmp:
        change_evidence.write_json(args.output,measure(Path(tmp),args.replay))
