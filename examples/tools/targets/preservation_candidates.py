"""Nominate finite public observations from differences in effective method bodies."""
from collections import defaultdict

from targets import jvm_inspect as runtime_jar
from targets.change_inventory import digest, entry_name, instructions

BUDGET = 3
# Freeze the priorities independently of any case's outcome. Changes to these rows identify a new policy.
POLICY = (
    ("callback count and order", "record callback invocations on the supplied object, including arguments", 1),
    ("exceptional post-state", "catch the escaping exception and inspect the same destination or receiver", 2),
    ("argument post-state", "read the original array roots, retaining aliases", 3),
    ("ordered effects", "record the operation order and payload when each call occurs", 4),
    ("reuse after a call", "read the same receiver and caller-owned views, then repeat a legal operation", 5),
    ("boundary invariant", "compare the result with a separately registered bound or reference", 6),
    ("public linkage", "invoke the original public operation on both provider graphs", 7),
)
IDENTITY = digest({"ranking": POLICY, "budget": BUDGET, "version": 2})


def sites(data):
    pool, methods, _ = runtime_jar._declarations(data, with_code=True)
    result = {}
    for member, (_, code, handlers) in methods.items():
        found = defaultdict(list)
        code = code or b""
        decoded = list(instructions(code))
        guarded = []
        for pc,op in decoded:
            if 0x99 <= op <= 0xa6 or op in (0xc6,0xc7):
                destination = pc + int.from_bytes(code[pc+1:pc+3],"big",signed=True)
                guarded.append((min(pc,destination),max(pc,destination)))
        for pc, op in decoded:
            event = None
            if 0xb2 <= op <= 0xb9:
                target = runtime_jar._member_ref(pool, pool[int.from_bytes(code[pc+1:pc+3], "big")][1])
                event = ("call" if op >= 0xb6 else "write" if op in (0xb3, 0xb5) else "read", entry_name(target))
            elif 0x4f <= op <= 0x56:
                event = ("array write", str(op))
            elif 0x78 <= op <= 0x7d or op in (0x60, 0x61, 0x64, 0x65, 0x68, 0x69):
                event = ("arithmetic", str(op))
            elif 0x99 <= op <= 0xa6 or op in (0xaa, 0xab, 0xc6, 0xc7):
                event = ("guard", str(op))
            elif op == 0xbf:
                event = ("throw", "athrow")
            if event:
                found[event[0]].append((pc, event[1]))
                if event[0]=="call" and any(lo < pc < hi for lo,hi in guarded):
                    found["guarded call"].append((pc,event[1]))
        if handlers:
            found["handler"].append((None, str(handlers)))
        result[member] = dict(found)
    return result


def classify(before, after):
    def targets(rows, kind):
        return [symbol for _, symbol in rows.get(kind, [])]
    old_calls, new_calls = [targets(rows, "call") for rows in (before, after)]
    calls = old_calls + new_calls
    method = lambda symbol: symbol.split("#", 1)[-1].partition("(")[0]
    names = {method(c) for c in calls}
    kinds = set(before) | set(after)
    rules = {}
    moved = targets(before,"guarded call") != targets(after,"guarded call")
    if moved or old_calls != new_calls and (names & {"orElseGet","apply","accept","run","getAsInt","call"} or
                                   any("java.util.function." in c for c in calls)):
        rules["callback count and order"] = "call"
    writes_array = "array write" in kinds or any(c.startswith("java.lang.System#arraycopy(") for c in calls)
    if (writes_array or "write" in kinds or calls) and kinds & {"handler","throw"}:
        rules["exceptional post-state"] = "throw" if "throw" in kinds else "handler"
    if writes_array:
        rules["argument post-state"] = "array write" if "array write" in kinds else "call"
    if names & {"close","send","publish","emit","addSuppressed"}:
        rules["ordered effects"] = "call"
    if kinds & {"write","array write"} or names & {"put","add","set","write","remove","clear"}:
        rules["reuse after a call"] = "write" if "write" in kinds else "array write" if "array write" in kinds else "call"
    if "arithmetic" in kinds and ("guard" in kinds or any(c in {"120","121","122","123","124","125"}
                                                       for c in targets(before,"arithmetic")+targets(after,"arithmetic"))):
        rules["boundary invariant"] = "arithmetic"
    if old_calls != new_calls:
        rules["public linkage"] = "call"
    return rules


def nominate(views, inventory, declared=(), budget=BUDGET):
    if type(budget) is not int or not 0 <= budget <= BUDGET:
        raise ValueError("the default pass admits zero to three additional obligations")
    paths = defaultdict(set)
    for r in inventory.get("candidates", []):
        for side in r.get("sides", {}).values():
            for target in side.get("chain", []):
                paths[target].add(r["entry"])
    rows, outside = [], []
    for definition in inventory.get("changedDefinitions", []):
        if not definition["selectors"]:
            continue
        reachable = [m for m in definition["selectors"] if m["entry"] in paths]
        outside.extend(m["entry"] for m in definition["selectors"] if m["entry"] not in paths)
        if not reachable:
            continue
        owner = definition["owner"]
        methods = {}
        for side, view in views.items():
            winner = view.winners.get(owner)
            methods[side] = sites(winner[1].data) if winner else {}
        for changed in reachable:
            entry = changed["entry"]
            _, name, desc = runtime_jar.parse_target(entry)
            old, new = [methods[s].get((name, desc), {}) for s in ("old","new")]
            reasons = classify(old,new)
            for observation, oracle, cost in POLICY:
                if observation not in reasons:
                    continue
                kind = reasons[observation]
                reachable = sorted(paths[entry])
                registered = sorted(set(reachable) & set(declared))
                rows.append({"id": digest([IDENTITY, entry, observation]), "method": entry, "observation": observation,
                             "oracle": oracle, "publicEntries": reachable, "registeredEntries": registered,
                             "sites": {s: v.get(kind, []) for s,v in (("old",old),("new",new))},
                             "costRank": cost, "control": "same public operation on an ordinary input or equivalent implementation"})
    rows.sort(key=lambda r: (not r["registeredEntries"], not r["publicEntries"], r["costRank"], r["method"]))
    for i,row in enumerate(rows):
        row["selected"] = i < budget and bool(row["publicEntries"])
        row["reason"] = ("changed operation on a public path" if row["selected"] else
                         "no public invocation path" if not row["publicEntries"] else "additional-obligation budget exhausted")
    return {"policy": IDENTITY, "budget": budget, "candidates": rows, "outsideRankedPublicPaths":outside}


def projections(columns, primary, properties=None):
    """Choose sibling observations before scoring. Only the public field layout and selected question enter."""
    if not primary.get("fields") or any(f not in columns[1:] for f in primary["fields"]):
        raise ValueError("the selected question has no matching public readback")
    rows = [{**primary, "cohort":"registered"}]
    remaining = [f for f in columns[1:] if f not in primary["fields"]]
    # Preserve alias scopes independently. For an interrupted history keep the readback and next operation together.
    groups = []
    if remaining == ["left root", "right root"]:
        groups = [["right root"],remaining]
    elif "bounds agree" in remaining:
        groups = [["bounds agree"]]
    else:
        companions = {"caller-owned view":"rebuild", "cursor":"bytes after following write", "contains key":"retry"}
        while remaining:
            first = remaining.pop(0)
            group = [first]
            if companions.get(first) in remaining:
                group.append(companions[first])
                remaining.remove(companions[first])
            groups.append(group)
    independent = dict(properties or {})
    if "bounds agree" in remaining or "bounds agree" in columns:
        independent.setdefault("bounds agree", "axis-aligned bounds are the coordinate extrema of a nonempty polygon in the identity transform")
    for fields in groups[:BUDGET]:
        item = {"name":" and ".join(fields), "fields":fields, "cohort":"additional"}
        if len(fields)==1 and fields[0] in independent:
            source = independent[fields[0]]
            if not isinstance(source,(str,dict)) or not source:
                raise ValueError("a property needs an identified independent contract")
            item.update(relation="true-on-each",oracle=source)
        rows.append(item)
    return rows
