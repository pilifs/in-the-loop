"""Copy a readiness closure into a registered volume and restore it by its public reference."""
from __future__ import annotations

import contextlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

import archives
import immutable
import readiness
import storage

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[(HERE.parent / "__init__.py").is_file()]    # this file is in jobs/ or in the package build/jobs/
sys.path.append(str(CHECKOUT / "llm-dlc/tools"))
import artifacts


def git_snapshot(mirror, pins, destination):
    """Only refs requested by this consumer, with their reachable objects at the source's shallow boundary."""
    if not pins or not all(re.fullmatch(r"[0-9a-f]{40}", pin) for pin in pins):
        raise storage.Held("source snapshots require exact commits")
    subprocess.run(["git", "init", "--quiet", "--bare", destination], check=True)
    command = ["git", "-c", "protocol.file.allow=always", "-C", destination, "fetch", "--quiet",
               "--no-tags", "--update-shallow", "--no-write-fetch-head", mirror.as_uri()]
    subprocess.run([*command, *(f"{p}:refs/pins/{p}" for p in sorted(set(pins)))], check=True)
    subprocess.run(["git", "-C", destination, "fsck", "--connectivity-only", "--no-dangling"], check=True)
    for pin in pins:
        subprocess.run(["git", "-C", destination, "cat-file", "-e", pin + "^{tree}"], check=True)
    if (destination / "objects/info/alternates").exists():
        raise storage.Held("source mirror still relies on an external alternate")


def copy_input(path, to):
    if path.is_dir():
        shutil.copytree(path, to, symlinks=True)
    else:
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, to)


def prepare(router, repo, store, receipt, harness=()):
    op, key = receipt["operation"], receipt["key"]
    if readiness.key(op) != key or store.verify(key):
        raise storage.Held("input receipt or bundle digest differs")
    desc = op["describes"]
    pins = desc["revisions"]
    lock = json.loads((repo / receipt["lock"]["file"]).read_bytes())
    mirrors = {e["mirror"]: e for e in lock["entries"] if e["kind"] == "git-mirror"}
    with router.staging("resolver", "copy and verify declared replay inputs") as tmp:
        folder = Path(tmp) / "verified"
        folder.mkdir()
        base = Path(op["base"]["path"]).expanduser()
        without = readiness.left_out(op)
        # The base may contain legacy working trees, private keyrings and dependency caches.
        # Copy precisely its declared view. No filtered-out sibling enters archive custody.
        def omit(parent, children):
            rel = Path(parent).relative_to(base)
            return [n for n in children if str(rel / n) in without]
        shutil.copytree(base, folder / "base", symlinks=True, ignore=omit)
        if store.verify(key):
            raise storage.Held("readiness bundle changed during snapshot")
        copy_input(store.bundle(key), folder / "bundle")
        if readiness.tree_digest(readiness.tree(folder / "bundle")) != receipt["bundle"]["digest"]:
            raise storage.Held("copied dependencies differ from the ready receipt")
        mapped = []
        for i, read in enumerate(readiness.reads_of(op)):
            logical, source = read["path"], Path(read["path"]).expanduser()
            rel = f"reads/{i}"
            target = folder / rel
            target.parent.mkdir(exist_ok=True)
            if logical in mirrors:
                git_snapshot(source, pins.values(), target)
            elif read.get("sha256"):
                copy_input(source, target)
                if readiness.read_digest(target)[0] != read["sha256"]:
                    raise storage.Held(f"declared read {i} differs from its digest")
            else:
                raise storage.Held(f"declared read {i} has neither pins nor a digest")
            mapped.append({"logical": logical, "member": rel})
        for digest in readiness.named_lists(receipt):
            path = archives.list_path(store.entries, digest)
            archives._read_list(path, digest)
            copy_input(path, folder / "entries" / path.name)
        for relative in harness:
            path = repo / relative
            if not path.resolve().is_relative_to(repo.resolve()):
                raise storage.Held("harness is outside the source checkout")
            copy_input(path, folder / "harness" / relative)
        info = {"readiness": key, "bundleDigest": receipt["bundle"]["digest"], "operation": op, "mapped": mapped}
        (folder / "replay.json").write_bytes(immutable.encoded(info))
        storage.freeze(folder)
        content = storage.measure(folder, contents=True)
        allocation = immutable.digest(immutable.encoded({"access": "ordinary", "readiness": key, "tree": content["digest"]}))
        ref = router.publish(folder, allocation, "resolver", role="readiness-replay", expected=content["digest"])
    router.reference(allocation, project=desc["project"], pr=desc.get("pullRequest", "").split("/")[-1], job=os.environ.get("VERIFY_JOB_ID", ""),
                     task=desc["task"], parent=pins["parent"], landed=pins["fix"])
    return {**ref, "operation": key, "project": storage.project_id(desc["project"]), "pins": pins,
            "task": desc["task"], "pr": desc.get("pullRequest", "").split("/")[-1], "producer": producer()}


def producer():
    return {"revision": os.environ.get("VERIFY_SOURCE_COMMIT"), "job": os.environ.get("VERIFY_JOB_ID"),
            "attempt": os.environ.get("VERIFY_ATTEMPT_ID")}


def verified_receipt(reader, ref):
    if ref.get("access") != "ordinary" or not storage.HEX.fullmatch(ref["key"]):
        raise storage.Held("no accessible input")
    doc = reader.receipt(ref["archiveReceipt"])
    if (doc["kind"] != "proof-replay-input" or doc["access"] != "ordinary" or doc["status"] != "complete"
            or doc["logical"] != "inputs/" + ref["key"] or doc["inventory"]["sha256"] != ref["archiveManifest"]
            or doc["inventory"]["files"] != ref["files"] or doc["raw"]["bytes"] != ref["bytes"]):
        raise storage.Held("archive receipt differs from the durable input reference")
    return doc


def seal(router, ref):
    if ref["access"] != "ordinary":
        raise storage.Held("no sealable ordinary input")
    if ref.get("project"):
        pins = ref.get("pins") or {}
        router.reference(ref["key"], project=ref["project"], pr=ref.get("pr", ""), job=ref["producer"].get("job") or "",
                         task=ref.get("task", ""), parent=pins.get("parent", ""), landed=pins.get("fix", ""))
    with router.input_writer(ref["key"], "seal"):
        return _seal(router, ref)


def _seal(router, ref):
    key = ref["key"]
    lease = router.lease(key, "archive")
    try:
        with router.writer() as db:
            local = router.get(db, key)
            source = router.live(local)
            router.check_inode(local, source)
            existing = local["archive"]
        if existing:
            reader = artifacts.Reader()
            doc = reader.receipt(existing)
            ref = {**ref, "archiveReceipt": existing, "archiveManifest": doc["inventory"]["sha256"]}
            verified_receipt(reader, ref)
            return {**ref, "archiveBytes": doc["custody"]["stored_bytes"]}
        with contextlib.closing(artifacts.PinnedInputArchive()) as archive:
            if storage.measure(source, contents=True)["digest"] != ref["manifestDigest"]:
                raise storage.Held("input changed before sealing")
            capture = archive.capture(source, "proof-replay-input", "inputs/" + key, job=ref["producer"]["job"],
                                      source={"commit": ref["producer"]["revision"]})
            if not capture:
                raise storage.Held("archive capture is unavailable")
            ref = {**ref, "archiveReceipt": capture["id"], "archiveManifest": capture["inventory"]["sha256"]}
            result = archive.settle([capture["id"]])
            if not archive.releasable(capture["id"]):
                raise storage.Held(f"archive receipt {capture['id']} pending: {result}")
            reader = artifacts.Reader(journal=archive)
            doc = verified_receipt(reader, ref)
            ref["archiveBytes"] = doc["custody"]["stored_bytes"]
        with router.writer() as db:
            db.execute("UPDATE allocations SET archive=?,disposition=COALESCE(disposition,?) WHERE id=?",
                       (ref["archiveReceipt"], "complete ordinary generation has verified archive custody", key))
            router.event(db, "verified archive", key, ref["archiveReceipt"])
        return ref
    finally:
        router.finish(lease)


def restore(router, ref, reader):
    with router.input_writer(ref["key"], "restore"):
        return _restore(router, ref, reader)


def _restore(router, ref, reader):
    verified_receipt(reader, ref)
    key = ref["key"]
    if router.recall(key, ref["manifestDigest"], ref["access"]) is None:
        with router.staging("restore", "restore " + key) as tmp:
            stage = Path(tmp) / "verified"
            laid = reader.fetch(ref["archiveReceipt"], stage, flat=True)
            if laid["unsafe_links"] or laid["other"] or (laid["files"], laid["bytes"]) != (ref["files"], ref["bytes"]):
                raise storage.Held("incomplete archive generation")
            storage.freeze(stage)
            router.publish(stage, key, "resolver", role=ref["role"], expected=ref["manifestDigest"])
    if ref.get("project"):
        pins = ref.get("pins") or {}
        router.reference(key, project=ref["project"], pr=ref.get("pr", ""), job=ref["producer"].get("job") or "",
                         task=ref.get("task", ""), parent=pins.get("parent", ""), landed=pins.get("fix", ""))
    with router.writer() as db:
        row = router.get(db, key)
        if row["state"] != "live":
            raise storage.Held("restored generation is no longer live")
        db.execute("UPDATE allocations SET archive=?,disposition=COALESCE(disposition,?) WHERE id=?",
                       (ref["archiveReceipt"], "complete ordinary generation has verified archive custody", key))
        router.event(db, "restore verified", key, ref["archiveReceipt"])
        return router.live(row)


def replay(router, ref, repo, command, scratch, reader, *, hidden=()):
    """The runner prepares from the archive with a fresh private cache, then closes the network.
    Bind restored bytes at legacy names inside the namespace. Nothing at a legacy path is opened on the host.
    """
    import sandbox
    start = time.monotonic()
    root = restore(router, ref, reader)
    restored = time.monotonic() - start
    lease = router.lease(ref["key"], "offline-replay")
    try:
        info = json.loads((root / "replay.json").read_bytes())
        op = info["operation"]
        if info["readiness"] != ref["operation"] or readiness.key(op) != ref["operation"]:
            raise storage.Held("restored operation differs from its registration")
        bundle, base, view = root / "bundle", root / "base", scratch / "view"
        listed = readiness.tree(bundle)
        if readiness.tree_digest(listed) != info["bundleDigest"]:
            raise storage.Held("restored dependencies differ from the registered digest")
        files = {f["path"]: bundle / f["path"] for f in listed}
        readiness.overlay(base, readiness.left_out(op), files, view, walk=(op.get("view") or {}).get("walk") or [])
        tools = readiness.equip(view, op, files)
        door = readiness.door_of(op)
        settings = scratch / "door.json"
        settings.write_bytes(immutable.encoded(readiness.door_config(view, op, bundle / (op.get("layout") or {}).get("maven", "m2"))))
        box = scratch / "box"
        build = scratch / "build"
        build.mkdir()
        parents = sorted({router.root, router.control, *hidden}, key=lambda path: len(path.parts))
        mask = [p for p in parents if not any(parent in parents for parent in p.parents)]
        prefix, tmp = sandbox.alone(box, [repo, build], [view, bundle, base, settings], hidden=mask)
        if not prefix:
            raise storage.Held("offline namespace unavailable")
        aliases = []
        for row in info["mapped"]:
            target = Path(row["logical"]).expanduser()
            if ".." in target.parts or ".." in Path(row["member"]).parts:
                raise storage.Held("unexpected legacy mount")
            if not target.is_relative_to(Path.home()) or not (root / row["member"]).is_relative_to(root / "reads"):
                raise storage.Held("unexpected legacy mount")
            aliases += ["--ro-bind", str(root / row["member"]), str(target)]
        for _, row in storage.members(root / "harness") if (root / "harness").is_dir() else []:
            if row["type"] == "file":
                aliases += ["--ro-bind", str(root / "harness" / row["path"]), str(repo / row["path"])]
        prefix, enter = prefix[:-1] + aliases + ["--"], []
        if door:
            readiness.furnish(box / "home", op)
            prefix, names, _ = readiness.own_names(prefix, scratch / "names", [op])
            enter = readiness.door_enter(door["port"], *names, "--closed", str(settings))
        prefix = prefix + enter
        env = {**sandbox.clean(os.environ, Path("/tmp")), **tools, op["view"]["env"]: str(view),
               "ITL_READINESS_VIEW": str(view), "ITL_READINESS_KEY": ref["operation"], "ITL_READINESS_SCRATCH": str(build)}
        # The negative control examines the same namespace and mounts that run the comparison.
        probe = subprocess.run([*prefix, sys.executable, "-c",
            "import os,socket; from pathlib import Path; assert not (Path.home()/'.cache/in-the-loop/readiness/receipts').exists(); "
            "assert set(n for _,n in socket.if_nameindex()) <= {'lo'}; assert not (Path.home()/'.gradle').exists(); "
            "import sys; assert not any(Path(p).exists() for p in sys.argv[1:])",
            *[str(p / marker) for p in parents for marker in (".volume", "binding.json") if (p / marker).is_file()]],
            env=env, cwd=repo)
        if probe.returncode:
            raise storage.Held("legacy isolation or closed network control failed")
        subprocess.run([*prefix, *command], cwd=repo, env=env, check=True)
        return {"key": ref["key"], "verifiedRestoreSeconds": round(restored, 3), "emptyHomeAndNetworkControl": True}
    finally:
        router.finish(lease)


def migrate_mirror(router, project, legacy, pins):
    """Pilot copy under the pin writer's own per-project lock. Keep the old mirror for rollback."""
    import fcntl
    mirror = router.mirror(project)
    with router.writer() as db:
        mirror.parent.mkdir(parents=True, exist_ok=True)
        router.event(db, "pin mirror requested", project, ",".join(sorted(pins)))
    with (mirror.parent / ".mirror.git.pin.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not mirror.is_dir():
            with tempfile.TemporaryDirectory(dir=router.root / "staging") as scratch:
                prepared = Path(scratch) / "mirror.git"
                git_snapshot(legacy, pins, prepared)
                with router.writer() as db:
                    os.rename(prepared, mirror)
                    storage.sync_dir(mirror.parent)
                    router.event(db, "verified mirror copy", project)
        for pin in pins:
            tree = ["rev-parse", pin + "^{tree}"]
            if subprocess.check_output(["git", "-C", mirror, *tree]) != subprocess.check_output(["git", "-C", legacy, *tree]):
                raise storage.Held("pilot mirror differs at a requested revision")
    return mirror


def public_why(receipt: dict, access: str) -> str:
    """Keep a sanitized one-line diagnostic on failed ordinary receipts; compact ready and scoped ones stay generic."""
    if receipt.get("state") == "ready" or access != "ordinary" or not receipt.get("why"):
        return "Producer detail is in the verified private readiness record."
    home = str(Path.home())
    text = readiness.without_queries(str(receipt["why"]))
    text = text.replace(home, "~").replace(re.sub(r"[^A-Za-z0-9]", "-", home), "-home-user")
    return " ".join(text.split())[:400]


def public_readiness(store, receipt):
    """The Git receipt, with the complete producer record and detached entry lists behind one digest."""
    router = store.router
    access = store.access
    full = immutable.encoded({k: v for k, v in receipt.items() if k != "reused"})
    sha = immutable.digest(full)
    with router.staging("resolver", "retain private readiness metadata", access) as stage:
        folder = stage / "record"
        folder.mkdir()
        (folder / "receipt.json").write_bytes(full)
        for digest in readiness.named_lists(receipt):
            listed = archives.list_path(store.entries, digest)
            archives._read_list(listed, digest)
            copy_input(listed, folder / "entries" / listed.name)
        key = immutable.digest(immutable.encoded(["readiness-metadata", access, sha]))
        ref = router.publish(folder, key, "resolver", role="readiness-metadata", access=access)
    desc = receipt["operation"]["describes"]
    ref.update(producer=producer(), project=receipt["operation"]["storage"]["project"], operation=receipt["key"],
               task=desc["task"], pr=desc.get("pullRequest", "").split("/")[-1], pins=desc.get("revisions", {}))
    if access == "ordinary" and not artifacts.off():
        try:
            ref = seal(router, ref)
        except (artifacts.Unavailable, artifacts.StoreError, artifacts.ManifestError, storage.Held, OSError) as exc:
            with router.writer() as db:
                router.event(db, "metadata archive held", key, str(exc))
    summary = {k: receipt[k] for k in ("schema", "key", "state", "stage", "outcome", "level", "at", "startedAt", "reused", "storageRef", "archiveHold") if k in receipt}
    summary.update(metadata={**ref, "receiptDigest": sha}, why=public_why(receipt, access))
    if receipt.get("bundle"):
        summary["bundle"] = {"digest": receipt["bundle"]["digest"], "count": len(receipt["bundle"]["files"])}
    if receipt.get("offline"):
        summary["offline"] = {k: receipt["offline"][k] for k in ("passed", "exitCode") if k in receipt["offline"]}
        summary["offline"]["evidence"] = {k: n for k, n in (receipt["offline"].get("evidence") or {}).items()
                                          if isinstance(n, (int, float, bool))}
    return summary


def full_readiness(doc, router, access):
    meta = doc.get("metadata")
    if not meta:
        return doc
    if not router or meta["access"] != access:
        raise storage.Held("private readiness metadata needs its assigned storage view")
    if meta.get("archiveReceipt"):
        checked = artifacts.Reader()
        verified_receipt(checked, meta)
    folder = router.confined(f"inputs/{storage.name(access)}/{storage.name(meta['key'])}")
    if not folder.exists():
        if access != "ordinary" or not meta.get("archiveReceipt"):
            raise storage.Held("private readiness metadata is unavailable")
        folder = restore(router, meta, checked)
    data = (folder / "receipt.json").read_bytes()
    if immutable.digest(data) != meta["receiptDigest"]:
        raise storage.Held("private readiness record differs from its Git digest")
    private = json.loads(data)
    if private["key"] != doc["key"] or readiness.key(private["operation"]) != doc["key"]:
        raise storage.Held("private record is for another operation")
    for digest in readiness.named_lists(private):
        path = archives.list_path(folder / "entries", digest)
        archives._read_list(path, digest)
        entries = router.confined(f"inputs/{storage.name(access)}/readiness/entries")
        immutable.publish(archives.list_path(entries, digest), path.read_bytes())
    return {**private, **({"reused": True} if doc.get("reused") else {})}


def reconcile_refs(router, refs):
    """Rejoin the private inventory to the trusted ordinary Git references without materializing absent keys."""
    confirmed, absent, held = [], [], []
    reader = artifacts.Reader()
    for ref in refs:
        key = ref["key"]
        with router.reader() as db:
            local = db.execute("SELECT * FROM allocations WHERE id=? AND access=?", (key, ref["access"])).fetchone()
        if not local or local["state"] == "purged":
            absent.append(key)
            continue
        try:
            verified_receipt(reader, ref)
            with router.writer() as db:
                local = router.get(db, key, ref["access"])
                if local["digest"] != ref["manifestDigest"] or local["archive"] not in (None, ref["archiveReceipt"]):
                    raise storage.Held("Git and the inventory disagree on this generation")
                db.execute("UPDATE allocations SET archive=? WHERE id=?", (ref["archiveReceipt"], key))
                router.event(db, "reconcile receipt", key, ref["archiveReceipt"])
            pins = ref.get("pins") or {}
            router.reference(key, project=ref["project"], pr=ref.get("pr", ""), job=ref["producer"].get("job") or "",
                             task=ref.get("task", ""), parent=pins.get("parent", ""), landed=pins.get("fix", ""))
            confirmed.append(key)
        except (storage.Held, artifacts.ManifestError, artifacts.Unavailable, artifacts.StoreError, OSError) as exc:
            with router.writer() as db:
                db.execute("UPDATE allocations SET disposition=NULL WHERE id=?", (key,))
                router.event(db, "reconcile held", key, str(exc))
            held.append({"key": key, "reason": str(exc)})
    return {"confirmed": confirmed, "offMachine": absent, "held": held}
