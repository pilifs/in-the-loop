"""Apply the same disclosure boundary to selectors, retries and final transports."""
from __future__ import annotations

import hashlib
import re

from factory.base.refs import WriterError, encoded, key
from . import current, now, protected, isolated_destination


def public_target(root, revision, *, promotion=False, readonly=False):
    guard = current(root)
    if not guard:
        return None
    view = guard.view(readonly=True) if readonly else guard.view()
    target = view["boundary" if promotion else "commit"]
    if not view["active"]:
        raise WriterError("public projection is pending or paused")
    isolated_destination(guard.authority, "origin")
    if revision not in (target, "public" if not promotion else "public-develop"):
        raise WriterError("select the authorized public revision, not the private writer line")
    if promotion:
        with guard.authority.ledger() as ledger:
            state = guard.state(ledger)
        if any(not view["paths"].get(p, {}).get("gitAvailable") for p in state.get("checkpointPaths", {})):
            raise WriterError("checkpoint the corrected public scope before promotion")
    return target


def selected(services, rev, *, promotion=False):
    # Projected objects are written by Git. Give jj its normal opportunity to inspect
    # conflicts and decision files without pointing any working copy at a public tree.
    import checkpoint
    from promotion_records import jq
    target = public_target(services.repo.REPO, rev, promotion=promotion)
    if target:
        authority = current(services.repo.REPO).authority
        ref = "refs/remotes/itl-disclosure-local/" + target
        with current(services.repo.REPO).fence():
            if not authority.ref(ref):
                authority.transaction([f"create {ref} {target}"])
            try:
                if jq(services, "git", "import").returncode:
                    raise WriterError("cannot import projected revision into jj for checking")
            finally:
                authority.transaction([f"delete {ref} {target}"])
        return checkpoint.resolve(services, target)


def destination(authority, ref):
    return "git/" + key(str(isolated_destination(authority, "origin"))) + "/" + ref


def _objects(authority, commit, base):
    """Digest the exact outgoing Git objects, including tree names and all commit headers."""
    objects = authority.call("rev-list", "--objects", "--no-object-names", commit, "--not", base)
    from git_objects import batch_process
    digest = hashlib.sha256()
    names = objects.decode().splitlines()
    reader = batch_process(authority.root, names)
    try:
        for name in names:
            header = reader.stdout.readline()
            fields = header.split()
            if len(fields) != 3 or fields[0].decode() != name:
                raise WriterError("missing public Git object")
            digest.update(header)
            remaining = int(fields[2]) + 1
            while remaining:
                chunk = reader.stdout.read(min(remaining, 1 << 20))
                if not chunk:
                    raise WriterError("incomplete public Git object")
                digest.update(chunk)
                remaining -= len(chunk)
    finally:
        reader.stdout.close()
        status = reader.wait()
    if status:
        raise WriterError("cannot digest the public selection")
    return digest.digest()


class Rejected(WriterError):
    def __init__(self, result):
        self.result = result


def send(root, head, before, deliver, *, branch="develop", tag=None, tag_object=None):
    guard = current(root)
    if not guard:
        return deliver()
    promotion = branch == "main"
    authority = guard.authority
    view = guard.view()
    if branch not in ("develop", "main") or not before or not authority.ancestor(before, head):
        raise WriterError("guarded Git destinations must advance from an existing public parent")
    public_target(root, head, promotion=promotion)
    if not promotion and before != view["boundary"]:
        raise WriterError("unknown remote boundary")
    remote = destination(authority, branch)
    outputs = {"objects": _objects(authority, head, before), "selection": encoded([before, head]).encode()}
    if promotion:
        import promotion as releases
        if (tag != releases.tag_name(head) or not tag_object
                or authority.ref(tag_object + "^{}") != head):
            raise WriterError("unexpected promotion tag")
        outputs[tag] = authority.call("cat-file", "tag", tag_object)
    authorization = guard.authorize(remote, outputs, generation=view["generation"], commit=view["commit"])

    def send_once():
        result = deliver()
        if not result[0]:
            raise Rejected(result)
        return result

    try:
        ack = None if promotion else lambda ledger, state: _advance(guard, ledger, state, before, head)
        result = guard.egress(authorization, remote, outputs, send_once, on_success=ack)
    except Rejected as exc:
        return exc.result
    if result is None:
        raise WriterError("already delivered. Reconcile the observed remote before retrying")
    return result


def acknowledge(guard, before, head):
    """Only after the normal push/readback or matching interrupted checkpoint receipt."""
    with guard.fence(), guard.authority.ledger() as ledger, ledger.transaction():
        _advance(guard, ledger, guard.state(ledger), before, head)


def _advance(guard, ledger, state, before, head):
    if head == state["boundary"]:
        return
    if state["boundary"] != before or state["commit"] != head:
        raise WriterError("public receipt needs reconciliation against the projected head")
    for info in state["paths"].values():
        info["gitAvailable"] = True
    for u, item in guard.units(ledger).items():
        if u in state["selected"] and not item["priorExposure"] and item["kind"] != "trace":
            guard.store(ledger, {**item, "priorExposure": True})
    state.update(boundary=head, checkpointPaths=state["paths"])
    fresh = state["projected"] == state["generation"]
    guard.changed(ledger, state, "checkpoint")
    if fresh:
        state.update(projected=state["generation"], publishedAt=now())
        guard.save(ledger, state)


def trace(services, address, path, folder):
    """Only authorized, content-addressed trace renditions can enter an isolated CDN."""
    import gzip
    import io
    import zlib
    from factory.landing import writer_publication
    from artifacts import write_durably
    from .vault import digest

    guard = current(services.repo.REPO)
    if not guard:
        return False
    match = re.fullmatch(r"raw-traces/([a-zA-Z0-9_-]+)/([a-f0-9]{64})\.jsonl\.gz", address)
    if not match or not folder:
        raise WriterError("guarded trace output requires a scoped local destination")
    sid, sha = match.groups()
    view = guard.view()
    with guard.authority.ledger() as ledger:
        state, units = guard.state(ledger), guard.units(ledger)
    if not view["active"] or state["generation"] != view["generation"]:
        raise WriterError("stale or paused trace selection")
    approved = {units[u]["outputs"][address] for u in state["selected"]
                if units[u]["kind"] == "trace" and address in units[u]["outputs"]}
    if not approved:
        raise WriterError("trace rendition has no exact disclosure clearance")
    content = path.read_bytes()
    if digest(content) not in approved:
        raise WriterError("trace rendition has no exact disclosure clearance")
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(content), mode="rb") as source:
            actual = hashlib.file_digest(source, "sha256").hexdigest()
    except (OSError, EOFError, zlib.error) as exc:
        raise WriterError("corrupt or invalid gzip trace rendition") from exc
    if actual != sha:
        raise WriterError("trace digest differs from its content address")
    remote = "trace/" + key(str(folder.resolve())) + "/" + address
    outputs = {address: content}
    authorization = guard.authorize(remote, outputs, generation=view["generation"], commit=view["commit"])

    def create():
        if writer_publication.fenced(services, sid, sha):
            raise WriterError("trace withdrawn")
        target = folder / address
        if not target.resolve().is_relative_to(folder.resolve()):
            raise WriterError("invalid destination")
        if not target.exists():
            write_durably(target, content, replace=False)
        if target.read_bytes() != content:
            raise WriterError("trace destination differs from authorized bytes")

    guard.egress(authorization, remote, outputs, create)
    return True


def refuse_legacy(root):
    if protected(root):
        raise WriterError("legacy publication disabled for this protected repository")
