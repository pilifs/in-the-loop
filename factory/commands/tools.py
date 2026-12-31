"""External development tools, independent of the installed product."""
from ..areas import ROOT, load
from ..run import Answer, CHANGE, LATER, WRONG, Refused, command


def report(group=None, tool=None):
    try:
        data = load("toolchains").check(ROOT, group, tool=tool)
    except ValueError as error:
        raise Refused(str(error), WRONG) from None
    except OSError as error:
        raise Refused(str(error), LATER) from None
    rows = data["tools"]
    issues = sum(row["state"] != "ok" for row in rows)
    lines = [f"Tools · {group or tool or 'all groups'} · {len(rows)} checked · {issues} outside baseline"]
    for row in sorted(rows, key=lambda item: item["state"] == "ok"):
        spec = row["requirement"]
        expected = spec.get("exact") or "sha256 " + spec["sha256"][:12]
        actual = row.get("version") or (f"sha256 {row['sha256'][:12]}" if row.get("sha256") else "unknown")
        wanted = f"expected {expected}" if row["state"] != "ok" else ""
        lines.append("  ".join(filter(None, [row["tool"], row["state"], actual, wanted, spec["installer"], row.get("reason")])))
        if tool:
            lines.append(f"  Package  {spec.get('package', tool)}")
            lines.append("  Groups  " + ", ".join(g for g, names in data["groups"].items() if tool in names))
            if row.get("path"):
                lines.append("  Checked  " + row["path"])
            for key in ("exact", "minimum", "major", "sha256"):
                if key in spec:
                    lines.append(f"  {key}  {spec[key]}")
            for platform, pin in spec.items():
                if isinstance(pin, dict):
                    lines.extend([f"  {platform}  {pin['url']}", f"  Archive SHA-256  {pin['sha256']}"])
    return Answer(lines, data, code=0 if data["ok"] else LATER)


@command("tools", group=True)
def tools(group=None):
    """Compare local tools with the development pins in toolchains.toml.

    Try tools lint, tools engine or tools examples. Drift and missing tools appear first and exit 3.
    --json includes all groups, requirements, installer declarations and native dependency files.
    """
    return report(group=group)


@command("tools show")
def show(tool):
    """Show one tool's installed version, pin, installer, package and consumers.

    This checks the local installation without fetching or updating anything.
    """
    return report(tool=tool)


@command("tools install", CHANGE)
def install(tool, *, wheel: "FILE" = None, archive: "FILE" = None, dry_run=False):
    """Install a pinned tool for this checkout from local bytes.

    Use ruff after readiness or with --wheel FILE, or nextest with --archive FILE.
    --dry-run shows the destination without reading the archive or running a tool.
    No downloads, system installation or shell changes.
    """
    try:
        data = load("toolchains").install(ROOT, wheel, name=tool, archive=archive, dry_run=dry_run)
    except ValueError as error:
        raise Refused(str(error), WRONG) from None
    except OSError as error:
        raise Refused(str(error), LATER) from None
    lines = [f"{data['state'].title()} {tool} {data['version']} at {data['path']}"]
    if dry_run:
        lines.extend([data["url"], "SHA-256  " + data["sha256"]])
    return Answer(lines, data, next=f"tools show {tool}")
