# Setup record of transfer-10-rxjava-jdk26

## Setup record

Written by `jobs/setup.py record` from `verification/setups/transfer-10-rxjava-jdk26/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- t3-rxjava-8405: landed-tests at `tests-run` (parent `f5ba79bb54c689918fed2345d5ba865a46b07ed4`, fix `18a771be5b165cd99535cba511d4296016171299`), https://github.com/ReactiveX/RxJava/pull/8405
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/transfer-10-rxjava-jdk26/request.json`, asked by the domain session of llm-dlc/loops/in-the-loop-concurrency-transfer-10-brief.md, after round 1; the input lock is `verification/setups/transfer-10-rxjava-jdk26/input-lock.json` (pinned, 6 entries).

### What is ready, at which level, by which receipt

- t3-rxjava-8405: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/9eac4bba0977545e33d7696c1f30bbe6261508bf6a21ae6642c8da2e8f138ce5.json` (1 fetch run and 1 offline run(s), 1 test(s) executed). Lock entries: `revision:RxJava@18a771be5b165cd99535cba511d4296016171299`, `revision:RxJava@f5ba79bb54c689918fed2345d5ba865a46b07ed4`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`, `tool:jdk-26.0.2.1-1`. Job `20261208-172000-transfer-10-rxjava-j-t3-rxjava-8405-lande-dc3d84f5`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

Nothing.

### What a domain agent may and may not rely on

**May rely on:**

- t3-rxjava-8405 landed-tests: ready at `tests-run` by receipt `9eac4bba0977`: the task ran through with no network on the base and the bundle the receipt names, and 1 test(s) executed.
- t3-rxjava-8405 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 25.0.5+8-LTS, 26.0.2.1+1. None was offered as another version.
- t3-rxjava-8405 landed-tests: at the fix, the runtime closure was kept: .: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 9eac4bba0977 --module MODULE`), not by hand.
- t3-rxjava-8405 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- t3-rxjava-8405 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- t3-rxjava-8405 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 25.0.5+8-LTS, 26.0.2.1+1. None was offered as another version.
- t3-rxjava-8405 landed-tests: at the parent, the runtime closure was kept: .: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 9eac4bba0977 --module MODULE`), not by hand.
- t3-rxjava-8405 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- revision `f5ba79bb54c689918fed2345d5ba865a46b07ed4` of RxJava: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `18a771be5b165cd99535cba511d4296016171299` of RxJava: in the mirror, and its signature verifies (GitHub <noreply@github.com>).

**May not rely on:**

- t3-rxjava-8405 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the parent holds none of the landed test classes. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
