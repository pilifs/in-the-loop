"""A synthetic terminal boundary. No live configuration, board permit or messaging path."""
import json

from factory.base.refs import encoded
from factory.contracts.pairs_briefing_v1 import check as contract
from factory.operational import database
from factory.rules import pair_briefing as rules
from factory.services import pair_briefing_store as store

INVALID = (OSError, ValueError, KeyError, TypeError, IndexError, OverflowError, RecursionError)


def checked(view, at):
    """Use the unmodified release checker, including the bytes Factory would print."""
    if view in (store.UNAVAILABLE, store.WITHHELD):
        return view
    if view["canRefresh"] is not False or view["interpreter"]["state"] != "unknown":
        raise ValueError("unexpected briefing capability")
    raw = (json.dumps(view, ensure_ascii=False, allow_nan=False) + "\n").encode()
    return contract.validate("briefing", raw, status=200, now=at)


def project(state, scope, epoch, version, at):
    try:
        return checked(rules.project(state, scope, epoch, version, at), at)
    except INVALID:
        # A malformed or oversized projection cannot keep an older claim alive.
        return store.UNAVAILABLE.copy()


def execute(operation, name, *, stream=None):
    """Read one bounded, versioned input. Never echo private assertions or file paths on error."""
    try:
        if operation == "init":
            return store.create(name)
        if operation == "status":
            return store.status(name)
        if operation == "read":
            return store.read(name, validate=checked)
        if operation in ("ingest", "rebuild"):
            return store.update(name, None, rules.apply, project, rebuild=operation == "rebuild")
        if operation in ("observe", "record"):
            raw = stream.read(store.BATCH+1)
            if len(raw) <= store.BATCH:
                batch = contract.parse(raw)
                if type(batch) is dict and batch.get("op") == operation and len(encoded(batch)) <= store.BATCH:
                    return store.update(name, batch, rules.apply, project)
        raise ValueError("invalid operation")
    except database.Error as error:
        if str(error) in ("busy", "conflict", "exists", "interrupted"):
            return {"state": str(error)}
        return {"state": "unavailable"}
    except INVALID:
        return {"state": "invalid-input"}
