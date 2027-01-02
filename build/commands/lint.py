"""One view of the development linters."""
from .areas import ROOT, load
from .run import Answer, LATER, NO, START, WRONG, Refused, command


def lines(report):
    result = [f"Lint · {report['state']}"]
    for check in report["checks"]:
        name = {"python": "Ruff", "toml": "TOML", "rust": "Clippy"}[check["language"]]
        unit = "workspaces" if name == "Clippy" else "files"
        result.append(f"{name}  {check['checked']}/{len(check['targets'])} {unit} checked · {len(check['findings'])} findings")
        for problem in check["problems"]:
            result.append(f"  {problem['path']}  {problem['reason']}")
    if report["skipped"]:
        result.append(f"Skipped {len(report['skipped'])} deleted, linked or out-of-scope paths · see --json")
    for check in report["checks"]:
        if report["state"] == "preview":
            result.extend(check["targets"])
        for row in check["findings"]:
            location = ":".join(str(row[k]) for k in ("path", "line", "column") if row[k] is not None)
            result.append(f"{location}  {row['rule']}  {row['message']}")
    return result


@command("lint", START)
def lint(*paths: "PATH", changed=False, from_: "REV" = None, only: "LANGUAGE" = None, dry_run=False):
    """Check Python with Ruff, Rust with Clippy and TOML with Python's parser.

    Give repository paths, --changed for the working change or --from REV for a series.
    Without a scope check tracked sources. --only selects python, rust or toml.
    Clippy builds all targets of each selected engine or lib workspace offline. Queue large runs.
    --dry-run lists targets without running tools. --json includes files, diagnostics and gaps.
    Findings exit 1. An incomplete check exits 3. No automatic fixes or downloads.
    """
    try:
        report = load("build.checks.source_lint").run(ROOT, paths, changed=changed, base=from_, only=only, dry_run=dry_run)
    except ValueError as error:
        raise Refused(str(error), WRONG) from None
    except OSError as error:
        raise Refused(str(error), LATER) from None
    return Answer(lines(report), report, code={"findings": NO, "incomplete": LATER}.get(report["state"], 0))
