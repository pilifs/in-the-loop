#!/usr/bin/env bash
# case_task.sh CASE STEP OUT : one step of the landed-tests task of a case of the java-pr-intake-2026-11-30 setup
# (request.json beside this file, for llm-dlc/loops/java-pr-intake-2026-11-30-brief.md), run by its readiness
# operation (jobs/readiness.py) and by the job that consumes it. Adapted from the java-pr-project-depth setup's
# case_task.sh (Gradle Lucene, Maven), with Kafka's two lines and Guava's layout and toolchains added.
#
#   CASE  REPO-N, a label of this setup (kafka-24425, guava-8882, ...), not an example id
#   STEP  fix         build the case's jars at the fix and run its test classes there. Exit 0 when the build exited
#                     0, the classes ran at least one test, none failed, and a kept jar holds the classes compiled from
#                     the changed production files (or, for a case that changed none, a jar of each CASE_JAR_MODULES).
#         parent      the same at the parent, with the parent's own copies of the classes where it has them.
#         transplant  the parent with the fix's changed test files laid over it: the landed regression on the
#                     parent's code. It records what happened (tests-transplant.json: `verdict` is fails, passes or
#                     does-not-build) and exits 0 whenever the tree was laid out; it is evidence, not a gate.
#   OUT   the folder the step writes in: reports/STEP/**/TEST-*.xml, tests-STEP.json, and for fix and parent
#         artifacts-STEP.json (each jar the step built, its sha256, and the sha256 of every class compiled from the
#         revision's changed production files). Jars go to CASE_JARS_TO (default OUT/artifacts/STEP).
#
# The pins come from the step (CASE_MIRROR, CASE_FIX, CASE_PARENT). Each side's tree is a repository of the step's
# own into which the pin is fetched from the bare mirror by its id, at depth 1, and checked out; HEAD is checked to be
# the pin. The mirror's upload-pack is told to serve any commit id (the pin job fetched the pins by id).
#
# Source layouts. Production files: MODULE/src/main/java (Kafka), MODULE/src/java (Lucene), MODULE/src (Guava, whose
# modules are guava, guava-testlib and their android/ copies). Test files: MODULE/src/test/java (Kafka),
# MODULE/src/test (Lucene), MODULE/test (Guava). The classes to run are, by default, the changed test files whose
# name a test runner's default includes take (Test*, *Test, *Tests, *TestCase), present at the step's pin. Settings a
# step may make (the request says which case and why):
#   CASE_TESTS=M:FQCN,...        run these classes instead (MODULE-DIR:class): a case whose landing changed no test, or
#                                whose test classes are named by the brief.
#   CASE_SKIP_TESTS=FQCN,...     leave these classes out of the default plan.
#   CASE_JAR_MODULES=M,...       modules whose jars to build and keep when the landing changed no production file.
#   CASE_PARENT_FAILURES=allowed at the parent, failing tests are recorded and do not fail the step (the landing fixed
#                                an intermittent failure of the parent's own copy of the test).
#   CASE_FLAVOR=android          Guava: build the android/ reactor (android/pom.xml), not the JRE one.
#   CASE_MAVEN_FLAGS=...         added to a Maven build's command line.
#   CASE_GRADLE_TMPDIR=project   make the tree's .gradle/tmp and give Gradle -Djava.io.tmpdir there, as Lucene's gradlew
#                                does (LUCENE-9471).
#
# Behind a door (ITL_READINESS_DOOR) Maven reads the settings.xml the door laid in the step's home, and Gradle is given
# the view's init script and is not told --offline. With neither, the build is told --offline. The Gradle distribution
# is the one the pin's wrapper names (bin or all), which the view holds at downloads/gradle-VERSION-TYPE.zip (a pinned
# input), unpacked in the step's scratch; Gradle's user home is the step's own and emptied at the start of each run.
# Guava's POMs select a JDK toolchain of version 27 (maven-toolchains-plugin, and org.mvnsearch's toolchains-maven-plugin,
# which downloads one it does not find) and run Surefire on the toolchain of ${surefire.toolchain.version}: the step
# writes a toolchains.xml (given to Maven and laid in the step's home) naming this machine's JDKs, with JDK 25 also
# offered as the version 27 the POM asks for (the setup record's judgment calls say why).
set -uo pipefail
c=$1 step=$2 out=$3
: "${CASE_MIRROR:?}" "${CASE_FIX:?}" "${CASE_PARENT:?}"
view="${JPI_VIEW:-${ITL_READINESS_VIEW:-}}"
jdks="$HOME/.sdkman/candidates/java"
J11="$jdks/11.0.33.0+10-tem" J17="$jdks/17.0.21.0+9-tem" J21="$jdks/21.0.13.0+9-tem" J25="$jdks/25.0.5.0+8-tem"
MVN="$HOME/.sdkman/candidates/maven/3.10.0/bin/mvn"
repo=${c%-*}
# The build of each repository: its tool and the JDK Maven or the Gradle launcher runs on.
case $repo in
  kafka) tool=gradle jdk=$J17
         MAIN='^(.+)/src/main/java/(.+)\.java$' TESTS='^(.+)/src/test/java/(.+)\.java$' ;;
  lucene) tool=gradle jdk=$J25
         MAIN='^(.+)/src/java/(.+)\.java$' TESTS='^(.+)/src/test/(.+)\.java$' ;;
  guava) tool=maven jdk=$J25
         MAIN='^((?:android/)?guava(?:-testlib)?)/src/(.+)\.java$' TESTS='^((?:android/)?guava-(?:tests|testlib))/test/(.+)\.java$' ;;
  *) echo "no repository $repo here (case $c)"; exit 2 ;;
esac
mkdir -p "$out"; out=$(cd "$out" && pwd)
case $step in fix) side=fix revision=$CASE_FIX;; parent|transplant) side=parent revision=$CASE_PARENT;; *) echo "STEP is fix, parent or transplant, not $step"; exit 2;; esac
git -C "$CASE_MIRROR" cat-file -e "$revision^{commit}" || { echo "revision $revision is not in $CASE_MIRROR"; exit 2; }
work=$(mktemp -d "${ITL_READINESS_SCRATCH:-$out}/.build-$c-$step-XXXXXX")
trap 'rm -rf "$work"' EXIT
tree="$work/tree"
if ! { git -c init.defaultBranch=pin init -q "$tree" \
  && git -C "$tree" fetch -q --no-tags --depth=1 --upload-pack="git -c uploadpack.allowAnySHA1InWant=true upload-pack" "$CASE_MIRROR" "$revision" \
  && git -C "$tree" -c advice.detachedHead=false checkout -q --detach FETCH_HEAD; }; then
  echo "checkout of $revision failed; in the mirror it is a $(git -C "$CASE_MIRROR" cat-file -t "$revision" 2>&1)"
  exit 2
fi
test "$(git -C "$tree" rev-parse HEAD)" = "$revision" || { echo "HEAD is not $revision"; exit 2; }
changed=$(git -C "$CASE_MIRROR" diff --no-renames --name-only "$CASE_PARENT" "$CASE_FIX")
if test "$step" = transplant; then
  printf '%s\n' "$changed" | python3 -I -c 'import re,sys; [print(l.strip()) for l in sys.stdin if re.match(sys.argv[1], l.strip())]' "$TESTS" | while read -r f; do
    if git -C "$CASE_MIRROR" cat-file -e "$CASE_FIX:$f" 2>/dev/null; then
      mkdir -p "$tree/$(dirname "$f")"; git -C "$CASE_MIRROR" show "$CASE_FIX:$f" > "$tree/$f"; echo "transplanted $f"
    else rm -f "$tree/$f"; echo "removed $f (deleted by the landing)"; fi
  done
fi
# The classes to run, as lines MODULE-DIR<TAB>FQCN, the main modules, and the changed main classes.
eval "$(python3 -I - "$tree" "$changed" "$MAIN" "$TESTS" "${CASE_TESTS:-}" "${CASE_SKIP_TESTS:-}" "${CASE_JAR_MODULES:-}" <<'PY'
import os, re, shlex, sys
tree, changed, main, tests, explicit, skip, jar_modules = sys.argv[1:]
changed = [f for f in changed.split("\n") if f]
MAIN, TESTS = re.compile(main), re.compile(tests)
NAME = re.compile(r"^(Test\w*|\w*Tests?|\w*TestCase)$")
plan = []
if explicit:
    for item in explicit.split(","):
        module, fqcn = item.split(":")
        plan.append((module, fqcn))
else:
    for f in changed:
        m = TESTS.match(f)
        if m and NAME.match(m.group(2).rsplit("/", 1)[-1]) and os.path.isfile(os.path.join(tree, f)):
            plan.append((m.group(1), m.group(2).replace("/", ".")))
skipped = set(s for s in skip.split(",") if s)
plan = [(m, k) for m, k in plan if k not in skipped]
mains = [MAIN.match(f) for f in changed]
modules = sorted({m.group(1) for m in mains if m})
classes = [m.group(2) for m in mains if m]
print("plan=" + shlex.quote("\n".join(f"{m}\t{k}" for m, k in plan)))
print("main_modules=" + shlex.quote(" ".join(modules)))
print("main_classes=" + shlex.quote(" ".join(classes)))
print("jar_modules=" + shlex.quote(" ".join(modules) if modules else " ".join(j for j in jar_modules.split(",") if j)))
print("skipped=" + shlex.quote(" ".join(sorted(skipped))))
PY
)" || { echo "the plan could not be made"; exit 2; }
# Guava: the flavor's reactor, and the modules relative to it.
base=.
if test "$repo" = guava; then
  if test "${CASE_FLAVOR:-}" = android; then
    base=android
    keep_flavor() { for m in "$@"; do case $m in android/*) echo "${m#android/}";; esac; done; }
  else
    keep_flavor() { for m in "$@"; do case $m in android/*) ;; *) echo "$m";; esac; done; }
  fi
  jar_modules=$(keep_flavor $jar_modules | tr '\n' ' ')
  main_modules=$(keep_flavor $main_modules | tr '\n' ' ')
  plan=$(printf '%s\n' "$plan" | while IFS=$'\t' read -r m k; do test -n "$m" || continue; r=$(keep_flavor "$m"); test -n "$r" && printf '%s\t%s\n' "$r" "$k"; done)
fi
test_modules=$(printf '%s\n' "$plan" | cut -f1 | sed '/^$/d' | sort -u)
echo "case=$c step=$step revision=$revision tool=$tool base=$base door=${ITL_READINESS_DOOR:-none} phase=${ITL_READINESS_PHASE:-}"
echo "main modules: $main_modules; jar modules: $jar_modules"
echo "test classes at this pin: $(printf '%s\n' "$plan" | cut -f2 | tr '\n' ' ')"
test -z "$skipped" || echo "left out (the request says why): $skipped"
if test "$step" = parent && test "${CASE_PARENT_FAILURES:-}" = allowed; then echo "CASE_PARENT_FAILURES=allowed: the parent's failing tests are recorded, not a failure of the step"; fi
cd "$tree/$base" || exit 2
if test -n "${CASE_CALLER_RUNTIME:-}"; then
  # Only the public caller's runtime is requested. Its upstream test task has a separate receipt.
  setup_scripts="$OLDPWD/verification/setups/java-pr-intake-2026-11-30"
  export INTAKE_TREE="$tree" INTAKE_ORDER="$work/runtime-order.json"
fi
rc=0
case $tool in
  maven)
    how=-o; test -z "${ITL_READINESS_DOOR:-}" || how=
    ignore=; test "$step" = transplant && ignore="-Dmaven.test.failure.ignore=true"
    test "$step" = parent && test "${CASE_PARENT_FAILURES:-}" = allowed && ignore="-Dmaven.test.failure.ignore=true"
    modules=$(printf '%s\n' $jar_modules $test_modules | grep -v '^\.$' | sort -u | paste -sd, -)
    pl=; test -n "$modules" && pl="-pl $modules -am"
    tests=$(printf '%s\n' "$plan" | cut -f2 | sed '/^$/d' | while read -r k; do printf '%s,%s$*,' "$k" "$k"; done | sed 's/,$//')
    if test -n "$tests"; then sel="-Dtest=$tests -Dsurefire.failIfNoSpecifiedTests=false"; else sel="-DskipTests"; fi
    chains=
    if test "$repo" = guava; then
      chains="$work/toolchains.xml"
      { echo '<?xml version="1.0" encoding="UTF-8"?><toolchains>'
        for pair in "27:$J25" "25:$J25" "21:$J21" "17:$J17" "11:$J11"; do
          echo "<toolchain><type>jdk</type><provides><version>${pair%%:*}</version><vendor>temurin</vendor></provides><configuration><jdkHome>${pair#*:}</jdkHome></configuration></toolchain>"
        done; echo '</toolchains>'; } > "$chains"
      mkdir -p "$HOME/.m2" && cp "$chains" "$HOME/.m2/toolchains.xml"
      chains="--global-toolchains $chains --toolchains $chains"
    fi
    set -f   # the -Dtest patterns hold * and $ for nested classes: not for the shell to expand
    if test -n "${CASE_CALLER_RUNTIME:-}"; then pl="-pl $CASE_CALLER_RUNTIME -am"; sel=-DskipTests; fi
    JAVA_HOME=$jdk PATH="$jdk/bin:$PATH" MAVEN_OPTS="-Xmx2g" "$MVN" -B -e --no-transfer-progress $how $ignore $pl $chains \
      -Drat.skip=true -Dcheckstyle.skip=true -Dspotbugs.skip=true -Dpmd.skip=true -Dcpd.skip=true -Djapicmp.skip=true \
      -Dmaven.javadoc.skip=true -Djacoco.skip=true -Danimal.sniffer.skip=true -Dcyclonedx.skip=true -Dspdx.skip=true \
      -Denforcer.skip=true -Dspotless.check.skip=true -Dspotless.apply.skip=true -Drevapi.skip=true -Dlicense.skip=true \
      -Dforbiddenapis.skip=true -Dbnd.baseline.skip=true -Dgpg.skip=true -Dmaven.source.skip=true -Dsortpom.skip=true -Dimpsort.skip=true \
      ${CASE_MAVEN_FLAGS:-} $sel package
    rc=$?; set +f
    jar_dir=target ;;
  gradle)
    props=gradle/wrapper/gradle-wrapper.properties
    v=$(sed -n 's#^distributionUrl=.*gradle-\(.*\)-\(bin\|all\)\.zip#\1#p' "$props")
    type=$(sed -n 's#^distributionUrl=.*gradle-.*-\(bin\|all\)\.zip#\1#p' "$props")
    test -n "$v" || { echo "no Gradle wrapper version at $revision"; exit 2; }
    zip="$view/downloads/gradle-$v-$type.zip"
    test -f "$zip" || { echo "Gradle $v is not pinned at downloads/gradle-$v-$type.zip in the view ($view)"; exit 2; }
    dist="${ITL_READINESS_SCRATCH:-$work}/gradle-dist-$v-$type"
    test -x "$dist/gradle-$v/bin/gradle" || { rm -rf "$dist" && mkdir -p "$dist" && unzip -q "$zip" -d "$dist"; } || { echo "unzip of gradle $v failed"; exit 2; }
    export GRADLE_USER_HOME="${ITL_READINESS_SCRATCH:-$work}/gradle-home-$c-$step"
    rm -rf "$GRADLE_USER_HOME"; mkdir -p "$GRADLE_USER_HOME"
    export JDK17=$J17 JDK21=$J21 JDK25=$J25 JAVA21_HOME=$J21 JAVA25_HOME=$J25
    gen=build-tools/build-infra/src/main/java/org/apache/lucene/gradle/GradlePropertiesGenerator.java
    if test "$repo" = lucene && test ! -e gradle.properties && test -f "$gen"; then
      "$jdk/bin/java" "$gen" gradle/template.gradle.properties gradle.properties || { echo "Lucene's gradle.properties generator failed"; exit 2; }
    fi
    if test "${CASE_GRADLE_TMPDIR:-}" = project; then
      mkdir -p "$tree/.gradle/tmp"; export GRADLE_OPTS="${GRADLE_OPTS:-} -Djava.io.tmpdir=$tree/.gradle/tmp"
    fi
    extra=
    # Kafka: one test JVM and two Scala compiler threads, so that the build keeps to the task's memory (the
    # daemon's -Xmx4g from gradle.properties, and a test JVM of 3g).
    test "$repo" = kafka && extra="-PmaxParallelForks=1 -PmaxScalacThreads=2"
    how=--offline; test -z "${ITL_READINESS_DOOR:-}" || how=
    test -z "${ITL_READINESS_GRADLE_INIT:-}" || how=
    tasks=""; prev=""
    while IFS=$'\t' read -r m k; do
      test -n "$m" || continue
      p=":$(echo "$m" | tr / :)"
      test "$p" = "$prev" || tasks="$tasks $p:test"; prev=$p
      tasks="$tasks --tests $k"
    done < <(printf '%s\n' "$plan" | sort)
    test "$step" = transplant || for m in $jar_modules; do tasks="$tasks :$(echo "$m" | tr / :):jar"; done
    ignore=; test "$step" = transplant && ignore="--continue"
    test "$step" = parent && test "${CASE_PARENT_FAILURES:-}" = allowed && ignore="--continue"
    if test -n "${CASE_CALLER_RUNTIME:-}"; then
      tasks=":${CASE_CALLER_RUNTIME}:itlIntakeRuntime"
      extra="$extra -I $setup_scripts/runtime.gradle"
    fi
    JAVA_HOME=$jdk "$dist/gradle-$v/bin/gradle" $how ${ITL_READINESS_GRADLE_INIT:+-I "$ITL_READINESS_GRADLE_INIT"} \
      --no-daemon --console=plain --max-workers=4 --no-build-cache -Dorg.gradle.caching=false --no-configuration-cache --no-scan \
      -Pkotlin.compiler.execution.strategy=in-process \
      -Porg.gradle.java.installations.auto-detect=false -Porg.gradle.java.installations.auto-download=false \
      "-Porg.gradle.java.installations.paths=$J17,$J21,$J25" "-Dmaven.repo.local=$work/mavenlocal-empty" \
      $extra $ignore $tasks
    rc=$?
    jar_dir=build/libs ;;
esac
echo "build-exit=$rc"
if test -n "${CASE_CALLER_RUNTIME:-}"; then
  test "$rc" = 0 || exit "$rc"
  python3 "$setup_scripts/export_runtime.py" "$c" "$side" "$revision" "$tree" "$out" "$INTAKE_ORDER"
  exit $?
fi
cd "$tree" || exit 2
rm -rf "$out/reports/$step"; mkdir -p "$out/reports/$step"
find . -path '*/node_modules' -prune -o \( -path '*/target/surefire-reports/TEST-*.xml' -o -path '*/build/test-results/test/TEST-*.xml' \) -print 2>/dev/null | while read -r r; do
  d="$out/reports/$step/$(dirname "${r#./}" | tr / _)"; mkdir -p "$d"; cp "$r" "$d/"
done
keep=""
if test "$step" != transplant; then
  keep="${CASE_JARS_TO:-$out/artifacts}/$step"; rm -rf "$keep"; mkdir -p "$keep"
  for m in $jar_modules; do
    for j in "$base/$m/$jar_dir"/*.jar; do
      case $j in *-sources.jar|*-javadoc.jar|*-tests.jar|*-test.jar|*-test-sources.jar|*-test-fixtures.jar|*/original-*) continue;; esac
      test -f "$j" && cp "$j" "$keep/"
    done
  done
fi
allowed=; test "$step" = parent && test "${CASE_PARENT_FAILURES:-}" = allowed && allowed=1
python3 -I - "$c" "$step" "$revision" "$rc" "$out/reports/$step" "$out" "$keep" "$main_classes" "$plan" "$allowed" <<'PY'
import glob, hashlib, json, os, sys, zipfile
import xml.etree.ElementTree as E
case, step, revision, rc, folder, out, keep, main, plan, allowed = sys.argv[1:]
classes = [line.split("\t")[1] for line in plan.split("\n") if "\t" in line]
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
ran = counts["tests"] - counts["skipped"]
record = {"case": case, "step": step, "revision": revision, "buildExit": int(rc), "testClasses": classes, **counts,
          "failing": sorted(failing), "failuresAllowed": bool(allowed)}
if step == "transplant":
    record["verdict"] = "fails" if failing else ("passes" if ran and int(rc) == 0 else "does-not-build")
with open(os.path.join(out, f"tests-{step}.json"), "w") as f:
    f.write(json.dumps(record, sort_keys=True) + "\n")
print(json.dumps(record, sort_keys=True))
built = None
prefixes = [m for m in main.split() if m]
if keep:
    built = {"case": case, "step": step, "revision": revision, "jars": [], "changedSources": prefixes}
    for jar in sorted(glob.glob(os.path.join(keep, "*.jar"))):
        data = open(jar, "rb").read()
        entry = {"name": os.path.basename(jar), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "changedClasses": {}}
        with zipfile.ZipFile(jar) as z:
            for name in sorted(z.namelist()):
                stem = name[:-len(".class")] if name.endswith(".class") else None
                if stem and any(stem == p or stem.startswith(p + "$") for p in prefixes):
                    entry["changedClasses"][name] = hashlib.sha256(z.read(name)).hexdigest()
        built["jars"].append(entry)
    with open(os.path.join(out, f"artifacts-{step}.json"), "w") as f:
        f.write(json.dumps(built, indent=1, sort_keys=True) + "\n")
    print(f"{len(built['jars'])} jar(s) kept; changed classes found: {sum(len(j['changedClasses']) for j in built['jars'])}")
if step == "transplant":
    sys.exit(0)                                   # evidence, not a gate: the verdict says what happened
if classes and not ran:
    sys.exit(1)                                   # classes were asked for and the build ran none
if allowed:
    ok = bool(built and built["jars"]) and (int(rc) == 0 or bool(ran))
else:
    ok = int(rc) == 0 and not failing and bool(built and built["jars"])
if ok and prefixes:
    # the changed production classes that exist at this pin must be in a kept jar (at least one of them)
    ok = any(j["changedClasses"] for j in built["jars"])
sys.exit(0 if ok else 1)
PY
