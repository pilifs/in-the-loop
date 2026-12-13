# Setup record of setup-19-reuse

## Setup record

Written by `jobs/setup.py record` from `verification/setups/setup-19-reuse/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-770: landed-tests at `tests-run` (parent `52c1e545be7c0c0fad766e4133a055706f4a222d`, fix `14657580972a27e504d08c1057699aaa31e0e6bc`), https://github.com/apache/commons-text/pull/770
- pr-768: landed-tests at `tests-run` (parent `a6cbba814422a06a0366468b2346f52aaacf8f3d`, fix `81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81`), https://github.com/apache/commons-text/pull/768
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/setup-19-reuse/request.json`, asked by Brief 19; the input lock is `verification/setups/setup-19-reuse/input-lock.json` (pinned, 7 entries).

### What is ready, at which level, by which receipt

- pr-770: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/2dbc4f53acb654e3de5745339fc31ff275ec4597980724f0b5688db8a439d03f.json` (1 fetch run and 1 offline run(s), 886 test(s) executed). Lock entries: `revision:commons-text@14657580972a27e504d08c1057699aaa31e0e6bc`, `revision:commons-text@52c1e545be7c0c0fad766e4133a055706f4a222d`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261211-074705-pr-commons-text-770-pr-770-landed-tests-1e39d4c9`: passed.
- pr-768: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/5d25dcc988e8dfe4d49c2d510bb5005938fe3df18ca91fbf8a11f079199710fa.json` (1 fetch run and 1 offline run(s), 4 test(s) executed). Lock entries: `revision:commons-text@81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81`, `revision:commons-text@a6cbba814422a06a0366468b2346f52aaacf8f3d`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261211-111155-pr-commons-text-768-pr-768-landed-tests-195f852b`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

Nothing.

### What a domain agent may and may not rely on

**May rely on:**

- pr-770 landed-tests: ready at `tests-run` by receipt `2dbc4f53acb6`: the task ran through with no network on the base and the bundle the receipt names, and 886 test(s) executed.
- pr-770 landed-tests reuses 20261211-074705-pr-commons-text-770-pr-770-landed-tests-1e39d4c9 from verification/setups/pr-commons-text-770-f21c1d94a919 by digest 9b81cf7747a5acb53c59ca6ef94553594af6427efa7d9f4994d22b47bf13762b.
- pr-770 landed-tests: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 2dbc4f53acb6 --module MODULE`), not by hand.
- pr-770 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.18.10.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-770 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-770 landed-tests: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 2dbc4f53acb6 --module MODULE`), not by hand.
- pr-770 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.18.10.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-770 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-768 landed-tests: ready at `tests-run` by receipt `5d25dcc988e8`: the task ran through with no network on the base and the bundle the receipt names, and 4 test(s) executed.
- pr-768 landed-tests reuses 20261211-111155-pr-commons-text-768-pr-768-landed-tests-195f852b from verification/setups/pr-commons-text-768-6142adec02c9 by digest 8a48d79d23815c55e563b9b358709e99d7e15cf500464e3742282f674fbc917c.
- pr-768 landed-tests: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 5d25dcc988e8 --module MODULE`), not by hand.
- pr-768 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.18.13.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-768 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-768 landed-tests: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 5d25dcc988e8 --module MODULE`), not by hand.
- pr-768 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).

**May not rely on:**

- pr-768 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the parent holds none of the landed test classes. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- revision `52c1e545be7c0c0fad766e4133a055706f4a222d` of commons-text is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `14657580972a27e504d08c1057699aaa31e0e6bc` of commons-text is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `a6cbba814422a06a0366468b2346f52aaacf8f3d` of commons-text is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81` of commons-text is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
