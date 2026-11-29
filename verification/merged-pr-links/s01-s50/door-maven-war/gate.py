#!/usr/bin/env python3
"""S48 with no copy in its reads: a Maven plugin's closure comes through a readiness door, in one fetch run.

../maven-war/readiness_gate.py passes with a folder declared under the operation's `reads`: a copy of the Maven
local repository the setup's online runs left in the home (maven-plugin-plugin 3.6.1 and what it needs, 282
artifacts), which each step lays into its empty home. No resolution fetched those files, and by rounds none could:
Maven names one artifact a failure. Here the operation reads no such folder and its steps copy nothing. It has a
door (jobs/door.py) for both tools of the task: the Gradle build resolves there, and the Maven that the build
starts for its plugin's descriptor finds the door's settings in its home and asks there too.

**What stands for Maven Central.** The copy is served by this gate as a repository on the machine's loopback, and it
is the door's first upstream. It is a Maven *local* repository, which is nearly a remote one: each artifact has the
`.sha1` Central served beside it, there is no index of versions in it (the build names every version), and Maven's
own marker files (`_remote.repositories`) are not served. The folder is read in full against the digest the earlier
gate recorded before a byte of it is served. The same server has the Maven distribution the operation pins, at the
path Central has it. The second upstream is a folder: every module the retained S cache holds, in Maven's layout
(../setup-control/gate.py, `mirror`), which has the BOM the base is laid without. No outside source is allowed, and
nothing is asked of one.

**What it shows.** One request, one resolution job: the task runs once behind the open door, where the plugin's
closure, the BOM and everything else it asks for are fetched, each file against the checksum beside it, and once
behind the closed door, which makes it ready. Then a consumer job reads the four WARs with no network, in an empty
home, behind a closed door of its own, and its readbacks are the committed ones.

**What it does not.** The bytes are still the copy made on 2026-11-28, vouched for by the checksums inside that
copy. The earlier gate's qualification changes from "a declared folder" to "resolved through the door from a copy
on this machine". It goes when Maven Central serves the same closure, which is a later run's. The record lists
every path the door was served from the stand-in: that is what it would have asked Central for.

  python3 verification/merged-pr-links/s01-s50/door-maven-war/gate.py --output FILE

Exit 0 when every check passed; the record (FILE) has each check with what was seen.
"""
import argparse
import datetime as dt
import functools
import http.server
import importlib.util
import json
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REL = HERE.relative_to(ROOT).as_posix()
WAR = HERE.parent / "maven-war"
WAR_REL = WAR.relative_to(ROOT).as_posix()


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


readiness_gate = load("readiness_gate", WAR / "readiness_gate.py")
control = load("setup_control", HERE.parent / "setup-control" / "gate.py")
sys.path.insert(0, str(ROOT / "jobs"))
import readiness  # noqa: E402

HOME_M2 = Path(readiness_gate.HOME_M2).expanduser()
HOME_M2_DIGEST = "6780dd401edaf77a2972790ce5c8bf8ae94b865467b6046c5e81d19a5b018b38"     # as ../maven-war/readiness-operation.json names it
MAVEN = "org/apache/maven/apache-maven/3.9.13/apache-maven-3.9.13-bin.tar.gz"           # where Maven Central has the distribution
NOT_SERVED = ("_remote.repositories", ".lastUpdated", "resolver-status.properties")     # Maven's own notes in a local repository


SPOILED = "spoiled/"                                                                    # the same repository, for a control: one checksum is not its file's
PLUGIN = "org/apache/maven/plugins/maven-plugin-plugin/3.6.1/maven-plugin-plugin-3.6.1"


class StandIn(http.server.SimpleHTTPRequestHandler):
    """The copy of the home's Maven repository as a repository over HTTP, and the pinned Maven distribution at its
    path: what stands for Maven Central here. Every request is kept."""
    asked, distribution = [], None

    def log_message(self, *args):
        pass

    def translate_path(self, path):
        rel = path.split("?")[0].lstrip("/").removeprefix(SPOILED)
        if rel == MAVEN:
            return str(self.distribution)
        if rel.endswith(NOT_SERVED):
            return str(Path(self.directory) / "not-served")
        return super().translate_path("/" + rel)

    def do_GET(self):
        StandIn.asked.append(self.path.lstrip("/"))
        if self.path.lstrip("/") == SPOILED + PLUGIN + ".pom.sha1":
            body = b"0" * 40 + b"\n"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()


def operation(stand_in: str, folder: str) -> dict:
    """../maven-war's request with a door and without the copy: nothing of the home's repository under `reads`, no
    copy step, and the two tools of the task pointed at the door."""
    was = json.loads((WAR / "readiness-operation.json").read_text())
    replay = f"python3 {WAR_REL}/replay.py"
    return {**was,
            "title": "Build and read the upstream Maven plugin's WARs on both pins of Spring Boot S48, behind a door",
            "describes": {**was["describes"],
                          "configuration": "replay.py of ../maven-war behind a readiness door: Gradle with no --offline and the view's init script, which sends "
                                           "every repository of the build to the door; the Maven the build starts for its plugin reads the door's settings in "
                                           "its home; the harness's own settings.xml pointed at a file mirror of the retained caches, as before"},
            "base": {**was["base"],
                     "why": "A state made insufficient for this gate, not one the cache is known to have been in: the Maven 3.9.13 distribution and the ActiveMQ "
                            "BOM 6.1.8 are left out wherever they are recorded, as in ../maven-war, so that the task has to ask for them. The Maven local "
                            "repository in the home, which the Spring Boot build's own Maven reads (maven-plugin-plugin 3.6.1 and what it needs), is no part "
                            "of the base and is not read: the task's home is empty, and that Maven asks the door."},
            "reads": [r for r in was["reads"] if isinstance(r, str)],
            "door": {"tools": ["gradle", "maven"], "held": [{"layout": "gradle-files", "path": control.FILES}]},
            "repositories": [stand_in, folder],
            "pinned": [{**was["pinned"][0], "url": stand_in + MAVEN}],
            "task": {"timeout": 2400, "steps": [{"name": side, "run": f'mkdir -p "$ITL_READINESS_OUT/tmp" && TMPDIR="$ITL_READINESS_OUT/tmp" {replay} {side} '
                                                                     f'--output "$ITL_READINESS_OUT/{side}.json"'} for side in ("parent", "fix")]},
            "rounds": 3}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--output", type=Path, required=True, help="where the gate's record is written")
    parser.add_argument("--work", type=Path, help="a folder for the throwaway repository and the store (default: a new one under ~/.cache/in-the-loop/readiness-gates)")
    parser.add_argument("--wait", type=float, default=5400, help="seconds to wait for the resolution and the consumer (default 5400)")
    parser.add_argument("--no-controls", action="store_true")
    args = parser.parse_args(argv)
    gates = Path.home() / ".cache/in-the-loop/readiness-gates"
    work = args.work or gates / (dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-door-maven-war")
    work.mkdir(parents=True, exist_ok=True)
    cache = Path(control.CACHE).expanduser()
    StandIn.distribution = cache / "downloads" / Path(MAVEN).name
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(StandIn, directory=str(HOME_M2 / "repository")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    stand_in = f"http://127.0.0.1:{server.server_address[1]}/"
    folder = (gates / "s-full-mirror").as_uri() + "/"
    op = operation(stand_in, folder)
    resources = op.get("resources") or {}
    settings = {"isolation": "none", "workers": 2, "cpus": float(resources.get("cpus", 1)) + 1, "memory": "9G", "job_memory_max": "8G",
                "memory_floor": "0", "keep_workdirs": "never", "poll_seconds": 2, "link": [], "after_collect": [],
                "fetch_allow": []}      # no outside source: both repositories are this machine's
    replay = f"python3 {WAR_REL}/replay.py"
    gate = readiness_gate.Gate(work, op,
                               consumer_steps=[(side, f'mkdir -p readbacks tmp && TMPDIR="$PWD/tmp" {replay} {side} --output readbacks/{side}.json') for side in ("parent", "fix")],
                               expected={"readbacks/parent.json": f"{WAR_REL}/parent.json", "readbacks/fix.json": f"{WAR_REL}/fix.json"}, settings=settings)
    record = {"schema": "itl-s48-door-gate/v1", "startedAt": readiness_gate.now(), "work": str(work), "operation": op,
              "standIn": {"address": stand_in, "of": "https://repo.maven.apache.org/maven2/", "folder": readiness_gate.HOME_M2 + "/repository",
                          "notServed": list(NOT_SERVED), "distribution": str(StandIn.distribution)}}
    try:
        digest, files, size = readiness.read_digest(HOME_M2)
        artifacts = sorted(p.relative_to(HOME_M2 / "repository").as_posix() for p in (HOME_M2 / "repository").rglob("*")
                           if p.is_file() and p.suffix in (".pom", ".jar"))
        indexes = [p.name for p in (HOME_M2 / "repository").rglob("maven-metadata*")]
        record["standIn"].update(treeSha256=digest, files=files, bytes=size, artifacts=len(artifacts), indexesOfVersions=indexes)
        gate.check("the stand-in for Maven Central is the copy the earlier gate recorded, read in full against its digest before it is served",
                   digest == HOME_M2_DIGEST and len(artifacts) == 282 and not indexes, {"treeSha256": digest, "files": files, "artifacts": len(artifacts), "indexes": indexes})
        record["mirror"] = made = control.mirror(cache, gates / "s-full-mirror", everything=True)
        gate.check("the second repository is every module version the S cache holds, each file under the SHA-1 Gradle filed it by",
                   made["modules"] > 3000 and not made["misfiled"], {**made, "misfiled": made["misfiled"][:5]})
        gate.check("the operation declares no folder of the home's Maven repository, and no step copies one",
                   not any("s48-home-m2" in json.dumps(x) for x in (op["reads"], op["task"], gate.consumer_steps)), {"reads": op["reads"]})
        gate.build_repository([WAR_REL])
        record["request"] = request = gate.one_request(args.wait)
        receipt = request.get("receipt") or {}
        run, rounds = receipt.get("fetchRun") or {}, receipt.get("rounds") or []
        gate.check("ready after two starts of the task: one fetch run, and one offline run that asked for nothing more",
                   receipt.get("starts") == {"fetchRun": 1, "offline": 1} and len(rounds) == 1 and not rounds[0]["fetched"],
                   {"starts": receipt.get("starts"), "rounds": [{k: r.get(k) for k in ("n", "result", "offlineSeconds", "door")} for r in rounds],
                    "fetchRunSeconds": run.get("seconds"), "fetchRunExitedZero": run.get("exitedZero")})
        at = (run.get("network") or {}).get("door") or {}
        gate.check("in the fetch run the door was the one thing that answered, shown from inside", at.get("state") == "open" and at.get("enforced") is True, at)
        brought = [f for f in run.get("fetched") or [] if f.get("phase") == "the fetch run"]
        closure = [f for f in brought if f["source"].startswith(stand_in)]
        other = [f for f in brought if not f["source"].startswith(stand_in)]
        record["throughTheDoor"] = {
            "fromTheStandIn": {"files": len(closure), "bytes": sum(f["bytes"] for f in closure),
                               "wouldHaveAskedCentralFor": sorted(f["source"][len(stand_in):] for f in closure)},
            "fromTheFolder": [{k: f[k] for k in ("path", "bytes", "source")} for f in other],
            "pinned": [{k: f.get(k) for k in ("path", "bytes", "source", "verifiedBy")} for f in run.get("fetched") or [] if f.get("phase") == "pinned"],
            "door": run.get("door"), "upstream": {k: v for k, v in (run.get("upstream") or {}).items() if k != "outside"}}
        got = {f["source"][len(stand_in):] for f in closure}
        # The copy is what several online runs of the setup left; this task's Maven asks for what it needs of it.
        gate.check("the plugin's closure came through the door in the one fetch run: the plugin and what it needs, each against the checksum beside it",
                   got <= set(artifacts) and {PLUGIN + ".pom", PLUGIN + ".jar"} <= got and len(got) >= 150 and all(f["verifiedBy"] == "the repository's sha1" for f in closure),
                   {"served": len(got), "ofTheCopy": len(artifacts), "notAsked": len(set(artifacts) - got), "notAskedFirst": sorted(set(artifacts) - got)[:10]})
        gate.check("the BOM the base is laid without came through the door from the folder",
                   any(f["path"].endswith("activemq-bom-6.1.8.pom") for f in other), [f["path"] for f in other][:20])
        gate.check("nothing was asked of a repository outside the machine, and nothing unverified was served",
                   (receipt.get("fetch") or {}).get("outside") == {"files": 0, "bytes": 0} and (run.get("upstream") or {}).get("outside") == []
                   and not (run.get("door") or {}).get("unverifiable") and not (run.get("door") or {}).get("refused"),
                   {"fetch": receipt.get("fetch"), "unverifiable": (run.get("door") or {}).get("unverifiable"), "refused": (run.get("door") or {}).get("refused")})
        closed = ((receipt.get("offline") or {}).get("network") or {}).get("door") or {}
        gate.check("the offline run asked the same door, closed, and it is what made the request ready",
                   closed.get("state") == "closed" and closed.get("enforced") is True and ((rounds[0].get("door") if rounds else None) or {}).get("staged", 0) >= len(got),
                   {"door": closed, "round": rounds[0].get("door") if rounds else None})
        gate.check("the receipt names nothing of the home's Maven repository among what the task reads",
                   not any("s48-home-m2" in str(r.get("path")) for r in receipt.get("reads") or []), receipt.get("reads"))
        laid = (request.get("consumerResult") or {}).get("readiness") or [{}]
        gate.check("the consumer's job ran behind a closed door of its own, with Maven's settings for it",
                   laid[0].get("door") == {"address": "http://127.0.0.1:18480/", "tools": ["gradle", "maven"], "state": "closed"}, laid[0].get("door"))
        asked_before = len(StandIn.asked)
        record["standIn"]["requests"] = asked_before
        if not args.no_controls:
            def wrong_digest(op):        # the Maven distribution is not the one the operation pins
                op["pinned"][0]["sha512"] = "0" * 128

            def spoiled(op):             # the plugin's POM is not what the checksum beside it says (the same repository at another address: nothing of it is pooled)
                op["repositories"] = [stand_in + SPOILED, folder]

            def no_closure(op):          # the closure is in no source the operation names
                op["repositories"] = [folder]
            record["controls"] = [
                gate.control("wrong-maven-digest", wrong_digest, "fetch", "digest-mismatch", []),
                gate.control("an-artifact-that-is-not-what-its-checksum-says", spoiled, "fetch", "digest-mismatch", []),
                # Withheld as absent when the build's log names the artifact Maven lacks, and as undiagnosed when it does not:
                # either way the door was asked for the plugin, no repository had it, and nothing is published.
                gate.control("the-closure-in-no-source", no_closure, "fetch", "absent", [], also=[("consumer", "undiagnosed")])]
        record["standIn"]["requestsWithControls"] = len(StandIn.asked)
    except Exception as e:  # noqa: BLE001  (the record says what stopped it)
        gate.check("the gate ran to its end", False, f"{type(e).__name__}: {e}")
    finally:
        gate.stop_runner()
        server.shutdown()
    return readiness_gate.conclude(gate, record, work, args.output)


if __name__ == "__main__":
    sys.exit(main())
