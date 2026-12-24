"""Qualify a new public-comparison job's selector histories using its ordinary collected observations."""
from collections import Counter
import json
from pathlib import Path

from assessment_evidence import original_bytes, primary_outcome
from project_consumer import require, SIDES
from project_evidence import JobOutput, digest, load, registers, within
from project_first_evidence import census, selector_domain
from project_pr import folder
from qualifier_registry import Qualifier


def validate(plan):
    domains = plan.get("finiteDomains",[])
    by_id = {q["id"]:q for q in plan["claims"]}
    require(isinstance(domains,list) and len({d["claim"] for d in domains}) == len(domains),
            "each aggregate finite claim needs one declaration")
    for d in domains:
        ids = [h["question"] for h in d["histories"]]
        require(d["schema"]=="project-finite-domain/v1" and d["claim"] in by_id and
                by_id[d["claim"]].get("control")==d["control"] and d["control"] in by_id
                and by_id[d["control"]]["role"].lower() in ("control","preservation")
                and len(ids)==len(set(ids)) and set(ids)<=by_id.keys() and d["control"] not in ids,
                "register each distinct history, its aggregate claim and a separate unchanged control")
        selector_domain(d["parameter"],d["guard"],[h["selector"] for h in d["histories"]])
        require(type(d.get("deterministic")) is bool and isinstance(d.get("remaining"),dict)
                and all(isinstance(d["remaining"].get(k),list) for k in ("symbolicInputs","schedules","environment")),
                "declare determinism and remaining inputs, schedules and environmental scope")
        require(set(d["prediction"]) == set(SIDES) and all(type(v) is bool for v in d["prediction"].values())
                and set(d["callerClasses"]) == set(SIDES) and all(v.get("PublicCaller.class") for v in d["callerClasses"].values()),
                "register both side predictions and the separately compiled caller identity")
        require(plan.get("route",{}).get("kind")=="public-comparison" and plan["route"].get("runtimeSha256") == d["runtimeSha256"],
                "the aggregate requires the public caller's pinned runtime")


def population(domain, caller, observations, side):
    histories = domain["histories"]
    keys = selector_domain(domain["parameter"],domain["guard"],[h["selector"] for h in histories])
    names = [h["question"] for h in histories]
    require(len(set(names)) == len(names) and domain["control"] not in names,"each selector and its separate control need distinct histories")
    source = {q["id"]:q for q in caller["questions"]}
    deployment = domain["deployment"]
    actual = observations["deployments"][deployment]
    compiled = actual.get("callerClassesBySide",{}).get(side,actual["callerClasses"])
    require(compiled == domain["callerClasses"][side] and compiled.get("PublicCaller.class"),
            f"{side}: the deployed finite caller differs")
    true, false = domain["trueOutcome"],domain["falseOutcome"]
    require(isinstance(true,dict) and true and isinstance(false,dict) and false and true != false,
            "the property needs distinct, nonempty true and false observations")
    argument = domain["selectorArgument"]
    require(type(argument) is int and argument >= 0,"the public call needs its selector argument position")
    selected = {}
    for ident,key in zip(names,keys,strict=True):
        q = source[ident]
        require(q.get("deployment",deployment) == deployment and len(q["args"]) > argument and q["args"][argument] == key,
                f"{ident}: the actual public caller argument or deployment differs from the guard")
        selected[ident] = key
    results = []
    control = []
    for name,run in observations["deployments"].items():
        for row in run["observations"]:
            ident = row["id"]
            if row["side"] != side or (ident not in selected and ident != domain["control"]):
                continue
            require(name == deployment and not row.get("bindingBlocker"),f"{side} {ident}: wrong or unbound deployment")
            if ident == domain["control"]:
                control.append(row["outcome"])
            else:
                require(row["outcome"] in (true,false),f"{ident}: missing registered property observation")
                results.append((selected[ident],row["outcome"] == true))
    c = source[domain["control"]]
    require(c["args"] not in [source[q]["args"] for q in names] and c["expected"].get("parent") == c["expected"].get("fix")
            and c["expected"].get(side) and control == [c["expected"][side]],f"{side}: independent control did not match exactly once")
    counted = census(keys,results)
    return {"status":"complete","population":counted,"count":len(keys),"property":all(r["property"] for r in counted)}


def attach(root,pair,review,view):
    directory = root/folder(pair)
    plan = load(directory/"plan.json")
    questions = {q["id"]:q for q in review["qualifiedQuestions"]}
    claims = {q["id"]:q for q in review["claims"]}
    states = {j["id"]:j.get("result") for j in view["jobs"]}
    recorded = []
    for domain in plan["finiteDomains"]:
        ident = domain["claim"]
        require(domain["schema"] == "project-finite-domain/v1" and claims[ident].get("control") == domain["control"],
                "the original selector domain requires the registered claim and its independent control")
        out = {"claim":ident,"guard":domain["guard"],"remaining":domain["remaining"],"sides":{}}
        if strict := domain.get("strictClaim"):
            require(strict in questions,"the strict checker outcome needs its separately registered claim")
            out["strict"] = {s:{k:v for k,v in claims[strict]["sides"][s].items()
                                if k in ("kind","conclusion","formalConclusion","checkerBlocker","blocker","receipt")} for s in SIDES}
        recorded.append(out)
        for side in SIDES:
            try:
                rows = [claims[key]["sides"][side] for key in [domain["control"],*(r["question"] for r in domain["histories"])]]
                links = {r.get("receipt") for r in rows}
                require(all(r["kind"] == "finite original JVM" for r in rows) and len(links)==1 and None not in links,
                        f"{side}: missing a single receipt for the bound public histories and control")
                loc = Path(links.pop())
                require(len(loc.parts)==3 and loc.parts[0]=="runs" and loc.name=="observations.json","missing ordinary original-JVM receipt")
                job = loc.parts[1]
                collector = JobOutput(root,job,states.get(job))
                require(collector.receipt["status"]=="passed" and collector.receipt.get("fulfillment",{}).get("state")=="fulfilled"
                        and collector.receipt["job"]["spec"].get("case")==pair["entry"],"collect the fulfilled job for this PR assessment")
                source = collector.receipt["sourceCommit"]
                registered = json.loads(original_bytes(root,source,folder(pair)/"plan.json"))
                require(domain in registered.get("finiteDomains",[]) and registered["revisions"]==plan["revisions"],
                        "the producing job did not register this selector domain")
                path = Path(registered["route"]["asset"])/"comparison.json"
                within(root,str(path))
                original = original_bytes(root,source,path)
                observed = json.loads(collector.output(str(folder(pair)/loc)))
                runtime = collector.output(str(folder(pair)/loc.with_name("runtime.json")))
                require(registers(original, observed["comparisonSha256"]) and digest(runtime)==observed["runtimeSha256"]
                        and registered["route"].get("runtimeSha256")==domain["runtimeSha256"],
                        "the caller registration or executed runtime differs")
                value = population(domain,json.loads(original),observed,side)
                value.update(job=job,receipt=str(loc),receiptSha256=digest(collector.raw))
                out["sides"][side] = value
            except (ValueError,KeyError,IndexError,TypeError,OSError) as exc:
                out["sides"][side] = {"status":"incomplete","firstOperation":str(exc)}
        incomplete = next((v["firstOperation"] for v in out["sides"].values() if v["status"] != "complete"),None)
        missing = domain["remaining"]
        stop = incomplete or ("additional registered symbolic inputs or schedules remain" if
                              not domain.get("deterministic") or missing["symbolicInputs"] or missing["schedules"] else None)
        out["firstOperation"] = stop
        q = questions[ident]
        q["firstOperation"] = stop
        if stop:
            q["verdict"] = "open"
            continue
        require(set(domain["prediction"]) == set(SIDES),"register the finite prediction for each side")
        q.update(evidenceClass="complete finite original JVM",expected=domain["prediction"])
        for side,v in out["sides"].items():
            conclusion = "matched" if v["property"] is domain["prediction"][side] else "unexpected difference"
            q["sides"][side] = {"outcome":conclusion,"observed":v["property"],"receipt":v["receipt"]}
            claims[ident]["sides"][side] = {"kind":"complete finite original JVM","conclusion":conclusion,"receipt":v["receipt"],
                 "qualificationSummary":f"Observed all {v['count']} selectors on the registered deployment."}
        q["verdict"] = "established" if all(v["outcome"]=="matched" for v in q["sides"].values()) else "refuted"
    review["finiteDomains"] = recorded
    review["primaryOutcome"] = primary_outcome(review["qualifiedQuestions"],covered="covered")
    review["evidenceClasses"] = dict(Counter(q["evidenceClass"] for q in questions.values()))


def render(domains):
    if not domains:
        return []
    lines = ["## Finite original-JVM domains",""]
    for row in domains:
        lines += [f"**{row['claim']}** · `{row['guard']}`",""]
        for side,v in row["sides"].items():
            text = v.get("firstOperation") or f"{v['count']} selectors observed. The property on the complete guard was {v['property']}."
            lines.append(f"- {side.capitalize()} — {text}" + (f" [JVM receipt]({v['receipt']})" if v.get("receipt") else ""))
        if row.get("firstOperation"):
            lines += ["",f"Remaining obligation — {row['firstOperation']}."]
        if row.get("strict"):
            lines += ["","The separate strict checker grades are " + ", ".join(
                f"{s} `{v.get('formalConclusion',v['conclusion'])}`" for s,v in row["strict"].items())+"."]
        lines.append("")
    return lines


QUALIFIER = Qualifier("finiteDomains",attach,render)
