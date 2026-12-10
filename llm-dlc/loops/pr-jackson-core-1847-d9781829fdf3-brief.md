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
