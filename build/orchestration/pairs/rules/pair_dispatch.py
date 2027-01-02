"""Freeze the instructions and named audience before asking for one signature."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import re
import unicodedata

from factory.base.problem import Problem
from factory.base.refs import encoded, key

PACKET = 128 * 1024
MESSAGE = 4096
MAX_SEATS = 32
ROUTES = {"codex": "queue", "claude": "relay", "agy": "paste"}
FORMAT = "pairs.dispatch.message/1"
SCOPE = "message-only"

# Keep the wording fixed wherever an assignment is derived again for verification.
PROCEDURE = "pairs/2"
QUICK_WORK = ("Quick tests only. Check python3 factory pairs mailbox on join and return. "
              "Preview the exact scope with --dry-run. Use --quick-only at preview and launch. "
              "Only automatic inclusion of factory/test_borders.py, llm-dlc/tools/test_architecture.py "
              "or verification/test_workflow_replay.py is exempt. "
              "No exception for edits, draws or named files. Stricter frozen terms prevail. "
              "Agree who checks the final series. Cite the run and revision for independent review.")
EARLIER_WORK = "Quick tests only."


def require(condition, reason="invalid dispatch document"):
    if not condition:
        raise Problem(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(document):
    return encoded(document).encode("ascii")


def identity(value):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value), "expected a dispatch ID")
    return value


def label(name):
    require(isinstance(name, str) and re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", name),
            "invalid participant label")
    return name


def unique(entries):
    result = {}
    for name, value in entries:
        require(name not in result, "duplicate field")
        result[name] = value
    return result


def decode(raw):
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise Problem("expected one UTF-8 JSON document") from None


# Some invisible modifiers are printable, including both variation selector ranges.
HIDDEN = re.compile(r"[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164"
                    r"\ufe00-\ufe0f\uffa0\U0001d159\U000e0100-\U000e01ef]")


def prose(text, limit=PACKET):
    require(isinstance(text, str) and text.strip(), "empty instructions")
    for ch in text:
        if ch != "\n" and (not ch.isprintable() or HIDDEN.match(ch)):
            raise Problem(f"control or hidden character U+{ord(ch):04X}")
    require(unicodedata.normalize("NFC", text) == text and len(text.encode()) <= limit,
            "use normalized UTF-8 within the byte limit")
    require("from filip" not in text.casefold(), "the reader supplies the sender")
    return text


# Catch obvious misroutes at draft and edit time. This is an aid to review.
# Authority is fixed by the protocol and cannot be widened by any prose.
DIRECT = re.compile(
    r"^[ ]*(?:[-*] )?(?:(?:please|now|go ahead and|you may) +)*"
    r"(?:land|push|publish|promote|git +push|jj +git +push|factory +change +land|"
    r"grant +(?:additional +)?permissions?|permission +granted)\b", re.MULTILINE)
MENTION = re.compile(r"\b(?:land(?:ing|ings|ed)?|push(?:es|ed)?|publish|promote|permissions?)\b", re.IGNORECASE)


def mentions_direct_channel(manifest):
    return any(MENTION.search(text) for text in (
        manifest["message"], manifest["everybody"], *(s["text"] for s in manifest["sections"])))


def message(text, limit=PACKET):
    text = prose(text, limit)
    require(not DIRECT.search(unicodedata.normalize("NFKC", text).casefold().strip()),
            "use the direct channel for landing, publishing or permission decisions")
    return text


def names(values):
    require(isinstance(values, list) and 1 <= len(values) <= MAX_SEATS, "select 1 to 32 recipients")
    require(len({label(v).casefold() for v in values}) == len(values), "duplicate recipient")
    return values


def packet(raw):
    """Audience and sections are independent. Never replace a missing seat with an extra one."""
    require(len(raw) <= PACKET, "packet exceeds 128 KiB")
    return validate_packet(decode(raw))


def deadline(doc):
    value = doc.get("expires")
    require(isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value),
            "give the final draft an expiry in UTC as YYYY-MM-DDTHH:MM:SSZ")
    try:
        return int(datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())
    except (ValueError, OverflowError):
        raise Problem("invalid UTC expiry") from None


def landed(section):
    if "after" not in section:
        return []
    condition = section["after"]
    require(isinstance(condition, dict) and set(condition) == {"landed"}, "only after.landed is supported")
    revisions = condition["landed"]
    require(isinstance(revisions, list) and 1 <= len(revisions) <= 32
            and all(isinstance(r, str) and re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", r) for r in revisions)
            and len(set(revisions)) == len(revisions), "give distinct full commit IDs for after.landed")
    return revisions


def validate_packet(doc):
    fields = {"seats", "message", "everybody", "sections"}
    require(isinstance(doc, dict) and set(doc) in (fields, fields | {"expires"}))
    audience = names(doc["seats"])
    message(doc["message"], MESSAGE)
    message(doc["everybody"])
    require(isinstance(doc["sections"], list))
    covered = set()
    for section in doc["sections"]:
        require(isinstance(section, dict) and set(section) in ({"members", "text"}, {"members", "text", "after"}))
        landed(section)
        group = names(section["members"])
        require(not covered.intersection(group), "a recipient belongs to two sections")
        covered.update(group)
        message(section["text"])
    missing = set(audience) - covered
    require(not missing, "missing section for " + ", ".join(sorted(missing)))
    if "expires" in doc:
        deadline(doc)
    if "expires" in doc or any(landed(s) for s in doc["sections"]):
        require(covered == set(audience), "remove excluded seats and empty groups from the final draft")
    return doc


def freeze(raw, *, scope, occurrence, author, seats):
    doc = packet(raw)
    require([s["name"] for s in seats] == doc["seats"], "recipient order or membership changed")
    require(len({identity(s["owner"]) for s in seats}) == len(seats), "duplicate destination")
    for s in seats:
        require(s["client"] in ROUTES and s["role"] in ("worker", "reviewer", "actions", "advisor", "log"),
                "unsupported client or role, watcher excluded")
        for field in ("team", "round"):
            label(s[field])
    return dict(format=FORMAT, scope=identity(scope), draft=identity(occurrence), author=label(author),
                source=digest(raw), packet=doc, recipients=seats)


def select(draft, expiry, *, exclude=(), edit=None):
    """The exact object that the person reviews, the signer signs and the reader verifies."""
    require(type(expiry) is int and expiry > 0, "expected an expiry time")
    doc = draft["packet"]
    omit = set(exclude)
    if "expires" in doc:
        require(not omit and edit in (None, doc["message"]) and expiry == deadline(doc),
                "the approved draft must match the frozen text, recipients and expiry")
    require(omit <= set(doc["seats"]) and len(omit) < len(doc["seats"]), "invalid or empty selection")
    chosen = [dict(s, route=ROUTES[s["client"]], delivery=key([draft["draft"], s["name"]]))
              for s in draft["recipients"] if s["name"] not in omit]
    keep = {s["name"] for s in chosen}
    sections = [dict(group, members=[n for n in group["members"] if n in keep])
                for group in doc["sections"] if keep.intersection(group["members"])]
    body = doc["message"] if edit is None else message(edit, MESSAGE)
    selected = dict(format=FORMAT, authority=SCOPE, scope=draft["scope"], draft=draft["draft"], proposal=key(draft),
                author=draft["author"], edited=body != doc["message"], expires=expiry,
                message=body, everybody=doc["everybody"], recipients=chosen, sections=sections)
    if "group" in draft:
        selected["group"] = draft["group"]
    if "standing" in draft:
        selected["standing"] = draft["standing"]
    return selected


def current_rounds(message, updates):
    """A new personal signature may follow the same recipients across rounds of their team."""
    require(updates and isinstance(updates, dict) and "group" in message and not message["edited"]
            and "standing" not in message and "blanket" not in message, "expected an ordinary group approval")
    seats = {s["name"]: s for s in message["recipients"]}
    require(updates.keys() <= seats.keys(), "different audience")
    for section, request in zip(message["sections"], message["group"].get("requests", [])):
        if request.get("category") in ("answer", "close"):
            require(updates.keys().isdisjoint(section["members"]), "answer or close belongs to the earlier round")
    for name, update in updates.items():
        seat = seats[name]
        require(isinstance(update, dict) and set(update) == {"round", "assignment", "binding"}
                and seat["role"] in ("worker", "reviewer") and label(update["round"]) != seat["round"]
                and update["assignment"] == key(["assignment", name, seat["team"], update["round"]])
                and identity(update["binding"]), "invalid new assignment")
        seat.update(update)
    message["currentRounds"] = updates


def verify_selection(draft, manifest):
    """Rebuild every derived field, including the per-seat delivery IDs and the routes."""
    try:
        chosen = names([s["name"] for s in manifest["recipients"]])
        omitted = set(draft["packet"]["seats"]) - set(chosen)
        expected = select(draft, manifest.get("renewed", manifest["expires"]), exclude=omitted, edit=manifest["message"])
        if "currentRounds" in manifest:
            require(not omitted and "blanket" not in manifest and "standing" not in manifest)
            current_rounds(expected, manifest["currentRounds"])
        if "renewed" in manifest:
            require("group" in draft and "blanket" not in manifest and
                    manifest["renewed"] == deadline(draft["packet"]) < manifest["expires"])
            expected.update(expires=manifest["expires"], renewed=manifest["renewed"])
        if "blanket" in manifest:
            require("group" in draft and not omitted and "chat" not in manifest)
            expected["blanket"] = manifest["blanket"]
        if "selection" in manifest:
            require("intake" in draft and "group" in draft and not omitted and not manifest["edited"]
                    and {"standing", "blanket", "chat", "renewed", "currentRounds"}.isdisjoint(manifest),
                    "unexpected approval route on a one-time assignment")
            expected["selection"] = identity(manifest["selection"])
        if "group" in draft and "chat" in manifest:
            expected["chat"] = manifest["chat"]  # Verified by the signed group and permission.
        require(canonical(expected) == canonical(manifest), "selection no longer matches the draft")
    except (KeyError, TypeError, ValueError):
        raise Problem("invalid dispatch selection") from None


def instructions(manifest, name):
    for section in manifest["sections"]:
        if name in section["members"]:
            return (manifest["message"], manifest["everybody"], section["text"])
    raise Problem("this recipient is outside the selection")
