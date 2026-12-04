# Setup: pr-commons-imaging-558-db574b819c7c

The setup phase of [`pr-commons-imaging-558-db574b819c7c-brief.md`](pr-commons-imaging-558-db574b819c7c-brief.md)
(apache/commons-imaging#558, commons-lang3 3.20.0 → 3.21.0 as seen by a downstream Maven consumer), done through
`/run-setup`.

## What was asked

One request, the brief's own: [`verification/setups/pr-commons-imaging-558-db574b819c7c/request.json`](../../verification/setups/pr-commons-imaging-558-db574b819c7c/request.json),
case `pr-558`, its immutable pair unchanged (parent `ebe0572d828c9129869ec9d8b12e326cf4701681`, fix
`cb880244831a5a1dc11144b5002993050aad01f2`).

- **consumer-runtime** (the plan's `setupTask` for compile and observation, subject `subject-f534c12bd008`): a
  hand-written task at `builds`. At each pin, `mvn -DskipTests package install:install` at the root into a fresh
  local repository of that pin's own (both pins install `org.apache.commons:commons-imaging:1.0.0-alpha7-SNAPSHOT`),
  with the installed JAR and POM checked against the packaged JAR and the pin's `pom.xml`, and the module's effective
  model. Then the fixed consumer [`consumer/pom.xml`](../../verification/setups/pr-commons-imaging-558-db574b819c7c/consumer/pom.xml)
  (one direct dependency on that SNAPSHOT; one inactive profile, `manage-lang`, managing commons-lang3 at 3.20.0)
  resolved on that repository with the profile off (`baseline`) and on (`managed`): its active profiles, effective
  model, `maven-dependency-plugin:3.8.1:tree`, and the ordered runtime class path of `:build-classpath
  -DincludeScope=runtime`, each entry with its coordinates and SHA-256. Its step is
  [`consumer_runtime.py`](../../verification/setups/pr-commons-imaging-558-db574b819c7c/consumer_runtime.py). With
  `CASE_JARS_TO` set (the consumer job), each side's main JAR and installed POM, and each setting's class path in
  order, are copied out for the domain agent's class-loader checks and Imaging calls (558.1–558.5).
- Tools: Temurin 21.0.13+9 and Maven 3.10.0, both on this machine, the same on both pins and both settings.
- Resolution goes to this machine's S-batch Maven mirror first (it holds commons-lang3 3.20.0 and 3.21.0 and
  commons-io 2.22.0), then Maven Central.
- The routing index `llm-dlc/loops/pr-commons-imaging-558-db574b819c7c-brief.routing.json` is recorded by its
  SHA-256; its one row, `subject-f534c12bd008` (`build-proof`, `artifact-check`), is the task's `routingSubject`.

## What was decided

J1 to J4 in the record below: the existing mirror path in place of the one the generated request named; one
hand-written task rather than the template, since the claims are about a downstream consumer and not the module's
own scope; the level `builds`, since no claim rests on a test; one Maven and JDK, a fresh local repository per side,
`-nsu` on the consumer runs, plugins by full version.
