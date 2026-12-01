#!/usr/bin/env bash
# case_task.sh CASE STEP OUT : one step of the landed-tests task of a case of the pr-proof-workflow setup
# (request.json beside this file, for llm-dlc/loops/in-the-loop-project-pr-proof-workflow-brief.md), run by its
# readiness operation (jobs/readiness.py) and by the job that consumes it. Adapted from the preservation-bytecode
# setup's case_task.sh (Maven, commons-collections) and the R01-R50 setup's junit_job.sh (R49, the same JUnit pins).
#
#   CASE  commons-io-879 | junit-5839   (labels of this setup, not example ids; the brief's calibration cases,
#         whose earlier work is examples/338-commons-io-bom-reset and examples/586-junit-dynamic-suite-leaves)
#   STEP  fix         build the jars at the fix and run the landed test classes there. Exit 0 when the build exited
#                     0, the landed classes ran at least one test, and none failed.
#         parent      the same at the parent, with the parent's own copies of the landed classes. Exit 0 on the same
#                     terms: the parent's own tests pass on the parent's code.
#         transplant  the parent with the fix's changed test files laid over it: the landed regression on the
#                     parent's code. Exit 0 when tests ran and some failed, which is what a regression does.
#   OUT   the folder the step writes in: reports/STEP/**/TEST-*.xml, tests-STEP.json, and for fix and parent
#         artifacts-STEP.json (each jar the step built, its sha256, and the sha256 of every class compiled from the
#         revision's changed production files). The jars themselves go to CASE_JARS_TO (default OUT/artifacts/STEP).
#
# The pins come from the step (CASE_MIRROR, CASE_FIX, CASE_PARENT). Each side's tree is a standalone depth-1 clone
# of the bare mirror at the pin's ref (refs/pins/SIDE-SHA in the JUnit mirror, whose build runs `git rev-parse
# HEAD`), or `git archive` of the commit (Commons IO, whose build reads no git metadata); HEAD is checked to be the
# pin. The landed test classes are the mirror's own diff of the two pins: every changed *Test or *Tests java file
# under src/test/.
#
# Behind a door (ITL_READINESS_DOOR) Maven reads the settings.xml the door laid in the step's home, and Gradle is
# given the view's init script and is not told --offline. With neither, the build is told --offline.
set -uo pipefail
c=$1 step=$2 out=$3
: "${PR_BASE:?the readiness view of the base}" "${CASE_MIRROR:?}" "${CASE_FIX:?}" "${CASE_PARENT:?}"
jdks="$HOME/.sdkman/candidates/java"
J17="$jdks/17.0.21.0+9-tem" J21="$jdks/21.0.13.0+9-tem" J25="$jdks/25.0.5.0+8-tem"
J24="$HOME/.cache/in-the-loop/merged-pr-links/tools/jdk-24.0.2+12"
MVN="$HOME/.sdkman/candidates/maven/3.10.0/bin/mvn"
GRADLE="$HOME/.cache/in-the-loop/merged-pr-links-r01-r50/tools/gradle-9.6.1/bin/gradle"
mkdir -p "$out"; out=$(cd "$out" && pwd)
case $step in fix) side=fix revision=$CASE_FIX;; parent|transplant) side=parent revision=$CASE_PARENT;; *) echo "STEP is fix, parent or transplant, not $step"; exit 2;; esac
git -C "$CASE_MIRROR" cat-file -e "$revision^{commit}" || { echo "revision $revision is not in $CASE_MIRROR"; exit 2; }
work=$(mktemp -d "$out/.build-$step-XXXXXX")
trap 'rm -rf "$work"' EXIT
tree="$work/tree"
case $c in
  junit-5839)
    git -c init.defaultBranch=pin init -q "$tree" \
      && git -C "$tree" fetch -q --depth=1 "$CASE_MIRROR" "refs/pins/$side-$revision" \
      && git -C "$tree" -c advice.detachedHead=false checkout -q --detach FETCH_HEAD || { echo "clone of $revision failed"; exit 2; }
    test "$(git -C "$tree" rev-parse HEAD)" = "$revision" || { echo "HEAD is not $revision"; exit 2; } ;;
  commons-io-879)
    mkdir "$tree" && git -C "$CASE_MIRROR" archive "$revision" | tar -x -C "$tree" || { echo "git archive of $revision failed"; exit 2; } ;;
  *) echo "no case $c here"; exit 2 ;;
esac
changed=$(git -C "$CASE_MIRROR" diff --name-only "$CASE_PARENT" "$CASE_FIX")
if test "$step" = transplant; then
  printf '%s\n' "$changed" | grep -E '/src/test/|^src/test/' | while read -r f; do
    if git -C "$CASE_MIRROR" cat-file -e "$CASE_FIX:$f" 2>/dev/null; then
      mkdir -p "$tree/$(dirname "$f")"; git -C "$CASE_MIRROR" show "$CASE_FIX:$f" > "$tree/$f"; echo "transplanted $f"
    else rm -f "$tree/$f"; echo "removed $f (deleted by the landing)"; fi
  done
fi
landed=$(printf '%s\n' "$changed" | grep -E '(^|/)src/test/java/.*Tests?\.java$' | while read -r f; do test -f "$tree/$f" && echo "$f"; done)
test -n "$landed" || { echo "no landed test class is at this pin"; exit 2; }
classes=$(printf '%s\n' "$landed" | sed -E 's#^(.*/)?src/test/java/##; s#\.java$##; s#/#.#g')
echo "case=$c step=$step revision=$revision door=${ITL_READINESS_DOOR:-none} phase=${ITL_READINESS_PHASE:-}"
echo "landed test classes: $(echo $classes)"
cd "$tree" || exit 2
case $c in
  commons-io-879)   # Maven 3.10.0 on JDK 21, as examples/338's captured builds ran it; checks and reports skipped.
    how=-o; test -z "${ITL_READINESS_DOOR:-}" || how=
    ignore=; test "$step" = transplant && ignore=-Dmaven.test.failure.ignore=true
    JAVA_HOME=$J21 PATH="$J21/bin:$PATH" MAVEN_OPTS=-Xmx1g "$MVN" -B -e --no-transfer-progress $how $ignore \
      -Drat.skip=true -Dcheckstyle.skip=true -Dspotbugs.skip=true -Dpmd.skip=true -Djapicmp.skip=true \
      -Dmaven.javadoc.skip=true -Djacoco.skip=true -Danimal.sniffer.skip=true -Dcyclonedx.skip=true -Dspdx.skip=true \
      -Dsurefire.failIfNoSpecifiedTests=false "-Dtest=$(echo $classes | tr ' ' ',')" package
    rc=$?; results="target/surefire-reports"; jars="target/commons-io-*-SNAPSHOT.jar" ;;
  junit-5839)       # Gradle 9.6.1 on JDK 25, toolchains 17, 21, 24 and 25, as the R01-R50 setup's job ran R49.
    export GRADLE_USER_HOME="${ITL_READINESS_SCRATCH:-$work}/gradle-home-$c-$step"
    mkdir -p "$GRADLE_USER_HOME"
    export JDK17=$J17 JDK21=$J21 JDK24=$J24 JDK25=$J25
    how=--offline; test -z "${ITL_READINESS_DOOR:-}" || how=
    test -z "${ITL_READINESS_GRADLE_INIT:-}" || how=
    mods="junit-platform-suite-engine junit-platform-suite-api junit-platform-launcher junit-platform-engine junit-platform-commons junit-jupiter-api junit-jupiter-engine junit-jupiter-params"
    tasks=""; for m in $mods; do tasks="$tasks :$m:jar"; done
    filters=""; for k in $classes; do filters="$filters --tests $k"; done
    JAVA_HOME=$J25 "$GRADLE" $how ${ITL_READINESS_GRADLE_INIT:+-I "$ITL_READINESS_GRADLE_INIT"} \
      --no-daemon --console=plain --max-workers=4 --no-build-cache -Dorg.gradle.caching=false --no-scan \
      -Pkotlin.compiler.execution.strategy=in-process -Ptesting.retries=0 -Pjunit.develocity.predictiveTestSelection.enabled=false \
      -Porg.gradle.java.installations.auto-detect=false -Porg.gradle.java.installations.auto-download=false \
      "-Porg.gradle.java.installations.paths=$J17,$J21,$J24,$J25" "-Dmaven.repo.local=$work/mavenlocal-empty" \
      --continue $tasks :platform-tests:test $filters
    rc=$?; results="platform-tests/build/test-results/test"
    jars=""; for m in $mods; do jars="$jars $m/build/libs/$m-*-SNAPSHOT.jar"; done ;;
esac
echo "build-exit=$rc"
rm -rf "$out/reports/$step"; mkdir -p "$out/reports/$step"
test -d "$results" && cp "$results"/TEST-*.xml "$out/reports/$step/" 2>/dev/null
keep=""
if test "$step" != transplant; then
  keep="${CASE_JARS_TO:-$out/artifacts}/$step"; rm -rf "$keep"; mkdir -p "$keep"
  for j in $jars; do test -f "$j" && cp "$j" "$keep/"; done
fi
main=$(printf '%s\n' "$changed" | grep -E '(^|/)src/main/java/.*\.java$' | sed -E 's#^(.*/)?src/main/java/##; s#\.java$##')
python3 -I - "$c" "$step" "$revision" "$rc" "$out/reports/$step" "$out" "$keep" "$main" "$classes" <<'PY'
import glob, hashlib, json, os, sys, zipfile
import xml.etree.ElementTree as E
case, step, revision, rc, folder, out, keep, main, classes = sys.argv[1:]
counts = {"reports": 0, "tests": 0, "failures": 0, "errors": 0, "skipped": 0}
failing = []
for path in sorted(glob.glob(folder + "/**/TEST-*.xml", recursive=True)):
    root = E.parse(path).getroot()
    counts["reports"] += 1
    for key in ("tests", "failures", "errors", "skipped"):
        counts[key] += int(root.get(key, 0))
    for t in root.iter("testcase"):
        if t.find("failure") is not None or t.find("error") is not None:
            failing.append(f"{t.get('classname')}.{t.get('name')}")
record = {"case": case, "step": step, "revision": revision, "buildExit": int(rc), "landedClasses": classes.split(),
          **counts, "failing": sorted(failing)}
with open(os.path.join(out, f"tests-{step}.json"), "w") as f:
    f.write(json.dumps(record, sort_keys=True) + "\n")
print(json.dumps(record, sort_keys=True))
built = None
if keep:
    prefixes = [m for m in main.split() if m]
    built = {"case": case, "step": step, "revision": revision, "jars": []}
    for jar in sorted(glob.glob(os.path.join(keep, "*.jar"))):
        data = open(jar, "rb").read()
        entry = {"name": os.path.basename(jar), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "changedClasses": {}}
        with zipfile.ZipFile(jar) as z:
            entry["members"] = {}
            for member in z.infolist():
                name = member.filename
                if name in entry["members"]:
                    sys.exit(f"ambiguous duplicate JAR entry {name!r} in {jar}")
                with z.open(member) as contents:
                    entry["members"][name] = hashlib.file_digest(contents, "sha256").hexdigest()
                stem = name[:-len(".class")] if name.endswith(".class") else None
                if stem and any(stem == p or stem.startswith(p + "$") for p in prefixes):
                    entry["changedClasses"][name] = entry["members"][name]
        built["jars"].append(entry)
    built["changedSources"] = prefixes
    with open(os.path.join(out, f"artifacts-{step}.json"), "w") as f:
        f.write(json.dumps(built, indent=1, sort_keys=True) + "\n")
    print(f"{len(built['jars'])} jar(s) kept; changed classes found: {sum(len(j['changedClasses']) for j in built['jars'])}")
if not counts["tests"] - counts["skipped"]:
    sys.exit(1)                                   # the build never ran a landed test
if step == "transplant":
    sys.exit(0 if failing else 1)                 # the landed regression must fail on the parent's code
# fix and parent: the build passed, no landed test failed, and a kept jar holds the classes of the changed sources
ok = int(rc) == 0 and not failing and bool(built and any(j["changedClasses"] for j in built["jars"]))
sys.exit(0 if ok else 1)
PY
