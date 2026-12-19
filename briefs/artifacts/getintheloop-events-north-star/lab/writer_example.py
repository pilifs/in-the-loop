"""Create local inputs for an ITL adapter using the existing Python writer.

From a trusted in-the-loop checkout, run with Python 3.11+ and -ISB.
Only Git and the checked-out writer run. No worker, network, provider or release.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


def require(value, message):
    if not value:
        raise RuntimeError(message)


def example(folder, tools, git_path):
    # Start a new Git repository with no global or inherited factory settings.
    os.umask(0o077)
    os.environ.clear()
    os.environ.update(
        HOME=str(folder), PATH=git_path, XDG_STATE_HOME=str(folder / "state"),
        ITL_ORIGINALS_OFF="1", VERIFY_MACHINE_CONFIG="", GIT_ALLOW_PROTOCOL="",
        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
        GIT_AUTHOR_NAME="Example", GIT_AUTHOR_EMAIL="demo@example.invalid",
        GIT_COMMITTER_NAME="Example", GIT_COMMITTER_EMAIL="demo@example.invalid",
        GIT_AUTHOR_DATE="2026-01-01T00:00:00Z", GIT_COMMITTER_DATE="2026-01-01T00:00:00Z",
    )
    root = folder / "project"
    root.mkdir()
    os.chdir(root)
    sys.path.insert(0, str(tools))
    import commit_writer
    import writer_attention
    import writer_effects
    import writer_projections

    def git(*args):
        return subprocess.check_output(["git", *args], text=True).strip()

    git("init", "-q", "--template=", "--initial-branch=develop")
    git("commit", "-q", "--allow-empty", "-m", "Start a local example")
    base = git("rev-parse", "HEAD")
    authority = commit_writer.Authority(root)
    authority.initialize(base, "example-factory")

    # Hand-authored input to the receipt reader, never a checker result.
    inputs = {
        "verification/results/demo/result.json": {"id": "demo", "status": "passed"},
        "verification/test-costs/demo.json": {"example": True},
    }
    for name, content in inputs.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(content) + "\n", encoding="utf-8")
    git("add", "--", *inputs)
    git("commit", "-q", "-m", "Add a sample receipt and a cost input")
    tip = git("rev-parse", "HEAD")

    def admit(label, old):
        request = authority.request(label, old, tip, attempt=label + "-1", producer="demo")
        # The real submission checks are outside this example. Use only our own Git tree.
        def evidence(row, satisfied):
            return {"bindings": [], "changedPaths": authority.changes(row["before"], row["candidate"])}
        return authority.admit(request["attempt"], evidence)

    first = admit("apply", base)
    require(first["kind"] == "CommitLanded", "expected one accepted change")
    with authority.ledger() as db:
        authority.reconcile(db)
        before = db.status()
    require({item["consumer"] for item in before} == set(commit_writer.EFFECTS),
            "unexpected landing consumers")

    # Run exactly two existing local handlers. Leave all resulting requests unserved.
    for name, handle in (("notify", writer_attention.landing), ("projections", writer_projections.schedule)):
        result = writer_effects.work(authority, name, lambda event: handle(authority, event))
        require(len(result) == 1 and result[0]["state"] == "done", f"{name} did not complete")

    with authority.ledger() as db:
        previous = db.status()
    second = admit("already-present", tip)
    require(second["kind"] == "SubmissionSatisfied", "expected a satisfied request")
    with authority.ledger() as db:
        authority.reconcile(db)
        require(previous == db.status(), "a satisfied request changed deliveries")
        records = db.scan_events()
        deliveries = db.status()
    kinds = [r["kind"] for r in records]
    require(kinds.count("CommitLanded") == kinds.count("SubmissionSatisfied") == 1,
            "unexpected history")
    require(kinds.count("JobReceiptObserved") == 1, "missing receipt observation")
    require(any(r["kind"] == "ProjectionRequested" and r["payload"]["handler"] == "test-costs"
                for r in records), "missing cost request")
    require(any(r["consumer"] == "test-costs" and r["state"] == "pending" for r in deliveries),
            "the requested cost calculation should still be pending")

    # Convenience snapshots for trying an importer. These are legacy writer records.
    for name, rows in (("events", records), ("deliveries", deliveries)):
        (folder / (name + ".json")).write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print("Existing writer events in local SQLite order")
    for row in records:
        print(" ", row["seq"], row["kind"], row["payload"].get("handler", ""))
    print("Deliveries after the second request")
    for row in deliveries:
        print(" ", row["consumer"], row["state"])
    print("One change landed. The second request added no deliveries. No tests or jobs ran.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keep", type=Path, metavar="NEW_DIRECTORY",
                        help="keep the synthetic repository and inputs in a new directory outside this checkout")
    args = parser.parse_args()
    require(sys.version_info >= (3, 11) and sys.flags.isolated and sys.flags.no_site
            and sys.dont_write_bytecode, "use Python 3.11+ with -ISB")
    root = Path.cwd().resolve()
    tools = root / "llm-dlc/tools"
    require((tools / "commit_writer.py").is_file(), "run at a trusted repository root")
    git = shutil.which("git")
    require(git and Path(git).is_absolute(), "Git must be on an absolute search path")
    git_path = str(Path(git).parent) + os.pathsep + os.defpath
    if args.keep:
        folder = args.keep.absolute()
        require(not folder.resolve().is_relative_to(root), "choose a new location outside the checkout")
        folder.mkdir(mode=0o700)
        example(folder.resolve(), tools, git_path)
        print("Saved synthetic inputs in", folder)
    else:
        with TemporaryDirectory(prefix="itl-events-") as tmp:
            try:
                example(Path(tmp).resolve(), tools, git_path)
            finally:
                os.chdir(root)


if __name__ == "__main__":
    main()
