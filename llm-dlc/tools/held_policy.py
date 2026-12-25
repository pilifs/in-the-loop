"""History of private settings. The original hold document is always the only authority."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
import re
import secrets

import held_results as held
from factory.base import person
from factory.base.problem import Problem


def _terminal():
    if not person.at_terminal():
        raise Problem("only a person at their own terminal decides this")


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def _policy(row):
    return {"state": row["state"], "mayGo": sorted((row["decided"] or {}).get("mayGo", []))}


def _fingerprint(row):
    # A registration or note is independent of the decision and must survive a restore.
    return _hash([row["state"], row["decided"]])


def _sync(path):
    for name in (path, path.parent):
        fd = os.open(name, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _save(path, history):
    held.atomic_write(path, json.dumps(history, sort_keys=True) + "\n", private=True)
    _sync(path)


def _validate(settings):
    if settings["state"] not in (held.WAITS, held.KEPT, held.CLEARED) or not isinstance(settings["mayGo"], list):
        raise ValueError
    if any(not p or p.startswith(("/", "..")) or p == "." or os.path.normpath(p) != p for p in settings["mayGo"]):
        raise ValueError


def _reconcile(path, row):
    actual = _fingerprint(row)
    scope = _hash([row["repository"], row["id"], row["case"]])
    try:
        history = json.loads(path.read_bytes())
    except FileNotFoundError:
        history = dict(schema=1, scope=scope, initial=_policy(row), current=actual, changes=[])
        _save(path, history)
        return history
    if (history["schema"] != 1 or history["scope"] != scope or not isinstance(history["changes"], list)
            or not re.fullmatch("[0-9a-f]{64}", history["current"])):
        raise ValueError
    _validate(history["initial"])
    changes = history["changes"]
    known = set()
    for i, entry in enumerate(changes):
        datetime.fromisoformat(entry["at"])
        _validate(entry["after"])
        if entry["status"] != "gap":
            _validate(entry["before"])
            if (not re.fullmatch("C(?:[0-9a-f]{8}-)?[1-9][0-9]*", entry["id"]) or entry["id"] in known
                    or not re.fullmatch("[0-9a-f]{64}", entry["next"])):
                raise ValueError
            known.add(entry["id"])
        if entry["status"] == "pending" and i != len(changes) - 1:
            raise ValueError
        if entry["status"] not in ("applied", "aborted", "unknown", "pending", "gap"):
            raise ValueError
    dirty = False
    if changes and changes[-1]["status"] == "pending":
        entry = changes[-1]
        if actual == entry["next"] and actual != history["current"]:
            entry["status"] = "applied"
            history["current"] = actual
        elif actual == history["current"] and actual != entry["next"]:
            entry["status"] = "aborted"
        else:
            entry["status"] = "unknown"
        dirty = True
    if history["current"] != actual:
        changes.append(dict(status="gap", at=held.now(), after=_policy(row)))
        history["current"] = actual
        dirty = True
    if dirty:
        _save(path, history)
    return history


def _restricts(row, state, names):
    # Waiting also blocks unrelated uploads. Switching from waiting to kept can release them.
    return state == held.KEPT and (row["state"] == held.CLEARED or
            row["state"] == held.KEPT and all(held._let_go(name, row) for name in names))


@contextmanager
def _locked(row, *, protect=False):
    _terminal()
    folder = held.home() / row["id"]
    path = folder / "policy-history.json"
    try:
        with (folder / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            current = held._read(folder)
            if current != row:
                raise Problem("The hold changed. Preview again. No settings were applied.")
            try:
                journal = _reconcile(path, current)
            except (KeyError, ValueError, TypeError, AttributeError, IndexError):
                if not protect:
                    raise Problem(f"{row['id']} history is damaged. Restore policy-history.json from a private backup "
                                  "or set that file aside before a fresh preview. Keep hold.json intact.") from None
                journal = dict(schema=1, scope=_hash([row["repository"], row["id"], row["case"]]),
                               current=_fingerprint(row), initial=_policy(row), changes=[],
                               damaged=hashlib.sha256(path.read_bytes()).hexdigest())
            yield path, journal
    except (OSError, KeyError, ValueError, TypeError, AttributeError, IndexError):
        raise Problem("Cannot confirm the decision. Check history in private before trying again.") from None


def _write(row, after, path, history, restore=None):
    _terminal()
    if history.pop("damaged", None):
        # Preserve the exact original before any replacement. A failed backup stops the write.
        backup = path.with_name("policy-history.damaged-" + secrets.token_hex(8))
        os.link(path, backup)
        _sync(backup)
        history["epoch"] = secrets.token_hex(4) + "-"
        history["changes"].append(dict(status="gap", at=held.now(), after=_policy(row)))
    number = sum("id" in e for e in history["changes"]) + 1
    change = dict(id=f"C{history.get('epoch', '')}{number}", before=_policy(row), after=_policy(after),
                  at=held.now(), actor=os.getuid(), restored=restore, status="pending", next=_fingerprint(after))
    history["changes"].append(change)
    _save(path, history)
    held._write(path.parent, after)
    _sync(path.parent / "hold.json")
    history["current"], change["status"] = change["next"], "applied"
    _save(path, history)
    return change["id"]


def _settings(policy):
    return policy["state"] + "   named exceptions  " + (", ".join(json.dumps(p) for p in policy["mayGo"]) or "none")


def history(row):
    with _locked(row) as (_, journal):
        print(row["id"], "first observed", _settings(journal["initial"]))
        for entry in journal["changes"]:
            if entry["status"] == "gap":
                print("Gap in local history. An outside change was observed at", entry["at"], _settings(entry["after"]))
                continue
            print(entry["id"], entry["at"], entry["status"], _settings(entry["before"]), "->", _settings(entry["after"]))
        print("Current", _settings(_policy(row)))
        print("Restore uses the settings before an applied change. It leaves later participants and earlier transfers intact.")


def choose(row, state, sessions=(), may_go=(), restore=None):
    with _locked(row, protect=not restore and _restricts(row, state, may_go)) as (_, journal):
        if "damaged" in journal:
            print("Damaged history. Confirming this protective change preserves that file and begins a new history with a gap.")
        if journal["changes"] and journal["changes"][-1]["status"] in ("unknown", "gap"):
            print("Earlier settings changed outside the recorded history. Check this new preview carefully.")
        if restore:
            entry = next((e for e in journal["changes"] if e.get("id") == restore and e["status"] == "applied"), None)
            if not entry:
                raise Problem("No applied decision with this number. Check the private history.")
            state, may_go = entry["before"]["state"], entry["before"]["mayGo"]
        if state == row["state"] == held.WAITS:
            raise Problem("This hold already waits for a person.")
        names = [os.path.normpath(p.removeprefix(row["case"] + "/")) if not restore else p for p in may_go]
        if any(p.startswith(("/", "..")) or p == "." for p in names):
            raise Problem("name files or folders inside the case, such as runs")
        if (state != held.KEPT and names) or any(not s.strip() for s in sessions):
            raise Problem("Use named permissions only with keep and give a session ID.")
        after = dict(row, sessions=sorted(set(row["sessions"]) | set(sessions)), state=state,
                     decided=None if state == held.WAITS else {"mayGo": sorted(set(names))})
        return after, _hash(journal)


def apply(row, after, expected, reason, restore=None):
    _terminal()
    if not reason.strip():
        raise Problem("say why, for your own record. It stays on this machine")
    after = dict(after)
    with _locked(row, protect=not restore and _restricts(row, after["state"], _policy(after)["mayGo"])) as (path, journal):
        if expected != _hash(journal):
            raise Problem("The decision history changed. Preview again.")
        # A decision can only add participants. Preserve the private note and all other original fields.
        after = dict(row, state=after["state"], decided=after["decided"],
                     sessions=sorted(set(row["sessions"]) | set(after["sessions"])))
        _validate(_policy(after))
        at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        if after["state"] == held.WAITS:
            after["why"] += f"\n\nAdded {at} by person:\n{reason.strip()}"
        else:
            after["decided"] = dict(after["decided"], at=at, by=person.actor(), why=reason.strip())
        identity = _write(row, after, path, journal, restore)
    return identity, after


def preview(root, row, after):
    """The setting and the local evidence are separate. Never claim a completed delivery can be recalled."""
    import hold_impact
    rows = held.holds(root)
    if row not in rows:
        raise Problem("The hold changed. Preview again.")
    projected = [after if r == row else r for r in rows]
    print(f"{row['id']}  current   {_settings(_policy(row))}")
    print(f"{row['id']}  proposed  {_settings(_policy(after))}")
    for label, group in (("Now", rows), ("After", projected)):
        waits = [r["id"] for r in group if r["state"] == held.WAITS]
        kept = {s for r in group if r["state"] == held.KEPT for s in r["sessions"]}
        unknown = any(not r["sessions"] for r in group if r["state"] == held.KEPT)
        scope = "all uploads paused by " + ", ".join(waits) if waits else (
            f"{len(kept)} registered sessions held" + (", other participants unknown" if unknown else ""))
        print(f"{label}  {scope}")
    added = set(after["sessions"]) - set(row["sessions"])
    print("Retain all registrations. Add  " + (", ".join(json.dumps(s) for s in sorted(added)) or "none"))
    if after["state"] == held.KEPT:
        print("Registered sessions staying private  " + (", ".join(json.dumps(s) for s in after["sessions"]) or "unknown"))
        print("Check for missing reviewers, helpers and watchers. Add each with --session.")
        if not _policy(after)["mayGo"]:
            print("Measurements already on the line can stop a push. Check every version in runs before considering --may-go runs.")
    print("A named directory includes earlier versions and future files. Omitted exceptions lose permission.")
    if after["state"] == held.CLEARED:
        print("Clearing removes this hold only. Claims and other checks still apply.")
    evidence, lines = hold_impact.policy_effect(root, rows, projected)
    print("\n".join(lines))
    print("Outstanding transfers may proceed once permitted. This cannot recall a prior upload, publication or withdrawal.")
    return evidence


def command(root, args):
    import getpass
    import hold_impact
    _terminal()
    row = held._find(root, args.id)
    if input("Private settings, paths and sessions follow. In your own private terminal press Enter alone: "):
        return 1
    if args.action == "history":
        history(row)
        return 0
    restore = args.change
    if restore and (args.why or args.session or args.may_go):
        raise Problem("Restore takes a change number only. Give a fresh reason at the prompt.")
    if args.action != "keep" and (args.session or args.may_go):
        raise Problem("Use --may-go or --session with keep.")
    state = held.KEPT if args.action == "keep" else held.CLEARED
    after, expected = choose(row, state, args.session, args.may_go, restore)
    evidence = preview(root, row, after)
    reason = args.why or getpass.getpass("New private reason: ")
    if not reason.strip() or input("Type yes to apply this decision: ") != "yes":
        print("Nothing applied.")
        return 1
    _terminal()
    if not _restricts(row, after["state"], _policy(after)["mayGo"]):
        rows = held.holds(root)
        projected = [after if r == row else r for r in rows]
        if row not in rows or hold_impact.policy_effect(root, rows, projected)[0] != evidence:
            raise Problem("The hold or its effects changed. Preview again.")
    identity, result = apply(row, after, expected, reason, restore)
    print(f"{row['id']}  {result['state']}  {identity}. To preview the earlier settings run "
          f"{held.TOOL} restore {row['id']} {identity}")
    return 0
