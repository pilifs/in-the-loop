"""External development tools, independent of the installed product."""
from ..areas import ROOT, load
from ..run import Answer, CHANGE, LATER, WRONG, Refused, command


@command("tools", group=True)
def tools(group=None):
    """Check the external dependencies in toolchains.toml for one group or the whole checkout.

    Try tools lint, tools engine or tools examples. A present tool has no version requirement.
    --json includes all groups, version requirements and native dependency files.
    """
    try:
        report = load("toolchains").check(ROOT, group)
    except ValueError as error:
        raise Refused(str(error), WRONG) from None
    except OSError as error:
        raise Refused(str(error), LATER) from None
    rows = report["tools"]
    lines = [f"Tools · {group or 'all groups'} · {len(rows)} checked"]
    for row in sorted(rows, key=lambda item: item["state"] in ("ok", "present")):
        spec = row["requirement"]
        wanted = next((f"{key} {spec[key]}" for key in ("minimum", "exact", "major") if key in spec), "")
        lines.append("  ".join(filter(None, [row["tool"], row["state"], row.get("version"), wanted, row.get("reason")])))
    return Answer(lines, report, code=0 if report["ok"] else LATER)


@command("tools install", CHANGE)
def install(tool, *, wheel: "FILE" = None):
    """Install the pinned Ruff binary for Factory from a prepared local wheel.

    Use tools install ruff after readiness, or pass --wheel FILE. Checks the archive digest.
    No downloads, system installation or shell changes.
    """
    if tool != "ruff":
        raise Refused("only ruff has an installer", WRONG)
    try:
        data = load("toolchains").install(ROOT, wheel)
    except (OSError, ValueError) as error:
        raise Refused(str(error), LATER) from None
    return Answer([f"Installed Ruff {data['version']} at {data['path']}"], data, next="tools lint")
