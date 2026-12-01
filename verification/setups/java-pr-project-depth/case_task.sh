#!/usr/bin/env bash
# case_task.sh CASE STEP OUT : one step of the landed-tests task of a case of the java-pr-project-depth setup
# (request.json beside this file, for llm-dlc/loops/java-pr-project-depth-brief.md), run by its readiness operation
# (jobs/readiness.py) and by the job that consumes it. Adapted from the java-pr-fast-follow setup's case_task.sh,
# which 47 of 47 tasks passed at tests-run (Maven Commons IO and Jackson, Gradle Spring), with Lucene's layout added.
#
#   CASE  REPO-N, a label of this setup (commons-io-874, lucene-16382, ...), not an example id
#   STEP  fix         build the case's jars at the fix and run the landed test classes there. Exit 0 when the build
#                     exited 0, the landed classes ran at least one test, none failed, and a kept jar holds the
#                     classes compiled from the changed production files.
#         parent      the same at the parent, with the parent's own copies of the landed classes where it has them
#                     (a class the landing added is not there to run; with none, the step builds the jars alone).
#         transplant  the parent with the fix's changed test files laid over it: the landed regression on the
#                     parent's code. It records what happened (tests-transplant.json: `verdict` is fails, passes
#                     or does-not-build) and exits 0 whenever the tree was laid out; it is evidence, not a gate.
#   OUT   the folder the step writes in: reports/STEP/**/TEST-*.xml, tests-STEP.json, and for fix and parent
#         artifacts-STEP.json (each jar the step built, its sha256, and the sha256 of every class compiled from the
#         revision's changed production files) and, for Maven builds, classpath-STEP/MODULE.txt (the module's
#         runtime class path, with the local repository written as $M2). Jars go to CASE_JARS_TO (default
#         OUT/artifacts/STEP).
#
# The pins come from the step (CASE_MIRROR, CASE_FIX, CASE_PARENT). Each side's tree is a repository of the step's
# own into which the pin is fetched from the bare mirror by its id, at depth 1, and checked out; HEAD is checked to
# be the pin. The mirror's upload-pack is told to serve any commit id, since most pins are reachable from no branch
# or tag there (the pin job fetched them by id).
#
# Source layouts. Production files are under MODULE/src/main/java (Maven, Spring) or MODULE/src/java (Lucene), test
# files under MODULE/src/test/java or MODULE/src/test (Lucene). The landed test classes are the mirror's own diff of
# the two pins: every changed test file whose name Surefire's default includes would take (Test*, *Test, *Tests,
# *TestCase). A landed class that is abstract is run through its concrete subclasses in the same test tree (found by
# `extends`, transitively), since an abstract class runs nothing by itself.
#
# Behind a door (ITL_READINESS_DOOR) Maven reads the settings.xml the door laid in the step's home, and Gradle is
# given the view's init script and is not told --offline. With neither, the build is told --offline. The Gradle
# distribution is the one the pin's wrapper names, which the view holds at downloads/gradle-VERSION-bin.zip (a
# pinned input), unpacked in the step's scratch. Gradle's user home is the step's own and is emptied at the start of
# each run (a home kept between a resolution's rounds remembers a miss, and Gradle then never asks the door again).
# Lucene's gradlew writes gradle.properties from gradle/template.gradle.properties before its first build; the step
# calls Gradle itself, so it runs the same generator the same way when the file is absent. CASE_MAVEN_FLAGS, when the
# step sets it, is added to a Maven build's command line (the request says which case and why).
#
# Two more settings a step may make (the request says which case and why):
#   CASE_GRADLE_TMPDIR=project  make the tree's .gradle/tmp and give Gradle -Djava.io.tmpdir there, as Lucene's gradlew
#                               does (LUCENE-9471): Lucene's build service lists that folder when the build ends and fails
#                               the build when it is not there.
#   CASE_PARENT_TESTS=none      at the parent, run no landed class: the parent's copy of the landed test runs nothing as
#                               the landing meant (it holds no runnable test there, or is a dormant class the landing
#                               renamed and repaired), so the parent step builds the jars alone, as it does where the
#                               landing added its classes. The transplant step still runs the fix's tests on the parent.
set -uo pipefail
c=$1 step=$2 out=$3
if test -n "${CASE_CAPTURE_RUNTIME:-}"; then
  runtime_tools=$(cd "$(dirname "$0")/../../experiments/java-pr-project-depth" && pwd) || exit 2
fi
: "${CASE_MIRROR:?}" "${CASE_FIX:?}" "${CASE_PARENT:?}"
view="${JPPD_VIEW:-${ITL_READINESS_VIEW:-}}"
jdks="$HOME/.sdkman/candidates/java"
J11="$jdks/11.0.33.0+10-tem" J17="$jdks/17.0.21.0+9-tem" J21="$jdks/21.0.13.0+9-tem" J25="$jdks/25.0.5.0+8-tem"
MVN="$HOME/.sdkman/candidates/maven/3.10.0/bin/mvn"
repo=${c%-*}
# The build of each repository: its tool and the JDK Maven or the Gradle launcher runs on (the setup record's
# judgment calls say why each).
case $repo in
  commons-io|jackson-core|jackson-databind|avro|logging-log4j2) tool=maven jdk=$J21 ;;
  spring-framework|lucene) tool=gradle jdk=$J25 ;;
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
  echo "checkout of $revision failed; in the mirror it is a $(git -C "$CASE_MIRROR" cat-file -t "$revision" 2>&1) with tree $(git -C "$CASE_MIRROR" rev-parse "$revision^{tree}" 2>&1)"
  exit 2
fi
test "$(git -C "$tree" rev-parse HEAD)" = "$revision" || { echo "HEAD is not $revision"; exit 2; }
changed=$(git -C "$CASE_MIRROR" diff --no-renames --name-only "$CASE_PARENT" "$CASE_FIX")
if test "$step" = transplant; then
  printf '%s\n' "$changed" | grep -E '(^|/)src/test/' | while read -r f; do
    if git -C "$CASE_MIRROR" cat-file -e "$CASE_FIX:$f" 2>/dev/null; then
      mkdir -p "$tree/$(dirname "$f")"; git -C "$CASE_MIRROR" show "$CASE_FIX:$f" > "$tree/$f"; echo "transplanted $f"
    else rm -f "$tree/$f"; echo "removed $f (deleted by the landing)"; fi
  done
fi
# The classes to run, as lines MODULE-DIR<TAB>FQCN (MODULE-DIR is . for the root); the main modules and classes.
plan=$(python3 -I - "$tree" "$changed" <<'PY'
import os, re, sys
tree, changed = sys.argv[1], sys.argv[2].split("\n")
TEST = re.compile(r"^(?:(.*)/)?src/test/(?:java/)?(.+)\.java$")
NAME = re.compile(r"^(Test\w*|\w*Tests?|\w*TestCase)$")
def split(path):
    m = TEST.match(path)
    return ((m.group(1) or "."), m.group(2).replace("/", ".")) if m else (None, None)
landed = [f for f in changed if split(f)[0] and NAME.match(split(f)[1].rsplit(".", 1)[-1]) and os.path.isfile(os.path.join(tree, f))]
def abstract(path, simple):
    text = open(path, errors="replace").read()
    return re.search(r"\babstract\s+(?:static\s+)?class\s+" + re.escape(simple) + r"\b", text) is not None
run, seen = [], set()
for f in landed:
    module, fqcn = split(f)
    simple = fqcn.rsplit(".", 1)[-1]
    if not abstract(os.path.join(tree, f), simple):
        run.append((module, fqcn)); continue
    # an abstract landed class: its concrete subclasses in the same module's test tree, transitively
    root = os.path.join(tree, f[: len(f) - len(fqcn.replace(".", "/") + ".java")].rstrip("/"))
    files = []
    for d, _, names in os.walk(root):
        files += [os.path.join(d, n) for n in names if n.endswith(".java")]
    texts = {p: open(p, errors="replace").read() for p in files}
    frontier, parents = [simple], {simple}
    while frontier:
        name = frontier.pop()
        for p, text in texts.items():
            child = os.path.basename(p)[:-5]
            if child in parents or not re.search(r"\bextends\s+(?:[\w.]+\.)?" + re.escape(name) + r"\b", text):
                continue
            parents.add(child); frontier.append(child)
            if not abstract(p, child):
                run.append((module, os.path.relpath(p, root)[:-5].replace(os.sep, ".")))
    print(f"# {fqcn} is abstract: run through its concrete subclasses", file=sys.stderr)
for module, fqcn in run:
    if (module, fqcn) not in seen:
        seen.add((module, fqcn)); print(f"{module}\t{fqcn}")
PY
)
if test "$step" = parent && test "${CASE_PARENT_TESTS:-}" = none; then
  echo "CASE_PARENT_TESTS=none: the parent's copies of the landed classes are not run (the request says why): $(printf '%s\n' "$plan" | cut -f2 | tr '\n' ' ')"
  plan=""
fi
MAIN='(^|/)src/(main/)?java/.+\.java$'
main_modules=$(printf '%s\n' "$changed" | grep -E "$MAIN" | sed -E 's#^(.*)/src/(main/)?java/.*#\1#; s#^src/(main/)?java/.*#.#' | sort -u)
main_classes=$(printf '%s\n' "$changed" | grep -E "$MAIN" | sed -E 's#^(.*/)?src/(main/)?java/##; s#\.java$##')
test_modules=$(printf '%s\n' "$plan" | cut -f1 | sed '/^$/d' | sort -u)
if test -n "${CASE_CAPTURE_RUNTIME:-}"; then
  main_modules=${CASE_CAPTURE_RUNTIME//,/ }
  plan="" test_modules=""
  export DEPTH_TREE="$tree" DEPTH_ORDERS="$work/classpaths"
fi
echo "case=$c step=$step revision=$revision tool=$tool door=${ITL_READINESS_DOOR:-none} phase=${ITL_READINESS_PHASE:-}"
echo "main modules: $(echo $main_modules)"; echo "landed test classes at this pin: $(printf '%s\n' "$plan" | cut -f2 | tr '\n' ' ')"
cd "$tree" || exit 2
rc=0
case $tool in
  maven)
    how=-o; test -z "${ITL_READINESS_DOOR:-}" || how=
    ignore=; test "$step" = transplant && ignore="-Dmaven.test.failure.ignore=true"
    modules=$(printf '%s\n' $main_modules $test_modules | grep -v '^\.$' | sort -u | paste -sd, -)
    pl=; test -n "$modules" && pl="-pl $modules -am"
    tests=$(printf '%s\n' "$plan" | cut -f2 | sed '/^$/d' | while read -r k; do printf '%s,%s$*,' "$k" "$k"; done | sed 's/,$//')
    if test -n "$tests"; then sel="-Dtest=$tests -Dsurefire.failIfNoSpecifiedTests=false"; else sel="-DskipTests"; fi
    cp=; test "$step" = transplant || cp="dependency:build-classpath -Dmdep.includeScope=runtime -Dmdep.outputFile=target/itl-runtime-classpath.txt"
    if test -n "${CASE_CAPTURE_RUNTIME:-}"; then cp="dependency:build-classpath -DincludeScope=runtime -Dmdep.outputFile=target/itl-runtime-classpath.txt"; fi
    # Avro's root POM selects JDK toolchains 11, 17 and 21 and fails fast when one is missing: say where they are.
    chains=
    if test "$repo" = avro; then
      chains="$work/toolchains.xml"
      { echo '<?xml version="1.0" encoding="UTF-8"?><toolchains>'
        for pair in "11:$J11" "17:$J17" "21:$J21"; do
          echo "<toolchain><type>jdk</type><provides><version>${pair%%:*}</version></provides><configuration><jdkHome>${pair#*:}</jdkHome></configuration></toolchain>"
        done; echo '</toolchains>'; } > "$chains"
      chains="--global-toolchains $chains"
    fi
    set -f   # the -Dtest patterns hold * and $ for nested classes: not for the shell to expand
    JAVA_HOME=$jdk PATH="$jdk/bin:$PATH" MAVEN_OPTS="-Xmx2g" "$MVN" -B -e --no-transfer-progress $how $ignore $pl $chains \
      -Drat.skip=true -Dcheckstyle.skip=true -Dspotbugs.skip=true -Dpmd.skip=true -Dcpd.skip=true -Djapicmp.skip=true \
      -Dmaven.javadoc.skip=true -Djacoco.skip=true -Danimal.sniffer.skip=true -Dcyclonedx.skip=true -Dspdx.skip=true \
      -Denforcer.skip=true -Dspotless.check.skip=true -Dspotless.apply.skip=true -Drevapi.skip=true -Dlicense.skip=true \
      -Dforbiddenapis.skip=true -Dbnd.baseline.skip=true -Dgpg.skip=true -Dmaven.source.skip=true -Dsortpom.skip=true -Dimpsort.skip=true \
      ${CASE_MAVEN_FLAGS:-} $sel package $cp
    rc=$?; set +f
    jar_dir=target ;;
  gradle)
    v=$(sed -n 's#^distributionUrl=.*gradle-\(.*\)-bin.zip#\1#p' gradle/wrapper/gradle-wrapper.properties)
    test -n "$v" || { echo "no Gradle wrapper version at $revision"; exit 2; }
    zip="$view/downloads/gradle-$v-bin.zip"
    test -f "$zip" || { echo "Gradle $v is not pinned at downloads/gradle-$v-bin.zip in the view ($view)"; exit 2; }
    dist="${ITL_READINESS_SCRATCH:-$work}/gradle-dist-$v"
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
    how=--offline; test -z "${ITL_READINESS_DOOR:-}" || how=
    test -z "${ITL_READINESS_GRADLE_INIT:-}" || how=
    tasks=""; prev=""
    while IFS=$'\t' read -r m k; do
      test -n "$m" || continue
      p=":$(echo "$m" | tr / :)"
      test "$p" = "$prev" || tasks="$tasks $p:test"; prev=$p
      tasks="$tasks --tests $k"
    done < <(printf '%s\n' "$plan" | sort)
    test "$step" = transplant || for m in $main_modules; do tasks="$tasks :$(echo "$m" | tr / :):jar"; done
    ignore=; test "$step" = transplant && ignore="--continue"
    if test -n "${CASE_CAPTURE_RUNTIME:-}"; then tasks="itlExportDepthRuntime"; ignore="-I $runtime_tools/runtime.gradle -Dorg.gradle.isolated-projects=false"; fi
    JAVA_HOME=$jdk "$dist/gradle-$v/bin/gradle" $how ${ITL_READINESS_GRADLE_INIT:+-I "$ITL_READINESS_GRADLE_INIT"} \
      --no-daemon --console=plain --max-workers=4 --no-build-cache -Dorg.gradle.caching=false --no-configuration-cache --no-scan \
      -Pkotlin.compiler.execution.strategy=in-process \
      -Porg.gradle.java.installations.auto-detect=false -Porg.gradle.java.installations.auto-download=false \
      "-Porg.gradle.java.installations.paths=$J17,$J21,$J25" "-Dmaven.repo.local=$work/mavenlocal-empty" \
      $ignore $tasks
    rc=$?
    jar_dir=build/libs ;;
esac
if test -n "${CASE_CAPTURE_RUNTIME:-}"; then
  test "$rc" = 0 || exit "$rc"
  python3 "$runtime_tools/export_runtime.py" "$tool" "$CASE_CAPTURE_RUNTIME" "$c" "$step" "$revision" "$out" "$DEPTH_ORDERS"
  exit $?
fi
echo "build-exit=$rc"
rm -rf "$out/reports/$step"; mkdir -p "$out/reports/$step"
find . -path '*/node_modules' -prune -o \( -path '*/target/surefire-reports/TEST-*.xml' -o -path '*/build/test-results/test/TEST-*.xml' \) -print 2>/dev/null | while read -r r; do
  d="$out/reports/$step/$(dirname "${r#./}" | tr / _)"; mkdir -p "$d"; cp "$r" "$d/"
done
keep=""
if test "$step" != transplant; then
  keep="${CASE_JARS_TO:-$out/artifacts}/$step"; rm -rf "$keep"; mkdir -p "$keep"
  for m in $main_modules; do
    for j in "$m/$jar_dir"/*.jar; do
      case $j in *-sources.jar|*-javadoc.jar|*-tests.jar|*-test-fixtures.jar|*/original-*) continue;; esac
      test -f "$j" && cp "$j" "$keep/"
    done
    if test "$tool" = maven && test -f "$m/target/itl-runtime-classpath.txt"; then
      mkdir -p "$out/classpath-$step"
      sed "s#${HOME}/.m2/repository#\$M2#g; s#${ITL_READINESS_M2:-/nonexistent}#\$M2#g" "$m/target/itl-runtime-classpath.txt" > "$out/classpath-$step/$(echo "$m" | tr / _).txt"
    fi
  done
fi
python3 -I - "$c" "$step" "$revision" "$rc" "$out/reports/$step" "$out" "$keep" "$main_classes" "$plan" <<'PY'
import glob, hashlib, json, os, sys, zipfile
import xml.etree.ElementTree as E
case, step, revision, rc, folder, out, keep, main, plan = sys.argv[1:]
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
record = {"case": case, "step": step, "revision": revision, "buildExit": int(rc), "landedClasses": classes, **counts, "failing": sorted(failing)}
if step == "transplant":
    record["verdict"] = "fails" if failing else ("passes" if ran and int(rc) == 0 else "does-not-build")
with open(os.path.join(out, f"tests-{step}.json"), "w") as f:
    f.write(json.dumps(record, sort_keys=True) + "\n")
print(json.dumps(record, sort_keys=True))
built = None
if keep:
    prefixes = [m for m in main.split() if m]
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
    sys.exit(1)                                   # landed classes were asked for and the build ran none
ok = int(rc) == 0 and not failing and bool(built and any(j["changedClasses"] for j in built["jars"]))
sys.exit(0 if ok else 1)
PY
