#!/usr/bin/env python3
"""A real Gradle build resolves behind a readiness door: the gate for the door's Gradle adapter.

../gradle-module/gate.py showed that an offline Gradle build reads, from a file repository, a library a resolution
fetched by the name the build printed. This is the same build with a door (jobs/door.py): Spring Boot's core module
at S48's parent pin, compiled with org.jspecify:jspecify taken out of every cache, and with no --offline. Gradle is
given the view's init script, which at a door sends every repository of the build, of buildSrc, of the settings and
of the plugin management to the door's address. So the whole graph is asked for there, some thousands of paths: the
door answers nearly all of them from the file store of the base's own Gradle cache (`door.held`), and the one
library the base is laid without from the operation's repository.

That repository is a folder, not the network: every module version the retained S cache holds, laid in Maven's
layout with each file's SHA-1 (../setup-control/gate.py, `mirror`). A mirror on the machine needs no permission, and
this gate allows no outside source at all.

One request: a consumer job that needs the operation and an unrelated job are committed to a throwaway repository
with this checkout's pipeline; the consumer waits; the request is admitted; the resolution job runs the task once
behind the open door (the fetch run), then once behind the closed one, which is what makes it ready; and the
consumer compiles the module itself behind a closed door of its own, with no network. Its compiled.json must be
byte for byte what the resolution's offline run wrote.

Two controls, each a resolution that must be withheld with nothing published: the same request where the only
repository is Maven Central and the machine allows no outside source (refused at the door, by name, with nothing
asked of it), and one whose repository is an empty folder (the library is in no source the operation names).

  python3 verification/merged-pr-links/s01-s50/door-gradle-module/gate.py --output FILE

Exit 0 when every check passed; the record (FILE) has each check with what was seen.
"""
import argparse
import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REL = HERE.relative_to(ROOT).as_posix()


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


readiness_gate = load("readiness_gate", HERE.parent / "maven-war" / "readiness_gate.py")
control = load("setup_control", HERE.parent / "setup-control" / "gate.py")
FILES = control.FILES
LIBRARY = "org/jspecify/jspecify/"


def operation(source: str) -> dict:
    """../gradle-module's request, with a door: the same base laid without the library, and the task with no --offline."""
    rounds = json.loads((HERE.parent / "gradle-module" / "readiness-operation.json").read_text())
    return {**rounds,
            "title": "Compile Spring Boot's core module behind a door, with a library the base is laid without",
            "describes": {**rounds["describes"],
                          "configuration": "compile.sh beside the gate: Gradle with no --offline, a read-only dependency cache, a fresh Gradle home, and the "
                                           "readiness view's init script, which sends every repository of the build to the door"},
            "door": {"tools": ["gradle"], "held": [{"layout": "gradle-files", "path": FILES}]},
            "repositories": [source],
            "task": {"steps": [{"name": "compile", "run": f"bash {REL}/compile.sh"}], "timeout": 1500},
            "rounds": 3}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--output", type=Path, required=True, help="where the gate's record is written")
    parser.add_argument("--work", type=Path, help="a folder for the throwaway repository and the store (default: a new one under ~/.cache/in-the-loop/readiness-gates)")
    parser.add_argument("--wait", type=float, default=3600, help="seconds to wait for the resolution and the consumer (default 3600)")
    parser.add_argument("--no-controls", action="store_true")
    args = parser.parse_args(argv)
    gates = Path.home() / ".cache/in-the-loop/readiness-gates"
    work = args.work or gates / (dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-door-gradle-module")
    work.mkdir(parents=True, exist_ok=True)
    source = (gates / "s-full-mirror").as_uri() + "/"
    op = operation(source)
    settings = {"isolation": "none", "workers": 2, "cpus": float(op["resources"]["cpus"]) + 1, "memory": "9G", "job_memory_max": "8G",
                "memory_floor": "0", "keep_workdirs": "never", "poll_seconds": 2, "link": [], "after_collect": [],
                "fetch_allow": []}      # no outside source: the one repository is a folder of this machine
    gate = readiness_gate.Gate(work, op, consumer_steps=[("compile", f"bash {REL}/compile.sh")], expected={"compiled.json": None}, settings=settings)
    record = {"schema": "itl-door-gradle-module-gate/v1", "startedAt": readiness_gate.now(), "work": str(work), "source": source, "operation": op}
    try:
        record["mirror"] = made = control.mirror(Path(control.CACHE).expanduser(), gates / "s-full-mirror", everything=True)
        gate.check("the repository is every module version the S cache holds, each file under the SHA-1 Gradle filed it by",
                   made["modules"] > 3000 and not made["misfiled"], {**made, "misfiled": made["misfiled"][:5]})
        gate.build_repository([REL])
        record["request"] = request = gate.one_request(args.wait)
        receipt = request.get("receipt") or {}
        run, rounds = receipt.get("fetchRun") or {}, receipt.get("rounds") or []
        gate.check("ready after two starts of the build: one fetch run, and one offline run that asked for nothing more",
                   receipt.get("starts") == {"fetchRun": 1, "offline": 1} and len(rounds) == 1 and not rounds[0]["fetched"], {"starts": receipt.get("starts"),
                   "rounds": [{k: r.get(k) for k in ("n", "result", "offlineSeconds", "door")} for r in rounds], "fetchRunSeconds": run.get("seconds")})
        at = (run.get("network") or {}).get("door") or {}
        gate.check("in the fetch run the door was the one thing that answered, shown from inside", at.get("state") == "open" and at.get("enforced") is True, at)
        served = (run.get("door") or {}).get("served") or {}
        gate.check("Gradle asked the door for the build's whole graph, and the base's own cache answered all but the library",
                   served.get("held", 0) > 500 and served.get("upstream", 0) > 0 and not (run.get("door") or {}).get("refused")
                   and not (run.get("door") or {}).get("unverifiable"), {"door": run.get("door"), "upstream": {k: v for k, v in (run.get("upstream") or {}).items() if k != "outside"}})
        brought = [f for f in run.get("fetched") or []]
        gate.check("what the fetch run brought is the library, each file against the repository's own checksum, from the folder",
                   bool(brought) and all(f["path"].startswith("m2/" + LIBRARY) and f["verifiedBy"] == "the repository's sha1" and f["source"].startswith(source)
                                         and f["phase"] == "the fetch run" for f in brought)
                   and any(f["path"].endswith(".jar") for f in brought) and any(f["path"].endswith(".module") for f in brought),
                   [{k: f.get(k) for k in ("path", "bytes", "source", "verifiedBy", "phase")} for f in brought])
        gate.check("nothing was asked of a repository outside the machine", (receipt.get("fetch") or {}).get("outside") == {"files": 0, "bytes": 0}
                   and (run.get("upstream") or {}).get("outside") == [] and run.get("slot") is None, {"fetch": receipt.get("fetch"), "slot": run.get("slot")})
        closed = ((receipt.get("offline") or {}).get("network") or {}).get("door") or {}
        door_1 = (rounds[0].get("door") if rounds else None) or {}
        gate.check("the offline run asked the same door, closed, and was answered from the base and what was staged",
                   closed.get("state") == "closed" and closed.get("enforced") is True and door_1.get("held", 0) > 500 and door_1.get("staged", 0) >= 1,
                   {"door": closed, "round": door_1})
        laid = (request.get("consumerResult") or {}).get("readiness") or [{}]
        gate.check("the consumer's job ran behind a closed door of its own", (laid[0].get("door") or {}).get("state") == "closed", laid[0].get("door"))
        if not args.no_controls:
            def central_alone(op):       # the library's own repository, on a machine that allows no outside source
                op["repositories"] = [readiness_gate.CENTRAL]

            def nowhere(op):             # a repository that answers and has nothing
                (work / "empty-repository").mkdir(exist_ok=True)
                op["repositories"] = [(work / "empty-repository").as_uri() + "/"]
            record["controls"] = [gate.control("outside-source-not-allowed", central_alone, "fetch", "unauthorized-source", []),
                                  gate.control("library-in-no-source", nowhere, "fetch", "absent", [])]
            refused = json.loads((gate.store / "receipts" / f"{record['controls'][0]['key']}.json").read_text())
            # The first path the base does not hold is the one refused: the library's, or a question Gradle asks before it.
            gate.check("control outside-source-not-allowed: the door refused an address of that source by name, and no offline run was started on it",
                       str(refused.get("asked") or "").startswith(readiness_gate.CENTRAL) and refused.get("rounds") == []
                       and (refused.get("fetch") or {}).get("outside") == {"files": 0, "bytes": 0},
                       {"asked": refused.get("asked"), "rounds": len(refused.get("rounds") or []), "fetch": refused.get("fetch")})
    except Exception as e:  # noqa: BLE001  (the record says what stopped it)
        gate.check("the gate ran to its end", False, f"{type(e).__name__}: {e}")
    finally:
        gate.stop_runner()
    return readiness_gate.conclude(gate, record, work, args.output)


if __name__ == "__main__":
    sys.exit(main())
