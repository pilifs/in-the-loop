#!/usr/bin/env python3
"""package_compatibility.py SIDE OUT: one step of the task `package-compatibility` of case pr-2595 (jhy/jsoup#2595).

The setup request beside this file asks for it, for llm-dlc/loops/pr-jsoup-2595-a2efbe9387fa-brief.md, whose build
claims B1 and B2 need the root Maven `package` execution with japicmp left on (the task template skips japicmp, so
its receipt cannot answer them). The registered plan names this task for its environment `compile` (JDK 21). A
readiness operation runs it once a side, and a domain agent's job that consumes the bundle runs the same command.

    SIDE  fix (444c5a5d9ebf) or parent (e333f6b60e21)
    OUT   the folder the step writes in

At the side's pin, with one Maven and one JDK held the same for both sides (PR2595_MAVEN, PR2595_JDK), it:

1. checks the pin out of the bare mirror (PR2595_MIRROR): fetched by its id into a repository of the step's own, at
   depth 1, and HEAD checked to be the pin;
2. writes the effective model and the active profiles, with maven-help-plugin 3.5.1;
3. runs the root module's `package` with `-X -DskipTests` and nothing else on the command line: every plugin the
   POM binds to the phases up to `package` runs as the POM configures it, japicmp-maven-plugin:0.26.1:cmp among
   them (no `japicmp.skip`); the test sources are compiled, no test runs;
4. keeps, from that run: its whole log (gzip), the lines of the japicmp execution with the configuration Maven
   gave the mojo (`japicmp-SIDE.log`), and the reports japicmp wrote under target/japicmp (`japicmp-SIDE.tar.gz`);
5. records in `artifacts-SIDE.json` the candidate JAR the package phase built (target/jsoup-1.24.1-SNAPSHOT.jar) and
   the baseline JAR the build resolved for japicmp's oldVersion (org.jsoup:jsoup:VERSION in the local repository,
   with VERSION read from the effective model), each with its SHA-256 and its entries (jobs/archives.py); and in
   `compat-SIDE.json` the runs, the japicmp execution's header and status lines, and the JAR paths its XML report
   names, where it names them.

Paths under the local repository are written as $M2 and paths in the step's checkout as $TREE.

With CASE_JARS_TO set, the candidate JAR is also copied to CASE_JARS_TO/SIDE/candidate/ and the baseline to
CASE_JARS_TO/SIDE/baseline/, for a consumer to read.

It exits 0 when every Maven run exited 0, the japicmp execution ran (its header is in the log and it did not say it
skipped), it wrote a report, and both JARs are there. It decides no claim: what the plugin compared and what the
JARs hold are the domain agent's observations.

Behind a door (ITL_READINESS_DOOR) Maven reads the settings.xml the door laid in the step's home. Without one it
runs offline (-o), on ITL_READINESS_M2 as its local repository where that is set.
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "jobs"))
import archives  # noqa: E402

CASE = "pr-2595"
REVISIONS = {"fix": "444c5a5d9ebf958aa5e834841455bf74384b9297", "parent": "e333f6b60e216f31869aaad99e7146ee41dbae7b"}
HELP = "org.apache.maven.plugins:maven-help-plugin:3.5.1"
JAPICMP = "com.github.siom79.japicmp:japicmp-maven-plugin:0.26.1:cmp"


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


def japicmp_lines(lines: list[str]) -> list[str]:
    """The lines of the log that are about the japicmp execution: the build plan's entry for it, the configuration
    Maven gave the mojo (from `Configuring mojo` to `-- end configuration --`), and the execution's own output (from
    its `--- japicmp:` header to the next execution's header, or to the end of the log when it broke the build). The
    build plan closes its last entry with a rule of `=`, the others with one of `-`."""
    kept, state = [], None
    for line in lines:
        if state is None:
            if "Configuring mojo" in line and "japicmp" in line:
                state = "configuration"
            elif re.search(r"\[INFO\] --- japicmp:", line):
                state = "execution"
            elif re.search(r"\[DEBUG\] Goal:\s+com\.github\.siom79\.japicmp", line):
                state = "plan"
        elif state == "configuration" and "-- end configuration --" in line:
            kept.append(line)
            state = None
            continue
        elif state == "execution" and re.search(r"\[INFO\] --- (?!japicmp:)", line):
            state = None
        elif state == "plan" and re.search(r"\[DEBUG\] [-=]{20,}", line):
            kept.append(line)
            state = None
            continue
        if state:
            kept.append(line)
    return kept


def execution_lines(lines: list[str]) -> list[str]:
    """The japicmp execution's own output alone: from its `--- japicmp:` header to the next execution's header or the
    build's closing rule. A skip is read here only, so that another plugin's (surefire's `Tests are skipped.` under
    -DskipTests) is not taken for japicmp's."""
    kept, inside = [], False
    for line in lines:
        if re.search(r"\[INFO\] --- japicmp:", line):
            inside = True
        elif inside and re.search(r"\[INFO\] (--- |-{20,}|BUILD )", line):
            inside = False
        if inside:
            kept.append(line)
    return kept


def main() -> int:
    side, out = sys.argv[1], Path(sys.argv[2])
    if side not in REVISIONS:
        print(f"SIDE is fix or parent, not {side}")
        return 2
    revision = REVISIONS[side]
    mirror = Path(os.path.expanduser(os.environ["PR2595_MIRROR"]))
    jdk = Path(os.path.expanduser(os.environ["PR2595_JDK"]))
    maven = Path(os.path.expanduser(os.environ["PR2595_MAVEN"]))
    out.mkdir(parents=True, exist_ok=True)
    out = out.resolve()
    log = (out / f"build-{side}.log").open("w")

    def say(text: str) -> None:
        print(text, flush=True)
        log.write(text + "\n")
        log.flush()

    scratch = Path(tempfile.mkdtemp(prefix=f".compat-{side}-", dir=os.environ.get("ITL_READINESS_SCRATCH") or out))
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

        repositories = local_repositories()
        prefixes = [(str(r), "$M2") for r in repositories] + [(str(tree), "$TREE")]

        def portable(text: str) -> str:
            for prefix, name in prefixes:
                text = text.replace(prefix, name)
            return text

        runs = []

        def maven_run(name: str, args: list[str]) -> tuple[int, str]:
            command = [mvn, *common, *args]
            say(f"== {name}: mvn {' '.join(command[1:])}")
            ran = subprocess.run(command, cwd=tree, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            runs.append({"name": name, "arguments": [*common, *args], "exit": ran.returncode})
            say(f"== {name}: exit {ran.returncode}")
            return ran.returncode, ran.stdout

        failed = False
        effective, profiles = scratch / "effective-pom.xml", scratch / "active-profiles.txt"
        for name, goal, target in (("effective-pom", "effective-pom", effective), ("active-profiles", "active-profiles", profiles)):
            code, text = maven_run(name, [f"{HELP}:{goal}", f"-Doutput={target}"])
            log.write(portable(text))
            failed |= code != 0
        for source, name in ((effective, f"effective-pom-{side}.xml"), (profiles, f"active-profiles-{side}.txt")):
            if source.is_file():
                (out / name).write_text(portable(source.read_text(errors="replace")))
            else:
                failed = True
                say(f"{source.name} was not written")

        code, text = maven_run("package", ["-X", "-DskipTests", "package"])
        failed |= code != 0
        text = portable(text)
        with gzip.open(out / f"package-{side}.log.gz", "wt") as f:
            f.write(text)
        lines = text.splitlines()
        print("\n".join(l for l in lines if not l.startswith("[DEBUG]"))[-6000:], flush=True)
        kept = japicmp_lines(lines)
        (out / f"japicmp-{side}.log").write_text("\n".join(kept) + "\n")
        headers = [l for l in lines if re.search(r"\[INFO\] --- japicmp:", l)]
        skipped = [l for l in execution_lines(lines) if re.search(r"\bskipp(ing|ed)\b", l, re.I) and not l.startswith("[DEBUG]")]
        if not headers:
            failed = True
            say("the japicmp execution is not in the package log: the plugin did not run")
        if skipped:
            failed = True
            say(f"the japicmp execution says it skipped: {skipped[:3]}")

        reports = tree / "target/japicmp"
        report_files = sorted(p for p in reports.rglob("*") if p.is_file()) if reports.is_dir() else []
        named = {}
        if report_files:
            with tarfile.open(out / f"japicmp-{side}.tar.gz", "w:gz") as tar:
                for p in report_files:
                    data = portable(p.read_text(errors="replace")).encode()
                    info = tarfile.TarInfo(p.relative_to(reports).as_posix())
                    info.size, info.mtime, info.mode = len(data), 0, 0o644
                    tar.addfile(info, io.BytesIO(data))
                    if p.suffix == ".xml":
                        for key in ("oldJar", "newJar"):
                            m = re.search(rf'{key}="([^"]*)"', data.decode())
                            if m:
                                named.setdefault(p.name, {})[key] = m.group(1)
        else:
            failed = True
            say("japicmp wrote no report under target/japicmp")

        # The baseline the POM names (oldVersion), read from the effective model, and its file in the local repository.
        model = (out / f"effective-pom-{side}.xml").read_text() if (out / f"effective-pom-{side}.xml").is_file() else ""
        m = re.search(r"<oldVersion>\s*<dependency>\s*<groupId>org\.jsoup</groupId>\s*<artifactId>jsoup</artifactId>\s*<version>([^<]+)</version>", model)
        baseline_version = m.group(1) if m else None
        baseline = None
        if baseline_version:
            for repository in repositories:
                candidate = repository / "org/jsoup/jsoup" / baseline_version / f"jsoup-{baseline_version}.jar"
                if candidate.is_file():
                    baseline = candidate
                    break
        if baseline is None:
            failed = True
            say(f"the baseline org.jsoup:jsoup:{baseline_version} is not in the local repository")

        target = tree / "target"
        built = sorted(target.glob("*.jar")) if target.is_dir() else []
        main_jar = target / "jsoup-1.24.1-SNAPSHOT.jar"
        if not main_jar.is_file():
            failed = True
            say(f"no target/jsoup-1.24.1-SNAPSHOT.jar; target holds: {[j.name for j in built]}")

        jars_to = Path(os.environ["CASE_JARS_TO"]) / side if os.environ.get("CASE_JARS_TO") else None
        if jars_to:
            shutil.rmtree(jars_to, ignore_errors=True)
        jars = []
        for role, jar, coordinates in (("candidate", main_jar, "org.jsoup:jsoup:1.24.1-SNAPSHOT (built at the pin)"),
                                       ("baseline", baseline, f"org.jsoup:jsoup:{baseline_version} (resolved for japicmp's oldVersion)")):
            if jar is None or not jar.is_file():
                continue
            row = {"name": jar.name, "role": role, "coordinates": coordinates, "path": portable(str(jar)), **archives.identity(jar, with_members=True)}
            jars.append(row)
            if jars_to:
                (jars_to / role).mkdir(parents=True, exist_ok=True)
                shutil.copy(jar, jars_to / role / jar.name)
        inventory = {"case": CASE, "step": side, "revision": revision, "module": "org.jsoup:jsoup (root)", "jars": jars,
                     "attached": [{"name": j.name, "bytes": j.stat().st_size, "sha256": sha256(j)} for j in built if j != main_jar]}
        (out / f"artifacts-{side}.json").write_text(json.dumps(inventory, indent=1, sort_keys=True) + "\n")

        release = jdk / "release"
        record = {"case": CASE, "side": side, "revision": revision,
                  "tree": subprocess.run(["git", "-C", str(tree), "rev-parse", "HEAD^{tree}"], capture_output=True, text=True).stdout.strip(),
                  "maven": {"home": os.environ["PR2595_MAVEN"], "version": version.stdout.strip().splitlines()[0] if version.stdout.strip() else None},
                  "jdk": {"home": os.environ["PR2595_JDK"], "releaseSha256": sha256(release) if release.is_file() else None},
                  "door": bool(door), "runs": runs, "plugin": JAPICMP,
                  "japicmp": {"headers": headers, "statusLines": [l for l in kept if not l.startswith("[DEBUG]")][:200],
                              "reports": [p.relative_to(reports).as_posix() for p in report_files], "reportNames": named},
                  "oldVersion": baseline_version,
                  "jars": [{k: j[k] for k in ("role", "name", "coordinates", "path", "sha256", "bytes")} for j in jars]}
        (out / f"compat-{side}.json").write_text(json.dumps(record, indent=1, sort_keys=True) + "\n")
        say(f"jars: {[(j['role'], j['name'], j['sha256'][:12]) for j in jars]}; japicmp headers: {headers}; reports: {len(report_files)}")
        return 1 if failed else 0
    finally:
        log.close()
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
