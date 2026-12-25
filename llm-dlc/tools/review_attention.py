"""Append-only, local review decisions. Actor authority is checked again at the write boundary."""
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import date, datetime, timezone
import json
import os
import re

from factory.base import person
import review_index as index


@dataclass(frozen=True)
class Change:
    item: int
    expected: int
    basis: str
    before: tuple
    after: tuple


@dataclass(frozen=True)
class Preview:
    action: str
    verb: str
    inverse: str | None
    changes: tuple[Change, ...]


def terminal():
    if not person.at_terminal():
        raise index.Missing("Only a person at their own terminal can change review attention.")


def _id(value):
    if not re.fullmatch("A[1-9][0-9]{0,22}", value):
        raise index.Missing("Give an action number such as A17.")
    return value


def _stale(stale):
    if stale:
        raise index.Missing("Changed since preview or decision: " + ", ".join(f"R{n}" for n in stale)
                            + ". Nothing applied. Preview the group again.")


def _basis(db, num):
    # A restore from another backup could reuse a number and version. Pin the actual identity too.
    identity = db.execute("SELECT namespace,kind,identity,first FROM items WHERE id=?", (num,)).fetchone()
    if not identity:
        return None
    return index.digest(json.dumps(list(identity)))


def preview(path, verb, words):
    terminal()
    words = list(words)
    inverse = until = None
    if verb == "snooze":
        if len(words) < 3 or words[-2] != "--until" or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", words[-1]):
            raise index.Missing("Give review IDs and --until YYYY-MM-DD.")
        try:
            until = date.fromisoformat(words[-1])
        except ValueError:
            raise index.Missing("Invalid reminder date.") from None
        if until <= datetime.now(timezone.utc).date():
            raise index.Missing("Use a future date in UTC.")
        words, until = words[:-2], until.isoformat()
    if not words or verb not in ("undo", "snooze", "seen", "reopen"):
        raise index.Missing("Give review IDs or one action number to undo.")
    with index.connect(path, write=True) as db:
        changes, stale = [], []
        if verb == "undo":
            if len(words) != 1:
                raise index.Missing("Undo one action at a time.")
            inverse = _id(words[0])
            for r in db.execute("""SELECT m.*, i.version FROM action_items m JOIN items i ON i.id=m.item
                                   WHERE action=? ORDER BY item""", (inverse,)):
                current = index.schedule(db, r["item"])
                latest, = db.execute("SELECT max(expected) FROM action_items WHERE item=?", (r["item"],)).fetchone()
                recorded = json.loads(r["after"])
                if latest != r["expected"] or current[:2] != tuple(recorded[:2]):
                    stale.append(r["item"])
                old = json.loads(r["before"])
                # Revert the schedule without acknowledging evidence that arrived after the action.
                after = old[0], old[1], bool(old[2] or (current[2] and not recorded[2]))
                changes.append(Change(r["item"], r["version"], _basis(db, r["item"]), current, after))
            if not changes:
                raise index.Missing("That action is not on record.")
        else:
            after = ({"snooze": "snoozed", "seen": "seen", "reopen": "reopened"}[verb], until, False)
            selected = {}
            for word in words:
                item = index.resolve(db, word)
                selected[item["id"]] = item["version"]
            for num, version in sorted(selected.items()):
                changes.append(Change(num, version, _basis(db, num), index.schedule(db, num), after))
        _stale(stale)
        number, = db.execute("""INSERT INTO counter VALUES(1,1)
                                ON CONFLICT(slot) DO UPDATE SET last=last+1 RETURNING last""").fetchone()
    return Preview(f"A{number}", verb, inverse, tuple(changes))


def apply(path, plan):
    terminal()
    request = index.digest(json.dumps(asdict(plan), sort_keys=True))
    with index.connect(path, write=True) as db:
        recorded = db.execute("SELECT request FROM actions WHERE id=?", (plan.action,)).fetchone()
        if recorded:
            if recorded[0] != request:
                raise index.Missing("Action number already in use. Preview again.")
            return plan.action
        stale = []
        for change in plan.changes:
            row = db.execute("SELECT version FROM items WHERE id=?", (change.item,)).fetchone()
            if (not row or row[0] != change.expected or _basis(db, change.item) != change.basis
                    or index.schedule(db, change.item) != change.before):
                stale.append(change.item)
        _stale(stale)
        db.execute("INSERT INTO actions VALUES(?,?,?,?,?,?)",
                   (plan.action, plan.verb, plan.inverse, request, index.now(), os.getuid()))
        for c in plan.changes:
            db.execute("INSERT INTO action_items VALUES(?,?,?,?,?)",
                       (plan.action, c.item, c.expected, json.dumps(c.before), json.dumps(c.after)))
            db.execute("INSERT OR REPLACE INTO attention VALUES(?,?,?,?)", (c.item, *c.after))
            db.execute("UPDATE items SET version=version+1 WHERE id=?", (c.item,))
    return plan.action


def _label(state):
    return state[0] + (f" until {state[1]}" if state[1] else "") + (" (new evidence)" if state[2] else "")


def run(path, args):
    terminal()
    if args[:1] == ["retry"] and len(args) == 2:
        action = _id(args[1])
        with index.connect(path, write=True) as db:
            if not db.execute("SELECT 1 FROM actions WHERE id=?", (action,)).fetchone():
                raise index.Missing("No confirmed action with that number. Preview again.")
    else:
        plan = preview(path, args[0], args[1:])
        print(f"{plan.action}  {plan.verb}  {plan.inverse or ''}  local attention only")
        for change in plan.changes:
            print(f"  R{change.item}  {_label(change.before)} -> {_label(change.after)}")
        print("Holds, publication permissions and copies already served stay unchanged.")
        if input("Type yes to apply the whole group: ") != "yes":
            print("Nothing applied.")
            return 1
        action = apply(path, plan)
    print(f"Recorded {action}. To reverse it run python3 llm-dlc/tools/sync.py review undo {action}")
    return 0
