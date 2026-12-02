#!/usr/bin/env bash
# tika_task.sh STEP OUT : one step of the landed-tests task of the case tika-3543 (apache/tika#3543) of the
# java-pr-intake-2026-11-30 setup (request.json beside this file), added for the held-out mixed PR of
# llm-dlc/loops/in-the-loop-pr-intake-classification-and-proof-routing-brief.md. Run by its readiness operation
# (jobs/readiness.py) and by the job that consumes it. case_task.sh beside it serves the ten Kafka, Lucene and Guava
# cases and is left as their receipts ran it.
#
#   STEP  fix     build at the fix (5992a150) and run the three test classes the landing changed
#         parent  the same at the parent (339693b6), with the parent's own copies of those classes
#   OUT   the folder the step writes in: reports/STEP/**/TEST-*.xml, tests-STEP.json, artifacts-STEP.json. Jars go
#         to CASE_JARS_TO (default OUT/artifacts)/STEP: the four module jars, and runtime/ with the runtime
#         dependencies of the two changed parser modules (tika-core from this build among them).
#
# What the landing changed (git diff 339693b6 5992a150): the bundled MIME registry in tika-core
# (src/main/resources/org/apache/tika/mime/tika-mimetypes.xml: model/3mf with the old name as an alias, a subclass of
# application/zip), OPCPackageDetector (tika-parser-microsoft-module), ZipParser (tika-parser-pkg-module), the tests
# MimeTypesReaderTest (tika-core), TestContainerAwareDetector and ZipParserTest (tika-parsers-standard-integration-
# tests, whose test-documents hold the 3MF fixture test3mf.3mf), and CHANGES.txt.
#
# The build: the pin's tree is a repository of the step's own, into which the pin is fetched by its id from the bare
# mirror at depth 1 and checked out (HEAD is checked to be the pin). Maven 3.10.0 (the version the pin's
# .mvn/wrapper names; this machine's tree of it, pinned in the lock) on Temurin 17.0.21+9 (the pin's
# maven.compiler.release is 17), from the tree's root so that .mvn/extensions.xml and maven.config apply, with
# `-pl` the four modules and `-am`, `package` and the managed maven-dependency-plugin's copy-dependencies (runtime
# scope). Behind a door (ITL_READINESS_DOOR) Maven reads the settings.xml the door laid in the step's home;
# without one it is told -o. The quality gates (checkstyle, spotless, rat, forbiddenapis, enforcer, ...) are
# skipped: they are not what the case asks.
#
# The step passes when the build exited 0, each of the three classes ran at least one test, none failed, the kept
# tika-core jar holds a tika-mimetypes.xml, and a kept jar holds the classes compiled from OPCPackageDetector and
# ZipParser. artifacts-STEP.json also says whether the packaged registry's bytes are the pin's blob (git blob id),
# and gives the fixture's blob id at the pin; it is evidence, and not a gate.
set -uo pipefail
step=$1 out=$2
: "${CASE_MIRROR:?}" "${CASE_FIX:?}" "${CASE_PARENT:?}"
J17="$HOME/.sdkman/candidates/java/17.0.21.0+9-tem"
MVN="$HOME/.sdkman/candidates/maven/3.10.0/bin/mvn"
case $step in fix) revision=$CASE_FIX;; parent) revision=$CASE_PARENT;; *) echo "STEP is fix or parent, not $step"; exit 2;; esac
mkdir -p "$out"; out=$(cd "$out" && pwd)
git -C "$CASE_MIRROR" cat-file -e "$revision^{commit}" || { echo "revision $revision is not in $CASE_MIRROR"; exit 2; }
work=$(mktemp -d "${ITL_READINESS_SCRATCH:-$out}/.build-tika-3543-$step-XXXXXX")
trap 'rm -rf "$work"' EXIT
tree="$work/tree"
if ! { git -c init.defaultBranch=pin init -q "$tree" \
  && git -C "$tree" fetch -q --no-tags --depth=1 --upload-pack="git -c uploadpack.allowAnySHA1InWant=true upload-pack" "$CASE_MIRROR" "$revision" \
  && git -C "$tree" -c advice.detachedHead=false checkout -q --detach FETCH_HEAD; }; then
  echo "checkout of $revision failed; in the mirror it is a $(git -C "$CASE_MIRROR" cat-file -t "$revision" 2>&1)"
  exit 2
fi
test "$(git -C "$tree" rev-parse HEAD)" = "$revision" || { echo "HEAD is not $revision"; exit 2; }
std=tika-parsers/tika-parsers-standard
CORE=tika-core
MSO=$std/tika-parsers-standard-modules/tika-parser-microsoft-module
PKG=$std/tika-parsers-standard-modules/tika-parser-pkg-module
ITS=$std/tika-parsers-standard-integration-tests
CLASSES="MimeTypesReaderTest TestContainerAwareDetector ZipParserTest"
REGISTRY=tika-core/src/main/resources/org/apache/tika/mime/tika-mimetypes.xml
FIXTURE=$ITS/src/test/resources/test-documents/test3mf.3mf
echo "case=tika-3543 step=$step revision=$revision door=${ITL_READINESS_DOOR:-none} phase=${ITL_READINESS_PHASE:-}"
cd "$tree" || exit 2
how=-o; test -z "${ITL_READINESS_DOOR:-}" || how=
set -f
JAVA_HOME=$J17 PATH="$J17/bin:$PATH" MAVEN_OPTS="-Xmx3g" "$MVN" -B -e --no-transfer-progress $how \
  -pl "$CORE,$MSO,$PKG,$ITS" -am \
  -Drat.skip=true -Dcheckstyle.skip=true -Dspotbugs.skip=true -Dpmd.skip=true -Dcpd.skip=true -Djapicmp.skip=true \
  -Dmaven.javadoc.skip=true -Djacoco.skip=true -Danimal.sniffer.skip=true -Dcyclonedx.skip=true -Dspdx.skip=true \
  -Denforcer.skip=true -Dspotless.check.skip=true -Dspotless.apply.skip=true -Drevapi.skip=true -Dlicense.skip=true \
  -Dforbiddenapis.skip=true -Dbnd.baseline.skip=true -Dgpg.skip=true -Dmaven.source.skip=true -Dsortpom.skip=true -Dimpsort.skip=true \
  "-Dtest=MimeTypesReaderTest,TestContainerAwareDetector,ZipParserTest" -Dsurefire.failIfNoSpecifiedTests=false \
  -DincludeScope=runtime \
  package dependency:copy-dependencies
rc=$?; set +f
echo "build-exit=$rc"
rm -rf "$out/reports/$step"; mkdir -p "$out/reports/$step"
find . -path '*/target/surefire-reports/TEST-*.xml' -print 2>/dev/null | while read -r r; do
  d="$out/reports/$step/$(dirname "${r#./}" | tr / _)"; mkdir -p "$d"; cp "$r" "$d/"
done
keep="${CASE_JARS_TO:-$out/artifacts}/$step"; rm -rf "$keep"; mkdir -p "$keep/runtime"
for m in $CORE $MSO $PKG $std/tika-parsers-standard-modules/tika-parser-zip-commons; do
  for j in "$m"/target/*.jar; do
    case $j in *-sources.jar|*-javadoc.jar|*-tests.jar|*-test-jar.jar|*/original-*) continue;; esac
    test -f "$j" && cp "$j" "$keep/"
  done
done
for m in $MSO $PKG; do
  test -d "$m/target/dependency" && cp -n "$m"/target/dependency/*.jar "$keep/runtime/" 2>/dev/null
done
registry_blob=$(git -C "$CASE_MIRROR" rev-parse "$revision:$REGISTRY" 2>/dev/null)
fixture_blob=$(git -C "$CASE_MIRROR" rev-parse "$revision:$FIXTURE" 2>/dev/null)
python3 -I - "$step" "$revision" "$rc" "$out/reports/$step" "$out" "$keep" "$CLASSES" "$registry_blob" "$fixture_blob" "$FIXTURE" <<'PY'
import glob, hashlib, json, os, sys, zipfile
import xml.etree.ElementTree as E
step, revision, rc, folder, out, keep, classes, registry_blob, fixture_blob, fixture = sys.argv[1:]
classes = classes.split()
counts = {"reports": 0, "tests": 0, "failures": 0, "errors": 0, "skipped": 0}
ran_by_class, failing = {c: 0 for c in classes}, []
for path in sorted(glob.glob(folder + "/**/TEST-*.xml", recursive=True)):
    root = E.parse(path).getroot()
    counts["reports"] += 1
    for key in ("tests", "failures", "errors", "skipped"):
        counts[key] += int(root.get(key, 0))
    for t in root.iter("testcase"):
        simple = (t.get("classname") or "").rsplit(".", 1)[-1].split("$")[0]
        if t.find("failure") is not None or t.find("error") is not None:
            failing.append(f"{t.get('classname')}.{t.get('name')}")
        elif t.find("skipped") is None and simple in ran_by_class:
            ran_by_class[simple] += 1
record = {"case": "tika-3543", "step": step, "revision": revision, "buildExit": int(rc), "testClasses": classes,
          "ranByClass": ran_by_class, **counts, "failing": sorted(failing)}
with open(os.path.join(out, f"tests-{step}.json"), "w") as f:
    f.write(json.dumps(record, sort_keys=True) + "\n")
print(json.dumps(record, sort_keys=True))
def blob_id(data):
    return hashlib.sha1(b"blob %d\x00" % len(data) + data).hexdigest()
changed = ["org/apache/tika/detect/microsoft/ooxml/OPCPackageDetector", "org/apache/tika/parser/pkg/ZipParser"]
built = {"case": "tika-3543", "step": step, "revision": revision, "jars": [], "runtime": [], "changedSources": changed,
         "registry": {"path": "org/apache/tika/mime/tika-mimetypes.xml", "pinBlob": registry_blob or None},
         "fixture": {"path": fixture, "pinBlob": fixture_blob or None}}
for jar in sorted(glob.glob(os.path.join(keep, "*.jar"))):
    data = open(jar, "rb").read()
    entry = {"name": os.path.basename(jar), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "changedClasses": {}}
    with zipfile.ZipFile(jar) as z:
        names = z.namelist()
        for name in sorted(names):
            stem = name[:-len(".class")] if name.endswith(".class") else None
            if stem and any(stem == p or stem.startswith(p + "$") for p in changed):
                entry["changedClasses"][name] = hashlib.sha256(z.read(name)).hexdigest()
        if built["registry"]["path"] in names:
            packaged = z.read(built["registry"]["path"])
            built["registry"].update({"jar": entry["name"], "packagedBlob": blob_id(packaged),
                                      "packagedSha256": hashlib.sha256(packaged).hexdigest(),
                                      "matchesPin": bool(registry_blob) and blob_id(packaged) == registry_blob})
    built["jars"].append(entry)
for jar in sorted(glob.glob(os.path.join(keep, "runtime", "*.jar"))):
    data = open(jar, "rb").read()
    built["runtime"].append({"name": os.path.basename(jar), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
with open(os.path.join(out, f"artifacts-{step}.json"), "w") as f:
    f.write(json.dumps(built, indent=1, sort_keys=True) + "\n")
found = sum(len(j["changedClasses"]) for j in built["jars"])
print(f"{len(built['jars'])} jar(s) kept, {len(built['runtime'])} runtime jar(s); changed classes found: {found}; registry: {built['registry']}")
ok = (int(rc) == 0 and not failing and all(ran_by_class.values()) and "jar" in built["registry"]
      and all(any(n.startswith(p) for j in built["jars"] for n in j["changedClasses"]) for p in changed))
sys.exit(0 if ok else 1)
PY
