"""Offline examples and semantic checks. No transport, grant, clock or history access."""
import copy
import hashlib
import json
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator, ValidationError

HERE = Path(__file__).resolve().parent
POST = {"pairing", "refresh"}
ACTIVE = ("queued", "reviewing", "publishing")
ERRORS = {400: {"invalid"}, 413: {"too-large"}, 415: {"media-type"}, 401: {"unpaired"},
          403: {"withheld"}, 409: {"selection-changed", "conflict", "busy"}, 429: {"limited"},
          503: {"unavailable", "paused", "offline"}}
ID_FIELDS = ("scope", "epoch", "requestId", "mode")
MAX = (1 << 53) - 1
PATH = "/v1/pairs-briefing"
OPERATIONS = {
    ("POST", PATH + "/session"): ("pairing", {200: "session"}),
    ("DELETE", PATH + "/session"): (None, {204: None}),
    ("GET", PATH): (None, {200: "briefing"}),
    ("POST", PATH + "/refreshes"): ("refresh", {202: "receipt", 200: "receipt"}),
    ("GET", PATH + "/refreshes"): (None, {200: "list"}),
}


def require(ok):
    if not ok:
        raise ValueError("inconsistent briefing")


def reject(_):
    raise ValueError("invalid number")


def unique(entries):
    obj = dict(entries)
    require(len(entries) == len(obj))
    return obj


def parse(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=reject, parse_float=reject)


SCHEMA = parse((HERE / "briefing.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
ROOT = Draft202012Validator(SCHEMA)
TYPES = {ref["$ref"].split("/")[-1]: ROOT.evolve(schema=ref) for ref in SCHEMA["oneOf"]}


def strings(value):
    if isinstance(value, str):
        # JSON Schema '$' can also match just before a final LF.
        require(value.isascii() and value.isprintable() and value == value.strip())
    elif isinstance(value, list):
        for v in value:
            strings(v)
    elif isinstance(value, dict):
        for v in value.values():
            strings(v)


def copyable(text):
    """What a person types to approve a group of messages must not be there to copy."""
    return re.search(r"\b\d+-(?:all|\d+)\b|\bdispatch-(?:approve|show|close)\b", text, re.I)


def prose(row, keys):
    for field in keys:
        text = row[field]
        if text is not None:
            # A decimal number or a time of day is text. An address, a path or an option is not.
            require(not re.search(r"(?<!\d)\.(?! |$)|\.(?!\d| |$)|\d\.\d+\.\d|(?<!\d):|:(?!\d)|[a-fA-F0-9]{32}|--", text))
            require(not copyable(text))


def index(rows, key="id"):
    by_id = {r[key]: r for r in rows}
    require(len(by_id) == len(rows))
    return by_id


def window(doc, now):
    start, end = doc["checkedAtMs"], doc["expiresAtMs"]
    require(0 < end - start <= 60_000 and (now is None or start <= now < end))


def freshness(row, subjects, cut):
    f, reasons = row["freshness"], row["reasons"]
    review, evidence = row["reviewedAtMs"], row["evidenceAtMs"]
    require(all(t is None or t <= cut for t in (review, evidence)))
    deps = set(row["dependsOn"])
    require(deps <= subjects.keys() and row["id"] not in deps)
    for reason in reasons:
        source, seat, at = reason["subjectId"], reason["seatId"], reason["atMs"]
        require(source in subjects and (source in deps or source == row["id"]))
        require(seat is None or seat in index(subjects[source]["seats"]))
        require(at is None or at <= cut)
        require(at is None or evidence is None or reason["kind"] == "age" or at <= evidence)
        if reason["kind"] == "linked":
            require(source in deps)
    require(len({(r["kind"], r["subjectId"], r["seatId"]) for r in reasons}) == len(reasons))
    kinds = {r["kind"] for r in reasons}
    if f == "unknown":
        require("gap" in kinds)
    elif f == "unreviewed":
        require(review is None and evidence is not None and not reasons)
    else:
        require(review is not None and evidence is not None and "gap" not in kinds)
        if f == "current":
            require(not reasons and evidence <= review)
            for dep in deps:
                require(subjects[dep]["freshness"] == "current" and subjects[dep]["evidenceAtMs"] <= evidence)
        elif f == "aged":
            require(kinds == {"age"})
        else:
            require(kinds - {"age"})


def briefing(doc):
    rows, items = doc["subjects"], doc["items"]
    seats = [s for row in rows for s in row["seats"]]
    index(rows + items + seats)
    require(not any(copyable(name) for name in (doc["interpreter"]["label"], *(s["name"] for s in seats))))
    by_id = index(rows)
    complete = doc["coverage"] == "complete"
    if not rows:
        require(not complete and not items)
    else:
        require(sum(s["type"] == "general" for s in rows) == 1)
    # A gap ends its own target as unavailable. It must not stop the review of all others.
    require(not doc["canRefresh"] or rows and doc["interpreter"]["state"] == "ready")
    # Partial coverage has to show where. Otherwise current rows look like the whole picture.
    require(complete or not rows or any(r["freshness"] == "unknown" for r in rows + items))
    require(sum(i["area"] == "headline" for i in items) <= 1)
    for row in rows + items:
        freshness(row, by_id, doc["checkedAtMs"])
        if row["freshness"] == "unknown":
            require(not complete)
    for s in rows:
        prose(s, ("summary", "waitingFor", "earlier"))
        if s["earlier"] is not None:
            # Never the words about another assignment or a retired owner.
            require(s["freshness"] in ("changed", "aged"))
            require(not any(r["kind"] == "assignment" and r["subjectId"] == s["id"] for r in s["reasons"]))
        roles = [seat["role"] for seat in s["seats"]]
        if s["type"] == "general":
            require(not roles and s["state"] in ("other", "unknown") and s["waitingFor"] is None)
        else:
            require(len(set(roles)) == len(roles))
            require(len(roles) == 2 or s["freshness"] == "unknown")
        if s["freshness"] == "current":
            require(s["state"] != "unknown" and s["summary"] is not None)
            if s["state"] in ("waiting", "decision"):
                require(s["waitingFor"] is not None)
        else:
            require(s["state"] == "unknown" and s["summary"] is None and s["waitingFor"] is None)
    for i in items:
        prose(i, ("title", "body", "gate"))
        require(set(i["owners"]) <= set(i["dependsOn"]))
        require((i["queueId"] is not None) == (i["area"] == "queue"))
        if i["freshness"] == "current":
            require(i["title"] and i["body"])
            require(complete or i["area"] != "headline")
        else:
            require(i["title"] is None and i["body"] is None and i["gate"] is None)
        group = i["group"]
        if group:
            require(i["area"] in ("action", "queue"))
            if group["state"] == "pending":
                require(i["freshness"] == "current" and group["number"] and group["revision"])
            else:
                require(i["freshness"] != "current" and group["number"] is None and group["revision"] is None)
                require(any(r["kind"] in ("group", "gap") for r in i["reasons"]))


def receipt(doc, now):
    targets, state = doc["targets"], doc["state"]
    require(targets == sorted(targets) and (doc["mode"] == "all" or len(targets) <= 64))
    start, update, end = doc["createdAtMs"], doc["updatedAtMs"], doc["deadlineMs"]
    require(0 < end - start <= 300_000 and start <= update and (now is None or update <= now))
    require((update >= end) == (state == "expired"))
    if state in ACTIVE:
        require(not doc["results"] and (now is None or now < end))
        return
    require([r["id"] for r in doc["results"]] == targets)
    outcomes = {r["outcome"] for r in doc["results"]}
    done = {"updated", "unchanged"}
    if state == "published":
        require(outcomes <= done)
    elif state == "partial":
        require(outcomes - done and outcomes & (done | {"changed-again"}))
    elif state == "failed":
        require(outcomes <= {"failed", "unavailable"})
    else:
        require(outcomes == {state})


def same(left, right, keys):
    return all(left[k] == right[k] for k in keys)


def receipts(doc):
    rows = doc["requests"]
    index(rows, "requestId")
    require(rows == sorted(rows, key=lambda r: (-r["updatedAtMs"], r["requestId"])))
    require(sum(r["state"] in ACTIVE for r in rows) <= 1)
    for row in rows:
        require(same(row, doc, ("scope", "epoch")))
        receipt(row, doc["checkedAtMs"])
        if row["state"] in ACTIVE:
            require(doc["expiresAtMs"] <= row["deadlineMs"])


def validate(kind, raw, *, status=None, now=None):
    """Check a single body. Supply the response status and a trusted fixture clock when available."""
    try:
        require(kind in TYPES and type(raw) is bytes and len(raw) <= (8192 if kind in POST else 262144))
        require(now is None or type(now) is int and 0 < now <= MAX)
        doc = parse(raw)
        TYPES[kind].validate(doc)
        strings(doc)
        if kind in ("briefing", "list"):
            window(doc, now)
            (briefing if kind == "briefing" else receipts)(doc)
        elif kind == "refresh":
            require(doc["targets"] == sorted(doc["targets"]))
        elif kind == "receipt":
            receipt(doc, now)
        elif kind == "session" and now is not None:
            require(0 < doc["expiresAtMs"] - now <= 7_200_000)
        if kind == "error":
            require(type(status) is int and doc["code"] in ERRORS.get(status, set()))
        elif kind in POST:
            require(status is None)
        elif status is not None:
            expect = 202 if kind == "receipt" and doc["state"] in ACTIVE else 200
            require(type(status) is int and status == expect)
        return doc
    except (KeyError, ValueError, TypeError, RecursionError, OverflowError, ValidationError):
        raise ValueError("invalid briefing body") from None


def body(method, path, raw, *, status=None, now=None):
    """Offline direction check. No status means request. Empty means exactly zero bytes."""
    require((method, path) in OPERATIONS)
    kind, responses = OPERATIONS[method, path]
    if status is not None:
        require(type(status) is int and (status in responses or status in ERRORS))
        kind = "error" if status in ERRORS else responses[status]
    if kind is None:
        require(type(raw) is bytes and not raw)
        return None
    doc = validate(kind, raw, status=status, now=now)
    if kind == "error" and doc["code"] in {"busy", "selection-changed", "conflict", "paused", "offline"}:
        require((method, path) == ("POST", PATH + "/refreshes"))
    return doc


def match(view, intent, result):
    """Compare already validated examples at acceptance. This has no authorization semantics."""
    require(view["canRefresh"] and same(view, intent, ("scope", "epoch", "selectionRevision")))
    require(same(intent, result, ID_FIELDS))
    roster = index(view["subjects"])
    if intent["mode"] == "all":
        require(result["targets"] == sorted(roster))
    else:
        require(intent["targets"] == result["targets"])
        require(all(t in roster and roster[t]["type"] == "pair" for t in intent["targets"]))


def follows(old, new):
    """Compare observations in a single stream. A reset needs a new baseline."""
    require(same(old, new, ("schema", "scope", "epoch")))
    if old == new:
        return
    if old["schema"] == "pairs.refresh-status/1":
        require(same(old, new, (*ID_FIELDS, "targets", "createdAtMs", "deadlineMs")))
        require(old["state"] in ACTIVE and old["updatedAtMs"] <= new["updatedAtMs"])
        if new["state"] in ACTIVE:
            require(ACTIVE.index(old["state"]) <= ACTIVE.index(new["state"]))
    else:
        require(old["schema"] == "pairs.briefing/1" and old["version"] < new["version"])
        require(old["checkedAtMs"] <= new["checkedAtMs"])
        if old["selectionRevision"] == new["selectionRevision"]:
            def roster(doc):
                return {s["id"]: (s["type"], index(s["seats"])) for s in doc["subjects"]}
            require(roster(old) == roster(new))
        # Without a new review the earlier text is the one that was accepted, or nothing.
        before = index(old["subjects"])
        for s in new["subjects"]:
            was = before.get(s["id"])
            if was and s["earlier"] is not None:
                # An omitted assignment reason cannot make an old owner's words portable.
                require(was["type"] == s["type"] and index(was["seats"]) == index(s["seats"]))
                if was["reviewedAtMs"] == s["reviewedAtMs"]:
                    require(s["earlier"] in (was["summary"], was["earlier"]))


def inventory(folder, expected=None):
    """Compare the whole tree to the pin before relying on the corpus."""
    require(not folder.is_symlink() and folder.is_dir())
    manifest = folder / "SHA256SUMS"
    require(not manifest.is_symlink() and manifest.is_file())
    raw = manifest.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    require(expected is None or digest == expected)
    records = []
    for p in sorted(folder.rglob("*")):
        name = p.relative_to(folder).as_posix()
        require(not p.is_symlink())
        if p.is_dir():
            require(name in ("examples", "rejected", "__pycache__"))
            continue
        require(p.is_file())
        if p == manifest or re.fullmatch(r"__pycache__/check[.][\w.-]+[.]pyc", name):
            continue
        size = p.stat().st_size
        require(size <= 262144)
        records.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {name}\n")
    require("".join(records).encode("ascii") == raw)
    return digest


def refused(check, *args, **kwargs):
    try:
        check(*args, **kwargs)
    except ValueError:
        return
    raise AssertionError("unexpected acceptance")


def encode(obj):
    return json.dumps(obj, separators=(",", ":"), allow_nan=False).encode("ascii")


def examples(vectors):
    values = {}
    types = vectors["accepted"].copy()
    for group, folder in (("accepted", "examples"), ("rejected", "rejected")):
        require({f"{name}.json" for name in vectors[group]} == {p.name for p in (HERE / folder).iterdir()})
        for name, (kind, status) in vectors[group].items():
            raw = (HERE / folder / (name + ".json")).read_bytes()
            if group == "accepted":
                values[name] = validate(kind, raw, status=status)
            else:
                refused(validate, kind, raw, status=status)
    # Never store usable pairing material. Expand only these templates, only offline.
    for name, template in vectors["templates"].items():
        field = "proof" if name == "pairing" else "session"
        require(template[field] is None)
        kind, status = ("pairing", None) if name == "pairing" else ("session", 200)
        types[name] = [kind, status]
        obj = dict(template, **{field: "0" * 64})
        values[name] = validate(kind, encode(obj), status=status, now=1900000000000)
    for case in vectors["mutations"]:
        base, path = case["base"], case["path"]
        obj = holder = copy.deepcopy(values[base])
        kind, status = types[base]
        for k in path[:-1]:
            holder = holder[int(k)] if isinstance(holder, list) else holder[k]
        holder[int(path[-1]) if isinstance(holder, list) else path[-1]] = case["value"]
        refused(validate, kind, encode(obj), status=status)
    for case in vectors["comparisons"]:
        rule = {"match": match, "follows": follows}[case["rule"]]
        args = [values[name] for name in case["examples"]]
        if case["accept"]:
            rule(*args)
        else:
            refused(rule, *args)
    return values


def boundaries(values):
    # Stopping at the schema misses byte limits, lexical numbers and duplicate keys.
    intent = encode(values["02-refresh-selected"])
    base = encode(values["01-briefing"])
    for kind, raw, limit in (("refresh", intent, 8192), ("briefing", base, 262144)):
        validate(kind, raw.ljust(limit))
        refused(validate, kind, raw.ljust(limit+1))
        for invalid in (b"\xef\xbb\xbf" + raw, raw + b"\xff", raw + b"{}", b'{"sch\\u0065ma":0,' + raw[1:]):
            refused(validate, kind, invalid)
    for bad in (b"1.0", b"1e0", b"NaN", b"Infinity", b"true"):
        refused(validate, "briefing", base.replace(b'"version":1', b'"version":'+bad))
    for name, kind in (("01-briefing", "briefing"), ("receipt-list", "list")):
        doc = values[name]
        validate(kind, encode(doc), now=doc["checkedAtMs"])
        refused(validate, kind, encode(doc), now=doc["checkedAtMs"]-1)
        refused(validate, kind, encode(doc), now=doc["expiresAtMs"])
    refused(validate, "error", encode(values["error-withheld"]), status=503)
    refused(validate, "receipt", encode(values["05-published"]), status=202)
    refused(validate, "receipt", encode(values["03-queued"]), status=200)
    refused(validate, "session", encode(values["read-session"]), now=1900000000000-1)

    # An opaque ID can be well formed and still identify the wrong kind of target.
    view, selected, queued = (values[k] for k in ("01-briefing", "02-refresh-selected", "03-queued"))
    for target in (view["subjects"][0]["seats"][0]["id"], view["subjects"][-1]["id"], view["items"][0]["id"]):
        refused(match, view, dict(selected, targets=[target]), dict(queued, targets=[target]))
    all_receipt = values["all-queued"]
    refused(match, view, values["04-refresh-all"], dict(all_receipt, targets=all_receipt["targets"][:-1]))
    replacement = dict(values["owner-replaced"], selectionRevision=view["selectionRevision"])
    refused(follows, view, replacement)
    for wrong in (dict(queued, requestId="0"*32), dict(queued, targets=[view["subjects"][1]["id"]])):
        refused(match, view, selected, wrong)
    beat, busy = values["heartbeat"], values["reviewing"]
    for wrong in (dict(beat, epoch="0"*32), dict(beat, checkedAtMs=view["checkedAtMs"]-1)):
        refused(follows, view, wrong)
    refused(follows, values["publishing"], dict(busy, updatedAtMs=values["publishing"]["updatedAtMs"]))
    refused(validate, "refresh", intent, status=200)
    refused(validate, "briefing", base, now=True)

    # An earlier text without a new review is a repetition. It can disappear and never say something new.
    changed = copy.deepcopy(values["06-linked-change"])
    changed["subjects"][0]["earlier"] = None
    follows(view, changed)
    changed["subjects"][0]["earlier"] = "The label samples are complete."
    refused(follows, view, changed)
    replacement = copy.deepcopy(values["06-linked-change"])
    replacement["selectionRevision"] = values["owner-replaced"]["selectionRevision"]
    replacement["subjects"][0]["seats"][1]["id"] = f"{888:032x}"
    validate("briefing", encode(replacement))
    refused(follows, view, replacement)
    replacement["subjects"][0]["earlier"] = None
    follows(view, replacement)
    spoken = copy.deepcopy(view)
    for text in ("At 19:39 it had 1.6 of 2 pages.", "Rounds 2 to 3 repair the paste step. Decide on group 16."):
        spoken["items"][2]["body"] = text
        validate("briefing", encode(spoken))

    path = PATH + "/refreshes"
    for method, route, name, status in (
        ("POST", PATH + "/session", "pairing", None), ("POST", PATH + "/session", "read-session", 200),
        ("GET", PATH, "01-briefing", 200), ("POST", path, "02-refresh-selected", None),
        ("POST", path, "03-queued", 202), ("POST", path, "05-published", 200),
        ("GET", path, "receipt-list", 200), ("POST", path, "error-busy", 409),
    ):
        body(method, route, encode(values[name]), status=status)
    for method, route in (("GET", PATH), ("GET", path), ("DELETE", PATH + "/session")):
        body(method, route, b"")
        refused(body, method, route, intent)
    body("DELETE", PATH + "/session", b"", status=204)
    refused(body, "DELETE", PATH + "/session", b"{}", status=204)
    refused(body, "GET", PATH, encode(values["error-offline"]), status=503)
    refused(body, "GET", path, encode(queued), status=202)
    refused(body, "POST", path + "?mode=all", intent)
    refused(body, "POST", "/v2/pairs", intent)
    refused(body, "POST", PATH + "/session", intent)


def check(expected=None):
    digest = inventory(HERE, expected)
    vectors = parse((HERE / "vectors.json").read_bytes())
    values = examples(vectors)
    boundaries(values)
    return digest


if __name__ == "__main__":
    if len(sys.argv) > 2:
        sys.exit("usage: python3 -B check.py [SHA256_OF_MANIFEST]")
    try:
        result = check(sys.argv[1] if len(sys.argv) == 2 else None)
    except (AssertionError, OSError, ValueError, TypeError, KeyError, IndexError):
        sys.exit("briefing contract check failed")
    print("offline briefing checks passed", result)
