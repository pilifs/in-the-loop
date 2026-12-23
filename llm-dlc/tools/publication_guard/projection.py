"""Build an independent public tree from exact admitted blobs, never a private merge parent."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
import time

from factory.base.refs import LINE, WriterError, key
from git_objects import git_blob_id
from . import PUBLIC, dispositions, now


def tree(authority, base, edits):
    """Rewrite only affected directories. Unchanged blobs and subtrees are shared."""
    files = {}
    if base:
        for row in authority.call("ls-tree", "-z", base).split(b"\0"):
            if row:
                meta, name = row.split(b"\t", 1)
                files[name] = meta
    children = defaultdict(dict)
    for path, entry in edits.items():
        head, _, rest = path.partition("/")
        name = head.encode()
        if rest:
            children[name][rest] = entry
        elif entry is None:
            files.pop(name, None)
        else:
            prior = files.get(name)
            if prior and prior.startswith(b"040000 tree "):
                raise WriterError("public path would overwrite an existing directory")
            files[name] = entry
    for name, changes in children.items():
        prior = files.get(name)
        if prior and not prior.startswith(b"040000 tree "):
            raise WriterError("public path would overwrite a different file")
        child = tree(authority, prior.split()[2].decode() if prior else None, changes)
        if child:
            files[name] = b"040000 tree " + child.encode()
        else:
            files.pop(name, None)
    if not files:
        return None
    data = b"".join(meta + b"\t" + name + b"\0" for name, meta in files.items())
    return authority.call("mktree", "-z", data=data).decode().strip()


def edit_commit(authority, parent, tree_id):
    if tree_id == authority.ref(parent + "^{tree}"):
        return parent
    # No private identity, timing, trailer, submission id, source SHA or message in the synthetic header.
    who = f"ITL Publisher <publication@localhost> {int(time.time())} +0000"
    body = (f"tree {tree_id}\nparent {parent}\nauthor {who}\ncommitter {who}\n\n"
            "Publish cleared material\n").encode()
    return authority.call("hash-object", "-t", "commit", "-w", "--stdin", data=body).decode().strip()


def entries(authority, pin, paths):
    found = {}
    for offset in range(0, len(paths), 128):
        records = authority.call("--literal-pathspecs", "ls-tree", "-z", pin, "--", *paths[offset:offset + 128])
        for row in filter(None, records.split(b"\0")):
            meta, name = row.split(b"\t", 1)
            if meta.startswith((b"100644 blob ", b"100755 blob ")):
                found[name.decode()] = meta
    return found


def check_rendering(contents, rules):
    # Rehearsal has no host-specific secrets. Use the normal archive expansion and rules here,
    # then the full checkpoint scanner and decisions at the actual public revision before any push.
    import checkpoint
    for path, data in contents.items():
        if checkpoint.path_problems(path) or len(data) > checkpoint.MAX_BLOB:
            return False
        opened, error = checkpoint.opened_or_why(data)
        if error or opened is None:
            return False
        hits = rules.raw_hits(opened.decode(errors="replace"))[0]
        if any(k in checkpoint.STRICT_KINDS for k in hits):
            return False
    return True


def _identity(path):
    """Same sealed file, including replacement and same-size edit checks."""
    import stat
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode):
        raise WriterError("invalid sealed package")
    return [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def collect(guard, units, line, state):
    import checkpoint
    import redactor
    rules = redactor.Redactor(([], "fixture"), {})
    scanner = key([rules.fingerprint(), checkpoint.POLICY, checkpoint.OPENED_MAX])
    authority = guard.authority
    ready = dispositions(units)
    names = sorted({p for u in ready for p in units[u]["outputs"]})
    current = entries(authority, line, names)
    available, missing, verified = {}, {}, {}
    for uid in ready:
        item = units[uid]
        try:
            previous = state.get("verified", {}).get(uid)
            path = guard.packages / uid
            identity = _identity(path)
            if previous and previous["file"] == identity and previous["scanner"] == scanner:
                original = {name: meta.encode() for name, meta in previous["entries"].items()}
            else:
                contents = guard.open(item)
                if _identity(path) != identity or not check_rendering(contents, rules):
                    raise WriterError("private rendering check failed")
                if not authority.ancestor(item["pin"], line):
                    raise WriterError("awaiting admission of private evidence")
                original = {}
                if item["kind"] == "commit":
                    if contents != {"commit": authority.call("cat-file", "commit", item["pin"])}:
                        raise WriterError("commit metadata changed")
                elif item["kind"] != "trace":
                    original = entries(authority, item["pin"], sorted(contents))
                    for name, data in contents.items():
                        oid = git_blob_id(data, len(line)).encode()
                        if name not in original or original[name].split()[2] != oid:
                            raise WriterError("unbound private output")
            # Custody reuse never replaces the checks on current tree membership or dependencies.
            if any(current.get(name) != meta for name, meta in original.items()):
                raise WriterError("changed or missing pinned output")
            if item["producer"] == "writer_reviews":
                from finding_disclosure import current_files
                if not current_files(authority, line, item):
                    raise WriterError("a qualification input changed or is no longer available")
            available[uid] = original
            verified[uid] = dict(file=identity, scanner=scanner,
                                 entries={name: meta.decode() for name, meta in original.items()})
        except (WriterError, OSError) as error:
            missing[uid] = str(error)
    if missing:
        ready = dispositions({u: {**item, "state": "pending"} if u in missing else item
                              for u, item in units.items()})
    chosen = {p: meta for uid in sorted(ready) for p, meta in available.get(uid, {}).items()}
    return ready, chosen, missing, verified


def project(guard):
    authority = guard.authority
    line = authority.ref(LINE)
    with authority.ledger() as ledger:
        state = guard.state(ledger)
        units = guard.units(ledger)
    if not state["enabled"]:
        return guard.view()
    guard.renderer()
    selected, allowed, missing, verified = collect(guard, units, line, state)
    old = state["commit"]
    # If a private, not-yet-checkpointed representation loses permission, discard its ancestry.
    parent = old if set(state["selected"]) <= selected else state["boundary"]
    prior = state.get("checkpointPaths", {}) if parent == state["boundary"] else state["paths"]
    edits = {name: None for name in prior if name not in allowed}
    edits.update({p: meta for p, meta in allowed.items() if prior.get(p, {}).get("entry") != meta.decode()})
    new_tree = tree(authority, parent, edits) if edits else authority.ref(parent + "^{tree}")
    if new_tree is None:
        new_tree = authority.call("mktree", data=b"").decode().strip()
    # Reuse the object only if every parent and every byte, including the message, was approved.
    exact = any(units[u]["kind"] == "commit" and units[u]["pin"] == line for u in selected)
    if exact and authority.call("show", "-s", "--format=%T %P", line).decode().split() == [new_tree, parent]:
        commit = line
    else:
        commit = edit_commit(authority, parent, new_tree)
    timestamp = now()
    published_dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    paths = {}
    for u in sorted(selected):
        item = units[u]
        occurred = item["occurredAt"]
        try:
            occurred_dt = datetime.fromisoformat(occurred.replace("Z", "+00:00"))
            if occurred_dt.tzinfo is None:
                occurred_dt = occurred_dt.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            occurred_dt = published_dt
        path_published = (
            occurred_dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
            if occurred_dt > published_dt
            else timestamp
        )
        for path, sha in item["outputs"].items():
            if path not in allowed:
                continue
            previous = state["paths"].get(path, {})
            entry = allowed[path].decode()
            paths[path] = (previous if previous.get("entry") == entry else
                           dict(occurredAt=occurred, publishedAt=path_published, sha256=sha,
                                entry=entry, gitAvailable=False))
    changed = authority.changes(state["baseline"], line)
    unassigned = sorted(set(changed) - {p for i in units.values() if i["kind"] not in ("trace", "commit") for p in i["outputs"]})
    with guard.fence(), authority.ledger() as ledger:
        latest = guard.state(ledger)
        if latest["generation"] != state["generation"] or latest["commit"] != old or authority.ref(LINE) != line:
            raise WriterError("stale disclosure rendering")
        # A crash after the ref update leaves a mismatched pointer and closed detail gates.
        # Re-render from the durable ledger boundary before accepting any more output.
        actual = authority.ref(PUBLIC)
        if actual != commit:
            with authority.lock():  # or a killed Git leaves the line locked, and nothing lands any more
                authority.transaction([f"verify {LINE} {line}", f"update {PUBLIC} {commit} {actual}"])
        if (latest["projected"] == latest["generation"] and old == commit and latest["source"] == line
                and latest.get("missing", {}) == missing and latest.get("verified", {}) == verified):
            return guard.view()
        with ledger.transaction():
            if state["projected"] == state["generation"]:
                state["generation"] += 1
            state.update(source=line, commit=commit, projected=state["generation"], publishedAt=timestamp,
                         paths=paths, selected=sorted(selected), missing=missing, verified=verified, unassigned=unassigned)
            guard.save(ledger, state)
            record = dict(generation=state["generation"], private=line, public=commit,
                          boundary=state["boundary"], selected=state["selected"], at=timestamp)
            ledger.fact(authority.baseline()["repository"], "DisclosureProjected", "public", key(record), record)
    return guard.view()


def deliver(authority, event):
    from . import Guard
    guard = Guard(authority)
    result = guard.view()
    # The first delivery covers a burst of earlier private changes and decisions.
    if not result["active"]:
        result = guard.project()
    return {k: result[k] for k in ("commit", "generation", "active")}
