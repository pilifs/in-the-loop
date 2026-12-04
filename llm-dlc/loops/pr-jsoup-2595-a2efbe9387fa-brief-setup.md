# Setup: pr-jsoup-2595-a2efbe9387fa

The setup phase of [`pr-jsoup-2595-a2efbe9387fa-brief.md`](pr-jsoup-2595-a2efbe9387fa-brief.md) (jhy/jsoup#2595,
ASCII name folding and control characters), done through `/run-setup`.

## What was asked

One request, the brief's own: [`verification/setups/pr-jsoup-2595-a2efbe9387fa/request.json`](../../verification/setups/pr-jsoup-2595-a2efbe9387fa/request.json),
case `pr-2595`, its immutable pair unchanged (parent `e333f6b60e216f31869aaad99e7146ee41dbae7b`, fix
`444c5a5d9ebf958aa5e834841455bf74384b9297`).

- **landed-tests** (the plan's `caller-runtime`, subject `subject-edc1f49c109d`): the task template with
  `runtime: true`, at `tests-run`. Each pin's root `org.jsoup:jsoup:1.24.1-SNAPSHOT` multi-release JAR, its resolved
  runtime scope in order, the JVM identified, and the eight landed test classes run at the fix (and at the parent
  where its copies run). For J1 to J11.
- **package-compatibility** (the plan's compile task, subject `subject-f534c12bd008`): a hand-written task at
  `builds`. At each pin, `mvn -X -DskipTests package` at the root with japicmp-maven-plugin 0.26.1:cmp left on. It
  keeps the effective model, the mojo's configuration and output lines, the japicmp reports, the whole log, and the
  candidate and baseline JARs with their digests and entries. Its step is
  [`package_compatibility.py`](../../verification/setups/pr-jsoup-2595-a2efbe9387fa/package_compatibility.py). For B1
  and B2. The template cannot serve here because it skips japicmp.
- Tools: Temurin 21.0.13+9 and Maven 3.10.0, both on this machine, the same on both pins.
- Resolution goes to this machine's S-batch Maven mirror first, then Maven Central.
- The routing index `llm-dlc/loops/pr-jsoup-2595-a2efbe9387fa-brief.routing.json` is recorded by its SHA-256. The three
  `scope` rows need no task.

## What was decided

See [`judgments.json`](../../verification/setups/pr-jsoup-2595-a2efbe9387fa/judgments.json), which has J1 to J5:

- J1: the request's mirror path, corrected to the one this machine holds.
- J2: landed-tests stands for `caller-runtime`. The #2596 receipt is not reused: it is for another pair.
- J3: the japicmp task, and why it skips tests and nothing else.
- J4: Central and the local mirror only.
- J5: no tasks for the scope rows.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-jsoup-2595-a2efbe9387fa/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-2595: landed-tests at `tests-run` (parent `e333f6b60e216f31869aaad99e7146ee41dbae7b`, fix `444c5a5d9ebf958aa5e834841455bf74384b9297`), https://github.com/jhy/jsoup/pull/2595
- pr-2595: package-compatibility at `builds` (parent `e333f6b60e216f31869aaad99e7146ee41dbae7b`, fix `444c5a5d9ebf958aa5e834841455bf74384b9297`), https://github.com/jhy/jsoup/pull/2595
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/pr-jsoup-2595-a2efbe9387fa/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-jsoup-2595-a2efbe9387fa/input-lock.json` (pinned, 5 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

- pr-2595: landed-tests at `tests-run`: not resolved yet
- pr-2595: package-compatibility at `builds`: not resolved yet

### The judgment calls, and by whom

- J1. pr-2595: Kept the generated request and its immutable pair (parent e333f6b6, fix 444c5a5d) and corrected only its source mirror to ~/.cache/in-the-loop/git-mirrors/jsoup.git By setup agent of pr-jsoup-2595-a2efbe9387fa-brief (Claude Opus 5.5): The generated request named ~/.cache/in-the-loop/git-mirrors/jhy/jsoup.git, which does not exist on this machine; jsoup.git holds both commits by id (read locally with git cat-file) and is the mirror the #2615, #2616 and #2630 setups used.
- J2. pr-2595: The plan's observation task caller-runtime is made ready as the task template's landed-tests with runtime: true, at tests-run, on Temurin 21.0.13+9 and Maven 3.10.0 as expand read them, with routingSubject subject-edc1f49c109d (shipped runtime) By setup agent of pr-jsoup-2595-a2efbe9387fa-brief (Claude Opus 5.5): J1-J11 need each pin's original multi-release org.jsoup:jsoup:1.24.1-SNAPSHOT JAR, its ordered runtime classpath and the JVM identity on one JDK 21; the template provides exactly that and the task name is fixed by the template (plan.json calls the role caller-runtime and marks it proposed). The landing changed eight test sources (NameNormalizationTest, HtmlParserTest, SelectorTest, NormalizerTest among them), so the landed tests are asked to be seen to run at the fix and at the parent where its copies run. No receipt exists for this pair: #2596's tests-run receipt 51ff1c6a covers 444c5a5d only as the parent of another case's operation, so it is not a matching offline receipt to reuse; its recorded JAR digest 1a31fd9c... stays a cross-check for the domain agent, not a substitute.
- J3. pr-2595: The plan's compile task package-compatibility is a hand-written task at builds (subject-f534c12bd008, CI and build): at each pin mvn -X -DskipTests package at the root with japicmp-maven-plugin 0.26.1:cmp left on, keeping the effective model, active profiles, the mojo's configuration and output lines, its target/japicmp reports, the whole log, and the candidate and baseline JARs with digests and entries (verification/setups/pr-jsoup-2595-a2efbe9387fa/package_compatibility.py) By setup agent of pr-jsoup-2595-a2efbe9387fa-brief (Claude Opus 5.5): B1 and B2 need the executed, unskipped cmp, its loaded options and the exact old and candidate JARs; the task template passes -Djapicmp.skip=true (jobs/case_task.py MAVEN_SKIPS), so its receipt cannot answer them, and the brief says a skipped cmp leaves B1 open. Tests are skipped because B1/B2 claim no test outcome and the landed-tests task already runs them; nothing else is changed on the command line, so javadoc, sources, animal-sniffer and the bundle plugin run as the POM binds them. The step fails if the japicmp header is absent, it says it skipped, it writes no report, or either JAR is missing; a japicmp break-build failure on either pin also withholds the receipt, and that is then the observation to record.
- J4. pr-2595: Resolve from this machine's S-batch Maven mirror first, then Maven Central only; no snapshot repository By setup agent of pr-jsoup-2595-a2efbe9387fa-brief (Claude Opus 5.5): jsoup's root POM has no parent and names no repository; its plugins, dependencies and the japicmp baselines org.jsoup:jsoup:1.23.1 and 1.23.2 are releases on Central. 1.24.1-SNAPSHOT is what the build itself makes. The #2615 setup resolved the same build from the same two sources.
- J5. pr-2595: The two scope rows (subject-4ad396ecf24c changelog, subject-30f0e2072146 Selector.java Javadoc) and the repository-tests row (subject-a9e6caae9c4f) get no task of their own By setup agent of pr-jsoup-2595-a2efbe9387fa-brief (Claude Opus 5.5): They are routed scope / pinned-source: they read changed blobs of the pinned revisions, which the pin job holds by commit id; the landed test sources are also run by landed-tests.

### What a domain agent may and may not rely on

**May rely on:**

Nothing.

**May not rely on:**

- pr-2595 landed-tests: no readiness yet (not resolved yet).
- pr-2595 package-compatibility: no readiness yet (not resolved yet).
- revision `e333f6b60e216f31869aaad99e7146ee41dbae7b` of jsoup is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
- revision `444c5a5d9ebf958aa5e834841455bf74384b9297` of jsoup is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
