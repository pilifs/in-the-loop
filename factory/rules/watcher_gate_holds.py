"""Reconcile the complete installed holds --json response with original assignments, never display tips."""
from __future__ import annotations

import json
import re

from factory.rules.watcher_gates import Refusal, digest, fields, name, number, require, version

COMMAND = ["/usr/local/lib/itl-pairs/dispatch", "holds", "--json"]
IDENTITY = ("window", "team", "round", "batch")


def certain(ok, why):
    require(ok, "holds." + why, impact="group")


def unique(pairs):
    data = dict(pairs)
    certain(len(pairs) == len(data), "duplicate-key")
    return data


def hold_id(row):
    certain(type(row["window"]) is str and re.fullmatch(r"B[1-9][0-9]{0,11}", row["window"])
            and name(row["team"]) and name(row["round"]) and digest(row["batch"]), "identity")
    return tuple(row[k] for k in IDENTITY)


def response(reply, installed, length):
    fields(reply, "argv installed exit stdout stderr", "holds.protocol", impact="group")
    certain(reply["installed"] == installed and reply["argv"] == COMMAND, "installation")
    certain(type(reply["exit"]) is int and reply["exit"] == 0 and reply["stderr"] == "", "failed")
    certain(type(reply["stdout"]) is str, "output")
    try:
        rows = json.loads(reply["stdout"], object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise Refusal("holds.malformed", impact="group") from None
    certain(type(rows) is list, "output")
    indexed = {}
    for row in rows:
        fields(row, IDENTITY, "holds.row", optional=("current", "revision"), impact="group")
        ident = hold_id(row)
        certain(ident not in indexed, "duplicate")
        # The current seat is evidence about the original round only while it
        # still names that round. It is never a substitute for its history.
        certain("current" not in row or name(row["current"]), "display")
        certain("revision" not in row or "current" in row and (
            row["revision"] is None or digest(row["revision"], (length,))), "display")
        indexed[ident] = row.get("revision") if row.get("current") == row["round"] else None
    return indexed


def history(p, members, installed, reply, inventory):
    """Return unresolved starts and durable facts which must not disappear between probes."""
    visible = response(reply, installed, len(p["revision"]))
    fields(inventory, "version repository head seq starts", "holds.inventory", impact="group")
    certain(version(inventory) and inventory["repository"] == p["repository"] and number(inventory["seq"], 1)
            and inventory["head"] == members["head"] and inventory["seq"] == members["seq"]
            and type(inventory["starts"]) is list, "history")
    unresolved, retained, windows, batches = {}, {}, {}, {}
    for start in inventory["starts"]:
        fields(start, (*IDENTITY, "scope", "grant", "assignment", "handoffs", "release"),
               "holds.start", impact="group")
        ident = hold_id(start)
        window, team, round_name, batch = ident
        certain(ident not in retained and all(digest(start[k]) for k in ("scope", "grant", "assignment")),
                "ambiguous-start")
        binding = (start["grant"], start["scope"])
        certain(windows.setdefault(window, binding) == binding and batches.setdefault(batch, window) == window,
                "contradiction")
        handoffs = start["handoffs"]
        certain(type(handoffs) is list, "originals")
        seen = {}
        for row in handoffs:
            fields(row, "handoff revision", "holds.original", impact="group")
            certain(digest(row["handoff"], (32, 64)) and row["handoff"] not in seen
                    and digest(row["revision"], (len(p["revision"]),)), "originals")
            seen[row["handoff"]] = row["revision"]
        release = start["release"]
        if release is None:
            unresolved[ident] = start
        else:
            # Only a trusted historical verifier can attest this original-scope terminal signature.
            expected = dict(format="pairs.dispatch.lift/1", scope=start["scope"], grant=start["grant"],
                            batch=batch, team=team, round=round_name)
            fields(release, "actor verified document", "holds.release", impact="group")
            certain(release["actor"] == "Filip" and release["verified"] is True
                    and release["document"] == expected, "release")
        retained[ident] = (binding, start["assignment"], seen, release is not None)
    certain(visible.keys() == unresolved.keys(), "incomplete")
    for ident, displayed in visible.items():
        certain(not displayed or displayed in retained[ident][2].values(), "display-history")
    return unresolved, retained


def continuity(previous, current):
    for ident, (binding, assignment, seen, released) in previous.items():
        certain(ident in current, "missing-history")
        new, owner, handoffs, lifted = current[ident]
        certain(new == binding and owner == assignment and seen.items() <= handoffs.items()
                and (not released or lifted), "history-changed")


def check(p, unresolved, ancestry, assignments):
    """An independent candidate needs complete commit ownership even before the first held handoff."""
    for (_, team, round_name, _), start in unresolved.items():
        linked = (team, round_name) == (p["team"], p["round"]) or start["assignment"] in assignments
        linked |= any(h["handoff"] == p["handoff"] or h["revision"] in ancestry for h in start["handoffs"])
        require(not linked, "holds.active", "wait")
