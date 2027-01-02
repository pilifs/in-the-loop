"""Build a linear series without moving an editor's jj change or working copy."""
import re

import run_common
from factory.base.refs import WriterError, full_sha


def merge_tree(authority, left, right, *, base=None):
    args = ["merge-tree", "--write-tree", "--name-only", "-z", "--no-messages"]
    if base:
        args.append("--merge-base=" + base)
    result = authority.command("--no-lazy-fetch", *args, left, right)
    tree, *paths = result.stdout.split(b"\0")
    if result.returncode == 1:
        names = ", ".join(ascii(p.decode("utf8", "replace")) for p in paths[:6] if p)
        raise WriterError("Conflicting changes need watcher review" + (" in " + names if names else ""),
                          reason="conflict")
    if result.returncode:
        raise WriterError("Cannot verify a clean three-way merge. Leave the original handoff for the watcher.")
    return full_sha(tree.decode("ascii").strip())


def duplicate(authority, parent, source, tree, author, body):
    # The writer also inspects jj evolution for private owners. Create the
    # new change in jj so it is visible there before the admission checks.
    result = run_common.jj(authority.root, "--color", "never", "--config", "ui.quiet=false",
                           "--config", """templates.commit_summary='"pair-copy " ++ commit_id'""",
                           "--config", "templates.duplicate_description='description'",
                           "duplicate", "--onto", parent, source, snapshot=False)
    copies = re.findall(r"pair-copy ([0-9a-f]{40,64})$", result.stderr, re.M)
    if result.returncode or len(copies) != 1:
        raise WriterError("Cannot identify the isolated jj replay. Leave integration to the watcher.")
    candidate = full_sha(copies[0])
    headers, _, message = authority.call("cat-file", "commit", candidate).partition(b"\n\n")
    lines = headers.splitlines()
    if (lines[:2] != [b"tree " + tree.encode(), b"parent " + parent.encode()]
            or [h for h in lines if h.startswith(b"parent ")] != lines[1:2]
            or author not in lines or message != body):
        from factory.landing.writer_workspace import abandon_candidate
        abandon_candidate(authority.root, candidate)
        raise WriterError("The copied tree, parent, author or message differs. Ask the watcher.")
    return candidate


def discard(root, copies):
    from factory.landing.writer_workspace import abandon_candidate
    for candidate in reversed(copies):
        abandon_candidate(root, candidate)


def linear_candidate(authority, before, incoming, copies):
    try:
        return build(authority, before, incoming, copies)
    except BaseException:
        discard(authority.root, copies)
        raise


def build(authority, before, incoming, copies):
    """Require independent agreement between the tip merge and the individual replays.

    A pure merge inside the producer graph contributes no extra patch. Its
    parents are replayed in topological order. Hand resolutions require review.
    """
    driver = authority.command("config", "--get-regexp", r"^merge\..*\.driver$")
    if driver.returncode != 1:
        raise WriterError("Automatic replay requires Git's built-in merge drivers.")
    expected = merge_tree(authority, before, incoming)
    chain = authority.call("--no-lazy-fetch", "rev-list", "--reverse", "--topo-order", "--parents",
                           before + ".." + incoming, "--")
    tip = before
    for row in chain.decode("ascii").splitlines():
        commit, *parents = row.split()
        raw = authority.call("--no-lazy-fetch", "cat-file", "commit", commit)
        headers, separator, body = raw.partition(b"\n\n")
        lines = headers.splitlines()
        if (not separator or len(parents) not in (1, 2)
                or any(line.partition(b" ")[0] not in (b"tree", b"parent", b"author", b"committer",
                                                       b"encoding", b"change-id") for line in lines)):
            raise WriterError("Signed or unsupported commit metadata needs watcher review.")
        if len(parents) == 2:
            if b"LLM-Trace:" in body or lines[0] != b"tree " + merge_tree(authority, *parents).encode():
                raise WriterError("The producer merge contains extra evidence or a resolution. Ask the watcher.")
            continue
        tree = merge_tree(authority, tip, commit, base=parents[0])
        author, = [line for line in lines if line.startswith(b"author ")]
        tip = duplicate(authority, tip, commit, tree, author, body)
        copies.append(tip)
    if tip == before or authority.call("rev-parse", tip + "^{tree}").decode().strip() != expected:
        raise WriterError("Replay differs from the clean merge. Preserve the reviewed head for the watcher.")
    return tip
