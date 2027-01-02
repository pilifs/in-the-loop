"""Inspect only the selected writer line. No hooks, object replacements or remote fetches."""
from __future__ import annotations

from datetime import datetime, timezone
import re
import subprocess

from factory.base.problem import Problem
from factory.base import pair_replay
from factory.base.refs import JOURNAL, LINE, OID, PREFIX, key
from factory.rules.pair_dispatch import HIDDEN, decode, landed, require


def repository(d):
    if d.verifier.rehearsal:
        return d.vault.folder.parent / "git"
    from factory.services.dispatch_installation import home
    return home() / "code/in-the-loop"


def git(d, *args, raw=False, strict=False):
    root = repository(d)
    unavailable = "cannot check the writer line right now, retry the original request"
    env = dict(PATH="/usr/bin:/bin", LC_ALL="C", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
               GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="")
    try:
        result = subprocess.run(["/usr/bin/git", "--no-lazy-fetch", "--no-replace-objects",
                                 "--git-dir", str(root / ".git"), *args], cwd=root, env=env,
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        if strict:
            raise Problem(unavailable) from None
        return None
    # Only exit 1 is evidence that the commit is not an ancestor. Proving
    # both objects exist later cannot repair a failed ancestry check.
    if strict and result.returncode:
        require(args[:2] == ("merge-base", "--is-ancestor") and result.returncode == 1, unavailable)
    return (result.stdout if raw else result.stdout.strip()) if result.returncode == 0 else None


def title(d, revision):
    """Compare the whole object ID. Tags and prefixes cannot stand for a commit."""
    raw = git(d, "show", "--no-patch", "--no-notes", "--format=%H%x00%s", revision, "--")
    oid, sep, summary = (raw or b"").partition(b"\0")
    require(sep and oid == revision.encode(), f"expected an existing commit {revision}")
    text = summary.decode("utf-8", "replace")
    clean = "".join(c if c.isprintable() and not HIDDEN.match(c) else " " for c in text)
    return (clean[:100] + ("…" if len(clean) > 100 else "")) or "(untitled)"


def tip(d, *, strict=False):
    return git(d, "rev-parse", "--verify", LINE + "^{commit}", strict=strict)


def replay(d, revision, head):
    """The installed reader uses its own Git transport, never an editable checkout reader."""
    if not re.fullmatch(OID, head) or not re.fullmatch(OID, revision):
        return None
    ref = PREFIX + "accepted/" + key("land-candidate/" + revision)
    oid = git(d, "rev-parse", "--verify", "--quiet", ref)
    if not oid or not re.fullmatch(OID.encode(), oid):
        return None
    raw = git(d, "cat-file", "commit", oid.decode("ascii"), raw=True)
    if not raw:
        return None
    try:
        doc = decode(raw.partition(b"\n\n")[2])
    except Problem:
        return None
    if (pair_replay.valid(doc, revision)
            and git(d, "merge-base", "--is-ancestor", oid.decode("ascii"), JOURNAL) is not None
            and git(d, "merge-base", "--is-ancestor", doc["before"], doc["after"]) is not None
            and git(d, "merge-base", "--is-ancestor", doc["after"], head) is not None):
        return doc["after"], doc["before"]
    return None


def missing(d, revisions, *, strict=False):
    """Only verification needs a diagnosis. Observers keep an uncertain landing pending."""
    if not revisions:
        return []
    head = tip(d, strict=strict)
    if not head:
        return list(revisions)
    absent = [rev for rev in revisions if git(d, "merge-base", "--is-ancestor", rev, head.decode("ascii"),
                                             strict=strict) is None and not replay(d, rev, head.decode("ascii"))]
    if tip(d, strict=strict) != head:
        require(not strict, "cannot check the writer line while it is moving, retry the original request")
        return list(revisions)
    return absent


def check(d, revisions):
    absent = missing(d, revisions, strict=True)
    if absent:
        names = ", ".join(rev[:12] for rev in absent)
        require(tip(d) and all(git(d, "cat-file", "-e", rev + "^{commit}") is not None for rev in absent),
                f"cannot check the writer line for {names} right now, try again in a minute")
        raise Problem("waiting for the landing of " + names)


def review(d, section):
    revisions = landed(section)
    waiting = missing(d, revisions)
    from factory.services.dispatch_terminal import quoted
    return [f"  {rev[:12]} · " + ("waiting for landing" if rev in waiting else "on the line")
            + "\n" + quoted(title(d, rev)) for rev in revisions]


def finalize(d, packet):
    """Conditional messages get an absolute deadline at submission, never at landing."""
    revisions = {rev for section in packet["sections"] for rev in landed(section)}
    if revisions:
        for rev in revisions:
            title(d, rev)
        if "expires" not in packet:
            packet["expires"] = datetime.fromtimestamp(int(d.clock()) + 86400, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return packet


def section_for(manifest, name):
    for i, section in enumerate(manifest["sections"], 1):
        if name in section["members"]:
            return i, section
    raise Problem("no approved section for this seat")


def withdrawal(delivery):
    return "dispatch/withdrawn/" + delivery


def sender(d, manifest, actor=None):
    from factory.services.pair_dispatch import roster, still_current
    origin = d.proposal(manifest["draft"])["origin"]
    entries, snapshot = roster(d.work, [manifest["author"]])
    by, _, who = entries[0]
    still_current(by, origin)
    require(by["role"] == "actions" and who["client"] == "claude" and (actor is None or actor == who),
            "only the original Claude actions session can handle this message")
    return snapshot


def gate(d, manifest, seat, pending):
    from factory.services.pair_dispatch import guards
    from engine.python import itl_work as itl
    _, section = section_for(manifest, seat["name"])
    revisions = landed(section)
    if not revisions:
        return [], []
    marker = withdrawal(seat["delivery"])
    require(d.work.value(marker) == (None, 0), "section withdrawn")
    checks = [itl.check(name=marker, generation=0)]
    if pending:
        checks.extend(guards(sender(d, manifest)))
    check(d, revisions)
    return revisions, checks


def withdraw(desk, batch, index, actor):
    """Race the initial attempt, never revoke an attempt the client may have seen."""
    from engine.python import itl_work as itl
    from factory.services.pair_dispatch import guards, slot
    draft = None
    if "-" in batch:
        from factory.services.dispatch_groups import parse, frozen
        group, numbers = parse(batch)
        _, docs = frozen(desk.d, group)
        require(len(numbers) == 1 and numbers[0] <= len(docs), "choose one numbered message")
        draft = docs[numbers[0]-1]["draft"]
        batch, generation = desk.work.value(slot(draft))
        require(generation == 2, "expected an approved message")
    manifest = desk.manifest(batch)
    require(not draft or draft == manifest["draft"], "wrong numbered message")
    require(type(index) is int and 1 <= index <= len(manifest["sections"]), "no such section")
    section = manifest["sections"][index - 1]
    close = "blanket" in manifest and manifest["group"]["checked"]["sections"][index-1]["category"] == "close"
    require(landed(section) or close, "only a section with a landing condition can be taken back")
    snapshot = sender(desk.d, manifest, actor)
    require(desk.work.value(slot(manifest["draft"])) == (batch, 2), "message no longer selected")
    changes = [*guards(snapshot), itl.check(name=slot(manifest["draft"]), generation=2)]
    withdrawn, untouched = [], []
    for seat in manifest["recipients"]:
        if seat["name"] not in section["members"]:
            continue
        delivery = seat["delivery"]
        row = desk.work.show(delivery)
        if row["command"]["state"] != "pending":
            untouched.append(seat["name"])
            continue
        changes.extend([itl.check(item="dispatch/" + delivery, generation=1),
                        itl.check(command=delivery, state=["pending"]),
                        itl.put(withdrawal(delivery), seat["owner"], 0),
                        itl.answer(delivery, "withdrawn", states=["pending"])])
        withdrawn.append(seat["name"])
    require(withdrawn, "no untouched deliveries in that section")
    desk.work.apply(*changes)
    return withdrawn, untouched


def bringing_merge(d, revision):
    """Date of the bringing merge. Git history alone cannot date a fast-forward of a ref."""
    head = tip(d)
    if not head:
        return None
    span = revision + ".." + head.decode("ascii")
    # --first-parent and --ancestry-path in one traversal misses a nested merge.
    history = git(d, "log", "--first-parent", "--max-count=1025", "--format=%H %ct %P", span)
    descendants = git(d, "rev-list", "--ancestry-path", "--max-count=1025", span)
    if not history or not descendants or tip(d) != head:
        return None
    chain, later = history.splitlines(), set(descendants.splitlines())
    if len(chain) > 1024 or len(later) > 1024:
        return None
    for row in reversed(chain):
        oid, at, *parents = row.split()
        if oid in later:
            if len(parents) < 2 or parents[0] == revision.encode():
                return None
            return oid.decode(), parents[0].decode(), int(at)
    return None


def introduction(d, revision):
    merge = bringing_merge(d, revision)
    if merge:
        try:
            return datetime.fromtimestamp(merge[2], timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        except (ValueError, OverflowError, OSError):
            return None
    return None


def confirmation(d, revisions):
    from factory.services.dispatch_permission import utc
    lines = []
    for revision in revisions:
        head = tip(d)
        if head and (span := replay(d, revision, head.decode("ascii"))):
            lines.append(f"{revision[:12]} landed as {span[0][:12]} by clean replay · checked {utc(d.clock())}\n")
            continue
        at = introduction(d, revision)
        detail = f"since the merge dated {at}" if at else f"checked {utc(d.clock())}"
        lines.append(f"{revision[:12]} is on the line · {detail}\n")
    return "".join(lines)
