# Setup record of vf128-wrapper-readiness

## Setup record

Written by `jobs/setup.py record` from `verification/setups/vf128-wrapper-readiness/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- x1-flink-29386: landed-tests at `tests-run` (parent `140140a88fbf6e09ae76d37dd8da135c61e6cd1b`, fix `f63fac7fed3ca011ee0c58958695a0af7697f832`), https://github.com/apache/flink/pull/29386
- x3-ratis-1617: landed-tests at `builds` (parent `456f1ea49c39d2e0eda4358d50bec38b996b1e12`, fix `68d21674cc35df1078467ad19fe0975baa55b8cd`), https://github.com/apache/ratis/pull/1617
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/vf128-wrapper-readiness/request.json`, asked by setup orchestration acceptance; the input lock is `verification/setups/vf128-wrapper-readiness/input-lock.json` (pinned, 9 entries).

### What is ready, at which level, by which receipt

- x1-flink-29386: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/28d4f596937a08d33d14dff2351f124f22f19683be6b4e02f883c424ea837061.json` (1 fetch run and 1 offline run(s), 21 test(s) executed). Lock entries: `revision:flink@140140a88fbf6e09ae76d37dd8da135c61e6cd1b`, `revision:flink@f63fac7fed3ca011ee0c58958695a0af7697f832`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-wrapper-3.9.16-46b94c5baad6a523`. Job `20261207-195724-vf128-wrapper-readin-x1-flink-29386-lande-440f4076`: passed.
- x3-ratis-1617: landed-tests at `builds`, by receipt `verification/readiness/receipts/4c3f979915840ea3229a85a7fe0f2454bc3846fc7208d41eb9e8d5ad58498c62.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:ratis@456f1ea49c39d2e0eda4358d50bec38b996b1e12`, `revision:ratis@68d21674cc35df1078467ad19fe0975baa55b8cd`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-wrapper-3.9.16-75e192fe55dc6b3c`. Job `20261207-195724-vf128-wrapper-readin-x3-ratis-1617-landed-4506b760`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. x1-flink-29386: Resolve Flink's Jackson mapper from Red Hat GA when the existing repositories cannot serve it. By setup orchestration acceptance: Both pinned root POMs name this repository specifically for jackson-mapper-asl. The Maven 3.9.16 fetch advanced through the reactor and reported the missing 1.9.14.jdk17-redhat-00001 artifact.

### What a domain agent may and may not rely on

**May rely on:**

- x1-flink-29386 landed-tests: ready at `tests-run` by receipt `28d4f596937a`: the task ran through with no network on the base and the bundle the receipt names, and 21 test(s) executed.
- x1-flink-29386 landed-tests: at the fix, the runtime closure was kept: flink-connectors/flink-connector-base: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 28d4f596937a --module MODULE`), not by hand.
- x1-flink-29386 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.6.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- x1-flink-29386 landed-tests: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- x1-flink-29386 landed-tests: at the parent, the runtime closure was kept: flink-connectors/flink-connector-base: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 28d4f596937a --module MODULE`), not by hand.
- x1-flink-29386 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.6.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- x1-flink-29386 landed-tests: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- x3-ratis-1617 landed-tests: ready at `builds` by receipt `4c3f97991584`: the task ran through with no network on the base and the bundle the receipt names.
- x3-ratis-1617 landed-tests: at the fix, the runtime closure was kept: ratis-server: 7 entries, with the sibling jar(s) ratis-client-3.3.0-SNAPSHOT.jar, ratis-common-3.3.0-SNAPSHOT.jar, ratis-metrics-api-3.3.0-SNAPSHOT.jar, ratis-proto-3.3.0-SNAPSHOT.jar, ratis-server-api-3.3.0-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 4c3f97991584 --module MODULE`), not by hand.
- x3-ratis-1617 landed-tests: the job's build of the fix is bound to the build its resolution proved: 6 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- x3-ratis-1617 landed-tests: at the parent, the runtime closure was kept: ratis-server: 7 entries, with the sibling jar(s) ratis-client-3.3.0-SNAPSHOT.jar, ratis-common-3.3.0-SNAPSHOT.jar, ratis-metrics-api-3.3.0-SNAPSHOT.jar, ratis-proto-3.3.0-SNAPSHOT.jar, ratis-server-api-3.3.0-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 4c3f97991584 --module MODULE`), not by hand.
- x3-ratis-1617 landed-tests: the job's build of the parent is bound to the build its resolution proved: 6 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- revision `456f1ea49c39d2e0eda4358d50bec38b996b1e12` of ratis: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `68d21674cc35df1078467ad19fe0975baa55b8cd` of ratis: in the mirror, and its signature verifies (GitHub <noreply@github.com>).

**May not rely on:**

- x1-flink-29386 landed-tests: this resolution fetched from https://maven.repository.redhat.com/ga/ (8 request(s), first https://maven.repository.redhat.com/ga/org/codehaus/jackson/jackson-mapper-asl/1.9.14.jdk17-redhat-00001/jackson-mapper-asl-1.9.14.jdk17-redhat-00001.pom): outside the sources this machine allows. Each is proposed for the list (`pipeline.py sources`); a person adds it with `pipeline.py sources allow FOLDER`, or says why not
- x3-ratis-1617 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the landing changed no test class. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- revision `140140a88fbf6e09ae76d37dd8da135c61e6cd1b` of flink is pinned by its id alone: unsigned (no signature).
- revision `f63fac7fed3ca011ee0c58958695a0af7697f832` of flink is pinned by its id alone: unsigned (no signature).
