"""The `sync.py push` command."""
from __future__ import annotations

from sync_interfaces import Services

import argparse
import sys


def usage(args):
    """Parse before sync takes a lock or recovers a journal. The original arguments go to jj."""
    parser = argparse.ArgumentParser(prog="sync.py push", allow_abbrev=False,
                                     description="Check and publish the traced revision using jj git push.")
    for flags in (("-b", "--bookmark", "--branch"), ("-t", "--tag"), ("-r", "--revision", "--revisions"), ("-c", "--change"),
                  ("-o", "--option"), ("-R", "--repository"), ("--remote",), ("--named",),
                  ("--at-operation",), ("--color",), ("--config",), ("--config-file",), ("--skip-tests",)):
        parser.add_argument(*flags, action="append")
    for flag in ("all", "tracked", "deleted", "allow-empty-description", "allow-private", "allow-conflicts",
                 "dry-run", "ignore-working-copy", "no-integrate-operation", "ignore-immutable", "debug",
                 "quiet", "no-pager"):
        parser.add_argument("--" + flag, action="store_true")
    try:
        parser.parse_args(args)
    except SystemExit as exc:
        return exc.code
    return None


def run(services: Services, args: list[str]) -> int:
    from factory.landing.writer_workspace import configured
    if configured(services.repo.REPO):
        print("a push on this line needs a frozen promotion request: use `sync.py release --rev REV --queue`", file=sys.stderr)
        return 1
    if work := services.repo.uncommitted_work():
        print("uncommitted work in @; commit it first with `sync.py commit`:\n  " + "\n  ".join(work), file=sys.stderr)
        return 1
    args, skipped = services.operations.without_skip_tests(args)
    if not services.operations.tests_gate(skipped):
        return 1
    with services.state.journaled("publish", stage="sync") as step:
        return services.traces.publish(args, step)
