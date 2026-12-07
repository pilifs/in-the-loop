"""The `sync.py commit` command."""
from __future__ import annotations

import sys


def run(sync, args: list[str]) -> int:
    """Finish @ with a message whose trailers match the manifest in its tree, then start a new change. With
    `--only PATH ...` before the message, the commit takes those files and folders alone and is made beside the
    working copy (beside): whatever else is changed there stays uncommitted where it is, a merge in progress
    included, and the command says of each path whether the commit holds it (only_report). It exits 1 when a
    named path had a change that the commit does not hold, and when no named path has a change, in which case no
    commit is made: until 2026-12-04 that made a commit of the trace manifests alone under the message given."""
    try:
        only, args = sync.only_paths(args)
    except sync.Ambiguous as unclear:
        print(f"no commit was made: {unclear}", file=sys.stderr)
        return 2
    message = sync.commit_message(args)
    if message is None or only == []:
        print("usage: sync.py commit [--only PATH ...] -m SUMMARY [-m PARAGRAPH ...]", file=sys.stderr)
        return 2
    if times := sync.home_named(message):
        # Before anything is described: the session's manifest copies a commit's message and is published, so the
        # check after the commit raised this as an error that only a rewrite of the commit settled, three times on
        # 2026-12-05/06 during a live run (the brief in-the-loop-round-workflow-fixes, item 8).
        others = sync.home_in_other_names(message)
        print(f"no commit was made: the message names this machine's home directory ({times} time(s)), and a commit's "
              f"message is published with the session. {sync.HOME_INSTEAD}, and give the command again"
              + (f". {others} of them {'is another name that holds' if others == 1 else 'are other names that hold'} the home's words (a "
                 f"folder whose name begins like it, an option that ends like its dashed form): the check after a commit reads the "
                 f"message with the redactor's two literals, which do not tell such a name from the home, so say it another way" if others else ""),
              file=sys.stderr)
        return 2
    made = sync.beside(only, message) if only else None
    if made:
        if made["theirs"]:
            print(f"left uncommitted, as outside --only: {sync.listed(made['theirs'])}")
        if made["merge"]:
            print("the working copy is a merge in progress: it stays the working copy's own, uncommitted, and the "
                  "commit is made on the line below it")
        if not made["change"]:
            print("\n".join(sync.only_report(only, made)[0]))
            print("no commit was made: no path named after --only has a change that a commit could take", file=sys.stderr)
            return 1
    # Describe first: the sync then stamps the trailer onto this message and writes a manifest
    # that lists @ under its real summary, before `jj new` freezes both into the commit.
    with sync.journaled("describe", summary=message.split("\n", 1)[0], **({"beside": made["change"]} if made else {})):
        if made:
            # Described already, where it was made. The sync stamps that change and lists it; the manifests it
            # writes land in the working copy, and go into the commit as written.
            since = sync.jj_commits("@", must=True)[0]["commit_id"]
            sync.BESIDE = made
            try:
                redact = sync.cmd_sync([], render=False)
            finally:
                sync.BESIDE = None
            sync.traces_into(made, since)
            at = {"change_id": made["change"]}
            sync.note_commit_made(at["change_id"], sync.running_session())
        else:
            if sync.jj("describe", "-r", "@", "-m", message).returncode:
                print("jj describe failed", file=sys.stderr)
                return 1
            redact = sync.cmd_sync([], render=False)  # the manifest alone: the rest is rendered when it is published
            sync.adopt_outside_view()
            at = sync.jj_commits("@")[0]
            sync.note_commit_made(at["change_id"], sync.running_session())
            if sync.jj("new").returncode:
                print("jj new failed", file=sys.stderr)
                return 1
    print(f"committed {at['change_id'][:12]}")
    missed = []
    if made:
        lines, missed = sync.only_report(only, made)
        print("\n".join(lines))
        if missed:
            print(f"the commit {at['change_id'][:12]} does NOT hold {sync.listed(missed)}, which had a change: it is still "
                  f"uncommitted in the working copy. Read the lines above for why", file=sys.stderr)
    sync.nudge_queue(at["change_id"] if made else "@-")
    # The check that used to follow every commit, run here on what the commit left: the same one as
    # `sync.py check`, with its caches, so it rescans only what this commit added. The commit stands
    # either way; an error is fixed by a later commit, as before.
    with sync.perf.phase("check"):
        failed = sync.cmd_check([], redact=redact, notes_listed=False)  # LLM_TRACES_FULL=1: trusting no cache
    if failed:
        print(f"the check after commit {at['change_id'][:12]} found errors: fix them and commit the fix", file=sys.stderr)
    return failed or (1 if missed else 0)
