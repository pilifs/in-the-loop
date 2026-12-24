"""The `sync.py commit` command."""
from __future__ import annotations

from sync_interfaces import Services

from measure import perf

import sys


def run(services: Services, args: list[str]) -> int:
    explicit = None
    if args[:1] == ["--submission"]:
        if len(args) < 5 or args[2] != "--expected":
            print("usage: sync.py commit --submission KEY --expected SHA [--only PATH ...] -m SUMMARY", file=sys.stderr)
            return 2
        explicit, args = {"submission": args[1], "expected": args[3]}, args[4:]
    try:
        only, args = services.repo.only_paths(args)
    except services.state.Ambiguous as unclear:
        print(f"no commit was made: {unclear}", file=sys.stderr)
        return 2
    message = services.repo.commit_message(args)
    if message is None or only == []:
        print("usage: sync.py commit [--only PATH ...] -m SUMMARY [-m PARAGRAPH ...]", file=sys.stderr)
        return 2
    from factory.landing.writer_workspace import configured
    from factory.landing.commit_writer import WriterError
    try:
        authority = configured(services.repo.REPO)
        if authority:
            from factory.landing import writer_commit
            if (authority.directory.parent / "itl/pairs").is_dir():
                from factory.base.pairing import commit_guard
                with commit_guard(authority):
                    return writer_commit.commit(services, authority, only, message, explicit)
            return writer_commit.commit(services, authority, only, message, explicit)
        if explicit:
            raise WriterError("no canonical writer is configured for this submission")
    except (WriterError, OSError) as exc:
        print(f"commit: {exc}", file=sys.stderr)
        return 1
    made = services.operations.beside(only, message) if only else None
    if made:
        if made["theirs"]:
            print(f"left uncommitted, as outside --only: {services.operations.listed(made['theirs'])}")
        if made["merge"]:
            print("the working copy is a merge in progress: it stays the working copy's own, uncommitted, and the "
                  "commit is made on the line below it")
        if not made["change"]:
            print("\n".join(services.operations.only_report(only, made)[0]))
            print("no commit was made: no path named after --only has a change that a commit could take", file=sys.stderr)
            return 1
    # Describe first: the sync then stamps the trailer onto this message and writes a manifest
    # that lists @ under its real summary, before `jj new` freezes both into the commit.
    with services.state.journaled("describe", summary=message.split("\n", 1)[0], **({"beside": made["change"]} if made else {})):
        if made:
            # Described already, where it was made. The sync stamps that change and lists it; the manifests it
            # writes land in the working copy, and go into the commit as written.
            since = services.repo.jj_commits("@", must=True)[0]["commit_id"]
            redact = services.operations.sync_beside(made)
            services.operations.traces_into(made, since)
            at = {"change_id": made["change"]}
            services.operations.note_commit_made(at["change_id"], services.state.running_session())
        else:
            if services.repo.jj("describe", "-r", "@", "-m", message).returncode:
                print("jj describe failed", file=sys.stderr)
                return 1
            redact = services.operations.cmd_sync([], render=False)  # the manifest alone: the rest is rendered when it is published
            at = services.repo.jj_commits("@")[0]
            services.operations.note_commit_made(at["change_id"], services.state.running_session())
            if services.repo.jj("new").returncode:
                print("jj new failed", file=sys.stderr)
                return 1
    print(f"committed {at['change_id'][:12]}")
    missed = []
    if made:
        lines, missed = services.operations.only_report(only, made)
        print("\n".join(lines))
        if missed:
            print(f"the commit {at['change_id'][:12]} does NOT hold {services.operations.listed(missed)}, which had a change: it is still "
                  f"uncommitted in the working copy. Read the lines above for why", file=sys.stderr)
    services.operations.nudge_queue(at["change_id"] if made else "@-")
    # The check that used to follow every commit, run here on what the commit left: the same one as
    # `sync.py check`, with its caches, so it rescans only what this commit added. The commit stands
    # either way; an error is fixed by a later commit, as before.
    with perf.phase("check"):
        failed = services.operations.cmd_check([], redact=redact, notes_listed=False)  # LLM_TRACES_FULL=1: trusting no cache
    if failed:
        print(f"the check after commit {at['change_id'][:12]} found errors: fix them and commit the fix", file=sys.stderr)
    return failed or (1 if missed else 0)
