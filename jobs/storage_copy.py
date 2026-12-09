"""Verify the six areas as one inode graph during a drained volume switch."""
import collections
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess

import immutable
import storage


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
