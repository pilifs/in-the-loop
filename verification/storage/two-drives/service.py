"""Verify the current user timers and exercise the production service code on disposable allocations."""
import json
import os
from pathlib import Path
import pwd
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
    main()
