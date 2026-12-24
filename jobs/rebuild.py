#!/usr/bin/env python3
"""Rebuild a case's unreleased inputs from their own repositories: a step of the task `rebuilt-inputs`.

    python3 jobs/rebuild.py SPEC OUT

The pinned revision of an active project routinely takes inputs its project never released: a parent POM at a
SNAPSHOT version, a sibling repository's SNAPSHOT jar. A snapshot repository serves them for a while and then drops
them, so a setup made a week later finds none, and its build cannot be configured (Jackson Dataformats Binary #905:
`tools.jackson:jackson-base` and `jackson-core` at `3.4.0-SNAPSHOT`, gone from every repository its request named).
This step builds such an input instead, from the repository it comes from:

- **which revision** is not this step's to decide: the pin job chose it by a stated rule (`jobs/template.py`,
  `REBUILD_RULE`: the last commit of the input's own repository, on the branch named, at or before the commit
  time of the case's fix, whose root POM states the version the case asks for) and the input lock records it as a
  revision of the case (`as`: `rebuild:SOURCE`). The step reads the lock and builds what it names;
- **how**: each input is a Maven project, built in the order the spec lists them (`mvn install` with its tests
  skipped), behind the task's door like every other build, into a local repository of the step's own, so that a
  later input finds an earlier one there as a build of its own machine would;
- **what it leaves**: the files those builds installed, and nothing they downloaded, as one tree in Maven's layout
  (`OUT/rebuilt/`, or `$REBUILT_TREE_TO` for a job that keeps none), and an inventory of it (`OUT/rebuilt.json`):
  each input with its repository, revision and version, each file with its digest, and the tree's digest as a
  readiness operation names a folder it reads. A resolution that ends ready keeps the tree by that digest, and the
  case's other tasks read it at their door, where it answers alone for the folders it has (jobs/door.py, `owns`).

What it is: a reconstruction. The bytes are what the input's repository builds at that revision on this machine,
not what its project published under that version on some day; both sides of the case are built against the one
tree. Every record that uses it says so.

Standard library only; the step's helpers (checkout, the JDK) are the task template's (jobs/case_task.py).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import case_task  # noqa: E402
import readiness  # noqa: E402

SPEC = "itl-rebuild/v1"
INVENTORY = "itl-rebuilt/v1"
# What a local repository holds beside the files of a module: its own notes of where each came from.
NOTES = ("_remote.repositories", "maven-metadata-local.xml", "resolver-status.properties")
Stop = case_task.Stop


def chosen(lock: dict, case: str, source: str) -> dict | None:
    """The lock's entry for the revision of SOURCE that was chosen for this case's rebuild, or None."""
    return next((e for e in lock.get("entries") or [] if e.get("kind") == "revision" and e.get("source") == source
                 and any(c.get("case") == case and c.get("as") == f"rebuild:{source}" for c in e.get("cases") or [])), None)


def stated_version(pom: str) -> str | None:
    """The version a POM states for its own project: its own `<version>`, or its parent's where it has none."""
    own = re.sub(r"<parent>.*?</parent>", "", pom, flags=re.S)
    head = re.split(r"<(?:dependencies|dependencyManagement|build|properties|modules|profiles)>", own)[0]
    m = re.search(r"<version>\s*([^<\s]+)\s*</version>", head)
    if m:
        value = m.group(1)
        for key in ("revision", "changelist", "sha1"):
            default = re.search(fr"<{key}>([^<]*)</{key}>",pom)
            if default:
                value = value.replace("$"+"{"+key+"}",default[1].strip())
        return value
    parent = re.search(r"<parent>(.*?)</parent>", pom, re.S)
    m = re.search(r"<version>\s*([^<\s]+)\s*</version>", parent.group(1)) if parent else None
    return m.group(1) if m else None


GRADLE_FILES = ("gradle.properties", "build.gradle", "build.gradle.kts")


def gradle_version(files):
    for body in files:
        if m := re.search(r"""(?m)^\s*(?:project\.)?version\s*=\s*["']?([\w.+-]+)["']?\s*$""", body):
            return m[1]
    return None


def installed(local: Path) -> dict[str, list[Path]]:
    """What builds on this machine installed into a local repository, by `group:artifact:version`: the files its own
    notes list with no repository after them (`NAME>=`), which is how a local repository tells an installed file from
    a downloaded one (`NAME>central=`)."""
    found: dict[str, list[Path]] = {}
    for note in sorted(local.rglob("_remote.repositories")):
        names = [line.split(">", 1)[0] for line in note.read_text(errors="replace").splitlines()
                 if ">" in line and not line.startswith("#") and line.split(">", 1)[1].strip() == "="]
        files = [note.parent / name for name in names if (note.parent / name).is_file()]
        if files:
            version, artifact, *group = reversed(note.parent.relative_to(local).parts)
            found[f"{'.'.join(reversed(group))}:{artifact}:{version}"] = sorted(files)
    # A local repository that keeps no such notes (they can be turned off) still marks a snapshot it installed: the
    # index of local builds beside its files, which a downloaded snapshot does not have.
    for index in sorted(local.rglob("maven-metadata-local.xml")):
        folder = index.parent
        if not folder.name.endswith("-SNAPSHOT") or (folder / "_remote.repositories").is_file():
            continue
        files = sorted(p for p in folder.iterdir() if p.is_file() and p.name not in NOTES and not p.name.endswith(".lastUpdated"))
        if files:
            version, artifact, *group = reversed(folder.relative_to(local).parts)
            found.setdefault(f"{'.'.join(reversed(group))}:{artifact}:{version}", files)
    return found


def check_selection(spec, lock, describes):
    """Bind the local spec and pin choices to the identity shared with sibling cases."""
    if not describes.get("revisionInputs"):
        return  # historical operation before revision-scoped rebuilds
    if describes.get("recipe") != {k:v for k,v in spec.items() if k not in ("case", "lock")}:
        raise Stop("rebuild recipe changed since the operation was written")
    selected = describes["revisionInputs"]
    if len(selected) != len(spec["inputs"]):
        raise Stop("rebuild input count changed")
    for row, pinned in zip(spec["inputs"], selected):
        entry = chosen(lock, spec["case"], row["source"])
        if (not entry or entry.get("commit") != pinned["commit"] or pinned["version"] != row["version"]
                or pinned["coordinates"] != sorted(row.get("provides", []))):
            raise Stop(f"rebuild selection changed for {row['source']}. Request the task again from its pinned lock")


def rebuilt(spec: dict, out: Path, view: Path | None, scratch: Path, work: Path) -> int:
    case = spec["case"]
    lock = json.loads(Path(spec["lock"]).read_text())
    if key := os.environ.get("ITL_READINESS_KEY"):
        operation = Path("verification/readiness", f"{key}.json")
        if operation.is_file():
            check_selection(spec, lock, json.loads(operation.read_bytes()).get("describes") or {})
    java_home = case_task.jdk_home(next(j for j in spec["jdks"] if j["id"] == spec["jdk"]), view, scratch)
    homes = {j["id"]:case_task.jdk_home(j,view,scratch) for j in spec["jdks"]}
    chains = work / "toolchains.xml"
    chains.write_text(case_task.toolchains_xml(homes,{i:case_task.release_of(p) for i,p in homes.items()},[]))
    door = os.environ.get("ITL_READINESS_DOOR")
    local = work / "m2"
    env = {**os.environ, "JAVA_HOME": str(java_home), "PATH": f"{java_home}/bin:{os.environ.get('PATH', '')}", "MAVEN_OPTS": os.environ.get("MAVEN_OPTS") or "-Xmx2g"}
    print(f"case={case} step=rebuild door={door or 'none'} phase={os.environ.get('ITL_READINESS_PHASE', '')} jdk={spec['jdk']}")
    inputs, had = [], {}
    for row in spec["inputs"]:
        entry = chosen(lock, case, row["source"])
        if not entry or not entry.get("inMirror"):
            raise Stop(f"the lock {spec['lock']} names no revision of {row['source']} chosen for this case's rebuild (`rebuild:{row['source']}`): pin again")
        commit, mirror = entry["commit"], os.path.expanduser(row["mirror"])
        tree = work / "src" / row["source"]
        case_task.checkout(mirror, commit, tree)
        tree = tree / row.get("base","")
        build = row.get("tool","maven")
        wrapper = next((t for t in lock["entries"] if t["id"] == "tool:"+str(entry.get("buildTool"))), None)
        if build == "gradle":
            version = gradle_version([(tree / name).read_text() if (tree / name).is_file() else "" for name in GRADLE_FILES])
            if not wrapper or not view:
                raise Stop("Gradle rebuild needs its pinned distribution")
            dist = work / ("gradle-"+row["source"])
            case_task.extract_gradle(view / wrapper["as"],dist,wrapper["version"])
            runner = dist / ("gradle-"+wrapper["version"]) / "bin/gradle"
            runner.chmod(0o755)
            env["GRADLE_USER_HOME"] = str(scratch / ("gradle-home-"+row["source"]))
            cmd = [runner,"--no-daemon","--max-workers=2",*([] if door else ["--offline"]),
                   "-I",env["ITL_READINESS_GRADLE_INIT"],f"-Dmaven.repo.local={local}",
                   "-Porg.gradle.java.installations.auto-download=false",
                   "-Porg.gradle.java.installations.paths="+",".join(str(p) for p in homes.values()),
                   *(row.get("flags") or []),"publishToMavenLocal"]
        else:
            if not (tree / "pom.xml").is_file():
                raise Stop(f"{row['source']} at {commit} has no pom.xml")
            version = stated_version((tree / "pom.xml").read_text(errors="replace"))
            if wrapper:
                selected = {"archive":wrapper["as"],"version":wrapper["version"]}
                # Each input may bring a Maven of its own, and maven_home unpacks one distribution per folder.
                unpack = Path(tempfile.mkdtemp(prefix="maven-", dir=work))
                maven = case_task.maven_home({"mavenBySide":{"fix":selected}}, "fix", view, scratch, unpack)
            elif spec.get("maven"):
                maven = Path(os.path.expanduser(spec["maven"]))
            else:
                raise Stop(f"{row['source']} needs a pinned Maven wrapper or local installation")
            cmd = [maven / "bin/mvn", "-B", "-e", "--no-transfer-progress", *([] if door else ["-o"]), f"-Dmaven.repo.local={local}",
                   "--toolchains",chains,"--global-toolchains",chains, "-DskipTests", *case_task.maven_skips(row),
                   *(row.get("flags") or []), "install"]
        if version != row["version"]:
            raise Stop(f"the build of {row['source']} at {commit} states the version {version}, and the case asks for {row['version']}: the lock's choice is not one for this spec")
        print(f"rebuilding {row['source']} at {commit} ({version}): {' '.join(str(c) for c in cmd[1:])}", flush=True)
        done = case_task.run(cmd, cwd=tree, env=env)
        if done.returncode:
            raise Stop(f"the build of {row['source']} at {commit} exited {done.returncode}")
        now = installed(local)
        new = {name: files for name, files in now.items() if name not in had}
        had = now
        lacking = [name for name in row.get("provides") or [] if f"{name}:{version}" not in new]
        if not new or lacking:
            raise Stop(f"the build of {row['source']} at {commit} installed " + (f"no {', '.join(lacking)} at {version}" if lacking else "nothing")
                       + f" (it installed: {', '.join(sorted(new)) or 'nothing'})")
        chose = next((c for c in entry.get("chosen") or [] if c.get("for") == case), {})      # how the pin job chose it, for this case
        inputs.append({"source": row["source"], "commit": commit, "version": version, "installed": sorted(new),
                       **({"commitTime": chose["commitTime"]} if chose.get("commitTime") else {})})
        print(f"{row['source']}: installed {', '.join(sorted(new))}")
    into = Path(os.environ.get("REBUILT_TREE_TO") or out / "rebuilt")
    shutil.rmtree(into, ignore_errors=True)
    files = []
    for name, paths in sorted(had.items()):
        for path in paths:
            rel = path.relative_to(local)
            (into / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, into / rel)
            files.append({"path": rel.as_posix(), "module": name, "sha256": readiness.digest(into / rel), "bytes": (into / rel).stat().st_size})
    tree_sha, count, size = readiness.read_digest(into)
    inventory = {"schema": INVENTORY, "case": case, "rule": spec.get("rule"), "inputs": inputs, "files": sorted(files, key=lambda f: f["path"]),
                 "tree": {"sha256": tree_sha, "files": count, "bytes": size},
                 "is": "a reconstruction: what each input's own repository builds at the chosen revision, not what its project published"}
    (out / "rebuilt.json").write_text(json.dumps(inventory, sort_keys=True, indent=1) + "\n")
    print(f"rebuilt: {count} file(s), {size} bytes, tree {tree_sha}")
    return 0


def verify_tree(out):
    tree = Path(os.environ["ITL_REBUILT_TREE"])
    digest, count, size = readiness.read_digest(tree)
    if digest != os.environ["ITL_REBUILT_DIGEST"] or not count:
        raise Stop("the retained rebuild differs from its offline receipt")
    entries = [{"path":p.relative_to(tree).as_posix(), "sha256":readiness.digest(p), "bytes":p.stat().st_size}
               for p in sorted(tree.rglob("*")) if p.is_file()]
    out.mkdir(parents=True, exist_ok=True)
    (out / "rebuilt.json").write_text(json.dumps({"schema": INVENTORY, "verified":True, "files":entries,
                                        "tree":{"sha256":digest,"files":count,"bytes":size}}, indent=1) + "\n")
    return 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    if argv[0] == "--verify":
        return verify_tree(Path(argv[1]))
    spec = json.loads(Path(argv[0]).read_bytes())
    if spec.get("schema") != SPEC:
        print(f"{argv[0]} is not a rebuild's spec ({SPEC})", file=sys.stderr)
        return 2
    other = case_task.another_spec(argv[0], spec)
    if other:
        print(f"rebuild: {other}")
        return 2          # the tree another task reads is never made from a spec its operation does not describe
    out = Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    out = out.resolve()
    view = Path(v) if (v := os.environ.get(spec.get("viewEnv") or "ITL_READINESS_VIEW") or os.environ.get("ITL_READINESS_VIEW")) else None
    lasting = os.environ.get("ITL_READINESS_SCRATCH")
    work = Path(tempfile.mkdtemp(prefix=f".rebuild-{spec['case']}-", dir=lasting or out))
    try:
        return rebuilt(spec, out, view, Path(lasting) if lasting else work, work)
    except Stop as e:
        print(f"rebuild: {e}")
        return 2
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
