"""What a campaign keeps to itself. Its work reaches the canonical line only as one reviewed combined return.

Everything here is read from Git, so it holds for every way to the line and for every new process. The writer's own control
state names the campaigns. A private ref alone changes nothing, and no command enrolls a campaign: that is a person's decision."""
from __future__ import annotations

import json

from factory.base.refs import WriterError, encoded, full_sha, key

REFS = "refs/itl/campaign/v1/"
SEATS = "seats"  # a blob with the workspaces that the campaign has reserved. Each other name is a commit it keeps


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
    """The name of the campaign and its reserved workspaces."""
    try:
        doc = json.loads(authority.call("cat-file", "blob", oid))
        name, workspaces = doc["campaign"], doc["workspaces"]
        if doc.keys() != {"campaign", "workspaces"} or not isinstance(workspaces, list) or not all(isinstance(w, str) for w in [name, *workspaces]):
            raise ValueError
        return name, workspaces
    except (KeyError, TypeError, ValueError) as exc:
        raise WriterError("the reserved workspaces of a campaign can't be read", reason="trouble") from exc


def reserve(authority, campaign, workspaces):
    """Tell the writer which workspaces are the campaign's now, and enroll the campaign. It answers whether that was news.
    The caller holds the writer's lock. A new generation makes every landing that is being prepared look again."""
    name, identity = ref(campaign, SEATS), key(campaign)
    new = authority.call("hash-object", "-w", "-t", "blob", "--stdin",
                         data=encoded({"campaign": campaign, "workspaces": sorted(workspaces)}).encode()).decode().strip()
    enrolled = authority.mode().get("campaigns", [])
    old = kept(authority, identity)[SEATS] if identity in enrolled else authority.ref(name)
    if new != old:
        authority.call("update-ref", "--no-deref", name, new, old or "0" * len(new))
    kept(authority, identity)
    if identity not in enrolled:
        authority.enroll([*enrolled, identity])
    return new != old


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
        name, workspaces = seats(authority, refs.pop(SEATS))
        if missing := sorted(set(workspaces) - parents.keys()):
            raise WriterError(f"the campaign {name} has reserved the workspace {missing[0]}, which is gone. Nothing can land before "
                              "somebody has settled what was in it", reason="owner")
        tips = {tip for tip in set(refs.values()).union(*(parents[w] for w in workspaces)) if not authority.ancestor(tip, old)}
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
