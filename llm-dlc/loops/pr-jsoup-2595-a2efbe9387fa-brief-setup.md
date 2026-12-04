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

- pr-2595: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/80c9f8d29d36944dc75d111d2dd459b67b043affb879a64cda7db40f93facdf4.json` (1 fetch run and 1 offline run(s), 963 test(s) executed). Lock entries: `revision:jsoup@444c5a5d9ebf958aa5e834841455bf74384b9297`, `revision:jsoup@e333f6b60e216f31869aaad99e7146ee41dbae7b`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-224142-pr-jsoup-2595-a2efbe-pr-2595-landed-tests-3d83e65f`: recorded-elsewhere.
- pr-2595: package-compatibility at `builds`, by receipt `verification/readiness/receipts/a8fa991bf91904f56ba9442cea14fd422477a95644c4c25feab5b4aa8ac17ddf.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jsoup@444c5a5d9ebf958aa5e834841455bf74384b9297`, `revision:jsoup@e333f6b60e216f31869aaad99e7146ee41dbae7b`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-224142-pr-jsoup-2595-a2efbe-pr-2595-package-comp-4cc1c062`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-2595: Kept the generated request and its immutable pair (parent e333f6b6, fix 444c5a5d) and corrected only its source mirror to ~/.cache/in-the-loop/git-mirrors/jsoup.git By setup agent of pr-jsoup-2595-a2efbe9387fa-brief (Claude Opus 5.5): The generated request named ~/.cache/in-the-loop/git-mirrors/jhy/jsoup.git, which does not exist on this machine; jsoup.git holds both commits by id (read locally with git cat-file) and is the mirror the #2615, #2616 and #2630 setups used.
- J2. pr-2595: The plan's observation task caller-runtime is made ready as the task template's landed-tests with runtime: true, at tests-run, on Temurin 21.0.13+9 and Maven 3.10.0 as expand read them, with routingSubject subject-edc1f49c109d (shipped runtime) By setup agent of pr-jsoup-2595-a2efbe9387fa-brief (Claude Opus 5.5): J1-J11 need each pin's original multi-release org.jsoup:jsoup:1.24.1-SNAPSHOT JAR, its ordered runtime classpath and the JVM identity on one JDK 21; the template provides exactly that and the task name is fixed by the template (plan.json calls the role caller-runtime and marks it proposed). The landing changed eight test sources (NameNormalizationTest, HtmlParserTest, SelectorTest, NormalizerTest among them), so the landed tests are asked to be seen to run at the fix and at the parent where its copies run. No receipt exists for this pair: #2596's tests-run receipt 51ff1c6a covers 444c5a5d only as the parent of another case's operation, so it is not a matching offline receipt to reuse; its recorded JAR digest 1a31fd9c... stays a cross-check for the domain agent, not a substitute.
- J3. pr-2595: The plan's compile task package-compatibility is a hand-written task at builds (subject-f534c12bd008, CI and build): at each pin mvn -X -DskipTests package at the root with japicmp-maven-plugin 0.26.1:cmp left on, keeping the effective model, active profiles, the mojo's configuration and output lines, its target/japicmp reports, the whole log, and the candidate and baseline JARs with digests and entries (verification/setups/pr-jsoup-2595-a2efbe9387fa/package_compatibility.py) By setup agent of pr-jsoup-2595-a2efbe9387fa-brief (Claude Opus 5.5): B1 and B2 need the executed, unskipped cmp, its loaded options and the exact old and candidate JARs; the task template passes -Djapicmp.skip=true (jobs/case_task.py MAVEN_SKIPS), so its receipt cannot answer them, and the brief says a skipped cmp leaves B1 open. Tests are skipped because B1/B2 claim no test outcome and the landed-tests task already runs them; nothing else is changed on the command line, so javadoc, sources, animal-sniffer and the bundle plugin run as the POM binds them. The step fails if the japicmp header is absent, it says it skipped, it writes no report, or either JAR is missing; a japicmp break-build failure on either pin also withholds the receipt, and that is then the observation to record.
- J4. pr-2595: Resolve from this machine's S-batch Maven mirror first, then Maven Central only; no snapshot repository By setup agent of pr-jsoup-2595-a2efbe9387fa-brief (Claude Opus 5.5): jsoup's root POM has no parent and names no repository; its plugins, dependencies and the japicmp baselines org.jsoup:jsoup:1.23.1 and 1.23.2 are releases on Central. 1.24.1-SNAPSHOT is what the build itself makes. The #2615 setup resolved the same build from the same two sources.
- J5. pr-2595: The two scope rows (subject-4ad396ecf24c changelog, subject-30f0e2072146 Selector.java Javadoc) and the repository-tests row (subject-a9e6caae9c4f) get no task of their own By setup agent of pr-jsoup-2595-a2efbe9387fa-brief (Claude Opus 5.5): They are routed scope / pinned-source: they read changed blobs of the pinned revisions, which the pin job holds by commit id; the landed test sources are also run by landed-tests.
- J6. pr-2595: Receipt 80c9f8d2 (landed-tests, tests-run, ready, offline run passed, no unlisted source) is enough setup for the runtime claims J1-J11. By setup agent (Claude Opus 5.5): J1-J11 are in-memory public calls on each pin's original jsoup 1.24.1-SNAPSHOT multi-release JAR on one JDK 21. The receipt's bundle holds both pins' built JARs, the resolved runtime scope by coordinates and digest, JDK 21.0.13 and Maven 3.10.0 from the lock, and its task job (20261203-224142-...-landed-tests-3d83e65f) passed on it, the landed test classes having run at the fix (e.g. NormalizerTest 3, HtmlParserTest 253 nested). The caller, its classpath (classpath.py write RECEIPT) and the observations are the domain agent's; the receipt proves no claim.
- J7. pr-2595: Receipt 98b6d46c (package-compatibility, builds) was withheld (consumer, undiagnosed) by a fault in this setup's own step, not the build; the step was fixed and the task asked again as operation a8fa991b (step sha256 42ce3c24...), job ...-package-comp-4cc1c062, which supersedes ...-package-comp-6131039e. By setup agent (Claude Opus 5.5): In the withheld run both pins' mvn -X -DskipTests package exited 0 and japicmp 0.26.1:cmp ran and wrote 5 reports at each pin. The step failed itself because its log filter never closed the build plan's japicmp entry (Maven closes the plan's last entry with a rule of '=', the filter waited for '-'), so surefire's '[INFO] Tests are skipped.' (from -DskipTests) was read as japicmp skipping. The fix closes the plan on either rule and reads a skip only inside japicmp's own execution (header to next '[INFO] ---' or the closing rule); on the withheld logs it now keeps no surefire line on either side and still catches japicmp's own 'Skipping execution' message. A domain agent may not rely on the withheld run's outputs (no bundle was published); it relies on a8fa991b's receipt once that is ready.
- J8. pr-2595: Once a8fa991b is ready at builds, that level is enough setup for B1 and B2, and the B claims stay open if its compat-SIDE.json shows japicmp's execution missing or skipped. By setup agent (Claude Opus 5.5): B1 and B2 need the executed japicmp cmp (its resolved oldVersion and its excludes), the candidate JAR the package phase built and the baseline JAR it resolved, each with digest and entries: the step keeps the mojo configuration Maven gave japicmp, its reports, effective-pom/active-profiles and artifacts-SIDE.json, and it exits non-zero when japicmp did not run, skipped or wrote no report. It decides no claim: which baseline and exclusions the plugin used, and the class-file magic, are the domain agent's observations.
- J9. pr-2595: Receipt a8fa991b (package-compatibility, builds, ready; offline run behind the closed door passed; no unlisted source, no redirect) is enough setup for B1 and B2, as J8 said; its task job 20261203-224142-pr-jsoup-2595-a2efbe-pr-2595-package-comp-4cc1c062 passed. By setup agent (Claude Opus 5.5): At each pin the package exited 0 and the japicmp 0.26.1 cmp execution ran (its header, its configuration and five reports, no skip in its own output). Its XML report names the baseline it compared: jsoup-1.23.2 (e9d8c8568566) at the fix and jsoup-1.23.1 (8b15e2b28eeb) at the parent. The mojo's configuration carries excludes [org.jsoup.internal.*] at the fix only. artifacts-SIDE.json lists the candidate jsoup-1.24.1-SNAPSHOT.jar (fix 1a31fd9c4679, which matches #2596's recorded JAR; parent 643b65216131) with both org/jsoup/Jsoup.class and org/jsoup/internal/Normalizer.class among its entries. These are the inputs B1 and B2 read; the baseline, the exclusion and the class-file magic stay the domain agent's observations, not setup's.

### What a domain agent may and may not rely on

**May rely on:**

- pr-2595 landed-tests: ready at `tests-run` by receipt `80c9f8d29d36`: the task ran through with no network on the base and the bundle the receipt names, and 963 test(s) executed.
- pr-2595 landed-tests: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 80c9f8d29d36 --module MODULE`), not by hand.
- pr-2595 landed-tests: the job's build of the fix is bound to the build its resolution proved: 2 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-2595 landed-tests: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 80c9f8d29d36 --module MODULE`), not by hand.
- pr-2595 landed-tests: the job's build of the parent is bound to the build its resolution proved: 2 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-2595 package-compatibility: ready at `builds` by receipt `a8fa991bf919`: the task ran through with no network on the base and the bundle the receipt names.
- pr-2595: Receipt 80c9f8d2 (landed-tests, tests-run, ready, offline run passed, no unlisted source) is enough setup for the runtime claims J1-J11. (setup agent (Claude Opus 5.5): J1-J11 are in-memory public calls on each pin's original jsoup 1.24.1-SNAPSHOT multi-release JAR on one JDK 21. The receipt's bundle holds both pins' built JARs, the resolved runtime scope by coordinates and digest, JDK 21.0.13 and Maven 3.10.0 from the lock, and its task job (20261203-224142-...-landed-tests-3d83e65f) passed on it, the landed test classes having run at the fix (e.g. NormalizerTest 3, HtmlParserTest 253 nested). The caller, its classpath (classpath.py write RECEIPT) and the observations are the domain agent's; the receipt proves no claim.)
- pr-2595: Receipt 98b6d46c (package-compatibility, builds) was withheld (consumer, undiagnosed) by a fault in this setup's own step, not the build; the step was fixed and the task asked again as operation a8fa991b (step sha256 42ce3c24...), job ...-package-comp-4cc1c062, which supersedes ...-package-comp-6131039e. (setup agent (Claude Opus 5.5): In the withheld run both pins' mvn -X -DskipTests package exited 0 and japicmp 0.26.1:cmp ran and wrote 5 reports at each pin. The step failed itself because its log filter never closed the build plan's japicmp entry (Maven closes the plan's last entry with a rule of '=', the filter waited for '-'), so surefire's '[INFO] Tests are skipped.' (from -DskipTests) was read as japicmp skipping. The fix closes the plan on either rule and reads a skip only inside japicmp's own execution (header to next '[INFO] ---' or the closing rule); on the withheld logs it now keeps no surefire line on either side and still catches japicmp's own 'Skipping execution' message. A domain agent may not rely on the withheld run's outputs (no bundle was published); it relies on a8fa991b's receipt once that is ready.)
- pr-2595: Once a8fa991b is ready at builds, that level is enough setup for B1 and B2, and the B claims stay open if its compat-SIDE.json shows japicmp's execution missing or skipped. (setup agent (Claude Opus 5.5): B1 and B2 need the executed japicmp cmp (its resolved oldVersion and its excludes), the candidate JAR the package phase built and the baseline JAR it resolved, each with digest and entries: the step keeps the mojo configuration Maven gave japicmp, its reports, effective-pom/active-profiles and artifacts-SIDE.json, and it exits non-zero when japicmp did not run, skipped or wrote no report. It decides no claim: which baseline and exclusions the plugin used, and the class-file magic, are the domain agent's observations.)
- pr-2595: Receipt a8fa991b (package-compatibility, builds, ready; offline run behind the closed door passed; no unlisted source, no redirect) is enough setup for B1 and B2, as J8 said; its task job 20261203-224142-pr-jsoup-2595-a2efbe-pr-2595-package-comp-4cc1c062 passed. (setup agent (Claude Opus 5.5): At each pin the package exited 0 and the japicmp 0.26.1 cmp execution ran (its header, its configuration and five reports, no skip in its own output). Its XML report names the baseline it compared: jsoup-1.23.2 (e9d8c8568566) at the fix and jsoup-1.23.1 (8b15e2b28eeb) at the parent. The mojo's configuration carries excludes [org.jsoup.internal.*] at the fix only. artifacts-SIDE.json lists the candidate jsoup-1.24.1-SNAPSHOT.jar (fix 1a31fd9c4679, which matches #2596's recorded JAR; parent 643b65216131) with both org/jsoup/Jsoup.class and org/jsoup/internal/Normalizer.class among its entries. These are the inputs B1 and B2 read; the baseline, the exclusion and the class-file magic stay the domain agent's observations, not setup's.)

**May not rely on:**

- revision `e333f6b60e216f31869aaad99e7146ee41dbae7b` of jsoup is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
- revision `444c5a5d9ebf958aa5e834841455bf74384b9297` of jsoup is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
