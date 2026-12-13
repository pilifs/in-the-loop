# Setup record of setup-19-text

## Setup record

Written by `jobs/setup.py record` from `verification/setups/setup-19-text/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-770: landed-tests at `tests-run` (parent `52c1e545be7c0c0fad766e4133a055706f4a222d`, fix `14657580972a27e504d08c1057699aaa31e0e6bc`), https://github.com/apache/commons-text/pull/770
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/setup-19-text/request.json`, asked by Brief 19; the input lock is `verification/setups/setup-19-text/input-lock.json` (pinned, 5 entries).

### What is ready, at which level, by which receipt

- pr-770: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/f0c5d25a4fea546a27ddaf7ab78e4fa23c65c5d7dcabf85196e1ed27a920e041.json` (1 fetch run and 1 offline run(s), 886 test(s) executed). Lock entries: `revision:commons-text@14657580972a27e504d08c1057699aaa31e0e6bc`, `revision:commons-text@52c1e545be7c0c0fad766e4133a055706f4a222d`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261213-202500-setup-19-text-pr-770-landed-tests-80e55d8e`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

Nothing.

### What a domain agent may and may not rely on

**May rely on:**

- pr-770 landed-tests: ready at `tests-run` by receipt `f0c5d25a4fea`: the task ran through with no network on the base and the bundle the receipt names, and 886 test(s) executed.
- pr-770 landed-tests: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write f0c5d25a4fea --module MODULE`), not by hand.
- pr-770 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.18.10.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-770 landed-tests: the job's build of the fix is bound to the build its resolution proved: 2 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-770 landed-tests: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write f0c5d25a4fea --module MODULE`), not by hand.
- pr-770 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.18.10.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-770 landed-tests: the job's build of the parent is bound to the build its resolution proved: 2 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).

**May not rely on:**

- revision `52c1e545be7c0c0fad766e4133a055706f4a222d` of commons-text is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `14657580972a27e504d08c1057699aaa31e0e6bc` of commons-text is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
