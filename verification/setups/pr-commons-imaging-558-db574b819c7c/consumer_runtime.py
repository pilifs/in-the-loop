#!/usr/bin/env python3
"""consumer_runtime.py SIDE OUT: one step of the task `consumer-runtime` of case pr-558 (apache/commons-imaging#558).

The setup request beside this file asks for it, for llm-dlc/loops/pr-commons-imaging-558-db574b819c7c-brief.md; its
registered plan names this task for both of its environments (compile and observation). A readiness operation runs
it once a side, and a domain agent's job that consumes the bundle runs the same command.

    SIDE  fix (cb880244831a) or parent (ebe0572d828c)
    OUT   the folder the step writes in

At the side's pin, with one Maven and one JDK held the same for both sides (PR558_MAVEN, PR558_JDK), and with
nothing else on the command line but what is listed here, it:

1. checks the pin out of the bare mirror (PR558_MIRROR): fetched by its id into a repository of the step's own, at
   depth 1, and HEAD checked to be the pin;
2. makes a local Maven repository of this side's own (a fresh folder, never shared with the other side: both sides
   install the same SNAPSHOT coordinate), and in it packages the root module and installs what it packaged:
   `mvn -DskipTests package install:install` (the test sources are compiled; no test runs: the landing changes no
   test and the brief claims no test outcome; install:install is the version the project's own POM manages), then
   checks that the installed JAR and POM are the packaged JAR and the pin's pom.xml, byte for byte;
3. writes the module's effective model and active profiles, with maven-help-plugin 3.5.1;
4. copies the consumer POM beside this file (consumer/pom.xml, the same bytes at both sides, its SHA-256 recorded)
   into a fresh folder for each profile setting, `baseline` (no profile) and `managed` (-Pmanage-lang), and in each,
   as fresh Maven runs on this side's local repository with snapshot updates off (-nsu): the active profiles and
   effective model (help 3.5.1), the dependency tree (`maven-dependency-plugin:3.8.1:tree`), and the ordered runtime
   class path (`maven-dependency-plugin:3.8.1:build-classpath -DincludeScope=runtime`). The one argument that
   differs between the two settings is -Pmanage-lang;
5. records each class path in its emitted order, every entry with its coordinates (from its place in the local
   repository), its file name, its bytes and its SHA-256; and the main JAR the package phase built, with its
   SHA-256 and its entries (jobs/archives.py), in `artifacts-SIDE.json`, the inventory a proof's role gate reads.

Outputs in OUT: artifacts-SIDE.json, imaging-SIDE.json (the build, the install check, the Maven runs),
effective-pom-SIDE.xml, active-profiles-SIDE.txt, and for SETTING in baseline and managed: consumer-SIDE-SETTING.json
(the class path's entries and the tree), tree-SIDE-SETTING.txt, classpath-SIDE-SETTING.txt (the plugin's own output,
the local repository written as $M2), consumer-profiles-SIDE-SETTING.txt and consumer-effective-pom-SIDE-SETTING.xml;
build-SIDE.log. With CASE_JARS_TO set, the main JAR and the installed POM are also copied to CASE_JARS_TO/SIDE/main/
and each setting's class path files, in their order, to CASE_JARS_TO/SIDE/SETTING/ (a numbered prefix keeps the
order), for a caller to load from.

It exits 0 when every Maven run exited 0, the main JAR is there and is what was installed, and both settings wrote a
class path and a tree. It decides no claim: which JAR provides which class is the domain agent's observation.

Behind a door (ITL_READINESS_DOOR) Maven reads the settings.xml the door laid in the step's home, with this side's
local repository given on the command line. Without one it runs offline (-o), with ITL_READINESS_M2, where that is
set, as the read-only tail of this side's local repository.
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
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "jobs"))
import archives  # noqa: E402

CASE = "pr-558"
REVISIONS = {"fix": "cb880244831a5a1dc11144b5002993050aad01f2", "parent": "ebe0572d828c9129869ec9d8b12e326cf4701681"}
GROUP, ARTIFACT, VERSION = "org.apache.commons", "commons-imaging", "1.0.0-alpha7-SNAPSHOT"
DEPENDENCY = "org.apache.maven.plugins:maven-dependency-plugin:3.8.1"
HELP = "org.apache.maven.plugins:maven-help-plugin:3.5.1"
CONSUMER = HERE / "consumer" / "pom.xml"
SETTINGS = {"baseline": [], "managed": ["-Pmanage-lang"]}
POM_NS = "{http://maven.apache.org/POM/4.0.0}"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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


def pom_version(pom: Path) -> str | None:
    root = ET.parse(pom).getroot()
    node = root.find(f"{POM_NS}version")
    return node.text.strip() if node is not None and node.text else None


def main() -> int:
    side, out = sys.argv[1], Path(sys.argv[2])
    if side not in REVISIONS:
        print(f"SIDE is fix or parent, not {side}")
        return 2
    revision = REVISIONS[side]
    mirror = Path(os.path.expanduser(os.environ["PR558_MIRROR"]))
    jdk = Path(os.path.expanduser(os.environ["PR558_JDK"]))
    maven = Path(os.path.expanduser(os.environ["PR558_MAVEN"]))
    out.mkdir(parents=True, exist_ok=True)
    out = out.resolve()
    log = (out / f"build-{side}.log").open("w")

    def say(text: str) -> None:
        print(text, flush=True)
        log.write(text + "\n")
        log.flush()

    scratch = Path(tempfile.mkdtemp(prefix=f".consumer-{side}-", dir=os.environ.get("ITL_READINESS_SCRATCH") or out))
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
        declared = pom_version(tree / "pom.xml")
        if declared != VERSION:
            say(f"the pin's pom.xml declares version {declared}, not {VERSION}, which the consumer POM names")
            return 2

        side_repo = scratch / f"m2-{side}"            # this side's own local repository, fresh
        side_repo.mkdir()
        door = bool(os.environ.get("ITL_READINESS_DOOR"))
        common = ["-B", "-e", "--no-transfer-progress", f"-Dmaven.repo.local={side_repo}"]
        repositories = [side_repo]
        if not door:
            common.append("-o")
            if os.environ.get("ITL_READINESS_M2"):
                common.append(f"-Dmaven.repo.local.tail={os.environ['ITL_READINESS_M2']}")
                repositories.append(Path(os.environ["ITL_READINESS_M2"]))
        env = {**os.environ, "JAVA_HOME": str(jdk), "PATH": f"{jdk / 'bin'}:{os.environ.get('PATH', '')}", "MAVEN_OPTS": "-Xmx1g"}
        mvn = str(maven / "bin/mvn")
        say(f"case={CASE} side={side} revision={revision} door={os.environ.get('ITL_READINESS_DOOR') or 'none'} phase={os.environ.get('ITL_READINESS_PHASE', '')}")
        version = subprocess.run([mvn, "-v"], cwd=tree, env=env, capture_output=True, text=True)
        say(version.stdout.strip())

        runs = []

        def maven_run(name: str, args: list[str], cwd: Path) -> int:
            command = [mvn, *common, *args]
            say(f"== {name}: mvn {' '.join(command[1:])}")
            ran = subprocess.run(command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            log.write(ran.stdout)
            log.flush()
            print(ran.stdout[-4000:], flush=True)
            say(f"== {name}: exit {ran.returncode}")
            runs.append({"name": name, "arguments": [*common, *args], "exit": ran.returncode})
            return ran.returncode

        def portable(text: str) -> str:
            for prefix in repositories:
                text = text.replace(str(prefix), "$M2")
            return text.replace(str(scratch), "$SCRATCH")

        # 2-3. The pin's module: package, install into this side's repository, effective model.
        failed = maven_run("package-install", ["-DskipTests", "package", "install:install"], tree) != 0
        effective, profiles = scratch / "effective-pom.xml", scratch / "active-profiles.txt"
        failed |= maven_run("effective-pom", [f"{HELP}:effective-pom", f"-Doutput={effective}"], tree) != 0
        failed |= maven_run("active-profiles", [f"{HELP}:active-profiles", f"-Doutput={profiles}"], tree) != 0
        for source, name in ((effective, f"effective-pom-{side}.xml"), (profiles, f"active-profiles-{side}.txt")):
            if source.is_file():
                (out / name).write_text(portable(source.read_text(errors="replace")))
            else:
                failed = True
                say(f"{source.name} was not written")

        jars_to = Path(os.environ["CASE_JARS_TO"]) / side if os.environ.get("CASE_JARS_TO") else None
        if jars_to:
            shutil.rmtree(jars_to, ignore_errors=True)

        target = tree / "target"
        built = sorted(target.glob("*.jar")) if target.is_dir() else []
        attached = re.compile(r"-(tests|test-sources|sources|javadoc)\.jar$")
        main_jars = [j for j in built if not attached.search(j.name)]
        if len(main_jars) != 1:
            failed = True
            say(f"expected one main JAR under target/, found: {[j.name for j in built]}")
        installed_dir = side_repo.joinpath(*GROUP.split("."), ARTIFACT, VERSION)
        installed_jar, installed_pom = installed_dir / f"{ARTIFACT}-{VERSION}.jar", installed_dir / f"{ARTIFACT}-{VERSION}.pom"
        installed = {"folder": "$M2/" + installed_dir.relative_to(side_repo).as_posix(),
                     "jar": {"sha256": sha256(installed_jar)} if installed_jar.is_file() else {"missing": True},
                     "pom": {"sha256": sha256(installed_pom)} if installed_pom.is_file() else {"missing": True},
                     "files": sorted(p.name for p in installed_dir.iterdir()) if installed_dir.is_dir() else []}
        installed["jarIsPackaged"] = bool(main_jars) and installed_jar.is_file() and sha256(installed_jar) == sha256(main_jars[0])
        installed["pomIsPinPom"] = installed_pom.is_file() and sha256(installed_pom) == sha256(tree / "pom.xml")
        if not (installed["jarIsPackaged"] and installed["pomIsPinPom"]):
            failed = True
            say(f"the installed JAR or POM is not what the pin packaged: {installed}")
        jars = []
        for jar in main_jars:
            jars.append({"name": jar.name, **archives.identity(jar, with_members=True)})
            if jars_to:
                (jars_to / "main").mkdir(parents=True, exist_ok=True)
                shutil.copy(jar, jars_to / "main" / jar.name)
        if jars_to and installed_pom.is_file():
            shutil.copy(installed_pom, jars_to / "main" / installed_pom.name)
        inventory = {"case": CASE, "step": side, "revision": revision, "module": f"{GROUP}:{ARTIFACT}:{VERSION} (root)",
                     "jars": jars, "installedPom": installed["pom"],
                     "attached": [{"name": j.name, "bytes": j.stat().st_size, "sha256": sha256(j)} for j in built if attached.search(j.name)]}
        (out / f"artifacts-{side}.json").write_text(json.dumps(inventory, indent=1, sort_keys=True) + "\n")

        # 4-5. The consumer, once a profile setting, on this side's repository.
        consumers = {}
        for setting, flags in SETTINGS.items():
            folder = scratch / f"consumer-{setting}"
            folder.mkdir()
            shutil.copy(CONSUMER, folder / "pom.xml")
            files = {"profiles": folder / "active-profiles.txt", "effective": folder / "effective-pom.xml",
                     "tree": folder / "tree.txt", "classpath": folder / "classpath.txt"}
            consumer_common = ["-nsu", *flags]
            failed |= maven_run(f"{setting}-active-profiles", [*consumer_common, f"{HELP}:active-profiles", f"-Doutput={files['profiles']}"], folder) != 0
            failed |= maven_run(f"{setting}-effective-pom", [*consumer_common, f"{HELP}:effective-pom", f"-Doutput={files['effective']}"], folder) != 0
            failed |= maven_run(f"{setting}-tree", [*consumer_common, f"{DEPENDENCY}:tree", "-DoutputType=text", f"-DoutputFile={files['tree']}"], folder) != 0
            failed |= maven_run(f"{setting}-build-classpath", [*consumer_common, f"{DEPENDENCY}:build-classpath", "-DincludeScope=runtime",
                                                                f"-Dmdep.outputFile={files['classpath']}"], folder) != 0
            for key, name in (("profiles", f"consumer-profiles-{side}-{setting}.txt"), ("effective", f"consumer-effective-pom-{side}-{setting}.xml"),
                              ("tree", f"tree-{side}-{setting}.txt")):
                if files[key].is_file():
                    (out / name).write_text(portable(files[key].read_text(errors="replace")))
                else:
                    failed = True
                    say(f"{setting}: {files[key].name} was not written")
            record = {"setting": setting, "flags": flags, "consumerPomSha256": sha256(CONSUMER),
                      "tree": files["tree"].read_text(errors="replace").splitlines() if files["tree"].is_file() else None}
            if files["classpath"].is_file():
                text = files["classpath"].read_text().strip()
                (out / f"classpath-{side}-{setting}.txt").write_text(portable(text) + "\n")
                raw_entries = [e for e in text.split(os.pathsep) if e]
                entries = [entry_of(i, raw, repositories) for i, raw in enumerate(raw_entries)]
                if not entries or any(e.get("missing") for e in entries):
                    failed = True
                    say(f"{setting}: {len(entries)} class path entries, {sum(1 for e in entries if e.get('missing'))} missing on disk")
                record.update({"goal": f"{DEPENDENCY}:build-classpath", "argument": "-DincludeScope=runtime",
                               "outputSha256": sha256(files["classpath"]), "entries": entries})
                if jars_to:
                    (jars_to / setting).mkdir(parents=True, exist_ok=True)
                    for raw, entry in zip(raw_entries, entries):
                        if Path(raw).is_file():
                            shutil.copy(raw, jars_to / setting / f"{entry['index']:03d}-{Path(raw).name}")
            else:
                failed = True
                say(f"{setting}: build-classpath wrote no class path")
            (out / f"consumer-{side}-{setting}.json").write_text(json.dumps(record, indent=1, sort_keys=True) + "\n")
            consumers[setting] = [(e.get("coordinates") or e["file"], e.get("sha256", "")[:12]) for e in record.get("entries", [])]

        release = jdk / "release"
        record = {"case": CASE, "side": side, "revision": revision,
                  "tree": subprocess.run(["git", "-C", str(tree), "rev-parse", "HEAD^{tree}"], capture_output=True, text=True).stdout.strip(),
                  "maven": {"home": os.environ["PR558_MAVEN"], "version": version.stdout.strip().splitlines()[0] if version.stdout.strip() else None},
                  "jdk": {"home": os.environ["PR558_JDK"], "releaseSha256": sha256(release) if release.is_file() else None},
                  "door": door, "runs": runs, "installed": installed, "consumerPomSha256": sha256(CONSUMER),
                  "mainJar": [{"name": j["name"], "sha256": j["sha256"]} for j in jars]}
        (out / f"imaging-{side}.json").write_text(json.dumps(record, indent=1, sort_keys=True) + "\n")
        say(f"main JAR: {[(j['name'], j['sha256'][:12]) for j in jars]}; installed matches: {installed['jarIsPackaged']}/{installed['pomIsPinPom']}")
        for setting, entries in consumers.items():
            say(f"{setting} runtime class path: {entries}")
        return 1 if failed else 0
    finally:
        log.close()
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
