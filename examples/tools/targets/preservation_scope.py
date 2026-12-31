"""Qualify a requested preservation statement and score narrowly approved changes on retained public fields."""
from copy import deepcopy
import json

from targets.change_inventory import digest

# Explicitly name dimensions: two routes may return matching fields under different domains.
DIMENSIONS = ("subject", "observable", "domain", "exit", "depth", "identity", "environment",
              "allowed", "quantifier", "bounds", "assumptions", "gaps")


def qualify(request, actual, outcome, *, evidence, vacuity=None, witness=None):
    missing = [k for k in DIMENSIONS if request.get(k) is None or actual.get(k) is None]
    changed = [k for k in DIMENSIONS if k not in missing and digest(request[k]) != digest(actual[k])]
    blocker = None
    if missing or changed:
        blocker = {"missing":missing, "different":changed}
    elif not evidence:
        blocker = "no evidence for this statement"
    elif vacuity == "vacuous":
        blocker = "all inputs were excluded"
    elif outcome == "established" and vacuity != "non-vacuous":
        blocker = "no qualified admitted input"
    elif outcome == "refuted" and witness is None:
        blocker = "a counterexample needs an admitted original or checked witness"
    elif outcome not in ("established","refuted"):
        blocker = "the route did not decide this statement"
    return {"requestId":digest(request),"returnedId":digest(actual),"actual":actual,"evidence":evidence,
            "status":"open" if blocker else outcome,"firstBlocker":blocker,"vacuity":vacuity,"witness":witness}


def reconcile(results):
    decided = {r["status"] for r in results if r["status"] in ("established","refuted")}
    if len({r.get("matchedStatement",r.get("semanticId",r["requestId"])) for r in results}) != 1:
        raise ValueError("only results for the same requested statement can be compared")
    return "disputed" if len(decided)>1 else next(iter(decided),"open")


def _get(root, path):
    for index in path:
        if not isinstance(root,list) or type(index) is not int or not 0<=index<len(root):
            raise ValueError("approved field is outside the measured projection")
        root=root[index]
    return root


def changes(spec, intent):
    """Finite admission uses the existing input numbering and an explicit path in the measured field tuple."""
    if set(intent)!={"fieldChanges"} or not isinstance(intent["fieldChanges"],list) or not intent["fieldChanges"]:
        raise ValueError("expected explicit fieldChanges")
    if spec.get("predictionEncoding")!="typed-public-fields/v1" or not spec.get("generatedObserver"):
        raise ValueError("field changes require a generated typed public observation")
    if spec.get("assertedSides",["old","new"])!=["old","new"]:
        raise ValueError("field changes require the two original revisions")
    seen={}
    for row in intent["fieldChanges"]:
        if set(row)!={"input","path","expectedNew","decision"} or not isinstance(row["decision"],str) or not row["decision"].strip():
            raise ValueError("a field change names its input, path, expectedNew value and decision")
        i,path=row["input"],row["path"]
        if type(i) is not int or not 0<=i<len(spec["cases"]) or not isinstance(path,list) or not path:
            raise ValueError("field change lies outside the frozen domain")
        expected=spec["cases"][i].get("expected",{})
        if set(expected)!={"return"}:
            raise ValueError("field change requires a normal observed tuple")
        _get(json.loads(expected["return"]),path)
        for previous in seen.get(i,[]):
            p=previous["path"]
            if p[:len(path)]==path or path[:len(p)]==p:
                raise ValueError("overlapping approved public fields")
        seen.setdefault(i,[]).append(row)
    return seen


def has_complement(value, permitted):
    paths = {tuple(row["path"]) for row in permitted}
    def visit(node, path):
        if path in paths:
            return False
        if isinstance(node,list) and node:
            return any(visit(child,path+(i,)) for i,child in enumerate(node))
        return True
    return visit(value,())


def field_outcome(old, new, permitted):
    if set(old)!={"return"} or set(new)!={"return"}:
        return not permitted and old==new
    value=deepcopy(json.loads(old["return"]))
    for row in permitted:
        path=row["path"]
        _get(value,path)
        _get(value,path[:-1])[path[-1]]=row["expectedNew"]
    # JSON type and tuple order are part of the relation, including on an approved input.
    return digest(value)==digest(json.loads(new["return"]))


def admitted_inputs(rule, inputs):
    if "inputEquals" in rule:
        return [value for value in inputs if digest(value) == digest(rule["inputEquals"])]
    predicate = rule["where"]
    if not isinstance(predicate,dict) or set(predicate)!={"path","op","value"} or not isinstance(predicate["path"],list):
        raise ValueError("a finite region requires an input path, comparison and value")
    operation = predicate["op"]
    if operation not in ("eq","lt","le","gt","ge"):
        raise ValueError("unsupported input region comparison")
    expected = predicate["value"]
    matches = []
    for value in inputs:
        field = _get(value,predicate["path"])
        if operation=="eq":
            holds = digest(field)==digest(expected)
        elif type(field) not in (int,float) or type(expected) not in (int,float):
            raise ValueError("ordered input regions require numeric operands")
        else:
            holds = {"lt":field<expected,"le":field<=expected,"gt":field>expected,"ge":field>=expected}[operation]
        if holds:
            matches.append(value)
    return matches


def reassess(measurement, specs, approvals, *, prior):
    """Each decision creates a distinct assessment; sibling fields still have to agree."""
    from targets import preservation_experiment
    if measurement["identity"]!=digest(measurement["basis"]) or measurement["sha256"]!=digest(measurement["measurements"]):
        raise ValueError("stale preservation measurement")
    original=preservation_experiment.assess(measurement["columns"],measurement["measurements"],specs,measurement["identity"])
    if prior != [r["id"] for r in original]:
        raise ValueError("decision names another original assessment")
    columns=measurement["columns"]
    old=measurement["measurements"]["old"]["rows"]
    new={digest(row[0]):row for row in measurement["measurements"]["new"]["rows"]}
    fields={f for spec in specs if spec.get("relation","equal")=="equal" for f in spec["fields"]}
    permitted={}
    for rule in approvals:
        fixed={"field","expectedNew","decision"}
        if (set(rule) not in (fixed|{"inputEquals"},fixed|{"where"}) or
                not isinstance(rule["decision"],str) or not rule["decision"].strip()):
            raise ValueError("missing a decision, observable, input predicate or exact allowed relation")
        matches=admitted_inputs(rule,[row[0] for row in old])
        if not matches or rule["field"] not in fields:
            raise ValueError("ambiguous or out-of-domain field approval")
        for value in matches:
            cell=(digest(value),rule["field"])
            if cell in permitted:
                raise ValueError("overlapping field approvals")
            permitted[cell]=rule["expectedNew"]
    rows=[]
    for spec,previous in zip(specs,original):
        if spec.get("relation","equal")!="equal":
            rows.append(previous)
            continue
        failures=[]
        outside=0
        for before in old:
            k=digest(before[0])
            after=new[k]
            for field in spec["fields"]:
                cell=(k,field)
                i=columns.index(field)
                expected=permitted.get(cell,before[i])
                outside+=cell not in permitted
                if digest(after[i])!=digest(expected):
                    failures.append({"input":before[0],"field":field,"old":before[i],"new":after[i],"expected":expected})
        rows.append({"prior":previous["id"],"fields":spec["fields"],"status":"refuted" if failures else
                     "established" if outside else "vacuous","unapprovedChecks":outside,"witnesses":failures})
    return {"schema":"preservation-assessment/v1","id":digest([prior,approvals]),"prior":original,
            "decisions":approvals,"measurement":measurement["identity"],"claims":rows}


def assess_plan(plan, root, measurement, approvals, *, review=None):
    """Apply a decision only to fields qualified on this plan's original deployments."""
    from targets import preservation_review
    if plan.get("schema") != "java-change-plan/v1" or not measurement:
        raise ValueError("a field decision needs an original application plan and measurement")
    nodes = [n for n in plan["claims"] if n.get("executionKey") == measurement]
    if not nodes or not all(n.get("preservationSpecification") for n in nodes):
        raise ValueError("the decision requires a recorded preservation measurement")
    ref = nodes[0].get("receipt")
    raw = preservation_review.read_receipt(root, ref)
    if (not raw or raw.get("schema") != "preservation-experiment/v1" or raw.get("identity") != measurement
            or any(n.get("receipt") != ref for n in nodes)):
        raise ValueError("the original measured evidence is unavailable or changed")
    if review is None:
        review = preservation_review.project(plan, root)
    qualified = {c["name"]: c for c in review["claims"] if c.get("executionKey") == measurement}
    for node in nodes:
        claim = qualified.get(node["id"])
        if not claim or claim["status"] not in preservation_review.DECIDED:
            reason = claim.get("firstBlocker") if claim else "missing original question"
            raise ValueError(f"original observation {node['id']} is unqualified: {reason}")
    return reassess(raw, [n["preservationSpecification"] for n in nodes], approvals,
                    prior=[n.get("assessmentKey", n["claimKey"]) for n in nodes])
