"""A watcher-safe summary. Load the reader directly so private output never enters a subprocess log."""
import re

from ..areas import ROOT, load
from ..words import when
from ..run import Answer, LATER, NO, WRONG, command


def _count(n, singular, plural=None):
    return f"{n if n is not None else 'unknown'} {singular if n == 1 else plural or singular + 's'}"


def _row(row, counts):
    text = f"{row['id']}  {row['state']} since {when(row['decided'] or row['at'])}"
    parts = []
    if counts:
        if counts["paths"] or counts["records"]:
            parts += [_count(counts["paths"], "path") + " in range", f"{counts['atTip']} at tip",
                      _count(counts["records"], "job record")]
        else:
            parts.append("no block in range")
    parts.append(_count(row["registered"], "session") if row["registered"] else "participants unknown")
    return text + "  " + ", ".join(parts)


def _checkpoint(report):
    state = report["state"]
    if state == "not checked":
        return ["Checkpoint    not checked"]
    if state == "stale":
        return ["Checkpoint    stale comparison"]
    if state == "covered":
        message = "already covered by local tracking or a later receipt"
    else:
        affected = [k for k, item in report["byHold"].items() if item["paths"] or item["records"]]
        message = "blocked by " + ", ".join(affected) if affected else "no hold found in range"
    source = {"line": "writer line", "requested": "requested revision", "public": "authorized public selection"}[report["selection"]]
    lines = [f"Checkpoint    {message}",
             f"Local range   {source}, {_count(report['commits'], 'outgoing commit')} including merge parents, checked {when(report['at'])}"]
    if state == "blocked":
        total = report["total"]
        lines.append("Distinct      " + ", ".join([_count(total[k], label) for k, label in
                                                (("paths", "path"), ("versions", "path version"), ("records", "job record"),
                                                 ("sessions", "affected session"))]))
        earlier = report["earlier"]
        candidate = f"Step {earlier} is a candidate for a full check." if report["candidate"] else "No earlier candidate on this line."
        lines.append(f"First hit     step {earlier + 1} on the line. {candidate}")
    if report.get("cacheUnavailable"):
        lines.append("Could not save the comparison.")
    return lines


def _effects(rows, data):
    groups = {state: ", ".join(r["id"] for r in rows if r["state"] == state) for state in ("waits", "kept")}
    landing = []
    if groups["waits"]:
        landing.append(f"{groups['waits']} waiting, registration and measured results may land")
    if groups["kept"]:
        landing.append(f"{groups['kept']} kept, only registration and named exceptions may land")
    uploads = {"all": "all paused while a hold waits", "none": "no restriction from holds",
               "registered": _count(data["keptSessions"], "registered session") + " held",
               "unknown": (_count(data["keptSessions"], "known session") + " held, " if data["keptSessions"] else "")
                          + "some participants unknown"}[data["uploads"]]
    if len(rows) == 1 and rows[0]["state"] == "cleared":
        landing.append(f"no restriction from {rows[0]['id']}")
    return ["Local landing " + (". ".join(landing) or "no restriction from holds"),
            "Public logs   " + uploads, "Archive       private custody unknown, transfers independent"]


def _answer(*, compare=False, rev=None, ident=None, include_all=False):
    reader = load("hold_impact")
    try:
        data = reader.report(ROOT, compare=compare, rev=rev)
    except reader.Unavailable as error:
        return Answer(["Checkpoint not checked. " + str(error)], {"state": "not checked", "problem": str(error)},
                      code=LATER)
    report = data["checkpoint"]
    state, counts = report["state"], report.get("byHold", {})
    rows = data["holds"]
    for row in rows:
        row["landing"] = {"waits": "registration and measured results may land", "kept": "registration and named exceptions only",
                          "cleared": "no restriction from this hold"}[row["state"]]
    if ident:
        rows = [r for r in rows if r["id"] == ident]
        if not rows:
            return Answer(["No such hold in this repository."], {"state": "not found"}, code=NO)
        data["holds"] = rows
    lines = _checkpoint(report) + _effects(rows, data)
    lines.append("Not checked   claims, retained history and redaction scan")
    listed = sorted(rows, key=lambda r: not (counts.get(r["id"], {}).get("paths") or counts.get(r["id"], {}).get("records")))
    lines.extend(_row(row, counts.get(row["id"])) for row in listed if include_all or ident or row["state"] != "cleared")
    if ident:
        row = rows[0]
        lines += [f"Registered    {when(row['at'])}, {_count(row['exceptions'], 'named exception')}",
                  f"{ident} coverage   " + (_count(row["covered"], "registered session") + " still covered" if row["registered"]
                                            else "participants unknown"),
                  f"In a private terminal  python3 llm-dlc/tools/held_results.py show {ident} --impact"]
        if row["state"] == "cleared":
            lines.append("Clearing a hold leaves claim answers to be checked.")
    elif not include_all and (cleared := sum(r["state"] == "cleared" for r in rows)):
        lines.append(f"{cleared} cleared. See python3 factory redaction list --all.")
    unchecked = state in ("not checked", "stale")
    if not unchecked:
        selector = "public" if report["selection"] == "public" else "REV"
        lines.append(f"Only a full check can decide. Run python3 llm-dlc/tools/sync.py checkpoint --dry-run --rev {selector}")
    next_command = "redaction impact" if unchecked else ""
    if not ident and not unchecked and not rev:
        next_command = next((f"redaction show {row['id']}" for row in listed if row["state"] != "cleared"), "")
    return Answer(lines, data, next=next_command,
                  code=NO if compare and state == "blocked" else 0)


@command("redaction", group=True)
def redaction():
    """Show current holds and the last local checkpoint comparison."""
    return _answer()


@command("redaction list")
def listing(*, all=False):
    """List waiting and kept holds by number. Use --all to include cleared holds.

    Shows the last comparison of the writer line. A stale result needs a new redaction impact.
    """
    return _answer(include_all=all)


@command("redaction show")
def show(id):
    """Explain one hold by number, including shared coverage of its registered sessions."""
    if not re.fullmatch(r"[Hh][1-9][0-9]*", id):
        return Answer(["Give a hold number such as H7."], {"state": "invalid hold number"}, code=WRONG)
    return _answer(ident=id.upper())


@command("redaction impact")
def impact(*, rev=None):
    """Compare the writer line or --rev Git commit with local origin/develop and origin/main.

    Only the authorized public selection may be compared in a protected rehearsal.
    A default comparison saves counts for list. This never requests a checkpoint or a transfer.
    Returns 1 for a blocked range and 3 for an unavailable comparison. A full check is still required.
    """
    return _answer(compare=True, rev=rev)
