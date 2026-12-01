#!/usr/bin/env bash
# case_task.sh CASE STEP OUT : one step of the landed-tests task of a Spring Boot T case (request.json beside this
# file, for llm-dlc/loops/spring-boot-merged-pr-links-t01-t10-brief.md), run by its readiness operation
# (jobs/readiness.py) and by the job that consumes it. Adapted from the S batch's
# verification/merged-pr-links/s01-s50/setup-control/case_task.sh, which set up 46 of the S cases this way.
#
#   CASE  T01 ... T10, the brief's order (labels of this setup, not example ids)
#   STEP  fix         the case's jar projects and its landed test classes, at the fix. Exit 0 when Gradle exited 0,
#                     every landed class ran at least one test, and none failed.
#         parent      the same at the parent, for the landed classes the parent has (a class the landing added is
#                     not there to run). Exit 0 on the same terms.
#         transplant  the parent with the fix's changed test files laid over it: the landed regression on the
#                     parent's code. Exit 0 when its tests fail or do not compile, which is what a regression does.
#   OUT   the folder the step writes in ($ITL_READINESS_OUT): reports/STEP/**/TEST-*.xml and tests-STEP.json.
#
# The pins are given by the step (CASE_MIRROR, CASE_FIX, CASE_PARENT): each side's tree is taken from the bare mirror
# by its commit id with `git archive`, and the landed tests are the mirror's own diff of the two: every changed file
# under a project's src/test/ named *Test or *Tests (java or kotlin), *IntegrationTests left out (they start Gradle
# TestKit or a container). Test source sets that need Docker or the network (dockerTest, intTest) are not run.
# CASE_LEAVE_OUT, where a step gives it, is an extended regular expression over those paths: a landed test it matches
# is not run either, and the step says so (T10's task, by the setup record's judgment). Unset, nothing changes.
#
# The base ($T_BASE, the operation's view) is the S batch's cache laid with its scripts and its unpacked Gradle
# distributions alone. The Gradle is CASE_GRADLE where the step gives it (a pinned unpacked distribution, which may
# be a near release of the wrapper's own, as the setup record says); otherwise the one a pin's wrapper names, taken
# from the base's tools/ where it is held there, or from the pinned distribution the view holds at
# downloads/gradle-VERSION-bin.zip, unpacked in the step's scratch. Behind a door (ITL_READINESS_DOOR) Gradle is given the view's init script and is not told --offline.
# CASE_INIT_IN_HOME, where a step gives it, lays that init script in the step's Gradle home (init.d/) instead of
# naming it with -I: a Gradle before 8 does not hand a -I script to buildSrc, whose plugins then never ask the door
# (T08's task, on Gradle 7.6.1, by the setup record's judgment). Unset, nothing changes.
# CASE_BUILDSRC_CHECKS_OFF, where a step gives it, does not name buildSrc's checks with -x :buildSrc:... (a Gradle
# before 8 refuses the path: "project 'buildSrc' not found in root project") and instead lays an init script in the
# step's Gradle home (init.d/) that disables, in the buildSrc build alone, its Test and Checkstyle tasks and its
# checkFormat ones: what the -x flags leave out on Gradle 8 and later, where buildSrc is an included build. T08's task.
set -uo pipefail
c=$1 step=$2 out=$3
public=
case "$step" in
  public-parent|public-fix)
    public=$(cd "$(dirname "$0")/../../merged-pr-links/t01-t10" && pwd) || exit 2
    step=${step#public-}
    ;;
esac
base="${T_BASE:?the readiness view of the base of the case}"
: "${CASE_MIRROR:?}" "${CASE_FIX:?}" "${CASE_PARENT:?}"
jdks="$HOME/.sdkman/candidates/java"
case $c in      # the jar projects the brief's technical notes name for the case
  T01) JM="core:spring-boot" ;;
  T02) JM="core:spring-boot" ;;
  T03) JM="module:spring-boot-session" ;;
  T04) JM="module:spring-boot-micrometer-tracing-opentelemetry" ;;
  T05) JM="loader:spring-boot-jarmode-tools" ;;
  T06) JM="core:spring-boot" ;;
  T07) JM="core:spring-boot-autoconfigure core:spring-boot-docker-compose module:spring-boot-elasticsearch" ;;
  T08) JM="spring-boot-project:spring-boot-actuator-autoconfigure" ;;
  T09) JM="module:spring-boot-jms" ;;
  T10) JM="buildpack:spring-boot-buildpack-platform build-plugin:spring-boot-gradle-plugin" ;;
  *) echo "no case $c here"; exit 2 ;;
esac
mkdir -p "$out"; out=$(cd "$out" && pwd)
case $step in fix) revision=$CASE_FIX;; parent|transplant) revision=$CASE_PARENT;; *) echo "STEP is fix, parent or transplant, not $step"; exit 2;; esac
git -C "$CASE_MIRROR" cat-file -e "$revision^{commit}" || { echo "revision $revision is not in $CASE_MIRROR"; exit 2; }
work=$(mktemp -d "$out/.build-$step-XXXXXX")
trap 'rm -rf "$work"' EXIT
tree="$work/tree"; mkdir "$tree"
git -C "$CASE_MIRROR" archive "$revision" | tar -x -C "$tree" || { echo "git archive of $revision failed"; exit 2; }
landed=$(git -C "$CASE_MIRROR" diff --name-only "$CASE_PARENT" "$CASE_FIX")
if test "$step" = transplant; then
  printf '%s\n' "$landed" | grep -E '/src/(test|testFixtures)/|^([^/]+/)?[^/]+/build\.gradle$' | while read -r f; do
    if git -C "$CASE_MIRROR" cat-file -e "$CASE_FIX:$f" 2>/dev/null; then
      mkdir -p "$tree/$(dirname "$f")"; git -C "$CASE_MIRROR" show "$CASE_FIX:$f" > "$tree/$f"; echo "transplanted $f"
    else rm -f "$tree/$f"; echo "removed $f (deleted by the landing)"; fi
  done
fi
# The landed test classes, by project: PROJECT-DIR/src/test/(java|kotlin)/PACKAGE/NAME.(java|kt).
tasks="" results="" classes="" prev=""
while read -r f; do
  test -n "$f" || continue
  test -f "$tree/$f" || { echo "landed test $f is not at this pin: not run here"; continue; }
  if test -n "${CASE_LEAVE_OUT:-}" && printf '%s\n' "$f" | grep -qE "$CASE_LEAVE_OUT"; then echo "landed test $f is left out (CASE_LEAVE_OUT): not run here"; continue; fi
  project=${f%%/src/test/*}; rest=${f#*/src/test/}; rest=${rest#*/}; cl=$(echo "${rest%.*}" | tr / .)
  m=$(echo "$project" | tr / :)
  test "$m" = "$prev" || tasks="$tasks :$m:test"
  tasks="$tasks --tests $cl"; prev=$m
  results="$results $project/build/test-results/test"; classes="$classes $project/build/test-results/test|$cl"
done < <(printf '%s\n' "$landed" | grep -E '^.+/src/test/(java|kotlin)/.+Tests?\.(java|kt)$' | grep -vE 'IntegrationTests?\.(java|kt)$' | sort)
jars=""; test "$step" = transplant || for m in $JM; do jars="$jars :$m:jar"; done
v=$(sed -n 's#^distributionUrl=.*gradle-\(.*\)-bin.zip#\1#p' "$tree/gradle/wrapper/gradle-wrapper.properties")
test -n "$v" || { echo "no Gradle wrapper version at $revision"; exit 2; }
if test -n "${CASE_GRADLE:-}"; then
  # A pinned unpacked distribution the request names for the case (a tool `tree`, among the operation's reads), used
  # where the wrapper's own version is held nowhere on this machine and cannot be pinned from an allowed source.
  test -x "$CASE_GRADLE/bin/gradle" || { echo "CASE_GRADLE $CASE_GRADLE has no bin/gradle"; exit 2; }
  gradle="$CASE_GRADLE/bin/gradle"; used=$(basename "$CASE_GRADLE"); used=${used#gradle-}
  test "$used" = "$v" || echo "Gradle $used is used in place of the $v the wrapper at $revision names (the setup's judgment, recorded)"
  v=$used
elif test -x "$base/tools/gradle-$v/bin/gradle"; then gradle="$base/tools/gradle-$v/bin/gradle"
elif test -f "$base/downloads/gradle-$v-bin.zip"; then
  dist="${ITL_READINESS_SCRATCH:-$work}/gradle-dist-$v"
  test -x "$dist/gradle-$v/bin/gradle" || { rm -rf "$dist" && mkdir -p "$dist" && unzip -q "$base/downloads/gradle-$v-bin.zip" -d "$dist"; } || { echo "unzip of gradle $v failed"; exit 2; }
  gradle="$dist/gradle-$v/bin/gradle"
else echo "Gradle $v is neither in the base's tools/ nor pinned at downloads/gradle-$v-bin.zip"; exit 2; fi
case $v in 9.*) launcher=25.0.5.0+8-tem;; 7.*|8.*) launcher=17.0.21.0+9-tem;; *) launcher=8.0.512.0+9-tem;; esac
paths=""; for name in 8.0.512.0+9-tem 11.0.33.0+10-tem 17.0.21.0+9-tem 21.0.13.0+9-tem 25.0.5.0+8-tem; do paths="$paths$jdks/$name,"; done
export JAVA_HOME="$jdks/$launcher" GRADLE_USER_HOME="${ITL_READINESS_SCRATCH:-$out}/.gradle-home-$c"
mkdir -p "$GRADLE_USER_HOME"
init=${ITL_READINESS_GRADLE_INIT:-}
if test -n "${CASE_INIT_IN_HOME:-}" && test -n "$init"; then
  mkdir -p "$GRADLE_USER_HOME/init.d" && cp "$init" "$GRADLE_USER_HOME/init.d/itl-readiness.init.gradle" || { echo "could not lay the init script in $GRADLE_USER_HOME/init.d"; exit 2; }
  echo "the view's init script is laid in the Gradle home's init.d (CASE_INIT_IN_HOME), so that buildSrc reads it too"; init=
fi
skip="-x :buildSrc:test -x :buildSrc:checkstyleMain -x :buildSrc:checkstyleTest -x :buildSrc:checkFormat"
if test -n "${CASE_BUILDSRC_CHECKS_OFF:-}"; then
  mkdir -p "$GRADLE_USER_HOME/init.d" && cat > "$GRADLE_USER_HOME/init.d/itl-buildsrc-checks-off.init.gradle" <<'GR' || { echo "could not lay the buildSrc init script in $GRADLE_USER_HOME/init.d"; exit 2; }
// case_task.sh (CASE_BUILDSRC_CHECKS_OFF): in the buildSrc build alone, its tests and style checks do not run.
gradle.rootProject { p ->
  if (p.name == 'buildSrc') {
    p.tasks.configureEach { t ->
      if (t instanceof Test || t instanceof Checkstyle || t.name.startsWith('checkFormat')) { t.enabled = false }
    }
  }
}
GR
  echo "buildSrc's tests and checks are disabled by an init script in the Gradle home's init.d (CASE_BUILDSRC_CHECKS_OFF), not named with -x"; skip=
fi
cd "$tree" || exit 2
how=--offline; test -z "${ITL_READINESS_DOOR:-}" || how=
if test -n "$public"; then
  # The public callers use the same source export, wrapper, toolchains and repository view as the landed tests.
  export T_CLASSPATH_PARTS="$work/classpaths" T_JAR_PROJECTS="$JM" T_RUNTIME_PROJECTS="$T_TEST_PROJECT"
  if test "$c" = T10; then T_RUNTIME_PROJECTS+=" buildpack:spring-boot-buildpack-platform"; fi
  mkdir -p "$T_CLASSPATH_PARTS" || exit 1
  public_tasks=() parts=()
  for project in $T_JAR_PROJECTS; do
    public_tasks+=(":$project:publicCallerJar")
    parts+=("$T_CLASSPATH_PARTS/${project//:/_}.jar")
  done
  for project in $T_RUNTIME_PROJECTS; do
    public_tasks+=(":$project:publicCallerClasspath")
    parts+=("$T_CLASSPATH_PARTS/${project//:/_}.runtime")
  done
  "$gradle" $how ${init:+-I "$init"} -I "$public/classpath.gradle" \
    --no-daemon --console=plain --max-workers=4 --no-build-cache --no-scan \
    -Porg.gradle.java.installations.auto-detect=false -Porg.gradle.java.installations.auto-download=false \
    "-Porg.gradle.java.installations.paths=${paths%,}" -Pkotlin.compiler.execution.strategy=in-process \
    -Dorg.gradle.jvmargs=-Xmx3g $skip "${public_tasks[@]}" || exit 1
  awk 'NF && !seen[$0]++' "${parts[@]}" > "$work/classpath" || exit 1
  # A consumer may supply its own measurement of this same built classpath as argument four.
  python3 "${4:-$public/measure.py}" "$c" "$step" "$revision" "$work/classpath" "$out" "$tree" "$v"
  exit $?
fi
echo "case=$c step=$step revision=$revision gradle=$v launcher=$launcher door=${ITL_READINESS_DOOR:-none} phase=${ITL_READINESS_PHASE:-} tasks=$jars$tasks"
test -n "$jars$tasks" || { echo "nothing to run at this pin"; }
rc=0
if test -n "$jars$tasks"; then
  # shellcheck disable=SC2086
  "$gradle" $how ${init:+-I "$init"} -I "$base/scripts/setup-tests.init.gradle" \
    --no-daemon --console=plain --max-workers="${GRADLE_WORKERS:-4}" --no-build-cache -Dorg.gradle.caching=false --no-scan \
    -Porg.gradle.java.installations.auto-detect=false -Porg.gradle.java.installations.auto-download=false \
    "-Porg.gradle.java.installations.paths=${paths%,}" -Pkotlin.compiler.execution.strategy=in-process -Dorg.gradle.jvmargs=-Xmx3g \
    $skip --continue $jars $tasks 2>&1 | tee "$work/gradle.log"
  rc=${PIPESTATUS[0]}
fi
echo "gradle-exit=$rc"
rm -rf "$out/reports/$step"; mkdir -p "$out/reports/$step"
n=0; for r in $(echo $results | tr ' ' '\n' | sort -u); do n=$((n + 1)); test -d "$r" && mkdir -p "$out/reports/$step/$n" && cp "$r"/TEST-*.xml "$out/reports/$step/$n/" 2>/dev/null; done
python3 -I - "$c" "$step" "$revision" "$v" "$rc" "$out/tests-$step.json" $classes <<'PY'
import glob, json, sys
import xml.etree.ElementTree as E
case, step, revision, gradle, rc, target, *classes = sys.argv[1:]
rows = []
for pair in classes:
    folder, name = pair.split("|")
    row = {"class": name, "suites": 0, "tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for path in sorted(glob.glob(folder + "/TEST-*.xml")):
        root = E.parse(path).getroot()
        if root.get("name", "") == name or root.get("name", "").startswith(name + "$"):
            row["suites"] += 1
            for key in ("tests", "failures", "errors", "skipped"):
                row[key] += int(root.get(key, 0))
    rows.append(row)
record = {"case": case, "step": step, "revision": revision, "gradle": gradle, "gradleExit": int(rc), "classes": rows}
open(target, "w").write(json.dumps(record, sort_keys=True) + "\n")
print(json.dumps(record, sort_keys=True))
ran = all(r["tests"] > 0 for r in rows)
bad = sum(r["failures"] + r["errors"] for r in rows)
if step == "transplant":
    sys.exit(0 if bad else 3)             # 3: the caller decides between "does not compile" and "did not fail"
sys.exit(0 if int(rc) == 0 and ran and not bad else 1)
PY
said=$?
if test "$step" = transplant; then
  if test $said = 0; then echo TRANSPLANT-FAILS-AS-EXPECTED; exit 0; fi
  if test $rc != 0 && grep -qE 'compile(Test|TestFixtures)(Java|Kotlin) FAILED' "$work/gradle.log"; then
    grep -E '\.(java|kt):[0-9]+: error:|^e: ' "$work/gradle.log" | head -5; echo TRANSPLANT-DOES-NOT-COMPILE-AS-EXPECTED; exit 0
  fi
  echo "TRANSPLANT DID NOT FAIL (gradle-exit=$rc)"; exit 1
fi
exit $said
