#!/usr/bin/env bash
# case_task.sh CASE STEP OUT : one step of a landed-tests task of the preservation-and-unexamined-bytecode setup
# (request.json beside this file), run by a readiness operation (jobs/readiness.py) and by the job that consumes it.
#
#   CASE  538 | 539 | 551 | 451 | 457   (the example the case is; its pins are those of its comparison.json)
#   STEP  fix     the fix's own tests at the fix. Exit 0 when the build ran the landed tests and none failed.
#         parent  the fix's changed test files laid over the parent (the landed regression on the parent's code).
#                 Exit 0 when the build reached the tests and left reports: the failures expected there are named in
#                 the task's `tests.failing`, and the receipt holds them to that, so this step does not judge them.
#   OUT   the folder the step writes in ($ITL_READINESS_OUT): reports/STEP/**/TEST-*.xml and tests-STEP.json.
#
# The tree of each side is taken from the bare mirror by its commit id (CASE_MIRROR, CASE_FIX, CASE_PARENT, given by
# the step), with `git archive`, into a folder of the step's own; nothing of the earlier campaigns' worktrees, logs or
# builds is read. The base (PRESERVATION_BASE, the operation's view) is the earlier campaign's cache, laid without
# those: its Maven or Gradle cache, which the door serves as held, and its unpacked tools.
#
# Behind a door (ITL_READINESS_DOOR) Maven reads the settings.xml the door laid in the step's home, and Gradle is
# given the view's init script and is not told --offline. Without one (551, Ant) nothing is resolved.
set -uo pipefail
c=$1 step=$2 out=$3
base="${PRESERVATION_BASE:?the readiness view of the base of the case}"
: "${CASE_MIRROR:?}" "${CASE_FIX:?}" "${CASE_PARENT:?}"
jdks="$HOME/.sdkman/candidates/java"
J8="$jdks/8.0.512.0+9-tem" J11="$jdks/11.0.33.0+10-tem" J17="$jdks/17.0.21.0+9-tem" J21="$jdks/21.0.13.0+9-tem" J25="$jdks/25.0.5.0+8-tem"
MVN="$HOME/.sdkman/candidates/maven/3.10.0/bin/mvn"
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$out"; out=$(cd "$out" && pwd)
case $step in fix) revision=$CASE_FIX;; parent) revision=$CASE_PARENT;; *) echo "STEP is fix or parent, not $step"; exit 2;; esac
git -C "$CASE_MIRROR" cat-file -e "$revision^{commit}" || { echo "revision $revision is not in $CASE_MIRROR"; exit 2; }
work=$(mktemp -d "$out/.build-$step-XXXXXX")
trap 'rm -rf "$work"' EXIT
tree="$work/tree"; mkdir "$tree"
git -C "$CASE_MIRROR" archive "$revision" | tar -x -C "$tree" || { echo "git archive of $revision failed"; exit 2; }
if test "$step" = parent; then
  # The landed regression: every test file the landing changed, as the fix has it, over the parent's tree.
  git -C "$CASE_MIRROR" diff --name-only "$CASE_PARENT" "$CASE_FIX" | grep -E '(^|/)(src/)?test/' | while read -r f; do
    if git -C "$CASE_MIRROR" cat-file -e "$CASE_FIX:$f" 2>/dev/null; then
      mkdir -p "$tree/$(dirname "$f")"; git -C "$CASE_MIRROR" show "$CASE_FIX:$f" > "$tree/$f"; echo "transplanted $f"
    else rm -f "$tree/$f"; echo "removed $f (deleted by the landing)"; fi
  done
fi
# Maven's toolchains, for a build that asks for one; the JDKs are the sdkman Temurins the request pins.
cat > "$work/toolchains.xml" <<EOF
<toolchains>
$(for v in "8 $J8" "11 $J11" "17 $J17" "21 $J21" "25 $J25"; do set -- $v; echo "  <toolchain><type>jdk</type><provides><version>$1</version></provides><configuration><jdkHome>$2</jdkHome></configuration></toolchain>"; done)
</toolchains>
EOF
how=--offline; test -z "${ITL_READINESS_DOOR:-}" || how=
echo "case=$c step=$step revision=$revision door=${ITL_READINESS_DOOR:-none} phase=${ITL_READINESS_PHASE:-}"
ignore=""; test "$step" = parent && ignore="-Dmaven.test.failure.ignore=true"
mvn_() { JAVA_HOME=$J17 PATH="$J17/bin:$PATH" MAVEN_OPTS=-Xmx1g "$MVN" -B -e -t "$work/toolchains.xml" ${how:+-o} "$@"; }
gradle_() {   # gradle_ VERSION LAUNCHER-JDK ARGS...
  local v=$1 launcher=$2; shift 2
  export GRADLE_USER_HOME="${ITL_READINESS_SCRATCH:-$work}/.gradle-home-$c"
  mkdir -p "$GRADLE_USER_HOME"
  test ! -d "$base/gradle-home/caches/modules-2" || export GRADLE_RO_DEP_CACHE="$base/gradle-home/caches"
  JAVA_HOME=$launcher "$base/tools/gradle-$v/bin/gradle" $how ${ITL_READINESS_GRADLE_INIT:+-I "$ITL_READINESS_GRADLE_INIT"} \
    --no-daemon --console=plain --max-workers=4 --no-build-cache -Dorg.gradle.caching=false --no-scan \
    -Porg.gradle.java.installations.auto-detect=false -Porg.gradle.java.installations.auto-download=false \
    "-Porg.gradle.java.installations.paths=$J17,$J25" -Pkotlin.compiler.execution.strategy=in-process \
    "-Dmaven.repo.local=$work/mavenlocal-empty" "$@"
}
cd "$tree" || exit 2
case $c in
  538)  # eclipse-collections #1786: the code generator first (a reactor plugin, as upstream CI installs it), then the
        # map and bimap tests of both test modules, the set the R01 setup ran (120,694 tests at each pin).
    mvn_ -Denforcer.skip=true -DskipTests -pl eclipse-collections-code-generator,eclipse-collections-code-generator-maven-plugin install \
      && mvn_ $ignore -pl unit-tests,unit-tests-java8 -am -Dsurefire.failIfNoSpecifiedTests=false \
           '-Dtest=org/eclipse/collections/impl/map/**/*Test,org/eclipse/collections/impl/bimap/**/*Test,org/eclipse/collections/test/map/**/*Test,org/eclipse/collections/test/bimap/**/*Test' test
    rc=$?; results=$(find . -path '*/target/surefire-reports' -type d) ;;
  539)  # commons-collections #688: the landed class.
    mvn_ $ignore -Drat.skip -Dsurefire.failIfNoSpecifiedTests=false -Dtest=IndexedCollectionTest test
    rc=$?; results=$(find . -path '*/target/surefire-reports' -type d) ;;
  551)  # fastutil #384: the C-preprocessed sources, Ant's compile on JDK 17 (javac release 8), then the landed JUnit 4
        # class with Ant's junit task, which writes a JUnit XML report (junit-one.xml beside this file).
    export JAVA_HOME=$J17 PATH="$J17/bin:$PATH"
    ant="$base/tools/apache-ant-1.10.15/bin/ant"
    make -j4 sources > "$work/make.log" 2>&1 || { tail -20 "$work/make.log"; echo "make sources FAILED"; exit 1; }
    "$ant" compile compile-tests && "$ant" -f "$here/junit-one.xml" -Dbasedir="$tree" -Dreports="$tree/setup-reports" \
      -Dtest=it.unimi.dsi.fastutil.io.FastByteArrayOutputStreamTest
    rc=$?; results="setup-reports" ;;
  451)  # libgdx #7278: Gradle 8.4 on JDK 17, `:gdx` alone (configure on demand: the Android backend is not set up).
    gradle_ 8.4 "$J17" --configure-on-demand --continue :gdx:jar :gdx:test --tests com.badlogic.gdx.math.IntersectorTest
    rc=$?; results="gdx/build/test-results/test" ;;
  457)  # spring-framework #37322: Gradle 9.8.0 on JDK 25, toolchains 17 and 25, spring-jdbc's landed class.
    gradle_ 9.8.0 "$J25" --continue :spring-jdbc:jar :spring-jdbc:test \
      --tests org.springframework.jdbc.support.incrementer.DataFieldMaxValueIncrementerTests
    rc=$?; results="spring-jdbc/build/test-results/test" ;;
  *) echo "no case $c here"; exit 2 ;;
esac
echo "build-exit=$rc"
rm -rf "$out/reports/$step"; mkdir -p "$out/reports/$step"
n=0; for r in $results; do n=$((n + 1)); test -d "$r" && mkdir -p "$out/reports/$step/$n" && cp "$r"/TEST-*.xml "$out/reports/$step/$n/" 2>/dev/null; done
python3 -I - "$c" "$step" "$revision" "$rc" "$out/reports/$step" "$out/tests-$step.json" <<'PY'
import glob, json, sys
import xml.etree.ElementTree as E
case, step, revision, rc, folder, target = sys.argv[1:]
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
record = {"case": case, "step": step, "revision": revision, "buildExit": int(rc), **counts, "failing": sorted(failing)}
open(target, "w").write(json.dumps(record, sort_keys=True) + "\n")
print(json.dumps(record, sort_keys=True))
if not counts["tests"]:
    sys.exit(1)                                   # the build never reached the landed tests
if step == "fix":
    sys.exit(0 if int(rc) == 0 and not failing else 1)
sys.exit(0)                                       # the parent: the receipt holds the failures to the task's `tests.failing`
PY
