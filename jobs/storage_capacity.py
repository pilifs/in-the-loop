"""Admission per filesystem and space accounting for the current-drive router."""
from __future__ import annotations

import itertools
import os
import stat
import time

import storage


def capacity(router, requested, floor, recover, *, inodes=0, inode_floor=0, inode_recover=0,
             reservations=None, enforce=False, path=None, collection=True, preview=False):
    """Charge future writes once per device. A worker samples its retained footprint separately.
    Each reservation names its own device and unused bytes/inodes; the OS already charged its writes.
    """
    reservations = reservations or []
    with router.writer() as db:
        root = path or router.root
        fs = os.statvfs(root)
        device = root.stat().st_dev
        owed = [r for r in reservations if r["device"] == device]
        if collection:
            owed += [{"device": device, "owner": key.removeprefix("collect/"), "unusedBytes": int(amount), "unusedInodes": 0}
                     for key, amount in db.execute("SELECT key,value FROM settings WHERE key LIKE 'collect/%'")]
        free = fs.f_bavail * fs.f_frsize
        room = free - sum(r["unusedBytes"] for r in owed)
        remaining = fs.f_favail - sum(r["unusedInodes"] for r in owed)
        mark = "low-capacity-" + str(device)
        previous = db.execute("SELECT value FROM settings WHERE key=?", (mark,)).fetchone()
        reasons = []
        if room - requested < floor:
            reasons.append("byte floor")
        if remaining - inodes < inode_floor:
            reasons.append("inode floor")
        if previous and not reasons:
            if room < max(recover, floor):
                reasons.append("byte recovery target")
            if remaining < max(inode_recover, inode_floor):
                reasons.append("inode recovery target")
        held = bool(reasons)
        since = float(previous[0]) if previous else time.time()
        if held and not previous and not preview:
            db.execute("INSERT INTO settings VALUES(?,?)", (mark, str(since)))
            router.event(db, "capacity below floor", str(device))
        if not held and previous and not preview:
            db.execute("DELETE FROM settings WHERE key=?", (mark,))
            router.event(db, "capacity recovered", str(device))
        return {"device": device, "heldSince": since if held else None, "constraints": reasons,
                "availableBytes": free, "availableInodes": fs.f_favail, "unusedReservedBytes": free - room,
                "unusedReservedInodes": fs.f_favail - remaining, "requestedBytes": requested, "requestedInodes": inodes,
                "floorBytes": floor, "recoveryBytes": recover, "floorInodes": inode_floor, "recoveryInodes": inode_recover,
                "wouldDefer": held, "deferred": bool(enforce and held), "reservations": owed}


def admission(router, settings, requested, running, state_dir, collection_device, *, spare=None):
    """Charge estimates and samples to their physical device. Coalesce roles that share a disk."""
    data_dev, os_dev = router.root.stat().st_dev, state_dir.stat().st_dev
    os_bytes, os_inodes = settings["disk_os_job_bytes"], settings["disk_os_job_inodes"]
    roles = [("OS", state_dir, os_bytes, os_inodes, settings["disk_os_floor"], settings["disk_os_recover"],
              settings["disk_os_inode_floor"], settings["disk_os_inode_recover"]),
             ("data", router.root, requested, settings["disk_job_inodes"], settings["disk_floor"], settings["disk_recover"],
              settings["disk_inode_floor"], settings["disk_inode_recover"])]
    groups = {}
    for name, path, size, count, floor, recover, inode_floor, inode_recover in roles:
        g = groups.setdefault(path.stat().st_dev, {"names": [], "path": path, "size": 0, "count": 0, "floors": [0] * 4})
        g["names"].append(name)
        g["size"] += size
        g["count"] += count
        g["floors"] = list(map(max, g["floors"], (floor, recover, inode_floor, inode_recover)))
    observed = []
    for device, g in groups.items():
        owed = []
        for job, entry in running.items():
            estimate = os_bytes if device == os_dev else 0
            if device == data_dev:
                estimate += (entry.get("disk") or {}).get("reservation", 0)
            sample = getattr(entry.get("diskPeak"), "last_devices", {}).get(device, {})
            owed.append({"owner": job, "device": device, "unusedBytes": max(0, estimate - sample.get("bytes", 0)),
                         "unusedInodes": max(0, g["count"] - sample.get("inodes", 0))})
        floor, recover, inode_floor, inode_recover = g["floors"]
        # A background job leaves one foreground reservation on each physical device.
        # Its forecast must never create or clear the normal runner's low-capacity latch.
        extra = (os_bytes if device == os_dev else 0) + (spare if device == data_dev else 0) if spare is not None else 0
        stats = capacity(router, g["size"] + extra, floor, recover, inodes=g["count"] * (2 if spare is not None else 1),
                         inode_floor=inode_floor, preview=spare is not None,
                         inode_recover=inode_recover, reservations=owed, enforce=settings["disk_mode"] == "enforce",
                         path=g["path"], collection=device == collection_device)
        observed.append({"role": "+".join(g["names"]), **stats})
    held = [r for r in observed if r["wouldDefer"]]
    first = (held or observed)[0]
    reason = ", ".join(f"{r['role']} device {r['device']} at {' and '.join(r['constraints'])} "
                       f"({r['availableBytes']} bytes and {r['availableInodes']} inodes available, "
                       f"{r['unusedReservedBytes']} bytes and {r['unusedReservedInodes']} inodes reserved)" for r in held)
    return {"devices": observed, "freeBytes": first["availableBytes"], "outstandingBytes": first["unusedReservedBytes"],
            "reservationBytes": first["requestedBytes"], "floorBytes": first["floorBytes"], "recoverBytes": first["recoveryBytes"],
            "running": len(running), "held": bool(held), "heldSince": first["heldSince"], "said": reason, "why": reason}


def accounting(router, plan):
    """Count live and quarantined blocks by inode union. Show mixed states explicitly."""
    lookup = {r["id"]: r for r in plan}
    files = {}
    by_state = {}
    cutoff = time.time() - storage.grace_period()
    with router.writer(recover=False) as db:
        for row in db.execute("SELECT * FROM allocations WHERE state IN ('live','quarantined')"):
            record = lookup.get(row["id"])
            if not record:
                continue
            loc = router.live(row) if row["state"] == "live" else router.bin(row)
            labels = {"live" if row["state"] == "live" else "quarantined"}
            if record["references"]:
                labels.add("pinned")
            elif row["state"] == "quarantined" and row["deadline"] <= time.time():
                labels.add("eligibleForPurge")
            try:
                router.check_inode(row, loc)
                stats = [(loc.lstat(), None)]
                for st, _ in itertools.chain(stats, storage.members(loc)):
                    inode = (st.st_dev, st.st_ino)
                    files[inode] = st.st_blocks * 512
                    by_state.setdefault(inode, set()).update(labels)
            except (OSError, storage.Held):
                continue
        dates = list(db.execute("SELECT at,detail FROM events WHERE action='release bytes' AND at>=?", (cutoff,)))
        delta = list(db.execute("SELECT detail FROM events WHERE action='purge measured'"))
    areas = {a: footprint([router.root / a]) for a in storage.AREAS}
    return {"areas": areas, "volumeAreas": footprint([router.root / a for a in storage.AREAS]),
            "uniqueBytes": sum(files.values()), "uniqueInodes": len(files),
            **{label + "Bytes": sum(files[k] for k, labels in by_state.items() if label in labels)
               for label in ("live", "quarantined", "pinned", "eligibleForPurge")},
            "unlinkedExclusiveBytes": sum(row["freedBytes"] for row in plan),
            "observedPurgeFreeSpaceDeltaBytes": sum(int(r[0]) for r in delta),
            "observedReleaseBytesLast14Days": sum(int(n) for _, n in dates),
            "releaseDaysSampled": len({int(t // 86400) for t, _ in dates})}

def footprint(folders, *, ownership=False):
    """Physical bytes and inodes in the selected trees, including the links themselves.
    With ownership, count a file as exclusive only when every hard link is in the selection.
    """
    boundaries = storage.mounts()
    seen = set()
    linked = {}
    size = 0
    for folder in folders:
        folder = folder.absolute()
        try:
            device = folder.lstat().st_dev
        except FileNotFoundError:
            continue
        pending = [folder]
        while pending:
            path = pending.pop()
            try:
                st = path.lstat()
            except FileNotFoundError:
                continue
            if st.st_dev != device or path in boundaries and path != folder:
                continue
            inode = (st.st_dev, st.st_ino)
            if ownership and st.st_nlink > 1 and not stat.S_ISDIR(st.st_mode):
                # Overlapping roots can name the same directory entry twice.
                if inode not in linked:
                    linked[inode] = (st.st_blocks * 512, st.st_nlink, set())
                linked[inode][2].add(path)
            if inode in seen:
                continue
            seen.add(inode)
            size += st.st_blocks * 512
            if stat.S_ISDIR(st.st_mode):
                try:
                    pending.extend(path.iterdir())
                except FileNotFoundError:
                    continue
    result = {"allocatedBytes": size, "inodes": len(seen)}
    if ownership:
        shared = sum(blocks for blocks, count, paths in linked.values() if len(paths) < count)
        result.update(exclusiveBytes=size - shared, sharedOutsideSelectionBytes=shared)
    return result
