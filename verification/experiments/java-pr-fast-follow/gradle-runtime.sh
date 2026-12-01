#!/usr/bin/env bash
# Build only the original Gradle modules and the production classpath used by the public caller.
set -euo pipefail
case_id=$1
side=$2
revision=$3
modules=$4
experiment=$(cd "$(dirname "$0")" && pwd)
out=$ITL_READINESS_OUT
mkdir -p "$out"
out=$(cd "$out" && pwd)
scratch=$(mktemp -d "${ITL_READINESS_SCRATCH:-$out}/caller-launch-XXXXXX")
trap 'rm -rf "$scratch"' EXIT
repo=${case_id%-*}
git init -q "$scratch/tree"
git -C "$scratch/tree" fetch -q --no-tags --depth=1 --upload-pack='git -c uploadpack.allowAnySHA1InWant=true upload-pack' "$HOME/.cache/in-the-loop/git-mirrors/$repo.git" "$revision"
git -C "$scratch/tree" checkout -q --detach FETCH_HEAD
test "$(git -C "$scratch/tree" rev-parse HEAD)" = "$revision"
cd "$scratch/tree"
v=$(sed -n 's#^distributionUrl=.*gradle-\(.*\)-bin.zip#\1#p' gradle/wrapper/gradle-wrapper.properties)
unzip -q "$ITL_READINESS_VIEW/downloads/gradle-$v-bin.zip" -d "$scratch"
export JDK17="$HOME/.sdkman/candidates/java/17.0.21.0+9-tem"
export JDK21="$HOME/.sdkman/candidates/java/21.0.13.0+9-tem"
export JDK25="$HOME/.sdkman/candidates/java/25.0.5.0+8-tem"
export JDK24="$HOME/.cache/in-the-loop/merged-pr-links/tools/jdk-24.0.2+12"
export JAVA_HOME="$JDK25" GRADLE_USER_HOME="$scratch/gradle-home"
export JPFF_ROOT="$PWD" JPFF_PROJECTS="$modules" JPFF_RUNTIME_OUT="$out/runtime-$side"
paths="$JDK17,$JDK21,$JDK25"
if test "$repo" = junit-framework; then paths="$paths,$JDK24"; fi
"$scratch/gradle-$v/bin/gradle" -I "$ITL_READINESS_GRADLE_INIT" -I "$experiment/runtime.gradle" \
    --no-daemon --console=plain --max-workers=3 --no-build-cache --no-configuration-cache --no-scan \
    -Dorg.gradle.isolated-projects=false -Porg.gradle.java.installations.auto-detect=false \
    -Porg.gradle.java.installations.auto-download=false "-Porg.gradle.java.installations.paths=$paths" \
    -Pkotlin.compiler.execution.strategy=in-process itlCallerRuntime
python3 - "$out" "$side" "$revision" "$case_id" <<'PY'
import hashlib, json, os, shutil, sys
from pathlib import Path
out, side, revision, case = sys.argv[1:]
root = Path(out)
base = root / f"runtime-{side}"
modules = os.environ["JPFF_PROJECTS"].split(",")
orders = [(base / m, json.loads((base / m / "order.json").read_bytes())) for m in modules]
destination = base / "jars"
destination.mkdir(exist_ok=True)
by_name = {}
for directory, row in ([(d, rows[0]) for d, rows in orders] + [(d, row) for d, rows in orders for row in rows[1:]]):
    source = directory / row["name"]
    if hashlib.sha256(source.read_bytes()).hexdigest() != row["sha256"]:
        raise ValueError(f"Gradle runtime artifact changed: {source.name}")
    if row["name"] in by_name and by_name[row["name"]] != row:
        raise ValueError(f"Ambiguous classpath artifact: {source.name}")
    if row["name"] not in by_name:
        shutil.copyfile(source, destination / row["name"])
        by_name[row["name"]] = row
jars = list(by_name.values())
if not jars:
    raise SystemExit("Gradle returned no runtime")
(root / f"artifacts-{side}.json").write_text(json.dumps({"step": side, "revision": revision, "case": case, "jars": jars}, indent=2) + "\n")
PY
