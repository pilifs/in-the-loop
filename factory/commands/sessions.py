"""Repeat a comparison of two specific captures without disclosing the session."""
from ..areas import ROOT, load
from ..run import Answer, CHANGE, LATER, NO, Refused, WRONG, command


def _options(workspace, trace, at):
    if trace is not None and (not trace.isascii() or not trace.isdecimal() or len(trace) > 6 or int(trace) < 1):
        raise Refused("use a one-based trace number", WRONG)
    return dict(trace=int(trace) if trace is not None else None, workspace=workspace, at=at)


def _result(name, reading, state):
    summary = reading["summary"]

    def show(counts):
        return ", ".join(f"{n} {k}" for k, n in sorted(counts.items())) or "none"

    lines = [
        f"{name or 'preview'} · {state} · {summary['client']} · {reading['revision'][:12]} · {summary['rows']} redacted rows",
        f"  {summary['paired']} paired · {show(summary['counts'])} · {summary['reportedFailures']} failures in cut",
        f"  gaps · {show(summary['gaps'])} · {summary['helperTools']} helper tools excluded",
    ]
    return lines, dict(name=name, state=state, **reading)


@command("test sessions")
def sessions(*names: "NAME", rev: "REV" = None, trace: "NUMBER" = None, workspace: "NAME" = None, at: "HEAD" = None):
    """Recheck saved session comparisons or preview one traced commit against recorded hooks.

    With no names check every local reference. With --rev give a Git commit ID instead of names.
    Choose --trace from 1 for multiple trailers. The journal is the default workspace's unless
    --workspace names another jj workspace. --at fixes the journal head for a preview.
    Check the same cut and head each time. Claude cuts must also match after resuming midway.
    A changed comparison exits 1. Missing evidence or inconsistent reads exit 3.
    An unchanged comparison can contain gaps. See session-restructure.md.
    Run test pin-session NAME REV to create a reference. Use --json for the exact journal head.
    """
    service = load("factory.services.session_comparison")
    if rev is not None:
        if names:
            raise Refused("use names or --rev", WRONG)
        try:
            reading = service.observe(ROOT, rev, **_options(workspace or "default", trace, at))
        except service.Unavailable as exc:
            raise Refused(str(exc), LATER) from None
        usable = reading["summary"]["paired"] > 0
        lines, data = _result(None, reading, "observed" if usable else "no overlap")
        return Answer(lines, data, code=0 if usable else LATER)
    if any(v is not None for v in (trace, workspace, at)):
        raise Refused("saved references already specify the trace, workspace and journal head", WRONG)
    if not names:
        try:
            names = service.names(ROOT)
        except service.Unavailable as exc:
            raise Refused(str(exc), LATER) from None
    if not names:
        raise Refused("no local session references, see test pin-session --help", LATER)
    lines, results, code = [], [], 0
    for name in names:
        try:
            current, deltas = service.check(ROOT, name)
            text, data = _result(name, current, "unchanged" if deltas is None else "changed")
            lines.extend(text)
            if deltas is not None:
                data["deltas"] = deltas
                changes = ", ".join(f"{k} {v:+d}" for k, v in deltas.items())
                lines.append("  " + (changes or "evidence changed with the same comparison counts"))
                code = max(code, NO)
        except service.Unavailable as exc:
            label = name if service.NAME.fullmatch(name) else "invalid name"
            lines.append(f"{label} · unavailable · {exc}")
            data = dict(name=label, state="unavailable", reason=str(exc))
            code = LATER
        results.append(data)
    lines.append("Checks for drift on fixed inputs. The two captures can cover different intervals.")
    return Answer(lines, dict(schema="itl-session-check/v1", checks=results), code=code, whole=True)


@command("test pin-session", CHANGE)
def pin_session(name: "NAME", rev: "REV", *, trace: "NUMBER" = None, workspace: "NAME" = "default", at: "HEAD" = None):
    """Save a private reference for repeated session tool comparisons.

    Use a new lowercase name and a traced Git commit ID. Preview with test sessions --rev REV.
    Select --trace from 1 and --workspace by jj name. Omit --at to pin the current recorded head.
    Requires a local redacted primary cut and overlapping hook evidence. Keeps counts, pins and
    digests outside the checkout. Never replaces a reference or changes live capture.
    """
    service = load("factory.services.session_comparison")
    try:
        reading = service.pin(ROOT, name, rev, **_options(workspace, trace, at))
    except service.Unavailable as exc:
        raise Refused(str(exc), LATER) from None
    except OSError:
        raise Refused("cannot save the private reference", LATER) from None
    lines, data = _result(name, reading, "pinned")
    return Answer(lines, data, next=f"test sessions {name}")
