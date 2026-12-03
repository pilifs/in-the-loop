# Setup record of run-lessons-replays-callers

## Setup record

Written by `jobs/setup.py record` from `verification/setups/run-lessons-replays-callers/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- tika-3543: landed-tests at `tests-run` (fix `5992a150a7fe4f7ee7c04420c70fa4d379095799`, parent `339693b6cf22ddcc868294d0f597b946c967b67c`), https://github.com/apache/tika/pull/3543
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/run-lessons-replays-callers/request.json`, asked by the domain agent of the run in-the-loop-run-lessons-fast-follow (the acceptance replays of its brief, llm-dlc/loops/in-the-loop-run-lessons-fast-follow-brief.md); the input lock is `verification/setups/run-lessons-replays-callers/input-lock.json` (pinned, 5 entries).

### What is ready, at which level, by which receipt

- tika-3543: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/0903d737ca8cd4a3e9bacaa42d6fbe152211a7b77db96e37ac979f432ffcccdc.json` (1 fetch run and 1 offline run(s), 155 test(s) executed). Lock entries: `revision:tika@339693b6cf22ddcc868294d0f597b946c967b67c`, `revision:tika@5992a150a7fe4f7ee7c04420c70fa4d379095799`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-200000-run-lessons-replays-tika-3543-landed-tes-635e48db`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

Nothing.

### What a domain agent may and may not rely on

**May rely on:**

- tika-3543 landed-tests: ready at `tests-run` by receipt `0903d737ca8c`: the task ran through with no network on the base and the bundle the receipt names, and 155 test(s) executed.
- tika-3543 landed-tests: at the fix, the runtime closure was kept: tika-core: 6 entries; tika-parsers/tika-parsers-standard/tika-parsers-standard-modules/tika-parser-microsoft-module: 34 entries, with the sibling jar(s) tika-parser-datauri-commons-4.3.0-SNAPSHOT.jar, tika-parser-html-module-4.3.0-SNAPSHOT.jar, tika-parser-text-module-4.3.0-SNAPSHOT.jar, tika-parser-xml-module-4.3.0-SNAPSHOT.jar, tika-parser-zip-commons-4.3.0-SNAPSHOT.jar; tika-parsers/tika-parsers-standard/tika-parsers-standard-modules/tika-parser-pkg-module: 8 entries, with the sibling jar(s) tika-parser-zip-commons-4.3.0-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 0903d737ca8c --module MODULE`), not by hand.
- tika-3543 landed-tests: the job's build of the fix is bound to the build its resolution proved: 9 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- tika-3543 landed-tests: at the parent, the runtime closure was kept: tika-core: 6 entries; tika-parsers/tika-parsers-standard/tika-parsers-standard-modules/tika-parser-microsoft-module: 34 entries, with the sibling jar(s) tika-parser-datauri-commons-4.3.0-SNAPSHOT.jar, tika-parser-html-module-4.3.0-SNAPSHOT.jar, tika-parser-text-module-4.3.0-SNAPSHOT.jar, tika-parser-xml-module-4.3.0-SNAPSHOT.jar, tika-parser-zip-commons-4.3.0-SNAPSHOT.jar; tika-parsers/tika-parsers-standard/tika-parsers-standard-modules/tika-parser-pkg-module: 8 entries, with the sibling jar(s) tika-parser-zip-commons-4.3.0-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 0903d737ca8c --module MODULE`), not by hand.
- tika-3543 landed-tests: the job's build of the parent is bound to the build its resolution proved: 9 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- revision `5992a150a7fe4f7ee7c04420c70fa4d379095799` of tika: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `339693b6cf22ddcc868294d0f597b946c967b67c` of tika: in the mirror, and its signature verifies (GitHub <noreply@github.com>).

**May not rely on:**

Nothing.
