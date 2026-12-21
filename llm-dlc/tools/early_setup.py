"""Queue policy for ordinary, explicitly delegated setup. No phase is started here."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
from pathlib import Path
import re

import durable_brief
import families
import queue_settings
import queue_state as store
import run_record
from queue_settings import Problem, effective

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
                             "draining", "attention", "queueReadRetry", "settings", "attempt", "withheldDecisions") if k in p} or None


def head(data):
    return next(iter(families.scope(data)), None)


def occupies_slot(entry):
    """A set-aside brief releases its slot once its controller stops."""
    p = entry.get("preparation") or {}
    if p.get("draining") or p.get("state") in ("reserved", "running"):
        return True
    return not entry.get("deadLetter") and p.get("state") in BUSY


def summary(data):
    current = head(data)
    active, ahead = [], []
    for e in store.everywhere(data):
        p = e.get("preparation") or {}
        if e is current or "setup-start" in e.get("done", ()):
            continue
        if occupies_slot(e):
            active.append(e["name"])
            ahead.append(e["name"])
        elif p.get("state") == "ready" and not e.get("deadLetter"):
            ahead.append(e["name"])
    return {**policy(data), "active": active, "ahead": ahead, "foreground": current and current["name"]}


def permit(p):
    return {k: p[k] for k in ("run", "family", "generation")}


def hold_boundary(data):
    """A later hold, turn or stop-after decision requires a new selection."""
    return store.digest([data.get("hold"), families.active(data),
                         [e["name"] for e in families.live(data) if effective(data, e).get("holdAfter") == "yes"]])


def held_selection(data, entry):
    selection = policy(data).get("whileHeld")
    if (not selection or not data.get("hold") or selection["name"] != entry["name"]
            or not enabled(entry) or selection["family"] != families.key_of(entry)
            or entry.get("state") != "queued" or entry.get("runs") or entry.get("done")
            or entry.get("deadLetter") or entry.get("intake", {}).get("pending")
            or not head(data) or head(data) is entry or selection["boundary"] != hold_boundary(data)
            or not re.fullmatch("[0-9a-f]{32}", selection["generation"])):
        return None
    p = entry.get("preparation")
    if p and p.get("retry") and p["state"] not in ("cancelled", "stale", "blocked"):
        return None
    if p and not p.get("retry"):
        if (p["state"] not in BUSY or p["generation"] != selection["generation"]
                or p["family"] != selection["family"] or p["input"] != selection["input"]):
            return None
    return selection


def barrier(data, entry):
    family = families.key_of(entry)
    if entry.get("deadLetter") or entry.get("state") in ("done", "removed"):
        return "entry is set aside or withdrawn"
    if entry.get("intake", {}).get("pending"):
        return "intake is pending"
    if entry.get("hold") or entry.get("parked") or entry.get("budgetStop"):
        return "the entry has a hold or stopped budget"
    if family in families.parks(data) or families.excluded(data, family):
        return "family is parked or excluded"
    selected = held_selection(data, entry)
    if data.get("hold") and not selected:
        return "queue held"
    if head(data) is entry:
        return None
    if policy(data)["paused"] and not selected:
        return "advance setup paused"
    if (data.get("assembly") or {}).get("mode", "pipeline") != "pipeline":
        return "assembly is not in pipeline mode"
    if selected:
        return None
    if families.keepers(data, queue_settings):
        return "an active brief holds later work"
    for earlier in families.live(data):
        if earlier is entry:
            return None
        if effective(data, earlier).get("holdAfter") == "yes":
            return "behind holdAfter"
    return "outside the live queue"


def permits(data):
    early, foreground = [], []
    current = head(data)
    for e in data["entries"]:
        p = e.get("preparation") or {}
        if (p.get("state") not in BUSY or not enabled(e)
                or p["family"] != families.key_of(e) or barrier(data, e)):
            continue
        (foreground if e is current else early).append(permit(p))
    return early, foreground


def eligible(data, e):
    if not enabled(e):
        return "not enabled"
    if e.get("state") != "queued" or e.get("runs") or e.get("done"):
        return "already started"
    if e.get("project") or e.get("member") or e.get("wholeBrief") or e.get("agent") or e.get("view"):
        return "separately owned workflow"
    if e.get("brief") or e.get("generatorRun") or e.get("awaiting"):
        return "requires a handoff"
    settings = effective(data, e)
    if settings["setup"] == "none" or settings["generate"] != "none":
        return "setup is not next"
    if not head(data) or head(data) is e:
        return "foreground priority"
    if reason := barrier(data, e):
        return reason
    p = e.get("preparation") or {}
    if p and not p.get("retry"):
        return p["state"]
    if p.get("draining"):
        return "waiting for prior execution"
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
    return store.digest([e["name"], families.key_of(e), rel, text, params, template, assets, deps])


def change(e, state, **extra):
    p = e["preparation"]
    if state not in OPEN | TERMINAL:
        raise Problem("unknown early setup state")
    updated = {**p, "state": state, **extra}
    for key in ("queueReadRetry", "blockedAt"):
        if key in extra and extra[key] is None:
            updated.pop(key, None)
    store.update_entry(e, preparation=updated)


def invalidate(e, reason, *, cancel=False):
    p = e["preparation"]
    field = "cancelledAt" if cancel else "invalidatedAt"
    change(e, "cancelled" if cancel else "stale", reason=reason, retry=False, queueReadRetry=None,
           draining=p["state"] in BUSY, **{field: store.audit_time()})


def reconcile(root, data):
    """Revoke old work in the same queue edit. A park only suspends its permit."""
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
    if (not p or p["state"] not in BUSY or p["run"] != name or permit(p) != ticket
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
    owner = head(data)
    if not owner or not adopted(owner) or barrier(data, owner):
        return False
    p = owner["preparation"]
    try:
        return (enabled(owner) and (p["workspace"], p["run"], p["receipt"]["head"]) == (workspace, run, incoming)
                and inputs(root, data, owner) == p["input"])
    except (OSError, ValueError, Problem):
        return False
