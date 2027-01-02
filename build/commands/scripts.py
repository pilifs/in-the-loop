"""Named script targets in the repository toolchain manifest."""
from .areas import ROOT, load
from .run import Answer, NO, Refused, START, WRONG, command


def catalog():
    try:
        doc = load("build.checks.toolchains").read(ROOT)
        return doc.get("scripts", {})
    except (OSError, ValueError) as error:
        raise Refused(str(error), WRONG) from None


def describe(scripts, name):
    try:
        return load("build.checks.script_targets").plan(scripts, name)
    except ValueError as error:
        raise Refused(str(error), WRONG) from None


def shown(target, since=None):
    """A target's plan. A check of files names its command, because that depends on SINCE."""
    entries = catalog()
    if target is None:
        return Answer([f"{name}  {row['summary']}" for name, row in entries.items()], entries)
    data = describe(entries, target)
    lines = [entries[target]["summary"], "Tools  " + ", ".join(data["tools"])]
    if load("build.checks.script_targets").about_files(data):
        for row in data["checks"]:
            row["command"] = ["python3", *load("build.checks.script_targets").words(row["action"], since)]
    lines += ["  ".join([row["name"], row["action"], *([" ".join(row["command"])] if "command" in row else [])]) for row in data["checks"]]
    if data["publishes"]:
        lines.append("Then  checkpoint only with --publish")
    return Answer(lines, data)


def compares(plan, since, rev, workspace):
    """Whether a target of file checks compares with a base, as only the guide links do. An option that it would ignore is refused."""
    if rev or workspace:
        raise Refused("this target checks the files here. --rev and --workspace don't apply", WRONG)
    base = any(row["action"] == "guide-links" for row in plan["checks"])
    if since and not base:
        raise Refused("--from applies only to quick tests and guide links", WRONG)
    return base


@command("scripts", group=True)
def scripts(target=None):
    """List script targets or show a target's checks and tool dependencies.

    This only reads toolchains.toml. Try scripts preflight or scripts run quick.
    For the interface, example and tests use guide 'scripts guides' --interface.
    """
    answer = shown(target)
    if target:
        answer.next = f"guide 'scripts {target}' --interface"
    return answer


@command("scripts run", START)
def run(target, *, from_: "BASE" = None, rev: "REV" = None, workspace: "PATH" = None, dry_run=False, publish=False):
    """Run a named check or parallel group from toolchains.toml.

    --dry-run prints the graph without starting checks. Quick alone tests the working
    copy since origin/develop or --from BASE. Guides and retired ask what change check asks about
    the files here. For guides --from BASE replaces the comparison with the parent.
    Preflight checks the writer line or --rev REV.
    Use --workspace PATH for a clean test workspace already at the chosen revision.
    Only checkpoint --publish can request a push. It repeats every check.
    """
    if dry_run and publish:
        raise Refused("choose --dry-run or --publish", WRONG)
    plan = describe(catalog(), target)
    files = load("build.checks.script_targets").about_files(plan)
    base = files and compares(plan, from_, rev, workspace)
    if dry_run:
        return shown(target, from_)
    if publish != plan["publishes"]:
        raise Refused("only checkpoint takes and requires --publish. Use preflight for checks alone", WRONG)
    if files:
        if from_:
            from .changes import changed_since
            changed_since(from_)  # only for its refusal of an unknown revision
        from factory.services import file_checks

        lines, data = file_checks.execute(plan, from_)
        scope = f"files here, compared with {from_ or 'the parent'}" if base else "files here"
        return Answer([f"{target}  {scope}", *lines], data, code=0 if data["ok"] else NO)
    from factory.services import checkpoint_scripts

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
