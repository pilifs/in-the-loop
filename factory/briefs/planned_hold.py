"""`hold --after NAME`: hold the queue once the briefs named have landed. Nothing at work is interrupted before or after.

The queue keeps it as `plannedHold`:

  since, by, reason    when it was planned, by whom and why
  after                the briefs that it waits for
  heldSince            once it has taken effect: the `since` of the hold that it became
  finishing            and the briefs that were at work then. They go on to their review, their final pass and their
                       landing. A `hold` given later stops them too, as it always has

A brief is over when it is done, set aside or removed. When the last one named is over, the queue is held. Before that
the workspace of each one that is over starts nothing more, and every other workspace works as usual. No new early
setup starts. One that is under way loses its permit with the hold, unless `--finish-setup NAME` lets it finish.
That is a mark on the setup itself (`preparation.finish`), so no later change of the hold or the queue takes it back.
"""
from __future__ import annotations

from factory.briefs import queue_order
from factory.briefs.queue_settings import Problem


def _all(names) -> str:
    *some, last = names
    return f"{', '.join(some)} and {last}" if some else last


def pending(data: dict) -> dict | None:
    """The plan, while it has not taken effect."""
    plan = data.get("plannedHold")
    return plan if plan and not plan.get("heldSince") else None


def awaited(data: dict) -> list[str]:
    """The briefs that the plan still waits for."""
    live = {e["name"] for e in queue_order.live(data)}
    return [name for name in (pending(data) or {}).get("after", ()) if name in live]


def over_before(data: dict, entry: dict) -> str | None:
    """The brief named in the plan after which nothing more starts in ENTRY's workspace, while others are awaited."""
    if not (plan := pending(data)):
        return None
    here, awaits = queue_order.workspace(data, entry), awaited(data)
    beside = [e for e in [*(data.get("entries") or []), *(data.get("deadLetter") or [])]
              if e["name"] in plan["after"] and queue_order.workspace(data, e) == here]
    if any(e["name"] in awaits for e in beside):
        return None
    return next((e["name"] for e in beside), None)


def finishing(data: dict) -> list[str]:
    """The briefs that go on under the hold, if it is the planned one that they were let through."""
    plan, hold = data.get("plannedHold") or {}, data.get("hold")
    return plan["finishing"] if hold and plan.get("heldSince") and plan["heldSince"] == hold.get("since") else []


def goes_on(data: dict, run: str | None) -> bool:
    """Whether RUN is one of theirs: its end still wakes the queue."""
    names = finishing(data)
    return bool(run and names) and any(e["name"] in names and run in (e["name"], *(e.get("runs") or {}).values()) for e in queue_order.live(data))


def stops(data: dict, entry: dict | None, phase: str | None) -> str | None:
    """Why no run of PHASE starts for ENTRY now, or None. It is asked wherever a run would start or be continued."""
    if data.get("hold"):
        through = entry and entry.get("name") in finishing(data)
        return None if through and (phase in ("review", "final") or f"{phase}-start" in (entry.get("done") or ())) else "queue held"
    if entry and (last := over_before(data, entry)):
        return f"nothing more starts in {queue_order.workspace(data, entry)} after {last}: the queue is to be held after {_all(awaited(data))}"
    return None


def make(data: dict, names, *, at: str, by: str, reason: str | None) -> dict:
    """Plan a hold, or add briefs to the one planned. A plan that a person made or added to is a person's."""
    from factory.briefs import queue_state
    if hold := data.get("hold"):
        raise Problem(f"the queue is held already (since {hold['since']}): nothing starts until `resume`")
    known = {e["name"]: e for e in queue_state.everywhere(data) if e.get("state") != "removed"}
    for name in names:
        if name not in known:
            raise Problem(f"no brief {name} on the queue")
        if known[name].get("deadLetter"):
            raise Problem(f"{name} is set aside. Release it first, or name another brief")
        if known[name]["state"] == "done":
            raise Problem(f"{name} has landed already: `hold` without --after holds the queue now")
    was = pending(data) or {}
    plan = {"since": was.get("since") or at, "by": by if by.startswith("a person") else was.get("by") or by,
            "reason": reason or was.get("reason"), "after": list(dict.fromkeys([*was.get("after", ()), *names]))}
    queue_state.set_planned_hold(data, plan)
    return plan


def settle(data: dict, at: str) -> list[str] | None:
    """Let the plan take effect once nothing it names is on the queue any more. The names, when it did."""
    from factory.briefs import queue_state
    if not (plan := pending(data)) or awaited(data):
        return None
    if data.get("hold"):  # held by hand meanwhile: that hold stands as it was given
        queue_state.set_planned_hold(data, None)
        return None
    after = f"planned {plan['since']}, after {_all(plan['after'])}"
    queue_state.transition(data, "hold", "queue", "planned hold", record={
        "since": at, "by": plan["by"], "reason": f"{plan['reason']} ({after})" if plan.get("reason") else after})
    at_work = [e["name"] for e in queue_order.turns(data) if queue_order.begun(e) and not e.get("parked")]
    queue_state.set_planned_hold(data, {**plan, "heldSince": data["hold"]["since"], "finishing": at_work})
    return plan["after"]


def reach(data: dict) -> dict:
    """What a hold does to the work under way: which briefs go on under it, and which early setups end or finish."""
    from factory.briefs import early_setup
    busy = [e for e in [*(data.get("entries") or []), *(data.get("deadLetter") or [])]
            if (e.get("preparation") or {}).get("state") in early_setup.BUSY and early_setup.enabled(e)]
    lets = [e["name"] for e in busy if early_setup.finishes(e)]
    kept = {e["name"] for e in busy if early_setup.held_selection(data, e)}
    plan = data.get("plannedHold") or {}
    at_work = [e["name"] for e in queue_order.turns(data) if queue_order.begun(e) and not e.get("parked")]
    through = [name for name in at_work if (name in finishing(data) if data.get("hold") else plan and name not in plan["after"])]
    ends = [e["name"] for e in busy if e["name"] not in lets and e["name"] not in kept]
    return {"goesOn": through, "finishSetups": lets, "stopsSetups": ends}


def shown(data: dict) -> dict | None:
    """The plan for `status`, with what it means for the work under way."""
    plan = data.get("plannedHold")
    hold = data.get("hold")
    if not plan or plan.get("heldSince") and plan["heldSince"] != (hold or {}).get("since"):
        return None
    awaits = awaited(data)
    return {**{k: v for k, v in plan.items() if k != "finishing"}, "awaited": awaits,
            "over": [name for name in plan["after"] if name not in awaits], **reach(data)}


def lines(plan: dict) -> list[str]:
    """The same in words."""
    if plan.get("heldSince"):
        said = []
    else:
        said = [f"HOLD PLANNED since {plan['since']} by {plan['by']}" + (f": {plan['reason']}" if plan.get("reason") else "")
                + f"; it takes effect when {_all(plan['awaited'])} {'has' if len(plan['awaited']) == 1 else 'have'} landed"
                + (f" ({_all(plan['over'])} already {'is' if len(plan['over']) == 1 else 'are'} over)" if plan["over"] else "")
                + ". `resume` withdraws it"]
    if plan["goesOn"]:
        said.append(f"  {_all(plan['goesOn'])} {'goes' if len(plan['goesOn']) == 1 else 'go'} on to the landing under the hold")
    if plan["finishSetups"]:
        said.append(f"  the early setup of {_all(plan['finishSetups'])} may finish under the hold")
    if plan["stopsSetups"]:
        said.append(f"  the hold stops the early setup of {_all(plan['stopsSetups'])}. `hold --finish-setup NAME` lets one finish")
    return said
