"""Verify the six areas as one inode graph during a drained volume switch."""
import collections
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess

import immutable
import repository_bundle
import storage

NOTE = "repository-copy.json"


def read_note(folder):
    """Read and identify the same bytes. A missing note is normal for an untrimmed job."""
    path = Path(folder) / NOTE
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return {}, None
    if not stat.S_ISREG(mode):
        raise storage.Held("invalid repository copy note")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        raw = stream.read()
    try:
        note = json.loads(raw)
    except ValueError as exc:
        raise storage.Held("unreadable repository copy note") from exc
    if not isinstance(note, dict) or not note:
        raise storage.Held("invalid repository copy note")
    repository_bundle.validate(note)
    return note, immutable.digest(raw)


def export_binding(root, volume, row, folder, note, digest):
    return {"volume": volume, "root": storage.identity(root), "work": storage.identity(folder / "work"),
            "attempt": row["id"], "generation": row["generation"], "source": note["source"], "sha256": digest}


def verify_export(db, router, row, folder, note, digest):
    """Only a verified volume switch can replace the note's original directory identity."""
    if (note.get("schema") not in ("repository-copy/v2", repository_bundle.SCHEMA) or note.get("attempt") != row["id"]
            or note.get("generation") != row["generation"] or not isinstance(note.get("source"), str)
            or not re.fullmatch("[0-9a-f]{40}", note["source"]) or not isinstance(note.get("kept"), list)
            or not all(isinstance(p, str) for p in note["kept"])):
        raise storage.Held("trim note does not match its allocation")
    volume = db.execute("SELECT value FROM settings WHERE key='volume'").fetchone()[0]
    current = export_binding(router.root, volume, row, folder, note, digest)
    saved = db.execute("SELECT value FROM settings WHERE key=?", ("export-copy/" + row["id"],)).fetchone()
    if saved:
        if saved[0] != immutable.encoded(current).decode():
            raise storage.Held("trim note or copied work directory changed")
    elif current["work"] != note.get("work"):
        raise storage.Held("original work directory changed or its copy binding is missing")
    return current["work"]


def bound(db, old, new, binding):
    """The volume the journal describes. After a cut between its commit and the binding file that is already the copy."""
    saved = db.execute("SELECT value FROM settings WHERE key='bound-root'").fetchone()
    if not saved or json.loads(saved[0]) == binding["identity"]:
        return old
    if new.root.exists() and json.loads(saved[0]) == storage.identity(new.root):
        return new
    raise storage.Held("journal does not match the requested volume switch")


def allocations(db, router):
    """Each allocation with its trim note and the note's digest, checked on the volume it is bound to. Names all that hold a switch."""
    found, held, checked = [], [], {}
    for row in db.execute("SELECT * FROM allocations WHERE state!='purged'").fetchall():
        note = digest = None
        try:
            here = router.live(row) if row["state"] == "live" else router.bin(row)
            router.check_inode(row, here)
            if row["kind"] == "work" and row["access"] == storage.ORDINARY:
                note, digest = read_note(here)
                if not note:
                    if db.execute("SELECT 1 FROM settings WHERE key=?", ("export-copy/" + row["id"],)).fetchone():
                        raise storage.Held("missing copied trim note")
                elif note.get("state") == "trimmed":
                    verify_export(db, router, row, here, note, digest)
                    if note.get("localBundle") and checked.get(note["source"]) != note["localBundle"]:
                        repository_bundle.check(router.root, note["source"], note["localBundle"])
                        checked[note["source"]] = note["localBundle"]
                elif note.get("state") != "restored":
                    raise storage.Held("unfinished or unknown repository trim")
        except (OSError, storage.Held) as why:
            held.append(f"{row['id']}: {why}")
        found.append((row, note, digest))
    if held:
        raise storage.Held(f"{len(held)} allocation(s) hold the switch: " + "; ".join(held[:10]) + ("; ..." if held[10:] else ""))
    return found


def rebind_allocations(db, old, new, binding, destination, inventory):
    """Bind all allocations and nested work directories in one journal transaction.

    A cut after commit leaves the old binding file and the new inventory. Only
    complete that same switch, after comparing both volumes again.
    """
    proof = immutable.digest(immutable.encoded([binding, destination, inventory]))
    settings = dict(db.execute("SELECT key,value FROM settings WHERE key IN ('volume','verified-copy')"))
    if settings.get("volume") != binding["volume"]:
        raise storage.Held("inventory belongs to another volume")
    current = bound(db, old, new, binding)
    if current is new and settings.get("verified-copy") != proof:
        raise storage.Held("journal does not match the requested volume switch")
    count = 0
    for row, note, digest in allocations(db, current):
        there = new.live(row) if row["state"] == "live" else new.bin(row)
        if note:
            key = "export-copy/" + row["id"]
            if note["state"] == "trimmed":
                if read_note(there)[1] != digest:
                    raise storage.Held(f"{row['id']}: copied trim note differs")
                saved = export_binding(new.root, binding["volume"], row, there, note, digest)
                db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, immutable.encoded(saved).decode()))
                count += 1
            else:
                db.execute("DELETE FROM settings WHERE key=?", (key,))
        dev, ino = storage.identity(there)
        db.execute("UPDATE allocations SET dev=?,ino=? WHERE id=?", (dev, ino, row["id"]))
    db.execute("INSERT OR REPLACE INTO settings VALUES('bound-root',?)", (json.dumps(destination["identity"]),))
    db.execute("INSERT OR REPLACE INTO settings VALUES('verified-copy',?)", (proof,))
    if current is old:
        new.event(db, "bind verified copy", binding["volume"])
    return count


def visible_mount(mount):
    """Ask about the mount the kernel actually opened, including when a parent hides another mount."""
    fd = os.open(mount, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = Path(f"/proc/self/fdinfo/{fd}").read_text().splitlines()
        mount_id, = [line.split()[1] for line in info if line.startswith("mnt_id:")]
        st = os.fstat(fd)
        answer = subprocess.run(["findmnt", "--json", "--id", mount_id, "--output", "ID,TARGET,MAJ:MIN,UUID"],
                                capture_output=True, text=True)
        if answer.returncode:
            raise storage.Held("the open storage mount could not be identified")
        row, = json.loads(answer.stdout)["filesystems"]
        if str(row["id"]) != mount_id or row["maj:min"] != f"{os.major(st.st_dev)}:{os.minor(st.st_dev)}" or not os.path.samestat(st, os.stat(mount)):
            raise storage.Held("storage mount changed during identity check")
        return {"mountId": int(mount_id), "device": st.st_dev, "target": row["target"], "uuid": row["uuid"]}
    finally:
        os.close(fd)


def require_mount(root, mount, uuid):
    if not mount and not uuid:
        return
    if not mount or not uuid or Path(mount) not in root.parents:
        raise storage.Held("storage root must be below its configured UUID mount")
    try:
        actual = visible_mount(mount)
    except (OSError, ValueError, KeyError) as exc:
        raise storage.Held(f"expected storage mount {mount} with UUID {uuid}") from exc
    if actual["target"] != str(mount) or actual["uuid"] != uuid:
        raise storage.Held(f"expected storage mount {mount} with UUID {uuid}")


def permissions(path):
    st = path.lstat()
    attrs = {key: hashlib.sha256(os.getxattr(path, key, follow_symlinks=False)).hexdigest()
             for key in sorted(os.listxattr(path, follow_symlinks=False))}
    return [st.st_mode, st.st_uid, st.st_gid, attrs]


def inventory(root):
    """Hash link text without resolving it. Compare permissions, owners and hard links across areas."""
    boundaries = storage.mounts()
    dev = root.stat().st_dev
    first = {}
    areas = {}
    for area in storage.AREAS:
        digest = hashlib.sha256()
        stats = collections.Counter()
        pending = [root / area]
        while pending:
            path = pending.pop()
            st = path.lstat()
            if st.st_dev != dev or path in boundaries:
                raise storage.Held(f"nested mount in copied {area}")
            rel = path.relative_to(root).as_posix()
            entry = [rel, *permissions(path)]
            if stat.S_ISDIR(st.st_mode):
                pending.extend(sorted(path.iterdir(), reverse=True))
            elif stat.S_ISLNK(st.st_mode):
                entry.append(os.readlink(path))
            elif stat.S_ISREG(st.st_mode):
                if st.st_ino in first:
                    entry.extend(("link", first[st.st_ino]))
                    stats["hardLinks"] += 1
                else:
                    if st.st_nlink > 1:
                        first[st.st_ino] = rel
                    entry.extend((st.st_size, storage.digest_file(path)))
            else:
                raise storage.Held(f"special file in copied {area}")
            stats["entries"] += 1
            digest.update(immutable.encoded(entry) + b"\n")
        areas[area] = {"sha256": digest.hexdigest(), **stats}
    return areas


@contextlib.contextmanager
def stopped_writers(old):
    """The journal lock excludes new writer registrations. Check older out-of-transaction writers too."""
    locks = [old.control / "drill.lock", *(old.control / "seal-locks").glob("*"),
             *(old.root / "projects").glob("*/*/*/.mirror.git.pin.lock")]
    with contextlib.ExitStack() as stack:
        for path in locks:
            if path.is_file():
                file = stack.enter_context(path.open("rb"))
                try:
                    fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as exc:
                    raise storage.Held("volume has an active producer or restore drill") from exc
        yield


def transfer(old, new, marker):
    if new.exists() and any(new.iterdir()):
        saved = new / ".volume"
        if saved.is_symlink() or not saved.is_file() or saved.read_text() != marker:
            raise storage.Held("copy destination contains another volume")
    if any(m.is_relative_to(new) for m in storage.mounts()):
        raise storage.Held("copy destination contains a mount")
    for area in storage.AREAS:
        if (new / area).is_symlink():
            raise storage.Held("copy destination area is a link")
    if not new.exists():
        new.mkdir(mode=0o700)
        shutil.copystat(old, new, follow_symlinks=False)
    if permissions(old) != permissions(new):
        raise storage.Held("copy destination root permissions differ")
    # No deletion or replacement of a retained file during rollback. Divergence fails the digest check.
    subprocess.run(["rsync", "-aHAXx", "--fsync", "--ignore-existing", "--numeric-ids", "--",
                    *(str(old / name) for name in (".volume", *storage.AREAS)), str(new) + "/"], check=True)
    storage.sync_dir(new)
