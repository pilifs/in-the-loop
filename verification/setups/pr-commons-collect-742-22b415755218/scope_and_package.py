#!/usr/bin/env python3
"""scope_and_package.py SIDE OUT: one step of the task `scope-and-package` of case pr-742 (apache/commons-collections#742).

The setup request beside this file asks for it, for llm-dlc/loops/pr-commons-collect-742-22b415755218-brief.md; its
registered plan names this task for both of its environments (compile and observation). A readiness operation runs
it once a side, and a domain agent's job that consumes the bundle runs the same command.

    SIDE  fix (237cc935eb76) or parent (a350e2c73bf6)
    OUT   the folder the step writes in

At the side's pin, with one Maven and one JDK held the same for both sides (PR742_MAVEN, PR742_JDK), and with
nothing else on the command line but what is listed here, it:

1. checks the pin out of the bare mirror (PR742_MIRROR): fetched by its id into a repository of the step's own, at
   depth 1, and HEAD checked to be the pin;
2. packages the root module: `mvn package -DskipTests` (the test sources are compiled, so the test scope resolves;
   no test runs: the brief claims nothing about a test's outcome);
3. writes the effective model and the active profiles, with maven-help-plugin 3.5.1;
4. queries the root module's class path twice with
   `org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath`, once with `-DincludeScope=test` and
   once with `-DincludeScope=runtime`, each a fresh Maven run, transitive dependencies left on: the one argument
   that differs between the two queries is includeScope;
5. records each query's output in its emitted order, every entry with its coordinates (from its place in the local
   repository), its file name, its bytes and its SHA-256; and the main JAR the package phase built, with its
   SHA-256 and its entries (jobs/archives.py), in `artifacts-SIDE.json`, the inventory a proof's role gate reads.

Outputs in OUT: artifacts-SIDE.json, scope-SIDE.json, effective-pom-SIDE.xml, active-profiles-SIDE.txt,
classpath-SIDE-test.txt and classpath-SIDE-runtime.txt (the plugin's own output, the local repository written as
$M2), build-SIDE.log. With CASE_JARS_TO set, the main JAR is also copied to CASE_JARS_TO/SIDE/main/ and each class
path's files, in their order, to CASE_JARS_TO/SIDE/test/ and CASE_JARS_TO/SIDE/runtime/ (a numbered prefix keeps
the order), for a consumer to load from.

It exits 0 when every Maven run exited 0, the main JAR is there, and both queries wrote a class path. It decides no
claim: which JAR provides which class is the domain agent's observation.

Behind a door (ITL_READINESS_DOOR) Maven reads the settings.xml the door laid in the step's home. Without one it
runs offline (-o), on ITL_READINESS_M2 as its local repository where that is set.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "jobs"))
import archives  # noqa: E402

CASE = "pr-742"
REVISIONS = {"fix": "237cc935eb769417d2f09bb8e05a77776400f6a0", "parent": "a350e2c73bf61230afad1bf6f3dc770b2ddb36ee"}
DEPENDENCY = "org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath"
HELP = "org.apache.maven.plugins:maven-help-plugin:3.5.1"
SCOPES = ("test", "runtime")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def local_repositories() -> list[Path]:
    """Where Maven's local repository may be: the readiness view's, the one the door's settings.xml names, the default."""
    found = []
    if os.environ.get("ITL_READINESS_M2"):
        found.append(Path(os.environ["ITL_READINESS_M2"]))
    settings = Path(os.environ.get("ITL_READINESS_MAVEN_SETTINGS") or Path.home() / ".m2/settings.xml")
    if settings.is_file():
        m = re.search(r"<localRepository>\s*([^<]+?)\s*</localRepository>", settings.read_text(errors="replace"))
        if m:
            found.append(Path(m.group(1).replace("${user.home}", str(Path.home()))))
    found.append(Path.home() / ".m2/repository")
    return found


def entry_of(index: int, raw: str, repositories: list[Path]) -> dict:
    path = Path(raw)
    row = {"index": index, "file": path.name}
    repository = next((r for r in repositories if r in path.parents), None)
    if repository is not None:
        parts = path.relative_to(repository).parts
        row["path"] = "$M2/" + "/".join(parts)
        if len(parts) >= 4:
            group, artifact, version = ".".join(parts[:-3]), parts[-3], parts[-2]
            stem = path.name[len(f"{artifact}-{version}"):] if path.name.startswith(f"{artifact}-{version}") else None
            classifier = stem[1:].rsplit(".", 1)[0] if stem and stem.startswith("-") else None
            row["coordinates"] = f"{group}:{artifact}:{version}" + (f":{classifier}" if classifier else "")
    else:
        row["path"] = str(path)
        row["outsideLocalRepository"] = True
    if path.is_file():
        row["bytes"] = path.stat().st_size
        row["sha256"] = sha256(path)
    else:
        row["missing"] = True
    return row


def main() -> int:
    side, out = sys.argv[1], Path(sys.argv[2])
    if side not in REVISIONS:
        print(f"SIDE is fix or parent, not {side}")
        return 2
    revision = REVISIONS[side]
    mirror = Path(os.path.expanduser(os.environ["PR742_MIRROR"]))
    jdk = Path(os.path.expanduser(os.environ["PR742_JDK"]))
    maven = Path(os.path.expanduser(os.environ["PR742_MAVEN"]))
    out.mkdir(parents=True, exist_ok=True)
    out = out.resolve()
    log = (out / f"build-{side}.log").open("w")

    def say(text: str) -> None:
        print(text, flush=True)
        log.write(text + "\n")
        log.flush()

    scratch = Path(tempfile.mkdtemp(prefix=f".scope-{side}-", dir=os.environ.get("ITL_READINESS_SCRATCH") or out))
    try:
        tree = scratch / "tree"
        quiet = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        for command in (["git", "-c", "init.defaultBranch=pin", "init", "-q", str(tree)],
                        ["git", "-C", str(tree), "fetch", "-q", "--no-tags", "--depth=1",
                         "--upload-pack=git -c uploadpack.allowAnySHA1InWant=true upload-pack", str(mirror), revision],
                        ["git", "-C", str(tree), "-c", "advice.detachedHead=false", "checkout", "-q", "--detach", "FETCH_HEAD"]):
            if subprocess.run(command, env=quiet).returncode:
                say(f"checkout of {revision} from {mirror} failed at: {' '.join(command[:4])}")
                return 2
        head = subprocess.run(["git", "-C", str(tree), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        if head != revision:
            say(f"HEAD is {head}, not {revision}")
            return 2

        door = bool(os.environ.get("ITL_READINESS_DOOR"))
        common = ["-B", "-e", "--no-transfer-progress"]
        if not door:
            common.append("-o")
            if os.environ.get("ITL_READINESS_M2"):
                common.append(f"-Dmaven.repo.local={os.environ['ITL_READINESS_M2']}")
        env = {**os.environ, "JAVA_HOME": str(jdk), "PATH": f"{jdk / 'bin'}:{os.environ.get('PATH', '')}", "MAVEN_OPTS": "-Xmx1g"}
        mvn = str(maven / "bin/mvn")
        say(f"case={CASE} side={side} revision={revision} door={os.environ.get('ITL_READINESS_DOOR') or 'none'} phase={os.environ.get('ITL_READINESS_PHASE', '')}")
        version = subprocess.run([mvn, "-v"], cwd=tree, env=env, capture_output=True, text=True)
        say(version.stdout.strip())

        runs = []

        def maven_run(name: str, args: list[str]) -> int:
            command = [mvn, *common, *args]
            say(f"== {name}: mvn {' '.join(command[1:])}")
            ran = subprocess.run(command, cwd=tree, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            log.write(ran.stdout)
            log.flush()
            print(ran.stdout[-4000:], flush=True)
            say(f"== {name}: exit {ran.returncode}")
            runs.append({"name": name, "arguments": [*common, *args], "exit": ran.returncode})
            return ran.returncode

        failed = maven_run("package", ["-DskipTests", "package"]) != 0
        effective, profiles = scratch / "effective-pom.xml", scratch / "active-profiles.txt"
        failed |= maven_run("effective-pom", [f"{HELP}:effective-pom", f"-Doutput={effective}"]) != 0
        failed |= maven_run("active-profiles", [f"{HELP}:active-profiles", f"-Doutput={profiles}"]) != 0
        listed = {}
        for scope in SCOPES:
            listed[scope] = scratch / f"classpath-{scope}.txt"
            failed |= maven_run(f"build-classpath-{scope}", [DEPENDENCY, f"-DincludeScope={scope}", f"-Dmdep.outputFile={listed[scope]}"]) != 0

        repositories = local_repositories()
        m2_prefixes = [str(r) for r in repositories]

        def portable(text: str) -> str:
            for prefix in m2_prefixes:
                text = text.replace(prefix, "$M2")
            return text

        for source, name in ((effective, f"effective-pom-{side}.xml"), (profiles, f"active-profiles-{side}.txt")):
            if source.is_file():
                (out / name).write_text(portable(source.read_text(errors="replace")))
            else:
                failed = True
                say(f"{source.name} was not written")

        jars_to = Path(os.environ["CASE_JARS_TO"]) / side if os.environ.get("CASE_JARS_TO") else None
        if jars_to:
            shutil.rmtree(jars_to, ignore_errors=True)
        scopes = {}
        for scope in SCOPES:
            path = listed[scope]
            if not path.is_file():
                failed = True
                say(f"build-classpath with includeScope={scope} wrote no class path")
                continue
            text = path.read_text().strip()
            (out / f"classpath-{side}-{scope}.txt").write_text(portable(text) + "\n")
            entries = [entry_of(i, raw, repositories) for i, raw in enumerate([e for e in text.split(os.pathsep) if e])]
            if not entries or any(e.get("missing") for e in entries):
                failed = True
                say(f"includeScope={scope}: {len(entries)} entries, {sum(1 for e in entries if e.get('missing'))} missing on disk")
            scopes[scope] = {"goal": DEPENDENCY, "argument": f"-DincludeScope={scope}", "outputSha256": sha256(path), "entries": entries}
            if jars_to:
                (jars_to / scope).mkdir(parents=True, exist_ok=True)
                for raw, entry in zip([e for e in text.split(os.pathsep) if e], entries):
                    if Path(raw).is_file():
                        shutil.copy(raw, jars_to / scope / f"{entry['index']:03d}-{Path(raw).name}")

        target = tree / "target"
        built = sorted(target.glob("*.jar")) if target.is_dir() else []
        attached = re.compile(r"-(tests|test-sources|sources|javadoc)\.jar$")
        main_jars = [j for j in built if not attached.search(j.name)]
        if len(main_jars) != 1:
            failed = True
            say(f"expected one main JAR under target/, found: {[j.name for j in built]}")
        jars = []
        for jar in main_jars:
            jars.append({"name": jar.name, **archives.identity(jar, with_members=True)})
            if jars_to:
                (jars_to / "main").mkdir(parents=True, exist_ok=True)
                shutil.copy(jar, jars_to / "main" / jar.name)
        inventory = {"case": CASE, "step": side, "revision": revision, "module": "org.apache.commons:commons-collections4 (root)",
                     "jars": jars,
                     "attached": [{"name": j.name, "bytes": j.stat().st_size, "sha256": sha256(j)} for j in built if attached.search(j.name)]}
        (out / f"artifacts-{side}.json").write_text(json.dumps(inventory, indent=1, sort_keys=True) + "\n")

        release = jdk / "release"
        record = {"case": CASE, "side": side, "revision": revision, "tree": subprocess.run(["git", "-C", str(tree), "rev-parse", "HEAD^{tree}"],
                                                                                          capture_output=True, text=True).stdout.strip(),
                  "maven": {"home": os.environ["PR742_MAVEN"], "version": version.stdout.strip().splitlines()[0] if version.stdout.strip() else None},
                  "jdk": {"home": os.environ["PR742_JDK"], "releaseSha256": sha256(release) if release.is_file() else None},
                  "door": bool(door), "runs": runs, "scopes": scopes,
                  "mainJar": [{"name": j["name"], "sha256": j["sha256"]} for j in jars]}
        (out / f"scope-{side}.json").write_text(json.dumps(record, indent=1, sort_keys=True) + "\n")
        say(f"main JAR: {[(j['name'], j['sha256'][:12]) for j in jars]}; "
            + "; ".join(f"{s}: {len(v['entries'])} entries" for s, v in scopes.items()))
        return 1 if failed else 0
    finally:
        log.close()
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
