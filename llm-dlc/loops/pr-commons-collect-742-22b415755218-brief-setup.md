# Setup: pr-commons-collect-742-22b415755218-brief

Setup phase for [the brief](pr-commons-collect-742-22b415755218-brief.md) (Commons Collections #742: which Commons
Lang JAR reaches the tests, after the test dependency went from 3.20.0 to 3.21.0), done with `/run-setup`.

## What was asked

The brief names an existing setup request, `verification/setups/pr-commons-collect-742-22b415755218/request.json`,
case `pr-742`, with its immutable pair (parent `a350e2c73bf61230afad1bf6f3dc770b2ddb36ee`, fix
`237cc935eb769417d2f09bb8e05a77776400f6a0`) and an empty task list. I kept that request and completed it (J1–J4):

- the source is this machine's bare mirror `~/.cache/in-the-loop/git-mirrors/commons-collections.git`, the one the
  #704 fast-follow setup used. The request named an `apache/` path that does not exist. The pin job fetches both
  pins into the mirror by id;
- one task, `scope-and-package`, at the level `builds`: the registered plan's `setupTask` for both of its
  environments (compile and observation, JDK 21). Its step is `scope_and_package.py`, beside the request. At each
  pin it uses Maven 3.10.0 on Temurin JDK 21.0.13 and:
  - checks the pin out by id;
  - runs `mvn -DskipTests package`, so the test sources are compiled but no test runs;
  - writes the effective POM and the active profiles with maven-help-plugin 3.5.1;
  - runs `maven-dependency-plugin:3.8.1:build-classpath` twice, as fresh runs, once with `-DincludeScope=test` and
    once with `-DincludeScope=runtime`;
  - records each class path in emitted order, with coordinates, bytes and SHA-256 (`scope-SIDE.json`), and the
    original main JAR with its digest and entries (`artifacts-SIDE.json`).

  It decides no claim. It is not the task template: the landing changed no test class, and the template's step
  queries neither the test scope nor plugin 3.8.1 (J2). The level is `builds` because no claim rests on a test
  outcome (J3);
- `routingIndex` names the generation's routing index by its SHA-256 (decision `build-proof`, one position), and the
  task names its subject `subject-f534c12bd008`;
- `resolveFrom` lists this machine's S-batch Maven mirror first, which holds commons-lang3 3.20.0 and 3.21.0 and
  commons-codec 1.22.1, then Maven Central. Both are behind a Maven door.

No earlier receipt covers this pair: the brief's earlier-work lookup found no ready or withheld task for it. The #704
inventory method (an original main JAR bound to its revision and SHA-256) is reused in the step's
`artifacts-SIDE.json`.

## Progress

- Pin job submitted (batch `pr-commons-collect-742-22b415755218-pin`). Then come the lock, `tasks`, and the record.
- The pin job `20261203-224057-pr-commons-collect-7-pin-8d0c9cff` passed. The input lock is `pinned`, with five
  entries and no problems. Both revisions are in the mirror, and each one's OpenPGP signature is `not-checked` (keys
  `530AA5F25C25011F` and `B5690EEEBB952194` are not among the batch's keys, and none was looked up). So each pin is
  bound only by its commit id and tree. The JDK and Maven are pinned by their trees.
- `tasks` wrote the readiness operation `af5ac8d9b0f4…` for `pr-742-scope-and-package` (level `builds`). Its job
  `20261203-224057-pr-commons-collect-7-pr-742-scope-and-pac-a1fe7e98` is submitted in batch
  `pr-commons-collect-742-22b415755218`. The record comes after its receipt.
- Resolution job `20261204-080925-resolve-af5ac8d9b0f4-pr-742-at-each-pin` made the task **ready at `builds`**.
  It took one fetch run and one offline round, the round asked for nothing new, and there are no warnings and no
  unlisted sources. The task job passed both steps and wrote all four declared outputs (`scope-SIDE.json` and
  `artifacts-SIDE.json` for `fix` and `parent`). The receipt, the job's result and those outputs are in commit
  `96d0503bf4f7` (change `rmzxnpsxptwt`), on another head, so this line does not hold them until that commit is
  merged. The pin job's result is in `ad6f44ac6f48` (change `zuytwzxtxonx`). J5 records that this receipt is enough
  for CC742.1–4. **Setup is complete.**

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-commons-collect-742-22b415755218/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-742: scope-and-package at `builds` (parent `a350e2c73bf61230afad1bf6f3dc770b2ddb36ee`, fix `237cc935eb769417d2f09bb8e05a77776400f6a0`), https://github.com/apache/commons-collections/pull/742
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/pr-commons-collect-742-22b415755218/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-commons-collect-742-22b415755218/input-lock.json` (pinned, 5 entries).

### What is ready, at which level, by which receipt

- pr-742: scope-and-package at `builds`, by receipt `verification/readiness/receipts/af5ac8d9b0f44c1474cc83e86c9987bbcb188da850aabc69eea66a4063694353.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:commons-collections@237cc935eb769417d2f09bb8e05a77776400f6a0`, `revision:commons-collections@a350e2c73bf61230afad1bf6f3dc770b2ddb36ee`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-224057-pr-commons-collect-7-pr-742-scope-and-pac-a1fe7e98`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-742: Keep the request's immutable pair (parent a350e2c73bf6, fix 237cc935eb76) and point its source at this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/commons-collections.git in place of ~/.cache/in-the-loop/git-mirrors/apache/commons-collections.git. By setup agent of llm-dlc/loops/pr-commons-collect-742-22b415755218-brief.md (Claude Opus 5.5): The path the generated request named does not exist on this machine; the existing mirror is the one the java-pr-fast-follow setup used for commons-collections #704. Neither pin is in it yet, so the pin job fetches both commits by id from https://github.com/apache/commons-collections.git into it; the revisions themselves are unchanged.
- J2. pr-742: Write one task, scope-and-package (the registered plan's setupTask for both environments), with its own step verification/setups/pr-commons-collect-742-22b415755218/scope_and_package.py, rather than the task template landed-tests. By setup agent of llm-dlc/loops/pr-commons-collect-742-22b415755218-brief.md (Claude Opus 5.5): The landing changes pom.xml alone and no test class, so the template would give a task at the level builds whose step records only the runtime scope by its own dependency:build-classpath call. The brief needs more than that, at both pins on one Maven and JDK: maven-dependency-plugin 3.8.1:build-classpath with includeScope=test and with includeScope=runtime as two fresh runs, the effective model, and the original main JAR with its SHA-256. A second, template task would only build the same JAR again. The step follows the template's checkout (the pin fetched by id into a repository of its own), its door handling and its inventory form (artifacts-SIDE.json, which the plan's role gate reads), and it decides no claim.
- J3. pr-742: Ask for scope-and-package at the level builds, not tests-run. By setup agent of llm-dlc/loops/pr-commons-collect-742-22b415755218-brief.md (Claude Opus 5.5): No claim of the brief rests on a test's outcome: the PR changes no test and reports none, and the brief says a green CountingPredicateTest would not tell the two Lang JARs apart. CC742.1-3 read the resolved class paths, and CC742.4 the packaged main JAR. mvn -DskipTests package still compiles the test sources, so the test scope is resolved for real.
- J4. pr-742: Build configuration: Maven 3.10.0 (sdkman tree) on Temurin JDK 21.0.13, the same for both pins, with nothing but -B -e --no-transfer-progress and -DskipTests on the package run. The project's own checks are not turned off. Use maven-help-plugin 3.5.1 for the effective POM and active profiles. Resolve through a Maven door from this machine's S-batch mirror first, then Maven Central. By setup agent of llm-dlc/loops/pr-commons-collect-742-22b415755218-brief.md (Claude Opus 5.5): The brief fixes JDK 21 with the POM's Java 8 source and target, and asks that Maven, JDK, profiles and settings stay the same across the pins. Pinning the help plugin's version keeps the effective-model query off a version index that can move. The S-batch mirror already holds commons-lang3 3.20.0 and 3.21.0 and commons-codec 1.22.1. Central is the project's own repository for every release it names.
- J5. pr-742: Take receipt af5ac8d9b0f4 (scope-and-package, ready at builds) as enough for the brief's four claims and stop setup here, with no second task and no released-input fallback. By setup agent of llm-dlc/loops/pr-commons-collect-742-22b415755218-brief.md (Claude Opus 5.5): The receipt's offline run passed in one round and asked for nothing new, with no warnings and no unlisted source; its task job 20261203-224057-pr-commons-collect-7-pr-742-scope-and-pac-a1fe7e98 passed both steps (fix, parent) and produced all four declared outputs (scope-SIDE.json and artifacts-SIDE.json at each pin). CC742.1-3 read the test and runtime class paths those outputs record, and CC742.4 reads the original main JAR they bind by SHA-256; none needs a test outcome (J3). The job's result and outputs are recorded in commit 96d0503bf4f7 (change rmzxnpsxptwt), on another head, so a domain agent reads them once that commit is merged into its line.

### What a domain agent may and may not rely on

**May rely on:**

- pr-742 scope-and-package: ready at `builds` by receipt `af5ac8d9b0f4`: the task ran through with no network on the base and the bundle the receipt names.
- pr-742: Keep the request's immutable pair (parent a350e2c73bf6, fix 237cc935eb76) and point its source at this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/commons-collections.git in place of ~/.cache/in-the-loop/git-mirrors/apache/commons-collections.git. (setup agent of llm-dlc/loops/pr-commons-collect-742-22b415755218-brief.md (Claude Opus 5.5): The path the generated request named does not exist on this machine; the existing mirror is the one the java-pr-fast-follow setup used for commons-collections #704. Neither pin is in it yet, so the pin job fetches both commits by id from https://github.com/apache/commons-collections.git into it; the revisions themselves are unchanged.)
- pr-742: Write one task, scope-and-package (the registered plan's setupTask for both environments), with its own step verification/setups/pr-commons-collect-742-22b415755218/scope_and_package.py, rather than the task template landed-tests. (setup agent of llm-dlc/loops/pr-commons-collect-742-22b415755218-brief.md (Claude Opus 5.5): The landing changes pom.xml alone and no test class, so the template would give a task at the level builds whose step records only the runtime scope by its own dependency:build-classpath call. The brief needs more than that, at both pins on one Maven and JDK: maven-dependency-plugin 3.8.1:build-classpath with includeScope=test and with includeScope=runtime as two fresh runs, the effective model, and the original main JAR with its SHA-256. A second, template task would only build the same JAR again. The step follows the template's checkout (the pin fetched by id into a repository of its own), its door handling and its inventory form (artifacts-SIDE.json, which the plan's role gate reads), and it decides no claim.)
- pr-742: Ask for scope-and-package at the level builds, not tests-run. (setup agent of llm-dlc/loops/pr-commons-collect-742-22b415755218-brief.md (Claude Opus 5.5): No claim of the brief rests on a test's outcome: the PR changes no test and reports none, and the brief says a green CountingPredicateTest would not tell the two Lang JARs apart. CC742.1-3 read the resolved class paths, and CC742.4 the packaged main JAR. mvn -DskipTests package still compiles the test sources, so the test scope is resolved for real.)
- pr-742: Build configuration: Maven 3.10.0 (sdkman tree) on Temurin JDK 21.0.13, the same for both pins, with nothing but -B -e --no-transfer-progress and -DskipTests on the package run. The project's own checks are not turned off. Use maven-help-plugin 3.5.1 for the effective POM and active profiles. Resolve through a Maven door from this machine's S-batch mirror first, then Maven Central. (setup agent of llm-dlc/loops/pr-commons-collect-742-22b415755218-brief.md (Claude Opus 5.5): The brief fixes JDK 21 with the POM's Java 8 source and target, and asks that Maven, JDK, profiles and settings stay the same across the pins. Pinning the help plugin's version keeps the effective-model query off a version index that can move. The S-batch mirror already holds commons-lang3 3.20.0 and 3.21.0 and commons-codec 1.22.1. Central is the project's own repository for every release it names.)

**May not rely on:**

- revision `a350e2c73bf61230afad1bf6f3dc770b2ddb36ee` of commons-collections is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `237cc935eb769417d2f09bb8e05a77776400f6a0` of commons-collections is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
