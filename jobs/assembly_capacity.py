"""One local machine budget shared by the watcher and its verification runner."""
import contextlib
import fcntl
import json
import os
from pathlib import Path
import shutil
import tempfile
import time


@contextlib.contextmanager
def locked(state):
    state = Path(state)
    state.mkdir(parents=True, exist_ok=True)
    with (state / "assembly-budget.lock").open("a") as fp:
        fcntl.flock(fp, fcntl.LOCK_EX)
        yield


def write(path, data):
    tmp = path.with_suffix(".partial")
    tmp.write_text(json.dumps(data, sort_keys=True) + "\n")
    os.replace(tmp, path)


def publish_claim(state, job, record, *, create):
    """Under the budget lock, expose only complete claims, including during a download update.

    Every file in claims/ counts against the budget. Stage on the same filesystem
    outside that directory. Only the initial publication competes for ownership.
    """
    stage = Path(state) / "claim-staging"
    stage.mkdir(exist_ok=True)
    target = Path(state) / "claims" / job
    with tempfile.NamedTemporaryFile(dir=stage, prefix="pending-", delete=False) as fp:
        partial = Path(fp.name)
        try:
            fp.write((json.dumps(record, sort_keys=True) + "\n").encode())
            fp.flush()
            os.fsync(fp.fileno())
            if create:
                try:
                    os.link(partial, target)
                except FileExistsError:
                    return False
            else:
                os.replace(partial, target)
            return True
        finally:
            partial.unlink(missing_ok=True)


def read(state):
    path = Path(state) / "assembly-budget.json"
    return json.loads(path.read_text()) if path.is_file() else {}


def configure(state, policy):
    with locked(state):
        data = read(state)
        data.update(policy=policy)
        data.setdefault("controllers", {})
        write(Path(state) / "assembly-budget.json", data)


def demand(cpu, memory, *, download=0, spool=0):
    return {"cpus": cpu, "memory": memory, "downloads": download, "spool": spool}


def reason(state, data, request, reserve=False):
    if not data:
        return None
    p = data["policy"]
    usage = list(data["controllers"].values())
    for claim in (Path(state) / "claims").glob("*"):
        try:
            record = json.loads(claim.read_bytes())
        except FileNotFoundError:
            continue
        except ValueError:
            return "a runner claim is being published"
        if "resources" not in record:
            return "an earlier runner has an unpriced claim; waiting for its job boundary"
        usage.append(record["resources"])
    limits = {"cpus": p["cpus"], "memory": p["memoryGiB"] * 2**30, "downloads": p["downloads"],
              "spool": p["spoolGiB"] * 2**30}
    if reserve:
        limits["cpus"] -= p["proofReserveCPUs"]
        limits["memory"] -= p["proofReserveGiB"] * 2**30
    for key, limit in limits.items():
        if request[key] > limit:
            return f"requires {request[key]} {key} above the local limit {limit}; needs a larger budget or host"
        if request[key] + sum(u[key] for u in usage) > limit:
            return f"waiting for shared {key} capacity"
    free = shutil.disk_usage(state).free
    if free < request["spool"]:
        return "waiting for free spool space"
    # The normal runner also enforces its physical memory floor while jobs run.
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:") and int(line.split()[1]) * 1024 < p["memoryFloorGiB"] * 2**30 + request["memory"]:
            return "waiting for the physical memory floor"
    return None


def reserve(state, owner, request, speculative=False, *, early=False, leave_for_domain=False):
    with locked(state):
        data = read(state)
        if not data:
            return "the host has no assembly budget"
        if owner in data["controllers"]:
            return None if data["controllers"][owner] == request else "controller reservation identity changed"
        # Other launches can reserve after the dispatcher counts active sessions.
        # Recheck under the budget lock, without charging an existing owner twice.
        slots = data["policy"].get("sessions")
        if early and slots is not None and len(data["controllers"]) + int(leave_for_domain) >= slots:
            return "waiting for shared session capacity"
        tested = dict(request)
        if leave_for_domain:
            tested["cpus"] += data["policy"]["sessionCPUs"]
            tested["memory"] += data["policy"]["sessionGiB"] * 2**30
            tested["spool"] += data["policy"]["sessionSpoolGiB"] * 2**30
        why = reason(state, data, tested, speculative)
        if why is None:
            data["controllers"][owner] = request
            write(Path(state) / "assembly-budget.json", data)
        return why


def release(state, owner):
    with locked(state):
        data = read(state)
        if owner in data.get("controllers", {}):
            del data["controllers"][owner]
            write(Path(state) / "assembly-budget.json", data)


def headroom(data):
    """A forecast only. The claim itself always charges actual job demand."""
    p = data["policy"]
    return demand(p["proofReserveCPUs"], p["proofReserveGiB"] * 2**30,
                  download=1, spool=p["sessionSpoolGiB"] * 2**30)


def early_reason(state, data, request, *, fetch):
    if not data:
        return "early setup awaits the shared machine budget"
    if fetch and data["policy"]["downloads"] < 2:
        return "early setup leaves the last download slot for foreground work"
    spare = headroom(data)
    # A local task takes no download slot. Resolutions reserve at the first outside miss.
    spare["downloads"] = int(bool(request["downloads"]))
    tested = {k: request[k] + spare[k] for k in spare}
    if why := reason(state, data, tested):
        return f"early setup leaves foreground capacity: {why}"


def _download_available(state, data, reserve=0):
    used = sum(r["downloads"] for r in data["controllers"].values())
    for path in (state / "claims").glob("*"):
        try:
            used += json.loads(path.read_bytes())["resources"]["downloads"]
        except FileNotFoundError:
            continue
        except (KeyError, ValueError):
            return False
    return used + reserve < data["policy"]["downloads"]


@contextlib.contextmanager
def on_miss(state, job, claim_at):
    """Count a resolution's first outside request against the same ledger used at admission.
    The slot belongs to the runner claim, so clearing a dead claim also releases the slot.
    """
    state = Path(state)
    path = state / "claims" / job
    since = time.monotonic()
    while True:
        with locked(state):
            claim = json.loads(path.read_bytes())
            if claim.get("generation") != claim_at:
                raise ValueError("resolution attempt no longer owns its download claim")
            data = read(state)
            resources = claim.setdefault("resources", {})
            reserve = int(bool(resources.get("earlySetup")))
            if not data or _download_available(state, data, reserve):
                resources["downloads"] = 1
                publish_claim(state, job, claim, create=False)
                break
        time.sleep(0.2)
    try:
        yield time.monotonic() - since
    finally:
        with locked(state):
            if path.exists():
                claim = json.loads(path.read_bytes())
                if claim.get("generation") == claim_at:
                    claim.setdefault("resources", {})["downloads"] = 0
                    publish_claim(state, job, claim, create=False)
