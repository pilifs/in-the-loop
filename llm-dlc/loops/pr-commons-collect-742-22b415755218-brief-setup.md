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
