# Jackson Core 2.x — retaining the selected field name after an excluded sibling

## Objective

Can a caller copy the projected object through Jackson’s streaming API and recover its one selected member?

## fasterxml/jackson-core#1847 · FilteringParserDelegate and INCLUDE_NON_NULL

**Change and revisions.** The landed 2.x backport widens the field-name condition in the secondary token loop. The comparison record identifies a single-parent landing matching the complete PR patch. Parent and target tip are `e596bb432b9ad2b3527783030ab8720f0219a75f`. The submitted head was `2af80fe7359c3752590920fb65b494ef40635b14`. The landed revision is `270c08b82c722458aae5fc6d2a47085872044e42`. [PR #1847](https://github.com/fasterxml/jackson-core/pull/1847) · [Immutable diff](https://github.com/fasterxml/jackson-core/compare/e596bb432b9ad2b3527783030ab8720f0219a75f...270c08b82c722458aae5fc6d2a47085872044e42) · [Comparison record](../../verification/projects/fasterxml/jackson-core/1847/e596bb432b9ad2b3527783030ab8720f0219a75f-270c08b82c722458aae5fc6d2a47085872044e42/comparison.json)

**Routing.** Decision digest `cea8f242dbe34bf5e6ef8442031e29fe07ec77b73b2e69cac070a03bea78db70` covers four paths. No audit requested, unknown changed inputs or proposed correction. [Frozen routing](pr-jackson-core-1847-d9781829fdf3-brief.routing.json) · [Executable plan](../../verification/projects/fasterxml/jackson-core/1847/e596bb432b9ad2b3527783030ab8720f0219a75f-270c08b82c722458aae5fc6d2a47085872044e42/plan.json)

| Subject | Consumer | Route and smallest prerequisite |
|---|---|---|
| subject-4ad396ecf24c · documentation | API readers | Source scope. Read the changed credits and version-note blobs for attribution and release intent. |
| subject-717b9bb83eab · shipped runtime | Shipped API callers | Build-proof on the original JVM. Requires the original module, ordered dependencies and observation JVM. |
| subject-ce32392dd550 · repository test | Upstream test authors | Source scope. Read the pinned test invocation and expected events. |

**Public scenario.** Create a fresh JsonFactory and call createParser(String) on `{"a":1,"b":2}`. Wrap the result in com.fasterxml.jackson.core.filter.FilteringParserDelegate with a TokenFilter overriding includeProperty(name) to return TokenFilter.INCLUDE_ALL for b and null otherwise, TokenFilter.Inclusion.INCLUDE_NON_NULL, and allowMultipleMatches=true. Call nextToken() through null (EOF), reading currentName() at FIELD_NAME and getIntValue() at VALUE_NUMBER_INT.

The following ordered streams include the final null read.

- **B** = START_OBJECT, FIELD_NAME(b), VALUE_NUMBER_INT(2), END_OBJECT, EOF.
- **M** = START_OBJECT, VALUE_NUMBER_INT(2), END_OBJECT, EOF. AThe following ordered streams include the final null read.

- **B** = START_OBJECT, FIELD_NAME(a), VALUE_NUMBER_INT(1), FIELD_NAME(b), VALUE_NUMBER_INT(2), END_OBJECT, EOF.

### Claims

| ID and role | Input or history | Expected parent → landed | Independent basis | What would refute it |
|---|---|---|---|---|
| q1 · Intent | Filter the original document, skipping a before selecting b. | M → B | Removing a leaves one named member. An integer in an object requires a preceding field name. | The parent supplies the name, or the fix drops, duplicates or mislabels any token. |
| q2 · Variation | Reverse only the input member order to {"b":2,"a":1}. | B → B | The first field matches on the ordinary token path on both pins. Skipping a later sibling should preserve the emitted pair. | Either revision loses b or emits the trailing sibling. |
| q3 · Control | Traverse the original document directly with the factory parser. | AB → AB | The literal input fixes both field names, integer values and their encounter order. | Either revision omits a member or changes a name, value, position or termination. |
| q4 · Challenge | Repeat the intent history with a fresh delegate. For each nextToken() call returning a token, copyCurrentEvent(parser) to a JsonGenerator over a StringWriter. Close the generator and reparse completed output with a fresh factory parser. | Writer rejects integer 2 inside the object while expecting a field name. → B on independent reparse | The generator enforces object grammar. Reparse identifies the surviving member independently of output spacing. | The parent copies successfully or the fix rejects the stream or reparses to anything except B. |

**Evidence and limits.** The inclusion contract admits tokens for a non-null filter. Here the selected field returns INCLUDE_ALL, so its name and scalar belong together. [TokenFilter.Inclusion](https://github.com/FasterXML/jackson-core/blob/270c08b82c722458aae5fc6d2a47085872044e42/src/main/java/com/fasterxml/jackson/core/filter/TokenFilter.java)

 The backport report describes a missing name after an excluded sibling. The landed test reads individual tokens, copies the object, and also covers an excluded nested object preceding two included fields. Counting matches or reading just the integer 2 would miss the malformed stream. These four rows predict the String-parser histories. The upstream token test exempts DataInput from its EOF assertion. [Pinned regression](https://github.com/FasterXML/jackson-core/blob/270c08b82c722458aae5fc6d2a47085872044e42/src/test/java/com/fasterxml/jackson/core/filter/BasicParserFilteringTest.java) · [Original 3.1 report](https://github.com/FasterXML/jackson-core/pull/1846)

**Earlier evidence and fixture EW-1.** Reuse the two-member document, selective filter, member reversal and writer challenge from `verification/projects/fasterxml/jackson-core/1846/2c6141a9916040d9013e0490d0d7859b63c11f76-7083c4c1f292bd285a083f493739ee3f4e42a006/plan.json`. Its [3.1 review](../../verification/projects/fasterxml/jackson-core/1846/2c6141a9916040d9013e0490d0d7859b63c11f76-7083c4c1f292bd285a083f493739ee3f4e42a006/review.md) observed the missing name on its parent and the named value on its merge. This case adds an unfiltered traversal of the identical document and binds the caller to the 2.x namespace, token names, inclusion mode and artifacts. Compare the actual histories and counts across branches. [Earlier results](java-pr-fast-follow-brief-results.md) · [Lookup](pr-jackson-core-1847-d9781829fdf3-brief.earlier-work.json)

**Technical notes.** Setup request `verification/setups/pr-jackson-core-1847-d9781829fdf3/request.json`, case `pr-1847`, currently has an empty task list. Record the missing operation or receipt if setup cannot bind the original `com.fasterxml.jackson.core:jackson-core:2.24.0-SNAPSHOT` JARs, compile and observation JDKs and ordered classpaths. Record the selected provider and its class digest per revision. Source `src/main/java/com/fasterxml/jackson/core/filter/FilteringParserDelegate.java` has Git blob IDs `9f560f8c4c96f414e36a51511b3f61c9102f3d46` and `aa83115ed7aa37124297517c197a88942b4a54cd` respectively. All observations use public in-memory calls. [Changed parser](https://github.com/FasterXML/jackson-core/blob/270c08b82c722458aae5fc6d2a47085872044e42/src/main/java/com/fasterxml/jackson/core/filter/FilteringParserDelegate.java) · [Build descriptor](https://github.com/FasterXML/jackson-core/blob/270c08b82c722458aae5fc6d2a47085872044e42/pom.xml)

For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-jackson-core-1847-d9781829fdf3/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-1847: landed-tests at `tests-run` (parent `e596bb432b9ad2b3527783030ab8720f0219a75f`, fix `270c08b82c722458aae5fc6d2a47085872044e42`), https://github.com/fasterxml/jackson-core/pull/1847
- pr-1847: rebuilt-inputs at `builds` (parent `e596bb432b9ad2b3527783030ab8720f0219a75f`, fix `270c08b82c722458aae5fc6d2a47085872044e42`), https://github.com/fasterxml/jackson-core/pull/1847
- pr-1847: caller-runtime at `builds` (parent `e596bb432b9ad2b3527783030ab8720f0219a75f`, fix `270c08b82c722458aae5fc6d2a47085872044e42`), https://github.com/fasterxml/jackson-core/pull/1847
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/pr-jackson-core-1847-d9781829fdf3/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-jackson-core-1847-d9781829fdf3/input-lock.json` (pinned, 8 entries).

### What is ready, at which level, by which receipt

- pr-1847: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/303ac0ad33b581ce6581441191e293a7cf399655dce6dc1156e7dd40d8486ca5.json` (1 fetch run and 1 offline run(s), 95 test(s) executed). Lock entries: `revision:jackson-core@270c08b82c722458aae5fc6d2a47085872044e42`, `revision:jackson-core@e596bb432b9ad2b3527783030ab8720f0219a75f`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:maven-wrapper-3.9.11-0a8e45f9de5adff0`. Job `20261210-104930-pr-jackson-core-1847-pr-1847-landed-tests-e6600abd`: passed.
- pr-1847: rebuilt-inputs at `builds`, by receipt `verification/readiness/receipts/36b52fca6af3f70f6041770b8b0abdfb28f0eaf5f0afb11e95c03470e26209e2.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-bom@a85d157eb1794229bc3d14abae56ff52d5ea1fcd`, `revision:jackson-core@270c08b82c722458aae5fc6d2a47085872044e42`, `revision:jackson-core@e596bb432b9ad2b3527783030ab8720f0219a75f`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:maven-wrapper-3.9.11-0a8e45f9de5adff0`. Job `20261210-104930-pr-jackson-core-1847-pr-1847-rebuilt-inpu-5a35f52e`: recorded-elsewhere.
- pr-1847: caller-runtime at `builds`, by receipt `verification/readiness/receipts/78d4a7e4dadd723def7cf646a320a3875034e0d6ce34a6546d7ddc19d345646d.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-core@270c08b82c722458aae5fc6d2a47085872044e42`, `revision:jackson-core@e596bb432b9ad2b3527783030ab8720f0219a75f`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:maven-wrapper-3.9.11-0a8e45f9de5adff0`. Job `20261210-104930-pr-jackson-core-1847-pr-1847-caller-runti-fff1d3be`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-1847: Kept the Proof Workflow's request and immutable pair (parent e596bb43, fix 270c08b8), with one correction: the source's mirror is this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/jackson-core.git (the named fasterxml/jackson-core.git does not exist), and its url uses the FasterXML organisation as the runner's source list spells it By the setup agent of llm-dlc/loops/pr-jackson-core-1847-d9781829fdf3-brief.md (Claude Opus 5.5): That mirror already holds both pins by their commit ids, so the pin job clones nothing; the pins themselves are unchanged
- J2. pr-1847: Build configuration: the task template (landed-tests) with the runtime closure kept, on this machine's JDK 21.0.13+9 and Maven 3.10.0 (the build profile's JDK; the plan pins no JDK), resolving from the local S mirror, Maven Central, then Central's snapshot repository; expand wrote landed-tests (tests-run), rebuilt-inputs (builds) and caller-runtime (builds), the last under the name the plan's route and both its roles (observation, compile) use By the setup agent of llm-dlc/loops/pr-jackson-core-1847-d9781829fdf3-brief.md (Claude Opus 5.5): The plan's setupTask and both environments name caller-runtime, so the proof stage looks the original 2.24.0-SNAPSHOT JARs and ordered runtime closure up under that name; the landed BasicParserFilteringTest run at the fix (and at the parent where it has the class) shows the build and costs little, and the brief's repository-test subject only reads the pinned test source
- J3. pr-1847: Rebuild the parent com.fasterxml.jackson:jackson-base (with jackson-bom) at 2.24.0-SNAPSHOT from FasterXML/jackson-bom, branch 2.x, by the one rule (skill step 4), rather than take whatever Central's snapshot repository serves; pinNetwork stays fetch so that the pin job brings the mirror's 2.x branch (absent from this mirror) up to date By the setup agent of llm-dlc/loops/pr-jackson-core-1847-d9781829fdf3-brief.md (Claude Opus 5.5): Both pins declare jackson-base:2.24.0-SNAPSHOT as parent and no repository on this machine holds it. 2.24.0 is unreleased, so a served snapshot is the branch's state at fetch time, not at the fix (2026-11-29), and Central expires snapshots (profile note, VF-097 item 12). #1825 made the same choice for 3.3.1-SNAPSHOT; #1698 rebuilt 2.18.11-SNAPSHOT after the snapshot had gone. The parent is a reconstruction of build configuration only; jackson-core's classes are compiled from the exact pinned sources
- J4. pr-1847: routingIndex names llm-dlc/loops/pr-jackson-core-1847-d9781829fdf3-brief.routing.json by its SHA-256; no routingSubject; no earlier receipt reused; EW-1 (the #1846 plan's fixtures) needs no setup By the setup agent of llm-dlc/loops/pr-jackson-core-1847-d9781829fdf3-brief.md (Claude Opus 5.5): Its one position is this pair with the decision build-proof. The executable row is subject-717b9bb83eab (shipped runtime); the documentation and repository-test rows are source scope and need only the pinned sources. The #1846 comparison is the 3.1 line (tools.jackson namespace), so its receipts are other pins and another artifact; EW-1 is a caller-side fixture the domain agent recompiles against this case's caller-runtime JARs
- J5. pr-1847: The receipts are enough for the brief: caller-runtime (readiness 78d4a7e4dadd, builds) serves the plan's route and its observation and compile roles with each pin's jackson-core-2.24.0-SNAPSHOT JAR and runtime closure on JDK 21.0.13+9 (Temurin); landed-tests (readiness 303ac0ad33b5, tests-run) shows the landed BasicParserFilteringTest run. Setup is complete with no fallback; the provider's class digest per revision is the domain agent's to read from the receipts' archives By the setup agent of llm-dlc/loops/pr-jackson-core-1847-d9781829fdf3-brief.md (Claude Opus 5.5): All three resolutions passed offline in one round with the door closed and no unlisted source. landed-tests executed 95 tests (49 at the fix, 46 at the parent, whose BasicParserFilteringTest lacks the landed methods); both sides' builds are bound to their resolutions' archives, with FilteringParserDelegate.class as the binding control. The runtime closure of jackson-core is its JAR alone, so a caller's class path is that JAR plus the JDK, written with jobs/classpath.py. Condition: both pins were built against jackson-base/jackson-bom 2.24.0-SNAPSHOT rebuilt from jackson-bom a85d157e (J3), a reconstruction of build configuration only

### What a domain agent may and may not rely on

**May rely on:**

- pr-1847 landed-tests: ready at `tests-run` by receipt `303ac0ad33b5`: the task ran through with no network on the base and the bundle the receipt names, and 95 test(s) executed.
- pr-1847 landed-tests: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 303ac0ad33b5 --module MODULE`), not by hand.
- pr-1847 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1847 landed-tests: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 303ac0ad33b5 --module MODULE`), not by hand.
- pr-1847 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1847 landed-tests: it starts from the build profile of fasterxml/jackson-core (package-version-template); each side's record says which of its settings applied to that tree.
- pr-1847 rebuilt-inputs: ready at `builds` by receipt `36b52fca6af3`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1847 rebuilt-inputs: its inputs were rebuilt (jackson-bom at a85d157eb179, committed 2026-11-07T23:49:51+00:00) and kept as the tree 8039c2b0acaa (2 file(s)), which the case's other tasks read at their door.
- pr-1847 caller-runtime: ready at `builds` by receipt `78d4a7e4dadd`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1847 caller-runtime: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 78d4a7e4dadd --module MODULE`), not by hand.
- pr-1847 caller-runtime: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1847 caller-runtime: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 78d4a7e4dadd --module MODULE`), not by hand.
- pr-1847 caller-runtime: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1847 caller-runtime: it starts from the build profile of fasterxml/jackson-core (package-version-template); each side's record says which of its settings applied to that tree.

**May not rely on:**

- pr-1847 landed-tests: an unreleased input is a reconstruction: jackson-bom at a85d157eb179 (2.24.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 8039c2b0acaa. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- pr-1847 caller-runtime: an unreleased input is a reconstruction: jackson-bom at a85d157eb179 (2.24.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 8039c2b0acaa. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- revision `e596bb432b9ad2b3527783030ab8720f0219a75f` of jackson-core is pinned by its id alone: unsigned (no signature).
- revision `270c08b82c722458aae5fc6d2a47085872044e42` of jackson-core is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `a85d157eb1794229bc3d14abae56ff52d5ea1fcd` of jackson-bom is pinned by its id alone: unsigned (no signature).
- revision `a85d157eb1794229bc3d14abae56ff52d5ea1fcd` of jackson-bom: its Maven wrapper names `https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
