"""Compare each adapted job to the immutable first attempt on the original statement."""
import json

from collect import write
from deployment import HERE, ROOT, sha
from readbacks import values
from report import verified_measure


def comparison(jobs):
    freeze=HERE/"first/measured.json"
    first=json.loads(freeze.read_bytes())
    audit=json.loads((HERE/"readback-audit.json").read_bytes())
    rows=[]
    for group in ("adaptive-conventional","adaptive-stock"):
        arm=group.removeprefix("adaptive-")
        for j in jobs.get(group,[]):
            n=j["position"]
            spec=json.loads((HERE/"tasks"/group/f"{n:02}.json").read_bytes())
            orig=first["positions"][n-1]["arms"][arm]
            if (orig["job"],orig["receipt"],sha(freeze))!=(spec["previousJob"],spec["firstReceipt"],spec["frozenLedgerSha256"]):
                raise ValueError("adaptive receipt lost its first attempt")
            measured=verified_measure(j)
            sidevalues={s:values(o) for s,o in measured.get("sides",{}).items()}
            stable=spec["previousStatementSha256"]==spec["statementSha256"]
            if not stable:raise ValueError("adaptive job changed the question")
            control=audit.get(group,{}).get(str(n),{})
            if n==12 and sidevalues:
                key="loaded_commons_lang3" if arm=="conventional" else "loaded_commons_lang"
                dependency=sidevalues["parent"].get(key)=="3.20.0" and sidevalues["fix"].get(key)=="3.21.0"
            else:dependency=False
            scope=("changed public behavior" if control.get("centralPathReached") else
                   "loaded dependency" if dependency else "no qualifying central readback")
            rows.append({"position":n,"arm":arm,"firstJob":orig["job"],"firstReceipt":orig["receipt"],
                         "firstStop":orig.get("stops"),"change":spec["change"],"statementSha256":spec["statementSha256"],
                         "sameStatement":stable,"sameCallerSource":spec["sourceSha256"]==json.loads((HERE/"tasks"/arm/f"{n:02}.json").read_bytes())["sourceSha256"],
                         "job":j,"status":j["status"],"observations":sidevalues,"control":control,
                         "scope":scope,"countedAfterAdaptation":bool(j["status"]=="passed" and control.get("controlChecked") and (control.get("centralPathReached") or dependency)),
                         "transfer":{1:"A prior Spring setup supplied the same two archive bytes to both arm deployments. This tests artifact recovery across cases.",10:"The explicit-close patch concerns this observer. Transfer to another upstream PR was not tested.",12:"Both independent consumer callers can share the same recovery recipe. The executions remain specific to this PR."}[n]})
    historic=[]
    for case in json.loads((HERE/"first/ordinary.json").read_bytes())["rows"]:
        att=case.get("attempts",[])
        if len(att)<2:continue
        report=json.loads((ROOT/case["report"]).with_suffix(".json").read_bytes())
        historic.append({"position":case["position"],"firstStop":report["attempts"][0].get("blocker"),
                         "attempts":[{"job":a["job"],"status":a["status"],"sourceCommit":a["sourceCommit"],
                                      "wallSeconds":a["wallSeconds"],"collectorSha256":a["receiptSha256"]}
                                     for a in report["attempts"]],"currentPublication":report.get("primaryOutcome")})
    return {"sealedFirstLedger":str(freeze.relative_to(ROOT)),"sealedFirstSha256":sha(freeze),
            "studiedAdaptiveAttempts":rows,"earlierURLWorkflowRetries":historic,
            "heldOriginalEntries":[1,7,10],"scope":"Independent arm repairs have no effect on C's first outcome. The original hold and assessment remain in place."}


if __name__=="__main__":
    write(HERE/"adaptations.json",comparison(json.loads((HERE/"jobs.json").read_bytes())))
