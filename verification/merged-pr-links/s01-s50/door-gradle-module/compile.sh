#!/usr/bin/env bash
# Compile Spring Boot's core module at S48's parent pin with Gradle behind a readiness door, on a view of the S cache.
# The task of the gate beside this file (gate.py), run the same way three times: by the resolution's fetch run, with
# the door open; by its offline run, with the door closed; and by the consumer's job, with the door closed.
#
# It is ../gradle-module/compile.sh without --offline. Gradle is given the view's init script, which at a door sends
# every repository of the build, of its settings and of its plugin management to the door's address. The door
# answers from the file store of the base's Gradle cache (the operation's `door.held`), and for the one library
# the base is laid without, from what a resolution fetched. It writes compiled.json: the pin, how many classes
# were compiled, the digest of one of them, and where the withheld library came from.
set -euo pipefail
cache="${SPRING_BOOT_S_CACHE:?the readiness view of the S cache}"
out="${ITL_READINESS_OUT:-$PWD}"
door="${ITL_READINESS_DOOR:?this task resolves at a door}"
pin=d34a479879d348a1758196b7d1c696ea4f8ea8f0
jdks="$HOME/.sdkman/candidates/java"
paths=""
for name in 8.0.512.0+9-tem 11.0.33.0+10-tem 17.0.21.0+9-tem 21.0.13.0+9-tem 25.0.5.0+8-tem; do paths="$paths$jdks/$name,"; done
test "$(git -C "$cache/worktrees/S48-parent" rev-parse HEAD)" = "$pin" || { echo "wrong upstream revision"; exit 2; }
work=$(mktemp -d "$out/compile-XXXXXX")
trap 'rm -rf "$work"' EXIT
mkdir "$work/tree"
git -C "$cache/worktrees/S48-parent" archive "$pin" | tar -x -C "$work/tree"
# A Gradle home of this start alone: what one run fetched at the door is not there for the next.
export JAVA_HOME="$jdks/25.0.5.0+8-tem" GRADLE_USER_HOME="$work/gradle" GRADLE_RO_DEP_CACHE="$cache/gradle-home/caches"
cd "$work/tree"
echo "phase=${ITL_READINESS_PHASE:-} door=$door"
"$cache/tools/gradle-9.7.0/bin/gradle" -I "$ITL_READINESS_GRADLE_INIT" --console=plain --no-daemon --no-build-cache --no-scan \
  --max-workers=3 "-Dorg.gradle.jvmargs=-Xmx2g -XX:ActiveProcessorCount=3" -Pkotlin.compiler.execution.strategy=in-process \
  -Porg.gradle.java.installations.auto-detect=false -Porg.gradle.java.installations.auto-download=false \
  "-Porg.gradle.java.installations.paths=${paths%,}" \
  -x :buildSrc:test -x :buildSrc:checkstyleMain -x :buildSrc:checkstyleTest -x :buildSrc:checkFormat \
  :core:spring-boot:compileJava
classes=core/spring-boot/build/classes/java/main
one=org/springframework/boot/SpringApplication.class
# The base's cache has no file of the withheld library, and this start's own cache has it: it came through the door.
if find "$GRADLE_RO_DEP_CACHE/modules-2/files-2.1" -path '*org.jspecify/jspecify*' -name '*.jar' 2>/dev/null | grep -q .; then
  echo "the base's Gradle cache holds the withheld module: the door was not what supplied it"; exit 3
fi
find "$GRADLE_USER_HOME/caches" -path '*org.jspecify/jspecify*' -name '*.jar' | grep -q . \
  || { echo "this start's Gradle cache has no jspecify: the build did not resolve it at the door"; exit 4; }
python3 - "$pin" "$classes" "$one" > "$out/compiled.json" <<'PY'
import hashlib, json, sys
from pathlib import Path
pin, classes, one = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
print(json.dumps({"revision": pin, "task": ":core:spring-boot:compileJava", "classes": sum(1 for _ in classes.rglob("*.class")),
                  "class": one, "sha256": hashlib.sha256((classes / one).read_bytes()).hexdigest(),
                  "withheldModuleFrom": "the door"}, sort_keys=True))
PY
cat "$out/compiled.json"
