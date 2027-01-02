"""External development tools, independent of the installed product."""
from .areas import ROOT, load
from .run import Answer, CHANGE, LATER, WRONG, Refused, command


def report(group=None, tool=None):
    try:
        data = load("build.checks.toolchains").check(ROOT, group, tool=tool)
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
                    lines.extend([f"  {platform}  {pin['url']}", f"  Archive SHA-256  {pin['sha256']}",
                                  f"  Readiness  {pin['readiness']}"])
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

    Use prepared readiness inputs or pass --wheel FILE for ruff or --archive FILE for nextest.
    --dry-run shows the destination without reading the archive or running a tool.
    No downloads, system installation or shell changes.
    """
    try:
        data = load("build.checks.toolchains").install(ROOT, wheel, name=tool, archive=archive, dry_run=dry_run)
    except ValueError as error:
        raise Refused(str(error), WRONG) from None
    except OSError as error:
        raise Refused(str(error), LATER) from None
    lines = [f"{data['state'].title()} {tool} {data['version']} at {data['path']}"]
    if dry_run:
        lines.extend([data["url"], "SHA-256  " + data["sha256"]])
    return Answer(lines, data, next=f"tools show {tool}")


@command("tools sync", CHANGE)
def sync(group, *more: "GROUP", dry_run=False):
    """Bring one or more groups to their pinned versions using local readiness inputs.

    Try tools sync lint testing --dry-run to probe and preview without installing.
    Matching tools stay in place. Missing external tools need manual installation.
    Exit 3 reports outstanding work. No downloads or changes to system defaults.
    """
    try:
        data = load("build.checks.toolchains").sync(ROOT, [group, *more], dry_run=dry_run)
    except ValueError as error:
        raise Refused(str(error), WRONG) from None
    except OSError as error:
        raise Refused(str(error), LATER) from None
    label = "Preview" if dry_run else "Sync"
    lines = [f"{label} · {', '.join(data['groups'])} · {len(data['tools'])} tools"]
    for row in sorted(data["tools"], key=lambda item: item["state"] == "ok"):
        spec = row["requirement"]
        pin = spec.get("exact") or "sha256 " + spec["sha256"][:12]
        detail = row.get("reason") or row.get("destination", "")
        if row["action"] == "manual":
            detail = f"{spec['installer']}  {spec.get('package', row['tool'])}  {row['state']}  {detail}"
        lines.append(f"{row['action']}  {row['tool']}  {pin}  {detail}".rstrip())
    return Answer(lines, data, code=LATER if data["blocked"] else 0)


def change_preview(tool, **kwargs):
    try:
        data = load("build.checks.tool_updates").preview(ROOT, tool, **kwargs)
    except ValueError as error:
        raise Refused(str(error), WRONG) from None
    except OSError as error:
        raise Refused(str(error), LATER) from None
    platform = data["platform"]
    old, new = data["current"], data["proposed"]
    lines = [f"{data['action'].title()} preview · {tool} {old['exact']} to {new['exact']}",
             "Groups  " + ", ".join(data["groups"]),
             f"Keep request  {old[platform]['readiness']}",
             f"{data['request'].title()}  {data['requestPath']}",
             f"[tools.{tool}]  # change only exact",
             f'exact = "{new["exact"]}"', f"[tools.{tool}.{platform}]",
             *(f'{key} = "{value}"' for key, value in new[platform].items()),
             "No changes made. Use --json for the readiness operation and both pins."]
    return Answer(lines, data)


@command("tools upgrade")
def upgrade(tool, version, *, sha256: "HEX", url: "URL" = None):
    """Preview a newer Ruff or Nextest release and its readiness operation.

    Supply the published SHA-256 and, for Ruff, the PyPI wheel URL. Nextest uses its release URL.
    Stable X.Y.Z versions only. No downloads, submissions, edits or installations.
    """
    return change_preview(tool, version=version, sha256=sha256, url=url)


@command("tools rollback")
def rollback(tool, key):
    """Preview a return to an earlier Ruff or Nextest release by its full readiness key.

    Use the saved key from the previous pin. The request must still match this tool and recipe.
    No downloads, submissions, edits or installations.
    """
    return change_preview(tool, rollback=key)


@command("tools plugin")
def plugin(provider=None, *, interface: "ID" = None, project: "NAME" = None, operation: "NAME" = None, pins_only=False):
    """Check plugin external requirements against pinned tools and local evidence.

    A provider ID checks all its interfaces. Omit it for a catalog inventory or use
    --interface ID with a project binding. --operation selects matching operations.
    --pins-only skips local probes. Optional version conflicts also exit 3.
    --json gives source digests, bounds and observations. No providers are loaded.
    """
    try:
        data = load("build.checks.plugin_tools").check(ROOT, provider, interface=interface, project=project,
                                          operation=operation, pins_only=pins_only, all_interfaces=True)
    except ValueError as error:
        raise Refused(str(error), WRONG) from None
    except OSError as error:
        raise Refused(str(error), LATER) from None
    scope = "pins only" if pins_only else "pins and local evidence"
    blocked = sum(item["blocking"] for row in data["providers"] for item in row["external"])
    lines = [f"Plugin tools · {scope} · {len(data['providers'])} selections · {blocked} blocking requirements"]
    for name, evidence in data["tools"].items():
        pin = evidence["pin"]
        expected = pin.get("exact") or "sha256 " + pin["sha256"]
        lines.append(f"{name}  pinned {expected}  {pin['installer']}")
        if observed := evidence["observation"]:
            actual = observed.get("version") or observed.get("sha256") or "unknown"
            detail = observed.get("path") or observed.get("reason") or pin.get("distribution", "")
            lines.append(f"  Local  {actual}  {observed['state']}  {detail}".rstrip())
    for row in data["providers"]:
        heading = f"{row['id']} {row['version']}  {row['interface']}"
        if row["selectedBy"] != "inventory":
            heading += "  " + row["selectedBy"]
        if not row["external"]:
            lines.append(heading + "  no external requirements")
        for item in row["external"]:
            need = "optional" if item["optional"] else "required"
            detail = f"{', '.join(item['for'])}  {item['name']} {item.get('version', 'any')}  {item['state']}  {need}"
            if item["optional"]:
                detail += f", {item['on_missing']} if absent"
            lines.append(f"{heading}  {detail}" + ("  blocking" if item["blocking"] else ""))
    return Answer(lines, data, code=0 if data["ok"] else LATER)
