"""Verify the current user timers and exercise the production service code on disposable allocations."""
import json
import os
from pathlib import Path
import pwd
import struct
import subprocess
import tempfile

from inventory import DATA, HERE, JOURNAL, MOUNT, UUID, devices, write
import storage
import storage_service


def ask(*args):
    return subprocess.check_output(args, text=True).strip()


def properties(unit, *names):
    args = ["systemctl", "--user", "show", unit]
    for name in names:
        args.extend(["-p", name])
    return dict(line.split("=", 1) for line in ask(*args).splitlines())


def schedules():
    result = {}
    for duty in ("report", "drill"):
        rows = ask("systemctl", "--user", "list-units", "--state=active", "--plain", "--no-legend",
                   "--type=timer", f"proof-storage-{duty}@*.timer").splitlines()
        assert len(rows) == 1
        timer = rows[0].split()[0]
        unit = timer.removesuffix(".timer") + ".service"
        times = properties(timer, "ActiveState", "UnitFileState", "NextElapseUSecRealtime", "TimersCalendar", "Persistent")
        run = properties(unit, "Result", "ExecMainStatus", "ExecMainPID", "ExecMainStartTimestamp", "ExecMainExitTimestamp",
                         "WorkingDirectory", "Environment")
        assert run["Result"] == "success" and run["ExecMainStatus"] == "0" and "two-drives.toml" in run["Environment"]
        assert times["ActiveState"] == "active" and times["UnitFileState"] == "enabled" and times["NextElapseUSecRealtime"]
        logs = ask("journalctl", "--user", "--no-pager", "-o", "json", "-u", unit, "_PID=" + run["ExecMainPID"])
        entries = [json.loads(l) for l in logs.splitlines()]
        proof = json.loads("\n".join(e["MESSAGE"] for e in entries))
        uids = {e["_UID"] for e in entries}
        assert uids == {str(os.getuid())}
        evidence = proof if duty == "drill" else {"allocations": len(proof["allocations"]), "capacity": proof["capacity"]}
        result[duty] = {"unit": timer, **times, **run, "executingUid": int(next(iter(uids))),
                        "executingUser": pwd.getpwuid(os.getuid()).pw_name, "receipt": evidence}
    return result


def permission_copy():
    import storage_copy
    primary = storage.Router(DATA, JOURNAL, mount=str(MOUNT), filesystem_uuid=UUID)
    allocation = primary.allocate("scratch", "spring-51505", "cross-filesystem ACL and access-class copy control",
                                  os.environ["VERIFY_ATTEMPT_ID"])
    primary.reference(allocation["id"], project="github.com/spring-projects/spring-boot", pr="51505", task="copy access controls")
    lease = primary.lease(allocation["id"], "copy-control", os.environ["VERIFY_ATTEMPT_ID"])
    try:
        with tempfile.TemporaryDirectory(dir=JOURNAL) as tmp, tempfile.TemporaryDirectory(dir=allocation["path"]) as target:
            old = storage.Router(Path(tmp) / "os-volume", Path(tmp) / "os-journal")
            old.initialize()
            new = storage.Router(Path(target) / "data-volume", old.control, mount=str(MOUNT), filesystem_uuid=UUID)
            source = old.allocate("scratch", "case", "restricted disposable payload", access="case-spring")
            folder = Path(source["path"])
            member = folder / "only"
            member.write_text("restricted disposable input")
            os.link(member, old.root / "work" / "second-name")
            uid = pwd.getpwnam("nobody").pw_uid
            entries = [(1, 7, 0xffffffff), (2, 0, uid), (4, 0, 0xffffffff), (16, 0, 0xffffffff), (32, 0, 0xffffffff)]
            acl = struct.pack("<I", 2) + b"".join(struct.pack("<HHI", *e) for e in entries)
            os.setxattr(member, "system.posix_acl_access", acl)
            os.setxattr(folder, "system.posix_acl_default", acl)
            copied = new.bind_copy(old.root, copy=True)
            assert not new.explain(allocation=source["id"])
            with new.reader() as db:
                row = new.get(db, source["id"], "case-spring")
                dest = new.live(row)
                assert os.getxattr(dest / "only", "system.posix_acl_access") == acl
                assert os.getxattr(dest, "system.posix_acl_default") == acl
                assert (dest / "only").stat().st_ino == (new.root / "work/second-name").stat().st_ino
            os.removexattr(member, "system.posix_acl_access")
            try:
                old.bind_copy(new.root)
            except storage.Held as exc:
                drift = str(exc)
            else:
                raise RuntimeError("an ACL change at the destination was accepted")
            assert old.wait_reason() and new.verify()
            write("permissions", {"attempt": os.environ["VERIFY_ATTEMPT_ID"], "areas": copied["areas"],
                                  "sourceDevice": old.root.stat().st_dev, "dataDevice": new.root.stat().st_dev,
                                  "accessClass": row["access"], "ordinaryLookup": [], "driftHeld": drift,
                                  "supersededWriteFenced": bool(old.wait_reason()), "copiedAccess": storage_copy.permissions(dest / "only"),
                                  "copiedDefault": storage_copy.permissions(dest), "hardLinkPreserved": True})
    finally:
        primary.finish(lease)


def main():
    os.environ["VERIFY_CONFIG"] = str(HERE / "pilot.toml")
    router = storage.Router(DATA, JOURNAL, mount=str(MOUNT), filesystem_uuid=UUID)
    router.verify()
    actual = schedules()
    area = router.allocate("scratch", "spring-51505", "disposable cleanup and system handover rehearsal",
                           os.environ["VERIFY_ATTEMPT_ID"])
    router.reference(area["id"], project="github.com/spring-projects/spring-boot", pr="51505",
                     job=os.environ["VERIFY_JOB_ID"], task="cleanup rehearsal")
    lease = router.lease(area["id"], "service-rehearsal", os.environ["VERIFY_ATTEMPT_ID"])
    try:
        base = Path(area["path"])
        with tempfile.TemporaryDirectory(dir=JOURNAL) as os_dir:
            cleanup = storage_service.disposable(base, Path(os_dir))
            paired = {}
            for duty in ("report", "drill"):
                exchange = base / duty
                exchange.mkdir()
                storage_service.provide(duty, router, exchange)
                paired[duty] = storage_service.accept(duty, router, exchange)
                if duty == "drill":
                    (exchange / "sample").write_bytes(b"disposable changed sample")
                    try:
                        storage_service.accept(duty, router, exchange)
                    except storage.Held as exc:
                        paired[duty]["negativeControl"] = str(exc)
                    else:
                        raise RuntimeError("service accepted a changed sample")
            write("service", {"attempt": os.environ["VERIFY_ATTEMPT_ID"], "pilotTimers": actual,
                              "functionalRehearsal": paired, "disposable": cleanup, "devices": devices(),
                              "systemUnits": [line for line in ask("systemctl", "list-unit-files", "--no-legend").splitlines()
                                              if line.split()[0].startswith("itl-proof-")]})
    finally:
        router.finish(lease)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["permissions"]:
        permission_copy()
    else:
        main()
