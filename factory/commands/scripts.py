"""Named script targets in the repository toolchain manifest."""
from ..areas import ROOT, load
from ..run import Answer, NO, Refused, START, WRONG, command


def catalog():
    try:
        doc = load("toolchains").read(ROOT)
        return doc.get("scripts", {})
    except (OSError, ValueError) as error:
        raise Refused(str(error), WRONG) from None


def describe(scripts, name):
    try:
        return load("script_targets").plan(scripts, name)
    except ValueError as error:
        raise Refused(str(error), WRONG) from None


@command("scripts", group=True)
def scripts(target=None):
    """List script targets or show a target's checks and tool dependencies.

    This only reads toolchains.toml. Try scripts preflight or scripts run quick.
    """
    entries = catalog()
    if target is None:
        return Answer([f"{name}  {row['summary']}" for name, row in entries.items()], entries)
    data = describe(entries, target)
    lines = [entries[target]["summary"], "Tools  " + ", ".join(data["tools"])]
    lines += [f"{row['name']}  {row['action']}" for row in data["checks"]]
    if data["publishes"]:
        lines.append("Then  checkpoint only with --publish")
    return Answer(lines, data)


@command("scripts run", START)
def run(target, *, from_: "BASE" = None, rev: "REV" = None, workspace: "PATH" = None, dry_run=False, publish=False):
    """Run a named check or parallel group from toolchains.toml.

    --dry-run prints the graph without starting checks. Quick alone tests the working
    copy since origin/develop or --from BASE. Preflight checks the writer line or --rev REV.
    Use --workspace PATH for a clean test workspace already at the chosen revision.
    Only checkpoint --publish can request a push. It repeats every check.
    """
    if dry_run:
        if publish:
            raise Refused("choose --dry-run or --publish", WRONG)
        return scripts(target)
    plan = describe(catalog(), target)
    if publish != plan["publishes"]:
        raise Refused("only checkpoint takes and requires --publish. Use preflight for checks alone", WRONG)
    from ..services import checkpoint_scripts

    try:
        data = checkpoint_scripts.execute(ROOT, plan, from_, rev, workspace)
    except checkpoint_scripts.Stopped as error:
        raise Refused(str(error)) from None
    lines = [f"{target}  {data['base'][:12]} to {data['revision'][:12]}"]
    for row in data["results"]:
        lines.append(f"{row['name']}  {'passed' if row['ok'] else 'stopped'}  {row['detail']}")
    if data.get("message"):
        lines.append(data["message"])
    return Answer(lines, data, code=0 if data["ok"] else NO)
