"""Queue policy for ordinary, explicitly delegated setup. No phase is started here."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
from pathlib import Path
import re

from factory.briefs import durable_brief
from factory.briefs import planned_hold
from factory.briefs import queue_order
from factory.briefs import queue_state as store
from factory.briefs import run_record
from factory.briefs.queue_settings import Problem, effective

DEFAULTS = dict(maxEarlySetups=1, maxPreparedAhead=2, paused=False)
BUSY = {"reserved", "running", "waiting", "stopped"}
OPEN = BUSY | {"ready", "blocked"}
TERMINAL = {"consumed", "cancelled", "stale"}
PREFIX = "early-setup-"
WORKSPACE = re.compile(r"^early-setup-[0-9a-f]{32}$")


def is_workspace(name: str | None) -> bool:
    """Whether NAME matches the generated early-setup workspace shape (`early-setup-<32-hex>`)."""
    return bool(name and WORKSPACE.fullmatch(name))


def policy(data):
    return {**DEFAULTS, **data.get("earlySetup", {})}


def enabled(entry):
    return (entry.get("settings") or {}).get("earlySetup") == "yes"


def relevant(data):
    return any(enabled(e) or e.get("preparation") for e in store.everywhere(data)
               if (e.get("state") not in ("removed", "done") and not (e.get("deadLetter") or {}).get("archive"))
               or e.get("preparation", {}).get("draining")
               or e.get("preparation", {}).get("state") in ("reserved", "running"))


def status(entry):
    p = entry.get("preparation") or {}
    return {k: p[k] for k in ("state", "run", "workspace", "generation", "started", "readyAt", "foregroundAt",
                             "consumedAt", "invalidatedAt", "cancelledAt", "blockedAt", "reason", "jobs",
                             "draining", "attention", "queueReadRetry", "settings", "attempt", "withheldDecisions", "finish") if k in p} or None


def occupies_slot(entry):
    """A set-aside brief releases its slot once its controller stops."""
    p = entry.get("preparation") or {}
    if p.get("draining") or p.get("state") in ("reserved", "running"):
        return True
    return not entry.get("deadLetter") and p.get("state") in BUSY


def summary(data):
    turns = queue_order.turns(data)
    names = {e["name"] for e in turns}
    active, ahead = [], []
    for e in store.everywhere(data):
        p = e.get("preparation") or {}
        if e["name"] in names or "setup-start" in e.get("done", ()):
            continue
        if occupies_slot(e):
            active.append(e["name"])
            ahead.append(e["name"])
        elif p.get("state") == "ready" and not e.get("deadLetter"):
            ahead.append(e["name"])
    return {**policy(data), "active": active, "ahead": ahead, "foreground": turns[0]["name"] if turns else None}


def permit(p):
    return {k: p[k] for k in ("run", "generation")}


def owns(ticket, p):
    """Whether TICKET, as a run's record or launch keeps it, names this preparation. One written before 2026-12-22
    also has the brief's family, which was its name."""
    return bool(p) and isinstance(ticket, dict) and {k: ticket.get(k) for k in ("run", "generation")} == permit(p)


def held_selection(data, entry):
    selection = policy(data).get("whileHeld")
    if (not selection or not data.get("hold") or selection["name"] != entry["name"]
            or not enabled(entry) or entry.get("state") != "queued" or entry.get("runs") or entry.get("done")
            or entry.get("deadLetter") or entry.get("intake", {}).get("pending")
            or queue_order.has_turn(data, entry) or selection["boundary"] != store.hold_boundary(data)
            or not re.fullmatch("[0-9a-f]{32}", selection["generation"])):
        return None
    p = entry.get("preparation")
    if p and p.get("retry") and p["state"] not in ("cancelled", "stale", "blocked"):
        return None
    if p and not p.get("retry"):
        if p["state"] not in BUSY or p["generation"] != selection["generation"] or p["input"] != selection["input"]:
            return None
    return selection


def finishes(entry):
    """Whether a person or the watcher let this setup finish under any hold (`hold --finish-setup NAME`). The mark is
    on the setup under way. A new attempt, changed inputs or a cancelled setup ends it, and so does being ready."""
    p = entry.get("preparation") or {}
    return bool(p.get("finish") and p.get("state") in BUSY and enabled(entry))


def let_finish(data, name, *, at, by):
    """Mark the early setup of NAME as one that finishes. False when it is ready already."""
    entry = next((e for e in store.everywhere(data) if e["name"] == name and e.get("state") != "removed"), None)
    if entry is None:
        raise Problem(f"no brief {name} on the queue")
    p = entry.get("preparation") or {}
    if p.get("state") in ("ready", "consumed"):
        return False
    if p.get("state") not in BUSY or not enabled(entry) or entry.get("deadLetter"):
        raise Problem(f"{name} has no early setup under way" + (f" (it is {p['state']})" if p.get("state") else "")
                      + ". `brief_queue.py preparation` shows those that are")
    change(entry, p["state"], finish={"at": at, "by": by})
    return True


def barrier(data, entry):
    if entry.get("deadLetter") or entry.get("state") in ("done", "removed"):
        return "entry is set aside or withdrawn"
    if entry.get("intake", {}).get("pending"):
        return "intake is pending"
    if finishes(entry):
        return None
    selected = held_selection(data, entry)
    if planned_hold.held(data) and not selected and (why := planned_hold.stops(data, entry, "setup")):
        return why
    if queue_order.has_turn(data, entry):
        return None
    if policy(data)["paused"] and not selected:
        return "advance setup paused"
    if selected:
        return None
    if not any(e is entry for e in queue_order.live(data)):
        return "outside the live queue"
    if any(effective(data, earlier).get("holdAfter") == "yes" for earlier in queue_order.before(data, entry)):
        return "behind holdAfter"
    return None


def permits(data):
    early, foreground = [], []
    for e in data["entries"]:
        p = e.get("preparation") or {}
        if p.get("state") not in BUSY or not enabled(e) or barrier(data, e):
            continue
        (foreground if queue_order.has_turn(data, e) else early).append(permit(p))
    return early, foreground


def eligible(data, e):
    if not enabled(e):
        return "not enabled"
    if e.get("state") != "queued" or e.get("runs") or e.get("done"):
        return "already started"
    if effective(data, e)["setup"] == "none":
        return "setup is not next"
    if queue_order.has_turn(data, e):
        return "foreground priority"
    if reason := barrier(data, e):
        return reason
    p = e.get("preparation") or {}
    if p and not p.get("retry"):
        return p["state"]
    if p.get("draining"):
        return "waiting for prior execution"
    if planned_hold.pending(data):
        return "a hold is planned"
    used = summary(data)
    if len(used["active"]) >= used["maxEarlySetups"]:
        return "concurrency limit"
    if len(used["ahead"]) >= used["maxPreparedAhead"]:
        return "preparation window full"
    return None


def plan(data):
    return {**summary(data), "entries": [
        {"name": e["name"], "enabled": enabled(e), "preparation": status(e), "reason": eligible(data, e)}
        for e in store.everywhere(data) if enabled(e) or e.get("preparation")
    ]}


def inputs(root: Path, data, e):
    """Identify setup inputs independently of placement, delivery, review and domain choices."""
    rel = e["copy"]
    path = root / rel
    if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
        raise Problem("unsafe setup brief path")
    raw = path.read_bytes()
    template = None
    assets = None
    if meta := e.get("durableBrief"):
        doc = durable_brief.parse(raw.decode(), strict=True)
        if doc["definitionSha256"] != meta["definitionSha256"]:
            raise Problem("brief differs from approved definition")
        template = doc["definition"]["prompts"].get("setup")
        assets = doc["definition"]["settings"].get("artifacts")
        text = doc["body"]
    else:
        if (e.get("approvedBrief") or {}).get("digest") not in (None, hashlib.sha256(raw).hexdigest()):
            raise Problem("brief differs from approved writer input")
        text = raw.decode()
    if not template:
        template = (root / run_record.SETUP_TEMPLATE).read_text()
    settings = effective(data, e)
    params = {k: settings[k] for k in ("setup", "setupClient", "setupEffort", "setupFirst", "setupContinue",
                                        "cycles", "memory")}
    paths = {str(Path(rel).with_suffix(".routing.json"))}
    paths.update(re.findall(r"jobs/profiles/[\w.-]+/[\w.-]+\.json", text))
    resolved_root = root.resolve()
    deps = {}
    for r in paths:
        if ".." in Path(r).parts:
            continue
        dep = root / r
        if dep.is_symlink() or not dep.resolve().is_relative_to(resolved_root):
            raise Problem(f"unsafe setup dependency path {r}")
        deps[r] = hashlib.sha256(dep.read_bytes()).hexdigest() if dep.is_file() else None
    # The name stands twice: the second was the brief's family, and the digests of preparations at work include it.
    return store.digest([e["name"], e["name"], rel, text, params, template, assets, deps])


def change(e, state, **extra):
    p = e["preparation"]
    if state not in OPEN | TERMINAL:
        raise Problem("unknown early setup state")
    updated = {**p, "state": state, **extra}
    for key in ("queueReadRetry", "blockedAt", "finish"):
        if key in extra and extra[key] is None:
            updated.pop(key, None)
    store.update_entry(e, preparation=updated)


def invalidate(e, reason, *, cancel=False):
    p = e["preparation"]
    field = "cancelledAt" if cancel else "invalidatedAt"
    change(e, "cancelled" if cancel else "stale", reason=reason, retry=False, queueReadRetry=None,
           draining=p["state"] in BUSY, **{field: store.audit_time()})


def reconcile(root, data):
    """Revoke old work in the same queue edit."""
    for e in store.everywhere(data):
        p = e.get("preparation") or {}
        if not p or p.get("state") in TERMINAL or "setup-start" in e.get("done", []):
            continue
        if not enabled(e) or e.get("state") == "removed":
            invalidate(e, "withdrawn or early setup disabled", cancel=True)
        elif not e.get("intake", {}).get("pending"):
            try:
                if inputs(root, data, e) != p["input"]:
                    invalidate(e, "setup inputs changed")
            except (OSError, ValueError, Problem) as exc:
                invalidate(e, f"setup inputs unavailable: {exc}")

    if grant := policy(data).get("whileHeld"):
        entry = next((e for e in data["entries"] if e["name"] == grant["name"]), None)
        try:
            valid = (entry and held_selection(data, entry) and not barrier(data, entry)
                     and inputs(root, data, entry) == grant["input"])
        except (OSError, ValueError, Problem):
            valid = False
        if not valid:
            limits = policy(data)
            del limits["whileHeld"]
            store.set_preparation_policy(data, limits)


def launch_refusal(root, data, entry, name, ticket, workspace=None):
    """Rechecked under the writer lock at the final launch boundary, also on continuation."""
    p = (entry or {}).get("preparation") or {}
    if not ticket:
        if is_workspace(workspace) or name == p.get("run"):
            return "missing early setup authorization"
        return None
    if (not p or p["state"] not in BUSY or p["run"] != name or not owns(ticket, p)
            or not enabled(entry) or (workspace and p["workspace"] != workspace)):
        return "stale early setup authorization"
    if reason := barrier(data, entry):
        return reason
    try:
        if inputs(root, data, entry) != p["input"]:
            return "setup inputs changed"
    except (OSError, ValueError, Problem) as exc:
        return f"setup input unavailable: {exc}"
    return None


def adopted(entry):
    p = entry.get("preparation") or {}
    return bool(p and p["state"] == "ready" and p.get("foregroundAt")
                and entry.get("runs", {}).get("setup") == p["run"])


_LANDING = ContextVar("early_setup_landing", default=None)


@contextmanager
def landing(root, entry):
    p = entry["preparation"]
    token = _LANDING.set((root.resolve(), p["workspace"], p["run"], p["receipt"]["head"]))
    try:
        yield
    finally:
        _LANDING.reset(token)


def authorized(root, workspace, run, incoming):
    if _LANDING.get() != (root.resolve(), workspace, run, incoming):
        return False
    data = store.read(root)
    owner = next((e for e in queue_order.turns(data) if adopted(e) and e["preparation"]["run"] == run), None)
    if not owner or barrier(data, owner):
        return False
    p = owner["preparation"]
    try:
        return (enabled(owner) and (p["workspace"], p["run"], p["receipt"]["head"]) == (workspace, run, incoming)
                and inputs(root, data, owner) == p["input"])
    except (OSError, ValueError, Problem):
        return False
