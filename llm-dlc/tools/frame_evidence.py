"""Shared profiles and controls for collected concurrency evidence."""
from project_pr import Problem
from project_protocol import scalar_states, slot_permission

State = slot_permission.State
PROFILE = "compiled-pool-link-transfer/v1"
SCOPE = "two compiled steps from the registered post-exchange entry, sequentially consistent"
EXCHANGE_PROFILE = "compiled-pool-link-transfer/v2"
EXCHANGE_SCOPE = "three compiled steps from the two registered atomic call sites, sequentially consistent"
CALLBACK_PROFILE = "compiled-double-release-entry/v1"
PUBLIC_RELEASE_PROFILE = "compiled-public-release-entry/v1"


def require(condition, reason):
    if not condition:
        raise Problem(reason)


def permission_graph(dump, cover):
    model_rows = scalar_states(dump)
    require(slot_permission.check(model_rows) == cover, "the registered permission cover differs from its complete dump")
    return {(r["previous"], r["action"]): State(*(r[k] for k in State._fields))
            for r in model_rows if r["action"] >= 0}


def unchanged_controls(question, claim, review, job):
    controls = question["independentControls"]
    eligible = set(review["environmentAdmission"]["eligible"])
    require(isinstance(controls, list) and controls and len(set(controls)) == len(controls)
            and claim["control"] == question["control"] and claim["control"] in controls
            and claim["id"] not in controls and {claim["id"], *controls} <= eligible,
            "a conditional proof needs separate admitted controls including the registered control")
    claims = {c["id"]: c for c in review["claims"]}
    for ident in controls:
        control = claims.get(ident, {})
        paired = control.get("paired") or {}
        expected = control.get("expected") or {}
        sides = control.get("sides") or {}
        require(control.get("role", "").lower() == "control" and paired.get("status") == "established"
                and paired.get("job") == job and set(expected) == set(sides) == {"parent", "fix"}
                and expected["parent"] == expected["fix"]
                and all(sides[s]["conclusion"] == "matched" and sides[s]["observation"] == expected[s] for s in sides),
                "unchanged control is open: " + ident)

