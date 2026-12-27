"""What a campaign keeps to itself. Its work reaches the canonical line only as one reviewed combined return.

Everything here is read from Git, so it holds for every way to the line and for every new process. The writer's own control
state names the campaigns. A private ref alone changes nothing, and no command enrolls a campaign: that is a person's decision."""
from __future__ import annotations

import json

from factory.base.refs import WriterError, encoded, full_sha, key

REFS = "refs/itl/campaign/v1/"
SEATS = "seats"  # a blob, see `seats`. Each other name is a commit that the campaign keeps


def ref(campaign, name="head"):
    """By digest, like the writer's own. Not every name that a campaign can have can be part of a ref."""
    return f"{REFS}{key(campaign)}/{name}"


def kept(authority, campaign):
    """{name: object ID} of what one campaign (by its key) keeps."""
    found = {}
    for row in authority.call("for-each-ref", "--format=%(refname)%00%(objecttype)%00%(objectname)%00%(symref)", REFS + campaign + "/").decode().splitlines():
        name, kind, oid, link = row.split("\0")
        what = name.removeprefix(REFS + campaign + "/")
        if link or kind != ("blob" if what == SEATS else "commit"):
            raise WriterError("a private campaign ref is a link or damaged: " + name, reason="trouble")
        found[what] = oid
    if not {SEATS, "head"} <= found.keys():
        raise WriterError(f"the campaign {campaign[:12]} has lost a private ref. Nothing can land before that is settled", reason="trouble")
    return found


def seats(authority, oid):
    """What the campaign has reserved: its name, its WORKSPACES with the identity of each checkout, and the RELEASED ones by that
    identity. SINCE and each release are places in the writer's landing record. A commit prepared in between is the campaign's."""
    try:
        doc = json.loads(authority.call("cat-file", "blob", oid))
        said = lambda value: value is None or isinstance(value, str)  # noqa: E731
        if (doc.keys() != {"campaign", "since", "workspaces", "released"} or not isinstance(doc["campaign"], str) or not said(doc["since"])
                or not all(isinstance(doc[part], dict) and all(map(said, doc[part].values())) for part in ("workspaces", "released"))):
            raise ValueError
        return doc
    except (AttributeError, TypeError, ValueError) as exc:
        raise WriterError("the reserved workspaces of a campaign can't be read", reason="trouble") from exc


def reserve(authority, campaign, workspaces):
    """Tell the writer which workspaces, {name: folder}, are the campaign's now, and enroll the campaign. It answers whether that
    was news. The caller holds the writer's lock. A new generation makes every landing that is being prepared look again."""
    from factory.landing.commit_origin import place
    from factory.landing.landing_record import CHAIN

    name, identity, here = ref(campaign, SEATS), key(campaign), authority.ref(CHAIN)
    enrolled = authority.mode().get("campaigns", [])
    old = kept(authority, identity)[SEATS] if identity in enrolled else None
    try:
        before = seats(authority, old) if old else {"since": here, "workspaces": {w: place(folder) for w, folder in workspaces.items()}, "released": {}}
    except OSError as exc:
        raise WriterError("a workspace to reserve can't be identified") from exc
    if more := sorted(workspaces.keys() - before["workspaces"].keys()):
        raise WriterError("a campaign reserves its workspaces before it starts, not later: " + more[0])
    gone = {before["workspaces"][w]: here or "" for w in before["workspaces"].keys() - workspaces.keys()}
    doc = {"campaign": campaign, "since": before["since"], "workspaces": {w: before["workspaces"][w] for w in workspaces},
           "released": {**before["released"], **gone}}
    new = authority.call("hash-object", "-w", "-t", "blob", "--stdin", data=encoded(doc).encode()).decode().strip()
    if new != old:
        authority.call("update-ref", "--no-deref", name, new, old or authority.ref(name) or "0" * len(new))
    kept(authority, identity)
    if identity not in enrolled:
        authority.enroll([*enrolled, identity])
    return new != old


def _prepared(authority, doc):
    """What was committed with the writer's tools in a workspace while it was reserved, wherever the workspace stands now."""
    from factory.landing.landing_record import CHAIN, PREPARED

    inside = set(doc["workspaces"].values()) | {place for place, until in doc["released"].items() if until != (doc["since"] or "")}
    found = []
    if not inside or not authority.ref(CHAIN) and not doc["since"]:
        return found
    for row in authority.record.read(after=doc["since"])["records"]:
        if row["kind"] == PREPARED and (row.get("origin") or {}).get("workspace") in inside:
            found.append(row["data"]["candidate"])
        inside -= {place for place, until in doc["released"].items() if until == row["id"]}
    # Git may have cleaned up a commit that nobody kept. Then nothing can contain it either.
    known = authority.call("cat-file", "--batch-check=%(objecttype)", data="".join(oid + "\n" for oid in found).encode()).decode().splitlines()
    return [oid for oid, kind in zip(found, known) if kind == "commit"]


def _commits(authority, tips, base):
    """What the tips add to BASE, and with jj what these commits were before a rebase, a squash or a new description."""
    tips = sorted(tips)
    own = authority.call("rev-list", "--parents", *tips, "--not", base).decode().splitlines()
    found = {commit for commit, *_ in map(str.split, own)}
    if found and (authority.root / ".jj").exists():
        from factory.landing.writer_workspace import jj

        heads = " | ".join(f"present({tip})" for tip in tips)
        found |= set(jj(authority.root, "evolog", "--no-graph", "-r", f"present({base})..({heads})", "-T", 'commit.commit_id() ++ "\\n"').split())
    return found, [row.split() for row in own if len(row.split()) == 2]


def _placed(authority, base, tip):
    """The files that a change writes, each with its new content."""
    rows = authority.call("diff-tree", "-r", "-z", "--no-renames", "--diff-filter=d", base, tip).decode(errors="surrogateescape").split("\0")
    return {(path, row.split()[3]) for row, path in zip(rows[::2], rows[1::2])}


def holding(authority, old, new, campaigns):
    """{campaign key: (name, why)} for each campaign whose private work is in NEW and not yet in OLD."""
    if not campaigns or authority.ancestor(new, old):
        return {}
    parents, found = _workspaces(authority), {}
    (commits, _), placed = _commits(authority, [new], old), _placed(authority, old, new)
    for campaign in campaigns:
        refs = kept(authority, campaign)
        doc = seats(authority, refs.pop(SEATS))
        name, workspaces = doc["campaign"], doc["workspaces"]
        if missing := sorted(workspaces.keys() - parents.keys()):
            raise WriterError(f"the campaign {name} has reserved the workspace {missing[0]}, which is gone. Nothing can land before "
                              "somebody has settled what was in it", reason="owner")
        tips = {tip for tip in set(refs.values()).union(_prepared(authority, doc), *(parents[w] for w in workspaces)) if not authority.ancestor(tip, old)}
        if not tips:
            continue
        private, single = _commits(authority, tips, old)
        if commits & private:
            found[campaign] = name, "it contains its commits"
            continue
        # A copy has other commits. One equal file can be chance, a whole change with every file isn't.
        changes = [(parent, commit) for commit, parent in single] + [(_fork(authority, old, tip), tip) for tip in tips]
        if any(change and change <= placed for change in (_placed(authority, *pair) for pair in changes)):
            found[campaign] = name, "it has a copy of one of its changes"
    return found


def _fork(authority, old, tip):
    return authority.call("merge-base", old, tip).decode().split()[0]


def _workspaces(authority):
    from factory.landing.writer_workspace import jj

    rows = jj(authority.root, "workspace", "list", "-T", 'name ++ " " ++ target.parents().map(|p| p.commit_id()).join(" ") ++ "\\n"')
    return {name: parents for name, *parents in map(str.split, rows.splitlines())}


def check(authority, mode, old, new, campaign=None):
    """Refuse private work of any enrolled campaign. Only the writer names one, whose own decision about its return still follows."""
    enrolled = mode.get("campaigns", [])
    found = holding(authority, old, full_sha(new), enrolled)
    if campaign is not None:
        mine = key(campaign)
        if mine not in enrolled or found.keys() != {mine} or kept(authority, mine)["head"] != new:
            raise WriterError("this is not the private head of the campaign, or it holds other work", reason="owner")
        return
    for name, why in found.values():
        raise WriterError(f"this is private work of the campaign {name}: {why}. It can only land in the campaign's one reviewed return",
                          reason="owner")
