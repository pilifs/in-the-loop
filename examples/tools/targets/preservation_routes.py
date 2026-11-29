"""Dispatch an explicit preservation request and qualify the statement actually returned by a checker."""
from targets import qualification
from targets.change_inventory import digest


def dispatch(claim, target, route, engine):
    observations = claim.get("observations") or []
    kinds = [o.get("kind") if isinstance(o,dict) else o for o in observations]
    request = {"entry":target,"observations":observations,"precondition":claim.get("assume"),"nullable":claim.get("nullable",[]),
               "aliases":claim.get("mayAlias",[]),"bounds":claim.get("bounds",{}),"environment":claim.get("boundEnvironment",{}),
               "gaps":claim.get("gaps","strict"),"allowed":claim.get("allowedChange"),"route":route,"engine":engine,
               "exit":claim.get("exitKind"),"depth":claim.get("historyDepth"),"identity":claim.get("identityRule"),"admittedWitnesses":claim.get("admittedWitnesses")}
    reason = None
    if route == "explicit array roots":
        if request["allowed"]:
            reason = "selected array roots do not support --unchanged-unless"
        elif any(k not in ("result","exception","array-parameter") for k in kinds):
            reason = "explicit roots cannot measure this projection"
    elif route == "generic paired execution":
        if any(k not in ("result","exception") for k in kinds) or request["aliases"]:
            reason = "generic pairing does not compare selected post-state or qualify shared primitive array roots"
    elif route == "ordinary equivalence":
        if request["precondition"] or request["aliases"]:
            reason = "the requested precondition or explicit shared roots dispatch to a paired harness"
    else:
        reason = "unsupported preservation route"
    if isinstance(request["allowed"],(dict,list)):
        reason = "this checker route has no lowering for a field-specific finite approval"
    if not observations or any(not isinstance(o,dict) for o in observations):
        reason = "the requested route needs explicit typed observation descriptors"
    semantic = {k:v for k,v in request.items() if k not in ("route","engine")}
    return {"request":request,"id":digest(request),"semanticId":digest(["bounded checker",semantic]),
            "status":"unsupported" if reason else "eligible","reason":reason}


def import_proof(dispatch_record, claim, raw, evidence):
    request = dispatch_record["request"]
    if dispatch(claim,request["entry"],request["route"],request["engine"]) != dispatch_record:
        raise ValueError("the dispatched preservation request changed")
    stated = raw.get("stated") or {}
    witness = raw.get("counterexample")
    vacuity = (stated.get("vacuity") or {}).get("status")
    actual = {"statement":stated,"quantifier":"all inputs admitted by the stated bounded harness",
              "verdict":raw.get("verdict"),"witness":witness,"replay":raw.get("replay"),"vacuity":vacuity}
    reason = dispatch_record["reason"]
    if not reason:
        if not evidence or not stated or raw.get("verdict") not in ("verified","violation"):
            reason = "missing or undecided checker result"
        elif (stated.get("checker") or {}).get("engine") != request["engine"] or (stated.get("checker") or {}).get("fallback"):
            reason = "a different engine or fallback supplied the statement"
        elif stated.get("gap_mode") != request["gaps"]:
            reason = "the checker's gap policy differs from the request"
        elif any((stated.get("bounds") or {}).get(actual_name)!=request["bounds"][requested_name]
                 for requested_name, actual_name in (("unwind","unwind"),("maxArrayLength","max_array_length"))
                 if requested_name in request["bounds"]):
            reason = "the checker returned a different bounded domain"
        elif raw.get("verdict")=="violation" and request["admittedWitnesses"] is not None and (
                not witness or witness.get("inputs") not in request["admittedWitnesses"]):
            reason = "the witness is outside the registered input histories"
        elif vacuity == "vacuous":
            reason = "all inputs were excluded"
        elif any(request[k] is not None for k in ("exit","depth","identity")):
            # These dimensions need an explicit returned contract, not an assumption about this harness.
            returned = stated.get("preservation_scope", {})
            if any(request[k] is not None and returned.get(k)!=request[k] for k in ("exit","depth","identity")):
                reason = "the checker did not return the requested exit, history or identity contract"
        if not reason:
            reason = qualification.check(claim,{"target":request["entry"]},raw,request["bounds"].get("maxArrayLength"))
    status = ("unsupported" if dispatch_record["status"]=="unsupported" else "open" if reason else
              "established" if raw["verdict"]=="verified" else "refuted")
    returned_scope = {k:stated.get(k) for k in ("kind","domain","observations","spec","models","gap_mode")}
    returned_scope["assumptions"] = sorted(digest(a) for a in stated.get("assumptions",[]))
    returned_scope["bounds"] = {k:v for k,v in (stated.get("bounds") or {}).items() if k!="complete"}
    matched = digest([dispatch_record["semanticId"], returned_scope])
    return {"requestId":dispatch_record["id"],"semanticId":dispatch_record["semanticId"],"matchedStatement":matched,"status":status,"firstBlocker":reason,"actual":actual,"evidence":evidence}


def bound_result(plan, attachment, root):
    """Import a direct proof only when its two input graphs and effective class bytes match this inventory."""
    from targets import preservation_review
    def fail(reason):
        return {"status":"open","firstBlocker":reason}
    if not root:
        return fail("the original proof record is unavailable")
    evidence=preservation_review.read_receipt(root,attachment)
    if not evidence or evidence.get("schema")!="bound-preservation-proof/v1":
        return fail("restore the digest-bound direct proof record")
    entry=evidence["entry"]
    match=next((c for c in plan.get("inventory",{}).get("changedDefinitions",[])
                if any(m["entry"]==entry for m in c["selectors"])),None)
    if not match:
        return fail("the proof target is outside the localized inventory")
    for s,launch in preservation_review.production(plan).items():
        selected=next((d for d in match[s] if d.get("selected")),None)
        if not selected or not launch.get("key") or evidence["bindings"].get(s)!={"graph":launch["key"],"classSha256":selected["classSha256"]}:
            return fail("proof artifacts differ from the effective deployment pair")
    raw=preservation_review.read_receipt(root,evidence["output"])
    if raw is None:
        return fail("restore the original checker output")
    claim=evidence["claim"]
    request=dispatch(claim,entry,evidence["route"],evidence["engine"])
    if request["id"]!=evidence["requestId"]:
        return fail("the proof was dispatched for a different statement")
    return {**import_proof(request,claim,raw,evidence["output"]),"entry":entry,"claim":claim,"request":request}


def attach(plan, filename, root):
    import hashlib
    import json
    from targets import change_evidence, preservation_review
    envelope=json.loads(filename.read_bytes())
    if envelope.get("schema")!="bound-preservation-proof/v1":
        raise ValueError("unsupported direct proof record")
    raw=preservation_review.read_receipt(filename.parent,envelope["output"])
    if raw is None:
        raise ValueError("checker output is missing or has a different digest")
    def save(value):
        file=root/"receipts"/(digest(value)+".json")
        change_evidence.write_json(file,value)
        return {"path":str(file.relative_to(root)),"sha256":hashlib.sha256(file.read_bytes()).hexdigest()}
    envelope={**envelope,"output":save(raw),"sourceSha256":hashlib.sha256(filename.read_bytes()).hexdigest()}
    ref=save(envelope)
    plan.setdefault("preservationProofs",[]).append(ref)
    return bound_result(plan,ref,root)
