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

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-commons-imaging-558-db574b819c7c/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-558: consumer-runtime at `builds` (parent `ebe0572d828c9129869ec9d8b12e326cf4701681`, fix `cb880244831a5a1dc11144b5002993050aad01f2`), https://github.com/apache/commons-imaging/pull/558
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/pr-commons-imaging-558-db574b819c7c/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-commons-imaging-558-db574b819c7c/input-lock.json` (pinned, 5 entries).

### What is ready, at which level, by which receipt

- pr-558: consumer-runtime at `builds`, by receipt `verification/readiness/receipts/49276f01a3b0cf2ce9c4b85c7305963599669841342ac27136da026b4922f03f.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:commons-imaging@cb880244831a5a1dc11144b5002993050aad01f2`, `revision:commons-imaging@ebe0572d828c9129869ec9d8b12e326cf4701681`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-224538-pr-commons-imaging-5-pr-558-consumer-runt-a991333c`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-558: Keep the request's immutable pair (parent ebe0572d828c, fix cb880244831a) and point its source at this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/commons-imaging.git in place of ~/.cache/in-the-loop/git-mirrors/apache/commons-imaging.git. By setup agent of llm-dlc/loops/pr-commons-imaging-558-db574b819c7c-brief.md (Claude Opus 5.5): The path the generated request named does not exist on this machine; the existing mirror is the one an earlier commons-imaging setup used (refs/pins from 2023). Neither pin is in it yet, so the pin job fetches both commits by id from https://github.com/apache/commons-imaging.git into it; the revisions themselves are unchanged.
- J2. pr-558: Write one task, consumer-runtime (the registered plan's setupTask for both environments), with its own step consumer_runtime.py and a fixed consumer POM (consumer/pom.xml), rather than the task template landed-tests. By setup agent of llm-dlc/loops/pr-commons-imaging-558-db574b819c7c-brief.md (Claude Opus 5.5): The landing changes pom.xml alone and no test class, so the template would give a task at the level builds that records only the module's own runtime scope. The brief's claims 558.1-558.3 are about a downstream Maven consumer: they need, at both pins on one Maven and JDK, the original main JAR and installed POM in a local repository of that pin's own (both pins install the same SNAPSHOT coordinate), and the consumer's resolved tree and ordered runtime class path (maven-dependency-plugin 3.8.1:build-classpath, includeScope=runtime) with the profile manage-lang off and on. The consumer POM is the brief's public scenario as written: one direct dependency, one inactive profile that only manages commons-lang3 at 3.20.0, no parent, BOM or exclusion. The step follows the #742 setup's checkout, door handling and inventory form (artifacts-SIDE.json), and it decides no claim: the class-loader lookup and the Imaging calls of 558.1-558.5 are the domain agent's.
- J3. pr-558: Ask for consumer-runtime at the level builds, not tests-run. By setup agent of llm-dlc/loops/pr-commons-imaging-558-db574b819c7c-brief.md (Claude Opus 5.5): No claim of the brief rests on a test's outcome: the PR changes no test and reports none, and the brief says a passing filename check alone cannot tell the two Lang versions apart. 558.1-558.3 read the consumer's resolved graph and class path; 558.4-558.5 are in-process calls on that class path, with no image files, which the domain agent makes.
- J4. pr-558: Build configuration: Maven 3.10.0 (sdkman tree) on Temurin JDK 21.0.13, the same for both pins and both profile settings, with nothing but -B -e --no-transfer-progress, the side's own -Dmaven.repo.local, and -DskipTests on the package run; install by the project's own managed install:install right after package (no verify-phase checks run, none turned off); -nsu on the consumer runs; maven-help-plugin 3.5.1 and maven-dependency-plugin 3.8.1 by full version. Resolve through a Maven door from this machine's S-batch mirror first, then Maven Central. By setup agent of llm-dlc/loops/pr-commons-imaging-558-db574b819c7c-brief.md (Claude Opus 5.5): The plan selects JDK 21 with the POM's Java 8 source and target and asks for one locked Maven and JDK across pins. A fresh local repository per side keeps the two installations of the same SNAPSHOT coordinate apart, as the brief requires. -nsu keeps the consumer from asking any repository for a newer Imaging SNAPSHOT, so it resolves the one its own side installed. Pinned plugin versions keep the queries off a version index that can move. The S-batch mirror holds commons-lang3 3.20.0 and 3.21.0 and commons-io 2.22.0; Central is the project's own repository for every release it names.
- J5. pr-558: Take receipt 49276f01a3b0 (consumer-runtime, ready at builds, resolved by job 20261204-135840-resolve-49276f01a3b0-pr-558-at-each-pin; task job 20261203-224538-pr-commons-imaging-5-pr-558-consumer-runt-a991333c passed on it) as enough for all five claims 558.1-558.5, and ask for no further task. By setup agent of llm-dlc/loops/pr-commons-imaging-558-db574b819c7c-brief.md (Claude Opus 5.5): Its offline round ran through with no network in one round and asked for nothing new; it fetched nothing from outside the listed sources and carries no warning. For each pin it built and installed commons-imaging into that pin's own local repository and resolved the fixed consumer with manage-lang off and on, writing per pin the installed artifacts (artifacts-{parent,fix}.json) and per pin and profile the dependency tree, the ordered runtime classpath and the active profiles, each entry with its digest: what 558.1-558.3 compare. 558.4-558.5 are in-process calls on the baseline classpath that the same bundle holds (no image files, no test), so no tests-run level is needed (J3). The receipt reads the git mirror unverified, but each revision is pinned by its commit id in the lock, so the trees are still fixed. Whether the observed versions and returns match the brief's predictions is the domain agent's to establish; setup has not read them as evidence.

### What a domain agent may and may not rely on

**May rely on:**

- pr-558 consumer-runtime: ready at `builds` by receipt `49276f01a3b0`: the task ran through with no network on the base and the bundle the receipt names.
- pr-558: Take receipt 49276f01a3b0 (consumer-runtime, ready at builds, resolved by job 20261204-135840-resolve-49276f01a3b0-pr-558-at-each-pin; task job 20261203-224538-pr-commons-imaging-5-pr-558-consumer-runt-a991333c passed on it) as enough for all five claims 558.1-558.5, and ask for no further task. (setup agent of llm-dlc/loops/pr-commons-imaging-558-db574b819c7c-brief.md (Claude Opus 5.5): Its offline round ran through with no network in one round and asked for nothing new; it fetched nothing from outside the listed sources and carries no warning. For each pin it built and installed commons-imaging into that pin's own local repository and resolved the fixed consumer with manage-lang off and on, writing per pin the installed artifacts (artifacts-{parent,fix}.json) and per pin and profile the dependency tree, the ordered runtime classpath and the active profiles, each entry with its digest: what 558.1-558.3 compare. 558.4-558.5 are in-process calls on the baseline classpath that the same bundle holds (no image files, no test), so no tests-run level is needed (J3). The receipt reads the git mirror unverified, but each revision is pinned by its commit id in the lock, so the trees are still fixed. Whether the observed versions and returns match the brief's predictions is the domain agent's to establish; setup has not read them as evidence.)

**May not rely on:**

- revision `ebe0572d828c9129869ec9d8b12e326cf4701681` of commons-imaging is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `cb880244831a5a1dc11144b5002993050aad01f2` of commons-imaging is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
