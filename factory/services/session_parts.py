"""The transport of a wide primary pin list. Only the complete group is a preparation."""
from pathlib import Path
import tomllib

from factory.base.refs import key
from factory.services import session_events as cuts

KINDS = Path(__file__).with_name("session-parts.toml")
PART, MANIFEST = "CutBindingPart", "CutBindingManifest"
WIDTH = 8   # Even with 32 authors and a parent on every pin, one piece fits in 16 KiB.
MAX_PINS = 32 * WIDTH
DECLARATIONS = tomllib.loads(KINDS.read_text(encoding="utf-8"))
if (DECLARATIONS.pop("schema") != "itl-events/v1"
        or DECLARATIONS[PART]["facts"]["pins"] != cuts.DECLARATIONS["CutBindingPrepared"]["facts"]["pins"]):
    raise ValueError("incompatible binding declarations")


def _part_id(data):
    return key(["session-part/v1", data])[:32]


def preparation(operation, *, repo, attempt, revision, change, pins, actor, occurred):
    """Use the original event whenever it fits. The last ID always belongs to the preparation."""
    cuts._require(type(pins) is list and 0 < len(pins) <= MAX_PINS, "invalid binding width")
    common = dict(repo=repo, attempt=attempt, revision=revision, change=change)
    if len(pins) <= 32:
        try:
            return [cuts.event("CutBindingPrepared", operation, actor=actor, occurred=occurred, pins=pins, **common)]
        except cuts.Invalid:
            # A legal list can exceed 16 KiB. Validate the same fields in bounded pieces below.
            pass
    for offset in range(0, len(pins), WIDTH):
        cuts.event("CutBindingPrepared", operation, actor=actor, occurred=occurred,
                   pins=pins[offset:offset + WIDTH], **common)
    group = key(["session-binding/v2", operation, common, actor, occurred, pins])
    parts = []
    for offset in range(0, len(pins), WIDTH):
        data = dict(repo=repo, preparation=operation, attempt=attempt, group=group,
                    index=len(parts), pins=pins[offset:offset + WIDTH])
        parts.append(cuts._event(DECLARATIONS, PART, _part_id(data), occurred, actor, data))
    facts = dict(common, count=len(pins), group=group, parts=[part["id"] for part in parts])
    return [*parts, cuts._event(DECLARATIONS, MANIFEST, operation, occurred, actor, facts)]


def validate(row):
    if type(row) is not dict or row.get("kind") not in (PART, MANIFEST):
        return cuts.validate(row)
    try:
        expected = cuts._event(DECLARATIONS, row["kind"], row["id"], row["occurred"], row["actor"], row["data"])
    except (KeyError, TypeError):
        raise cuts.Invalid("invalid binding envelope") from None
    cuts._require(type(row.get("version")) is int and row == expected, "invalid binding envelope")
    return expected


def stage(view, part):
    data = part["data"]
    name, attempt = data["preparation"], data["attempt"]
    cuts._require(part["id"] == _part_id(data) and name != part["id"] and name not in view.events
                  and attempt not in view.prepared, "piece identity already used", cuts.Conflict)
    cuts._require(0 < len(data["pins"]) <= WIDTH and data["index"] < 32, "invalid binding part size")
    for pin in data["pins"]:
        view.cut(pin["cut"])
        if "childOf" in pin:
            # The root pin may arrive later, but its immutable cut must already exist.
            view.cut(pin["childOf"])
    prior = view.pending.get(name)
    identity = dict(group=data["group"], attempt=attempt, actor=part["actor"], occurred=part["occurred"])
    if prior is None:
        cuts._require(attempt not in view.reserved and data["index"] == 0, "missing first part", cuts.Gap)
        view.reserved[attempt] = name
    else:
        cuts._require(prior == dict(identity, next=data["index"]), "mixed or out-of-order parts", cuts.Conflict)
    view.pending[name] = dict(identity, next=data["index"] + 1)
    view.events[part["id"]] = part


def assemble(view, manifest):
    """Recreate the canonical transport. This checks counts, links, attribution, order and IDs."""
    name, data = manifest["id"], manifest["data"]
    pending = view.pending.get(name)
    cuts._require(pending and pending["next"] == len(data["parts"]) and data["count"] <= MAX_PINS,
                  "incomplete binding group", cuts.Gap)
    pieces, pins = [], []
    for ref in data["parts"]:
        piece = view._data(ref, PART)
        cuts._require(piece["preparation"] == name, "part belongs to another preparation")
        pieces.append(view.events[ref])
        pins.extend(piece["pins"])
    common = {k: data[k] for k in ("repo", "revision", "change", "attempt")}
    expected = preparation(name, actor=manifest["actor"], occurred=manifest["occurred"], pins=pins, **common)
    cuts._require(expected == [*pieces, manifest], "binding manifest does not cover exact parts", cuts.Conflict)
    # Keep the exact wire record too. The expanded projection is never written as a v1 ITL event.
    view.manifests[name] = manifest
    view.pending.pop(name, None)
    view.reserved.pop(data["attempt"], None)
    inputs = sorted({ref for piece in pieces for ref in piece["inputs"]})
    return dict(manifest, kind="CutBindingPrepared", version=2, inputs=inputs, data=dict(common, pins=pins))
