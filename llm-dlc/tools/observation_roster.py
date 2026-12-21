"""Independent attempt receipts for managed client selections and checked plan actions."""
from datetime import datetime, timezone
from pathlib import Path
import re
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "jobs"))
import attempt_roster

SCHEMA = "itl-activity-attempt/v1"


def _id(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{32}", value)


def _check(item):
    common = {"selection", "stream", "utc", "schema"}
    valid = False
    if "client" in item:
        valid = (set(item) == common | {"client", "number", "session", "legBinding", "invocation", "promptSha256"}
                 and item["client"] in ("claude", "codex", "agy") and _id(item["legBinding"])
                 and _id(item["invocation"]) and type(item["number"]) is int and item["number"] >= 0
                 and isinstance(item["session"], str) and item["session"]
                 and isinstance(item["promptSha256"], str) and re.fullmatch("[a-f0-9]{64}", item["promptSha256"]))
    elif "case" in item:
        valid = (set(item) == common | {"case", "kind", "planSha256", "call"}
                 and _id(item["call"]) and item["kind"] in ("PlanChecked", "PlanCheckBlocked", "PlanRevisionApplied")
                 and isinstance(item["case"], str) and item["case"].startswith("verification/projects/")
                 and ".." not in Path(item["case"]).parts
                 and isinstance(item["planSha256"], str) and re.fullmatch("[a-f0-9]{64}", item["planSha256"]))
    stamp = None
    if isinstance(item.get("utc"), str):
        try:
            stamp = datetime.fromisoformat(item["utc"])
        except ValueError:
            stamp = None
    if not valid or not _id(item.get("selection")) or stamp is None or stamp.tzinfo is None:
        raise ValueError("invalid activity receipt")
    return stamp


def save(root, env, **data):
    """Write before the journal observer. No flags, commands, prompts or returned data."""
    folder = Path(env["ITL_EVENT_ATTEMPT_ROSTER"])
    attempt_roster.private(folder)
    target = folder / "activity"
    target.mkdir(mode=0o700, exist_ok=True)
    doc = dict(schema=SCHEMA, stream=attempt_roster.stream_id(root),
               utc=datetime.now(timezone.utc).isoformat(), **data)
    _check(doc)
    attempt_roster.publish(target, doc)


def plan(root, env, directory, pin, kind):
    save(root, env, selection=env["ITL_EVENT_INPUT"], case=directory.relative_to(root).as_posix(),
         planSha256=pin, kind=kind, call=uuid.uuid4().hex)


def include(native, folder, stream, legs):
    """Time bounds select the cut. Only a matching leg and selection can identify its plan calls."""
    target = folder / "activity"
    if not target.exists() and not target.is_symlink():
        return
    windows = {r["binding"]: (r["controller"]["session"], datetime.fromisoformat(r["utc"]),
                              datetime.fromisoformat(r["throughUTC"])) for r in legs if r["stream"] == stream}
    selections, plans = {}, []
    for ref, doc in attempt_roster.documents(target, stream, SCHEMA):
        stamp = _check(doc)
        item = dict(ref=ref, due=True, **{k: v for k, v in doc.items() if k != "schema"})
        if "client" in item:
            window = windows.get(item["legBinding"])
            if window and item["session"] == window[0] and window[1] <= stamp <= window[2]:
                native.setdefault("turns", []).append(item)
                selections[item["selection"]] = window
        else:
            plans.append((item, stamp))
    for item, stamp in plans:
        window = selections.get(item["selection"])
        if window and window[1] <= stamp <= window[2]:
            native.setdefault("plans", []).append(item)
