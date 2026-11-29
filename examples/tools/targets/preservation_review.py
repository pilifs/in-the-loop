"""Project preservation questions, observations and remaining bytecode from an application change plan."""
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path

from targets import change_evidence
from targets.change_inventory import digest

DECIDED = {"established", "refuted"}
SIDES = ("old", "new")


def key(kind, *identity):
    return kind + "-" + digest(identity)[:24]


def read_receipt(root, ref):
    if not root or not ref or not ref.get("path"):
        return None
    file = (root / ref["path"]).resolve()
    if not file.is_relative_to(root.resolve()):
        return None
    try:
        data = file.read_bytes()
        if hashlib.sha256(data).hexdigest() == ref["sha256"]:
            return json.loads(data)
    except (OSError, KeyError, ValueError):
        pass
    return None


def production(plan):
    return {s: plan.get("launches", {}).get(s, {}).get("production", {}) for s in SIDES}


def deployment_pair(plan, inventory):
    launches = production(plan)
    if all(launches.values()):
        return key("pair", [(s, launch.get("key") or digest(launch)) for s, launch in launches.items()])
    # A ranking saved before launch keys existed is identifiable only within its recorded artifacts.
    return key("saved", plan.get("change"), inventory.get("changedDefinitions"), plan.get("measurementSha256"))


def raw_claims(plan):
    if plan.get("schema") == "wire-change-evaluation/v1":
        scenarios = {r["scenario"]: r for r in plan["matrix"]}
        baseline = scenarios["cold"]
        for row in plan["claims"]:
            outcome = baseline["outcomes"][row["id"]]
            if row["claimKey"] != outcome["claimKey"]:
                raise ValueError("matrix outcome belongs to a different registered claim")
            yield {**row, **outcome, "children": outcome["observations"], "receipt": plan["receipts"][row["id"]]}, "cold"
        for label, scenario in scenarios.items():
            if label.endswith("provider first"):
                for name, outcome in scenario["outcomes"].items():
                    yield {**outcome, "id": name, "cohort": "control", "children": outcome["observations"],
                           "source": "independent clean recomputation" if scenario.get("cleanEquivalent") else None,
                           "status": outcome["status"] if scenario.get("cleanEquivalent") else "open"}, label
        return
    for row in plan.get("claims", []):
        yield row, row["id"].split("/", 1)[0] if "entryInventory" in plan else "supplied deployments"
    binary = plan.get("deploymentQuestions", {}).get("originalBinary")
    if isinstance(binary, dict):
        for row in binary.get("claims", []):
            yield row, "old binary on new runtime"


def claim_record(node, profile, pair, state, root, measurement):
    scope = node.get("scope")
    observation = node.get("statement") or (scope.get("acceptance") if isinstance(scope, dict) else None)
    name = node["id"]
    cohort = node.get("cohort", "registered")
    children = node.get("children", [])
    witness = next((r for r in children if r.get("status") == "refuted" or r.get("comparison") == "different"), None)
    status = node.get("status", "open")
    blocker = node.get("firstOpenDependency")
    receipt = node.get("receipt")
    evidence = read_receipt(root, receipt)
    if receipt and root and evidence is None:
        status, blocker = "blocked", "restore the original receipt with its recorded SHA-256"
    elif node.get("vacuous") is True:
        status, blocker = "open", "the registered preservation domain is vacuous"
    elif evidence and evidence.get("entry") and evidence["entry"] != node.get("entry"):
        status, blocker = "blocked", "the receipt belongs to another public entry"
    elif measurement and root and not measurement.get("verified"):
        status, blocker = "blocked", "restore the original workflow measurement with its recorded SHA-256"
    elif status == "open":
        if state in ("planned", "running") and blocker == "original caller executions":
            status = "pending"
        elif blocker is not None:
            status = "blocked"
    source = node.get("intentSource") or {"kind": "selected claim" if cohort == "registered" else
                                          "inferred default" if cohort == "additional" else "control",
                                          "record": node.get("claimFile") or node.get("claimKey") or name}
    record = {"id": key("claim", pair, profile, name, node.get("claimKey")), "name": name, "cohort": cohort,
              "profile": profile, "source": source, "entry": node.get("entry"), "pair": pair,
              "claimKey": node.get("claimKey"), "executionKey": node.get("executionKey"),
              "domain": node.get("domain", scope), "assumptions": node.get("assumptions"),
              "observation": observation, "comparison": node.get("rule") or node.get("intent"),
              "allowedDifference": node.get("intent"), "status": status, "recordedStatus": node.get("status"),
              "evidence": receipt or measurement or node.get("attempt") or node.get("source"),
              "witness": witness if status == "refuted" else None, "firstBlocker": blocker,
              "observations": children}
    if node.get("supersedes"):
        record["supersedes"] = node["supersedes"]
    extras = []
    for reference in node.get("corroboration", []):
        original = read_receipt(root,reference["receipt"])
        if original:
            conclusion = original.get("conclusion",{})
            frozen = original.get("claim",{})
            if (conclusion.get("status")=="established" and conclusion.get("vacuous") is False and
                    frozen.get("id")==reference["sourceClaim"] and frozen.get("statement",{}).get("gaps")=="strict"):
                extras.append({**reference,"quantifier":"bounded proof on its recorded original deployment"})
    if extras:
        record["corroboration"] = extras
    if not record["evidence"] and status == "refuted":
        record["evidence"] = {"executionKey": node.get("executionKey"), "source": node.get("source")}
    return record, evidence


def public_entries(plan, inventory, claims):
    entries = {}
    for row in plan.get("entryInventory", []):
        entries[row["id"]] = {"entry": row["id"], "workflows": row["workflows"], "selected": bool(row["workflows"]),
                              "reason": row.get("disposition")}
    for row in inventory.get("candidates", []):
        linked = [c["id"] for c in claims if c["entry"] == row["entry"]]
        entries[row["entry"]] = {"entry": row["entry"], "workflows": linked, "selected": bool(linked),
                                 "reason": row.get("reason") or ("public workflow" if linked else
                                                                  "choose a public receiver, input and readback")}
    return list(entries.values())


def method_inventory(plan, inventory, pair, claims, ties, hits):
    definitions = inventory.get("changedDefinitions")
    unknown = {k: inventory[k] for k in ("unknownEdges", "truncated", "discoveryMisses","unreadable","firstBlocker") if inventory.get(k)}
    launches = production(plan)
    partial = [inventory["scopeLimit"]] if inventory.get("scopeLimit") else []
    unknown_order = False
    for side, launch in launches.items():
        if launch and (launch.get("layoutKnown") is False or launch.get("manifestClassPath", {}).get("unresolved")):
            partial.append(f"{side} has an unresolved deployment layout")
            unresolved = launch.get("manifestClassPath",{}).get("unresolved",[])
            unknown_order |= launch.get("layoutKnown") is False or any(
                "order is unknown" in str(issue) for issue in unresolved)
    if not all(launches.values()):
        partial.append("the saved record lacks the full ordered deployment identities")
    if inventory.get("unreadable") or inventory.get("coverage", {}).get("unreadable"):
        partial.append("some deployment inputs were unreadable")
    rows = {}
    candidates = {r["entry"]: r for r in inventory.get("candidates", [])}
    static = defaultdict(set)
    for c in claims:
        if c["profile"] == "old binary on new runtime" or (c["cohort"] == "control" and c["profile"].endswith("provider first")):
            continue
        for side in candidates.get(c["entry"], {}).get("sides", {}).values():
            for target in side.get("chain", []) + side.get("changedBoundaryCalls", []):
                static[target].add(c["id"])
        if c["entry"]:
            static[c["entry"]].add(c["id"])
    by_name = {c["name"]:c["id"] for c in claims if c.get("name") and c["profile"]=="supplied deployments"}
    for invalidated in plan.get("impact",{}).get("claims",[]):
        if invalidated.get("status")!="invalidated" or invalidated["id"] not in by_name:
            continue
        for difference in invalidated.get("changes",[]):
            kind, _, target = difference["part"].partition(" ")
            if kind=="method" and "(" in target:
                declared, descriptor = target.split("(",1)
                owner, _, method = declared.rpartition(".")
                static[owner.replace("/",".")+"#"+method+"("+descriptor].add(by_name[invalidated["id"]])
    physical, moved = [], []
    for definition in definitions or []:
        owner = definition["owner"]
        if definition.get("providerMoved"):
            moved.append(owner)
        for shadow in definition.get("otherPhysicalChanges", []):
            physical.append({"owner": owner, **shadow})
        for member in definition["selectors"]:
            entry = member["entry"]
            identity = key("method", pair, entry)
            if identity in rows:
                raise ValueError(f"duplicate localized method {entry}")
            sides = {}
            for side, fp in member["sides"].items():
                origin = next((r for r in definition[side] if r.get("selected") is True), None)
                client = launches[side].get("clientIndex")
                sides[side] = {**fp, "origin": origin, "role": ("unknown" if client is None or not origin else
                               "application" if client == origin["index"] else "dependency")}
            checked = [c for c in ties.get(entry, []) if not c.get("classSha256") or all(
                v.get("origin") and c["classSha256"].get(s) == v["origin"]["classSha256"] for s,v in sides.items())]
            rows[identity] = {"id": identity, "entry": entry, "owner": owner, "change": member["change"],
                              "sides": sides, "staticClaims": sorted(static[entry]), "bodyHits": hits.get(entry, {}),
                              "checks": checked, "remaining": "other observations, inputs and histories outside these checks"}
    questions = {c["id"]:c for c in claims}
    for row in rows.values():
        roles = list(dict.fromkeys(row["sides"][s]["role"] for s in SIDES if s in row["sides"]))
        row["role"] = " to ".join(roles) or "unknown"
        fields = []
        for check in row["checks"]:
            source = questions.get(check["claim"],{})
            check.setdefault("scope",{"domain":source.get("domain"),"assumptions":source.get("assumptions"),"pair":pair})
            observed=check["observation"]
            fields.extend(observed if isinstance(observed,list) else [observed])
        rendered=" ".join(str(f).lower() for f in fields)
        missing = []
        if "[" in row["entry"].partition("(")[2].partition(")")[0] and not any(f in rendered for f in ("root","destination","post-state","bytes")):
            missing.append("post-state of the caller-owned array arguments")
        if "Ljava/util/function/" in row["entry"] or "callback" in rendered:
            missing += [f for f in ("callback count","callback order","callback arguments") if f not in rendered]
        row["openObservations"] = missing
        if missing:
            row["remaining"] = ", ".join(missing) + ", plus inputs and histories outside the recorded scopes"
    if unknown_order:
        # A ranking under one hypothetical winner order cannot supply a qualified denominator.
        unknown["underAssumedOrder"] = {"localizedCandidates":len(rows),"why":"effective providers have not been established"}
        rows = {}
        definitions = None
    residual = [r for r in rows.values() if not r["checks"]]
    with_links = sum(bool(r["staticClaims"] or r["bodyHits"]) for r in residual)
    report = {"status": "unavailable" if definitions is None else "partial" if partial or inventory.get("classLevelCandidates") else "complete",
            "scope": pair, "methods": list(rows.values()),
            "byRole":dict(Counter(r["role"] for r in rows.values())) if definitions is not None else None, "localized": len(rows) if definitions is not None else None,
            "unexamined": len(residual) if definitions is not None else None,
            "onlyStaticOrExecuted": with_links if definitions is not None else None,
            "noEvidence": len(residual)-with_links if definitions is not None else None,
            "changedClasses": inventory.get("changedClasses"), "uncertainClasses": inventory.get("classLevelCandidates"),
            "changedResources": inventory.get("changedResources"), "providerMoves": moved if definitions is not None else None,
            "otherPhysicalChanges": physical if definitions is not None else None, "unknown": unknown, "limitations": partial}
    if unknown_order:
        for field in ("changedClasses", "uncertainClasses", "changedResources"):
            report[field] = None
    if definitions is not None and inventory.get("methodSizeUnit") == "decoded JVM instructions":
        totals = {}
        for side in SIDES:
            absent = "added" if side == "old" else "removed"
            counts = [r["sides"].get(side, {}).get("instructions") for r in residual if r["change"] != absent]
            totals[side] = sum(counts) if all(type(n) is int and n >= 0 for n in counts) else None
        report["unexaminedBodyInstructions"] = totals
    return report


def receipt_links(plan, node, claim, evidence, hits, ties):
    if evidence and evidence.get("schema") == "preservation-experiment/v1" and node.get("preservationSpecification"):
        from targets import preservation_experiment, preservation_scope
        basis = evidence["basis"]
        reason = None
        if (evidence["identity"] != digest(basis) or basis["entry"] != claim["entry"] or
                evidence["columns"] != basis["columns"] or evidence["sha256"] != digest(evidence["measurements"]) or
                node.get("executionKey") != evidence["identity"]):
            reason = "the receipt identity or observation schema differs from the requested measurement"
        launches = production(plan)
        for side, launch in launches.items():
            if ([r["sha256"] for r in launch.get("classpath", [])] != basis["providers"][side] or
                    launch.get("jdk") != basis["jdks"][side]):
                reason = "the receipt names another effective deployment"
            if launch.get("layoutKnown") is False or launch.get("manifestClassPath", {}).get("unresolved"):
                reason = "the effective provider order or deployment layout is unresolved"
        spec = node["preservationSpecification"]
        if reason is None:
            try:
                score, = preservation_experiment.assess(evidence["columns"], evidence["measurements"], [spec], evidence["identity"])
                owner = basis["entry"].split("#", 1)[0].replace(".", "/")
                definition = next((d for d in plan.get("inventory", {}).get("changedDefinitions", [])
                                   if d["owner"] == owner), {})
                for side, launch in launches.items():
                    measured = evidence["measurements"][side]
                    identities = sorted(digest(row[0]) for row in measured["rows"])
                    if digest(identities) != basis["inputIdentities"] or len(identities) != basis["domain"]["size"]:
                        raise ValueError("the receipt omits or substitutes a registered input history")
                    context = basis.get("context")
                    if isinstance(context, dict) and side in context and context[side] != launch.get("key"):
                        raise ValueError("the receipt names another original launch")
                    origin = next((r for r in definition.get(side, []) if r.get("selected")), None)
                    if (measured["providerSha256"] not in basis["providers"][side] or origin and
                            (origin["classSha256"], origin["artifactSha256"]) !=
                            (measured["classSha256"], measured["providerSha256"])):
                        raise ValueError("the measured class differs from the effective provider")
                actual = preservation_experiment.statement(evidence,spec)
                decision = preservation_scope.qualify(node.get("preservationContract",actual),actual,score["status"],
                    evidence=node["receipt"],vacuity="non-vacuous" if score["inputs"] else "vacuous",
                    witness=next(iter(score["witnesses"]),None))
                question = preservation_experiment.question_key(basis["entry"],basis["domain"],spec)
                if (score["id"] != node.get("assessmentKey",claim["claimKey"]) or
                        "assessmentKey" in node and question != claim["claimKey"] or
                        decision["status"] != claim["status"] or decision["firstBlocker"]):
                    reason = decision["firstBlocker"] or "the statement or score differs from the retained original observations"
            except (ValueError, KeyError, TypeError) as error:
                reason = str(error)
        if reason is not None:
            claim.update(status="blocked",firstBlocker=reason,witness=None)
        elif claim["status"] in DECIDED:
            if score["witnesses"]:
                first = score["witnesses"][0]
                claim["witness"] = {"arguments":first["input"], "old":first["old"], "new":first["new"],
                                    "status":"refuted", "classification":first["classification"]}
            ties.setdefault(basis["entry"], []).append({"claim":claim["id"],"observation":score["fields"],
                "tie":"witnessed operation with validated readback","status":score["status"],"inputs":score["inputs"],
                "classSha256":{s:evidence["measurements"][s]["classSha256"] for s in SIDES}, "receipt":node["receipt"]})
        return
    if not evidence or evidence.get("entry") != claim["entry"]:
        return
    entry = claim["entry"]
    checked = defaultdict(dict)
    for side in SIDES:
        deployed = evidence.get("sides", {}).get(side, {})
        ref = node.get("entryBindings", {}).get(side)
        binding = plan.get("entryBindings", {}).get(ref, {})
        if (not ref or ref != deployed.get("entryBinding") or digest(binding) != ref
                or binding.get("status") != "bound" or not deployed.get("classpath")):
            continue
        for trial in deployed.get("trials", []):
            executions = trial.get("changedBodyChains", [])
            if len(executions) == 2 and trial.get("qualifiedMethodEntries") == 2:
                common = set(tuple(c) for c in executions[0]) & set(tuple(c) for c in executions[1])
                for chain in common:
                    for target in chain:
                        hits.setdefault(target, {}).setdefault(side, set()).add(claim["id"])
            if claim["status"] not in DECIDED or node.get("observerProvenance", {}).get("kind") != "generated":
                continue
            value = change_evidence.outcome(trial, deployed.get("resolvedEntry", entry),
                                            change_evidence.entry_artifact(deployed), require_projection=True)
            if value is None:
                continue
            calls = {inv["dispatchedTo"] for inv in trial["entryInvocations"]}
            for target in calls if len(calls) == 1 else ():
                checked[target].setdefault(side, set()).add(trial["input"])
    for target, sides in checked.items():
        paired = sorted(sides.get("old", set()) & sides.get("new", set()))
        if paired:
            ties.setdefault(target, []).append({"claim": claim["id"], "observation": claim["observation"],
                                                "inputs": paired, "tie": "witnessed operation with validated readback",
                                                "status": claim["status"], "receipt": node["receipt"]})


def assessment_review(assessment, root):
    from targets import preservation_scope
    ref = assessment.get("sourceReport") or {}
    source = None
    if root and ref.get("path") and not Path(ref["path"]).is_absolute():
        # assess-fields permits a separate output directory. Raw receipts stay inside the source plan's tree.
        path = (root / ref["path"]).resolve()
        source = read_receipt(path.parent, {**ref, "path":path.name})
    measurement = assessment["measurement"]
    blocker = None
    if not isinstance(source, dict) or source.get("schema") != "java-change-plan/v1":
        blocker = "restore the original application plan with its recorded SHA-256"
        nodes = [{"id":r.get("name", r["id"]), "claimKey":r["id"], "cohort":r.get("cohort", "additional"),
                  "statement":r["fields"], "status":"open", "firstOpenDependency":blocker,
                  "executionKey":measurement, "preservationSpecification":r} for r in assessment["prior"]]
        view = project({"schema":"java-change-plan/v1", "change":"Saved field assessment", "claims":nodes})
    else:
        view = project(source, path.parent)
        nodes = [n for n in source["claims"] if n.get("executionKey") == measurement]
        try:
            computed = preservation_scope.assess_plan(source, path.parent, measurement, assessment["decisions"], review=view)
            if digest(computed) != digest({k:assessment.get(k) for k in computed}):
                blocker = "the saved decision or verdict differs from rescoring the original observations"
        except (KeyError, TypeError, ValueError) as error:
            blocker = str(error)
        # The watcher resolves these links from the assessment's directory, including for unrelated source claims.
        def relocate(receipt):
            if isinstance(receipt, dict) and receipt.get("path"):
                return {**receipt, "path":os.path.relpath(path.parent / receipt["path"], root)}
            return receipt
        for claim in view["claims"]:
            claim["evidence"] = relocate(claim.get("evidence"))
            if "checkerOutput" in claim:
                claim["checkerOutput"] = relocate(claim["checkerOutput"])
            for proof in claim.get("corroboration", []):
                proof["receipt"] = relocate(proof["receipt"])
        for method in view["bytecode"]["methods"]:
            for check in method["checks"]:
                if "receipt" in check:
                    check["receipt"] = relocate(check["receipt"])

    originals = {c["name"]: c for c in view["claims"] if c.get("executionKey") == measurement}
    reviewed = {r["prior"]: r for r in assessment["claims"] if r.get("prior")} if not blocker else {}
    for node in nodes:
        spec = node.get("preservationSpecification") or {}
        decisions = [d for d in assessment["decisions"] if d.get("field") in spec.get("fields", [])]
        if not decisions or spec.get("relation", "equal") != "equal":
            continue
        original = originals[node["id"]]
        result = reviewed.get(node.get("assessmentKey", node["claimKey"]), {})
        witnesses = [{"arguments":w["input"], "field":w["field"], "old":w["old"], "new":w["new"],
                      "expected":w["expected"], "status":"refuted"} for w in result.get("witnesses", [])]
        status = "blocked" if blocker else result["status"]
        row = {**original, "id":key("assessment", assessment["id"], original["id"]), "cohort":"reviewed",
               "name":"reviewed "+original["name"], "originalClaim":original["id"], "recordedStatus":status,
               "status":status, "comparison":"equal except for the exact approved values",
               "allowedDifference":{"fieldChanges":decisions}, "source":{"kind":"user decision", "record":decisions},
               "observations":witnesses, "witness":next(iter(witnesses), None),
               "firstBlocker":blocker or ("all measured fields in this projection were approved" if status=="vacuous" else None)}
        row.pop("corroboration", None)
        view["claims"].append(row)
    if blocker:
        view["assessmentBlocker"] = blocker
    view["sourceReport"] = ref
    return view


def project(plan, root=None):
    if plan.get("schema") == "preservation-assessment/v1":
        return assessment_review(plan, root)
    if plan.get("schema") == "prove-plan/v1":
        staged = []
        for example in plan["examples"]:
            for r in example.get("preservationObligations", []):
                question = {k:v for k,v in r.items() if k not in ("firstBlocker", "supersedes")}
                staged.append({"id":example["id"]+"/"+r["id"], "claimKey":digest([example["id"],question]),
                    "entry":r["entry"],"statement":r["observation"],"domain":{"inputs":r["domain"],"history":r.get("history"),
                    "revisions":r["revisions"]},"assumptions":r.get("assumptions"),"intent":r.get("allowedDifference"),
                    "rule":r["comparison"],"intentSource":r["source"],"status":"open","firstOpenDependency":
                    r.get("firstBlocker") or "original caller executions",
                    "cohort":"registered" if r["source"]["kind"]=="selected claim" else "additional",
                    "supersedes":r.get("supersedes")})
        result = project({"schema":"java-change-plan/v1","change":plan.get("request"),"claims":staged,"executionState":"planned"})
        result["historicalBoundaries"] = {e["id"]:e["boundary"] for e in plan["examples"] if e.get("boundary")}
        return result
    inventory = plan.get("inventory", {})
    if plan.get("schema") not in ("java-change-plan/v1", "wire-change-evaluation/v1") and "changedDefinitions" not in inventory:
        raise ValueError("unrecognized preservation input")
    pair = deployment_pair(plan, inventory)
    measurement = None
    if plan.get("measurementSha256"):
        measurement = {"sha256": plan["measurementSha256"]}
        if root:
            # Historical plans name the digest alone. Find the sibling receipt by its bytes.
            for p in sorted(root.glob("*-cost.json")):
                if hashlib.sha256(p.read_bytes()).hexdigest() == measurement["sha256"]:
                    measurement.update(path=p.name, verified=True)
                    break
    claims, hits, ties = [], {}, {}
    for node, profile in raw_claims(plan):
        claim, evidence = claim_record(node, profile, pair, plan.get("executionState"), root, measurement)
        claims.append(claim)
        if profile == "supplied deployments":
            receipt_links(plan, node, claim, evidence, hits, ties)
    outcomes = defaultdict(list)
    for ref in plan.get("preservationProofs", []):
        from targets import preservation_routes
        checked = preservation_routes.bound_result(plan, ref, root)
        source = checked.get("claim", {})
        entry = checked.get("entry", ref.get("path"))
        row = {"id":key("proof",pair,ref), "name":source.get("property") or entry,"entry":entry,"pair":pair,
               "profile":"direct checker target", "cohort":"additional","source":{"kind":"selected claim","record":ref},
               "domain":checked.get("actual",{}).get("statement",{}).get("domain"),"observation":source.get("observations"),
               "comparison":checked.get("request"),"allowedDifference":source.get("allowedChange"),
               "status":checked["status"],"evidence":ref,"firstBlocker":checked.get("firstBlocker"),
               "witness":None,"observations":[],"proof":checked.get("actual")}
        actual = checked.get("actual") or {}
        witness = actual.get("witness")
        if checked.get("evidence"):
            row["checkerOutput"] = checked["evidence"]
        if checked["status"] == "refuted" and isinstance(witness, dict):
            row["witness"] = {"arguments":witness.get("input") or witness.get("inputs"), "old":witness.get("before"),
                              "new":witness.get("after"), "replay":actual.get("replay")}
        claims.append(row)
        if checked["status"] in DECIDED:
            outcomes[checked["matchedStatement"]].append({"claim":row["id"],"status":row["status"]})
            ties.setdefault(entry,[]).append({"claim":row["id"],"status":row["status"],"observation":row["observation"],
                                               "tie":"direct checker target","receipt":ref})
    hits = {entry: {s: sorted(ids) for s, ids in sides.items()} for entry, sides in hits.items()}
    entries = public_entries(plan, inventory, claims)
    obligations = []
    framework = inventory.get("applicationEntries", {})
    for record in plan.get("obligations", framework.get("obligations", [])):
        item = record["obligation"]
        obligations.append({"id": key("framework", pair, item), "source": "framework comparator",
                            "pair": pair, "entry": item["entry"], "observation": item["observation"],
                            "declaration": item["change"], "status": "open", "domain": None, "evidence": None,
                            "firstBlocker": item.get("needs") or record.get("reason"), "comparison": "compare public behavior"})
    by_entry = defaultdict(list)
    for obligation in obligations:
        by_entry[obligation["entry"]].append(obligation["id"])
    for public in entries:
        public["openFrameworkObligations"] = by_entry[public["entry"]]
        public["status"] = ("not selected" if not public["selected"] else "open" if public["openFrameworkObligations"] else
                            "in scope")
    for row in entries:
        row["id"] = key("entry", pair, row["entry"])
    return {"schema": "preservation-review/v1", "change": plan.get("change"), "pair": pair,
            "phase": plan.get("executionState", "saved"), "claims": claims, "frameworkObligations": obligations,
            "entries": entries, "rankedEntries": inventory.get("candidateCount", len(entries)),
            "candidates":plan.get("preservationCandidates"),
            "disputes":[{"statement":statement,"checks":items,"status":"disputed",
                         "next":"adjudicate the witness on the original deployment"}
                        for statement,items in outcomes.items() if len({r["status"] for r in items})>1],
            "bytecode": method_inventory(plan, inventory, pair, claims, ties, hits)}


def groups(rows, field):
    return ", ".join(f"{n} {k}" for k, n in sorted(Counter(r[field] for r in rows).items()))


def display(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True)


def render(review, *, details=True, source=None, evidence_base=None):
    claims, entries, obligations, inv = (review[k] for k in ("claims", "entries", "frameworkObligations", "bytecode"))
    def link(label, anchor):
        if not (label.startswith("`") and label.endswith("`")):
            label = label.translate(str.maketrans({c:"\\" + c for c in "\\[]<>`"}))
        target = f"<{source}#{anchor}>" if source else f"#{anchor}"
        return f"[{label}]({target})"
    def evidence_path(path):
        return str(Path(evidence_base) / path) if evidence_base else path
    lines = ["## Preservation review", ""]
    for cohort in ("registered", "additional", "control", "reviewed"):
        selected = [c for c in claims if c["cohort"] == cohort]
        if selected:
            lines.append(f"- {cohort.capitalize()} checks {link(groups(selected,'status'), selected[0]['id'])}.")
    profiles = sorted({c["profile"] for c in claims if c["cohort"] == "registered"})
    if len(profiles) > 1:
        for profile in profiles:
            members = [c for c in claims if c["profile"] == profile and c["cohort"] == "registered"]
            lines.append(f"- {profile}: {link(groups(members, 'status'), members[0]['id'])}.")
    for c in claims:
        if c["profile"].endswith("provider first") and c["cohort"] == "control" and any(
            other["name"] == c["name"] and other["cohort"] == "additional" and other["status"] == "refuted" for other in claims
        ):
            lines.append(f"- {c['profile']} control {link(c['name'], c['id'])} {c['status']} "
                         f"on {len(c['observations'])} inputs.")
    approved = [c for c in claims if isinstance(c["allowedDifference"], dict) and
                (c["allowedDifference"].get("allowedChanges") or c["allowedDifference"].get("fieldChanges"))]
    lines.append("- Allowed differences " + (", ".join(link(c["name"], c["id"]) for c in approved) if approved else
                                              "none recorded explicitly") + ".")
    for c in approved:
        lines.append(f"  {link(c['name'],c['id'])} applies {display(c['allowedDifference'])}. Source {display(c['source'])}.")
    if review.get("assessmentBlocker"):
        lines.append(f"- The field decision is blocked. {review['assessmentBlocker']}.")
    if review.get("sourceReport", {}).get("path"):
        lines.append(f"- [Original application plan](<{evidence_path(review['sourceReport']['path'])}>).")
    for example, boundary in review.get("historicalBoundaries",{}).items():
        lines.append(f"- Recorded boundary for example {example}: {boundary}")
    first = next((c for c in claims if c["cohort"] == "registered" and c["status"] == "established"), None)
    if first:
        lines.append(f"- Established {link(first['name'], first['id'])}. {first['observation'] or ''}")
        if first.get("corroboration"):
            lines.append(f"- Strict bounded proofs {link(str(len(first['corroboration']))+' established',first['id'])} on their recorded deployments.")
    for c in claims:
        if c["status"] == "refuted" and c["cohort"] != "control":
            w = c["witness"]
            detail = (f" Input {display(w.get('arguments'))} gave {display(w.get('old'))} on the parent and "
                      f"{display(w.get('new'))} on the landing runtime.") if w else ""
            classification = w.get("classification") if w else None
            lines.append(f"- Refuted {link(c['name'], c['id'])}.{detail}" + (f" Classification: {classification}." if classification else ""))
    if obligations:
        lines.append(f"- Framework declarations {link(groups(obligations,'declaration'), 'framework')}. "
                     f"Behavioral obligations {link(groups(obligations,'status'), 'framework')}.")
    if entries:
        n = sum(e["selected"] for e in entries)
        lines.append(f"- Public entries {link(f'{n} of {len(entries)} in scope', 'entries')}, "
                     f"{link(str(len(entries)-n) + ' outside', 'entries')}.")
    if review["rankedEntries"] is not None and review["rankedEntries"] > len(entries):
        lines.append(f"- The entry list retained {len(entries)} rows from {review['rankedEntries']} ranked candidates.")
    if inv["localized"] is None:
        lines.append("- Changed-method denominator **unavailable from this run**.")
        if inv["unknown"].get("firstBlocker"):
            lines.append(f"- First inventory blocker: {inv['unknown']['firstBlocker']}.")
        if inv["unknown"].get("underAssumedOrder"):
            lines.append("- Establish the effective provider order to localize the changed methods.")

    else:
        lines.append(f"- {link(str(inv['unexamined'])+' of '+str(inv['localized'])+' localized changed methods', 'bytecode')} "
                     f"have no qualified check tied to an observable ({inv['status']}). "
                     f"{inv['onlyStaticOrExecuted']} have static or execution evidence only, {inv['noEvidence']} have none.")
        if inv.get("byRole"):
            lines.append("- Localized methods by provider " + link(", ".join(f"{count} {role}" for role,count in sorted(inv["byRole"].items())),"bytecode") + ".")
        sizes = inv.get("unexaminedBodyInstructions")
        if sizes:
            counts = ", ".join(f"{side} {n if n is not None else 'unavailable'}" for side,n in sizes.items())
            lines.append(f"- The unchecked method bodies contain {link(counts, 'bytecode')} decoded JVM instructions.")
    physical_groups = (("changedClasses", "Effective changed classes"), ("uncertainClasses", "Class-level uncertainties"),
                       ("changedResources", "Changed resources"), ("providerMoves", "Provider moves"),
                       ("otherPhysicalChanges", "Other physical changes"))
    units = [link(f"{len(inv[field])} {title.lower()}", field) for field,title in physical_groups if inv[field] is not None]
    if units:
        lines.append("- " + ", ".join([*units, f"{review['rankedEntries']} ranked entries"]) + ".")
    for disputed in review.get("disputes",[]):
        lines.append("- Disputed checker outcomes. " + ", ".join(link(r["status"],r["claim"]) for r in disputed["checks"]) +
                     ". Adjudicate the witness on the original deployment.")
    first_open = next((r for r in obligations if r["firstBlocker"]), None)
    missing = next((e for e in entries if not e["selected"]), None)
    if entries and obligations:
        affected = sum(bool(e["openFrameworkObligations"]) for e in entries)
        lines.append(f"- {link(str(affected)+' public entries', 'entries')} have open framework observations across "
                     f"{link(str(len(obligations))+' obligations', 'framework')}.")
    if first_open:
        lines.append(f"- First missing observation {link(first_open['entry']+' '+first_open['observation'],first_open['id'])}. {first_open['firstBlocker']}.")
        lines.append("  A caller can observe this independently of startup. Start with one admitted request and compare this field on both deployments.")
    elif missing:
        lines.append(f"- First missing public check {link(missing['entry'], missing['id'])}. {missing['reason']}.")
    else:
        uncovered = next((r for r in inv["methods"] if not r["checks"] or r["openObservations"]), None)
        if uncovered:
            field = next(iter(uncovered["openObservations"]), "a named caller observation")
            method_link = link(f"`{uncovered['entry']}`", uncovered['id'])
            lines.append(f"- The first missing observation for {method_link} is {field}. "
                         "Record that field on the original receiver or arguments on both deployments.")
    nominations = review.get("candidates") or {}
    if nominations:
        selected = [r for r in nominations["candidates"] if r["selected"]]
        deferred = len(nominations["candidates"]) - len(selected)
        lines.append(f"- Additional observations {link(str(len(selected))+' selected', 'candidates')} and {deferred} deferred. "
                     f"The default allowance is {nominations['budget']}.")
    if not details:
        return "\n".join(lines)
    for title, anchor, rows in (("Claims and observations", "claims", claims), ("Public entries", "entries", entries),
                                ("Framework obligations", "framework", obligations), ("Changed bytecode", "bytecode", inv["methods"]),
                                ("Additional candidates", "candidates", nominations.get("candidates", []))):
        lines += ["", f'<a id="{anchor}"></a>', f"### {title}", ""]
        if anchor == "bytecode" and inv["localized"] is not None and "unexaminedBodyInstructions" not in inv:
            lines.extend(["Instruction counts are unavailable from this inventory.", ""])
        for row in rows:
            label = row.get("name") or row.get("entry") or row.get("observation")
            lines.append(f'<a id="{row["id"]}"></a>')
            if anchor == "bytecode":
                origins = []
                for side, member in row["sides"].items():
                    origin = member.get("origin") or {}
                    provider = Path(origin.get("provider") or "").name
                    location = f" in slot {origin['index']}" if "index" in origin else ""
                    if provider:
                        location += f" ({provider})"
                    size = f", {member['instructions']} instructions" if "instructions" in member else ""
                    origins.append(f"{side} {member['role']}{location} `{origin.get('classSha256','unknown')[:12]}`{size}")
                checks = ", ".join(link(f"{display(c['observation'])} ({c['status']})", c["claim"]) for c in row["checks"])
                lines.append(f"- `{label}` ({row['change']}). {', '.join(origins)}. {len(row['staticClaims'])} static links. "
                             f"Body hits on {', '.join(row['bodyHits']) or 'neither side'}. "
                             f"Checked observations: {checks or 'none'}. Remaining: {row['remaining']}.")
            elif anchor == "entries":
                lines.append(f"- `{label}` · {'in scope' if row['selected'] else 'outside scope'}. {row['reason'] or ''}.")
            elif anchor == "framework":
                lines.append(f"- `{label}` · {row['observation']}. Declaration {row['declaration']}. "
                             f"Behavior {row['status']}. {row['firstBlocker']}.")
            elif anchor == "candidates":
                lines.append(f"- `{row['method']}` · {label}. {row['reason']}. {row['oracle']}.")
            else:
                lines.extend([f"**{label}** · {row['profile']} · {row['status']}", "",
                              f"The observation is {display(row['observation'])}.",
                              f"The recorded intent is {display(row['allowedDifference'])}, supplied by {display(row['source'])}.",
                              f"The domain is {display(row['domain'])}. Recorded assumptions are {display(row.get('assumptions'))}."])
                if row.get("originalClaim"):
                    lines.append("The decision revises the comparison for the " + link("original question", row["originalClaim"]) + ".")
                if row.get("supersedes"):
                    lines.append(f"The registration supersedes `{row['supersedes']}`.")
                if row["firstBlocker"] is not None:
                    lines.append(f"First missing evidence: {display(row['firstBlocker'])}.")
                if row["witness"]:
                    lines.append(f"Witness: {display(row['witness'])}.")
                if row.get("proof"):
                    proof = row["proof"]
                    returned = proof["statement"]
                    lines.append(f"The checker covered {proof['quantifier']}. Its bounds were {display(returned.get('bounds'))}. "
                                 f"The gap policy was {display(returned.get('gap_mode'))} and vacuity was {display(proof.get('vacuity'))}.")
            lines.append("")
            evidence = row.get("evidence")
            for corroboration in row.get("corroboration",[]):
                lines.append(f"[{corroboration['name']}](<{evidence_path(corroboration['receipt']['path'])}>), {corroboration['quantifier']}.")
            if isinstance(evidence, dict) and evidence.get("path"):
                lines += [f"[Original evidence](<{evidence_path(evidence['path'])}>).", ""]
            if row.get("checkerOutput"):
                lines += [f"[Original checker output](<{evidence_path(row['checkerOutput']['path'])}>).", ""]
    if units:
        lines.extend(["", "### Deployment inventory", ""])
    empty = []
    for field, title in physical_groups:
        values = inv[field]
        if values is None:
            continue
        if not values:
            empty.append((field, title.lower()))
            continue
        lines.extend(["", f'<a id="{field}"></a>', f"**{title}**", ""])
        collapsed = len(values) > 20
        if collapsed:
            lines += [f"<details><summary>{len(values)} {title.lower()}</summary>", ""]
        for item in values:
            if field == "otherPhysicalChanges":
                methods = ", ".join(f"`{s['entry']}`" for s in item.get("selectors", []))
                detail = display(item["localizationBlocker"]) if item.get("localizationBlocker") else methods or "no localized member"
                lines.append(f"- `{item['physicalEntry']}` in provider slot {item['index']}. {detail}.")
            else:
                lines.append(f"- `{item}`")
        if collapsed:
            lines += ["", "</details>"]
    if empty:
        lines += ["", *[f'<a id="{field}"></a>' for field,_ in empty], "",
                  "The inventory recorded zero " + ", ".join(title for _,title in empty) + "."]
    limitations = [*inv.get("limitations", [])]
    for side, owners in inv["unknown"].get("unreadable", {}).items():
        limitations.extend(f"{side} `{owner}` could not be read. {reason}" for owner,reason in owners.items())
    if inv["unknown"].get("unknownEdges"):
        limitations.append(inv["unknown"]["unknownEdges"])
    if limitations:
        lines += ["", "### Inventory limits", "", *[f"- {display(reason)}" for reason in limitations]]
    return "\n".join(lines)
