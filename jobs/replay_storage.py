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

sys.path.append(str(Path(__file__).resolve().parents[1] / "llm-dlc/tools"))
import artifacts


def frozen(folder):
    # Stable bits across machines and archive extraction. Read-only mounts protect the files in a job.
    for _, member in storage.members(folder):
        path = folder / member["path"]
        if member["type"] == "file":
            path.chmod(0o555 if member["mode"] & 0o111 else 0o444)
        elif member["type"] == "dir":
            path.chmod(0o755)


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
    with tempfile.TemporaryDirectory(dir=router.root / "staging") as tmp:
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
        frozen(folder)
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
    key = ref["key"]
    lease = router.lease(key, "archive")
    try:
        with router.writer() as db:
            local = router.get(db, key)
            source = router.live(local)
            router.check_inode(local, source)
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
            db.execute("UPDATE allocations SET archive=? WHERE id=?", (ref["archiveReceipt"], key))
            router.event(db, "verified archive", key, ref["archiveReceipt"])
        return ref
    finally:
        router.finish(lease)


def restore(router, ref, reader):
    verified_receipt(reader, ref)
    key = ref["key"]
    with tempfile.TemporaryDirectory(dir=router.root / "staging") as tmp:
        stage = Path(tmp) / "verified"
        laid = reader.fetch(ref["archiveReceipt"], stage, flat=True)
        if laid["unsafe_links"] or laid["other"] or (laid["files"], laid["bytes"]) != (ref["files"], ref["bytes"]):
            raise storage.Held("incomplete archive generation")
        frozen(stage)
        router.publish(stage, key, "resolver", role=ref["role"], expected=ref["manifestDigest"])
    with router.writer() as db:
        row = router.get(db, key)
        db.execute("UPDATE allocations SET archive=? WHERE id=?", (ref["archiveReceipt"], key))
        router.event(db, "restore verified", key, ref["archiveReceipt"])
        return router.live(row)


def replay(router, ref, repo, command, scratch, reader):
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
        prefix, tmp = sandbox.alone(box, [repo, build], [view, bundle, base, settings])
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
        enter = []
        if door:
            readiness.furnish(box / "home", op)
            enter = readiness.door_enter(door["port"], "--closed", str(settings))
        prefix = prefix[:-1] + aliases + ["--"] + enter
        env = {**sandbox.clean(os.environ, Path("/tmp")), **tools, op["view"]["env"]: str(view),
               "ITL_READINESS_VIEW": str(view), "ITL_READINESS_KEY": ref["operation"], "ITL_READINESS_SCRATCH": str(build)}
        # The negative control examines the same namespace and mounts that run the comparison.
        probe = subprocess.run([*prefix, sys.executable, "-c",
            "import os,socket; from pathlib import Path; assert not (Path.home()/'.cache/in-the-loop/readiness/receipts').exists(); "
            "assert set(n for _,n in socket.if_nameindex()) <= {'lo'}; assert not (Path.home()/'.gradle').exists()"],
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
