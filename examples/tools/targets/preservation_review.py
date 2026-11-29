"""Project preservation questions, observations and remaining bytecode from an application change plan."""
from collections import Counter, defaultdict
import hashlib
import json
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
    unknown = {k: inventory[k] for k in ("unknownEdges", "truncated", "discoveryMisses") if inventory.get(k)}
    launches = production(plan)
    partial = [inventory["scopeLimit"]] if inventory.get("scopeLimit") else []
    for side, launch in launches.items():
        if launch and (launch.get("layoutKnown") is False or launch.get("manifestClassPath", {}).get("unresolved")):
            partial.append(f"{side} has an unresolved deployment layout")
    if not all(launches.values()):
        partial.append("the saved record lacks the full ordered deployment identities")
    if inventory.get("coverage", {}).get("unreadable"):
        partial.append("some deployment inputs were unreadable")
    rows = {}
    candidates = {r["entry"]: r for r in inventory.get("candidates", [])}
    static = defaultdict(set)
    for c in claims:
        if c["profile"] in ("old binary on new runtime",) or c["cohort"] == "control" and c["profile"].endswith("provider first"):
            continue
        for side in candidates.get(c["entry"], {}).get("sides", {}).values():
            for target in side.get("chain", []) + side.get("changedBoundaryCalls", []):
                static[target].add(c["id"])
        if c["entry"]:
            static[c["entry"]].add(c["id"])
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
            rows[identity] = {"id": identity, "entry": entry, "owner": owner, "change": member["change"],
                              "sides": sides, "staticClaims": sorted(static[entry]), "bodyHits": hits.get(entry, {}),
                              "checks": ties.get(entry, []), "remaining": "other observations, inputs and histories outside these checks"}
    residual = [r for r in rows.values() if not r["checks"]]
    with_links = sum(bool(r["staticClaims"] or r["bodyHits"]) for r in residual)
    return {"status": "unavailable" if definitions is None else "partial" if partial or inventory.get("classLevelCandidates") else "complete",
            "scope": pair, "methods": list(rows.values()), "localized": len(rows) if definitions is not None else None,
            "unexamined": len(residual) if definitions is not None else None,
            "onlyStaticOrExecuted": with_links if definitions is not None else None,
            "noEvidence": len(residual)-with_links if definitions is not None else None,
            "changedClasses": inventory.get("changedClasses"), "uncertainClasses": inventory.get("classLevelCandidates"),
            "changedResources": inventory.get("changedResources"), "providerMoves": moved if definitions is not None else None,
            "otherPhysicalChanges": physical if definitions is not None else None, "unknown": unknown, "limitations": partial}


def receipt_links(plan, node, claim, evidence, hits, ties):
    if evidence and evidence.get("schema") == "preservation-experiment/v1" and node.get("preservationSpecification"):
        from targets import preservation_experiment
        basis = evidence["basis"]
        if (evidence["identity"] != digest(basis) or basis["entry"] != claim["entry"] or
                evidence["sha256"] != digest(evidence["measurements"]) or
                node.get("executionKey") != evidence["identity"]):
            return
        for side, launch in production(plan).items():
            if [r["sha256"] for r in launch.get("classpath", [])] != basis["providers"][side] or launch.get("jdk") != basis["jdks"][side]:
                return
        score, = preservation_experiment.assess(evidence["columns"], evidence["measurements"],
                                                [node["preservationSpecification"]], evidence["identity"])
        if score["id"] == claim["claimKey"] and score["status"] == claim["status"]:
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


def project(plan, root=None):
    inventory = plan.get("inventory", {})
    if plan.get("schema") not in ("java-change-plan/v1", "wire-change-evaluation/v1") and "changedDefinitions" not in inventory:
        raise ValueError("unrecognized preservation input")
    pair = deployment_pair(plan, inventory)
    measurement = None
    if plan.get("measurementSha256"):
        measurement = {"sha256": plan["measurementSha256"]}
        if root:
            # Historical plans name the digest alone. Find the sibling receipt by its bytes.
            for p in sorted(root.glob("*.json")):
                if hashlib.sha256(p.read_bytes()).hexdigest() == measurement["sha256"]:
                    measurement.update(path=p.name, verified=True)
                    break
    claims, hits, ties = [], {}, {}
    for node, profile in raw_claims(plan):
        claim, evidence = claim_record(node, profile, pair, plan.get("executionState"), root, measurement)
        claims.append(claim)
        if profile == "supplied deployments":
            receipt_links(plan, node, claim, evidence, hits, ties)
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
    for row in entries:
        row["id"] = key("entry", pair, row["entry"])
    return {"schema": "preservation-review/v1", "change": plan.get("change"), "pair": pair,
            "phase": plan.get("executionState", "saved"), "claims": claims, "frameworkObligations": obligations,
            "entries": entries, "rankedEntries": inventory.get("candidateCount", len(entries)),
            "candidates":plan.get("preservationCandidates"),
            "bytecode": method_inventory(plan, inventory, pair, claims, ties, hits)}


def groups(rows, field):
    return ", ".join(f"{n} {k}" for k, n in sorted(Counter(r[field] for r in rows).items()))


def display(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True)


def render(review, *, details=True, source=None):
    claims, entries, obligations, inv = (review[k] for k in ("claims", "entries", "frameworkObligations", "bytecode"))
    def link(label, anchor):
        return f"[{label}]({source or ''}#{anchor})"
    lines = ["## Preservation review", ""]
    for cohort in ("registered", "additional", "control"):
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
    first = next((c for c in claims if c["cohort"] == "registered" and c["status"] == "established"), None)
    if first:
        lines.append(f"- Established {link(first['name'], first['id'])}. {first['observation'] or ''}")
    for c in claims:
        if c["status"] == "refuted" and c["cohort"] != "control":
            w = c["witness"]
            detail = (f" Input {display(w.get('arguments'))} gave {display(w.get('old'))} on the parent and "
                      f"{display(w.get('new'))} on the landing runtime.") if w else ""
            lines.append(f"- Refuted {link(c['name'], c['id'])}.{detail}")
    if obligations:
        lines.append(f"- Framework declarations {link(groups(obligations,'declaration'), 'framework')}. "
                     f"Behavioral obligations {link(groups(obligations,'status'), 'framework')}.")
    if entries:
        n = sum(e["selected"] for e in entries)
        lines.append(f"- Public entries {link(f'{n} of {len(entries)} in scope', 'entries')}, "
                     f"{link(str(len(entries)-n) + ' outside', 'entries')}.")
    if inv["localized"] is None:
        lines.append("- Changed-method denominator **unavailable from this run**.")
    else:
        lines.append(f"- {link(str(inv['unexamined'])+' of '+str(inv['localized'])+' localized changed methods', 'bytecode')} "
                     f"have no qualified check tied to an observable ({inv['status']}). "
                     f"{inv['onlyStaticOrExecuted']} have static or execution evidence only, {inv['noEvidence']} have none.")
        lines.append(f"- {len(inv['changedClasses'] or [])} effective changed classes, {len(inv['uncertainClasses'] or [])} class-level uncertainties, "
                     f"{len(inv['changedResources'] or [])} changed resources, {review['rankedEntries']} ranked entries.")
    first_open = next((r for r in obligations if r["firstBlocker"]), None)
    missing = next((e for e in entries if not e["selected"]), None)
    if first_open:
        lines.append(f"- First missing observation {link(first_open['entry']+' '+first_open['observation'],first_open['id'])}. {first_open['firstBlocker']}.")
    elif missing:
        lines.append(f"- First missing public check {link(missing['entry'], missing['id'])}. {missing['reason']}.")
    if not details:
        return "\n".join(lines)
    for title, anchor, rows in (("Claims and observations", "claims", claims), ("Public entries", "entries", entries),
                                ("Framework obligations", "framework", obligations), ("Changed bytecode", "bytecode", inv["methods"])):
        lines += ["", f'<a id="{anchor}"></a>', f"### {title}", ""]
        for row in rows:
            label = row.get("name") or row.get("entry")
            lines += [f'<a id="{row["id"]}"></a>', f"**{label}**", "", "```json",
                      json.dumps(row, ensure_ascii=False, indent=2), "```", ""]
            evidence = row.get("evidence")
            if isinstance(evidence, dict) and evidence.get("path"):
                lines += [f"[Original evidence](<{evidence['path']}>).", ""]
    return "\n".join(lines)
