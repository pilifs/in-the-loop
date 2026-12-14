# Spring Batch · Failure recovery, checkpoints and callback order

**10 merged pull requests · 41 claims · spring-projects/spring-batch**

## Objective

Check which state survives a failed open, a partial read, a skipped item or a change of writer. Trace return values, callback arguments and resource ownership through cleanup. For restart, pass a genuine saved context to a second reader.

Every expected outcome is a prediction for the stated inputs. Record each side separately. A result on a later Spring revision cannot settle a claim here.

| Case | Merged PR | What the caller should be able to observe |
|---|---|---|
| **J01** | [#5050](https://github.com/spring-projects/spring-batch/pull/5050) | Reject unnamed job parameters at construction |
| **J02** | [#5367](https://github.com/spring-projects/spring-batch/pull/5367) | Combining statuses must leave an existing reference intact |
| **J03** | [#5393](https://github.com/spring-projects/spring-batch/pull/5393) | Keep nullable numeric record fields distinct from zero |
| **J04** | [#4885](https://github.com/spring-projects/spring-batch/pull/4885) | Reject ambiguous flat-file mapping at build time |
| **J05** | [#5046](https://github.com/spring-projects/spring-batch/pull/5046) | Forward the stream lifecycle through a mapping writer |
| **J06** | [#5282](https://github.com/spring-projects/spring-batch/pull/5282) | Preserve the original JSON resource failure during cleanup |
| **J07** | [#5540](https://github.com/spring-projects/spring-batch/pull/5540) | Close an idle paging reader without acquiring a manager |
| **J08** | [#5532](https://github.com/spring-projects/spring-batch/pull/5532) | Deliver skip callbacks to an annotation-only listener |
| **J09** | [#3682](https://github.com/spring-projects/spring-batch/pull/3682) | Resume a directly constructed JSON reader at the next item |
| **J10** | [#733](https://github.com/spring-projects/spring-batch/pull/733) | Treat hash-prefixed lines as data when comments are disabled |

## Setup and shared fixtures

No dedicated Batch profile was present in the reviewed checkout. Detect the build and compatible JDK at each pin. The first eight cases use module POMs and the last two use the older Gradle build. Keep the two package generations and their Jackson versions separate. Use recording collaborators and in-memory resources. No database or application server is required.

Use the original module on each side with the same independently compiled caller wherever the API permits. Record the ordered classpath, compiler and runtime JDKs, artifact digests and resources. Reuse a deployment only when its pins and inputs match. Isolate static or thread-local state between histories. A fallback or partial build needs an explicit coverage limit.

For an imported whole brief, register any missing comparisons inside the owning setup workspace, using the exact URLs and pins in these sections. Use one setup request with distinct case identities. Preserve the first stop on any withheld position and continue independent cases.

**EW-1** · Share the history for a named flat-file reader over a byte-array resource. Record builder outcome, ordered line and mapping calls, returned items, EOF and close. Use pin-specific adapters for the older Gradle builder and the Maven builder. Keep incompatible classes off each other’s classpaths.

## Evidence to return

Register every claim, control and challenge before measurement. Keep a fresh receiver per row except where a history explicitly retains state. Read sequences in the specified order. Capture exception type, cause and subsequent state separately. Record the plausible alternative that each challenge can distinguish.

Report bounded proof, counterexample, finite JVM observation and open question separately. A test result or isolated example cannot establish a universal property. Report which behavior changed as intended, which stayed fixed, which differed unexpectedly and what remains outside the evidence. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

## J01 · spring-projects/spring-batch#5050 — Reject unnamed job parameters at construction

Require a name even when the value is valid, and identify the actual missing argument when the value is absent.

**Merged [#5050](https://github.com/spring-projects/spring-batch/pull/5050)** · [Full comparison](https://github.com/spring-projects/spring-batch/compare/b848638e5798a19d847798891b586908426487b0...d6ce9f60c3b89076224ed6ffc016b59bf1547b7e) · [Routing](#comparison-index)

Parent `b848638e5798a19d847798891b586908426487b0` → landed `d6ce9f60c3b89076224ed6ffc016b59bf1547b7e`

**Public scenario.** Construct `new JobParameter<String>(name, value, String.class, true)`. Record the exception class and message, or read `name()`, `value()`, `type()` and `identifying()` from the returned record.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| J01.1 · Intent | Use `(null, "v")` for name and value. | Record `(null,"v",String.class,true)` → `IllegalArgumentException` with `name must not be null`. | The constructor requires a name for every parameter in the namespace. | A parent rejection or an unnamed record on the merge. |
| J01.2 · Variation | Change only `identifying` to `false`. | Same unnamed record with flag `false` → the same name error. | The flag selects participation in job identity, independently of naming. | Only identifying parameters reject the missing name. |
| J01.3 · Control | Use `("p","v")`. | Both return `("p","v",String.class,true)`. | Every required input is present. | Any exception or altered component. |
| J01.4 · Challenge | Call the three-argument constructor with `("p",null,String.class)`. | Both throw `IllegalArgumentException`. The message changes from `name must not be null` to `value must not be null`. | The overload supplies the identifying flag. Only the value is absent. | Either accepts the input or the merge blames the name. |

**Evidence and limits.** Issue #5049 describes the duplicate value check. The added tests distinguish all three null arguments on the four-argument entry. A generic rejection test misses the misleading diagnostic. The overload and flag variation extend the regression.

**Technical notes.** Use `spring-batch-core` and its Spring Core assertions. The four-component record is the 6.0-era API. The constructor and component accessors require no repository.

**Earlier work and fixture.** No earlier fixture for this repository surfaced in the reviewed checkout. Start from the pinned sources below.

**Sources.** [Parent source](https://github.com/spring-projects/spring-batch/blob/b848638e5798a19d847798891b586908426487b0/spring-batch-core/src/main/java/org/springframework/batch/core/job/parameters/JobParameter.java) · [JobParameter.java](https://github.com/spring-projects/spring-batch/blob/d6ce9f60c3b89076224ed6ffc016b59bf1547b7e/spring-batch-core/src/main/java/org/springframework/batch/core/job/parameters/JobParameter.java) · [JobParameterTests.java](https://github.com/spring-projects/spring-batch/blob/d6ce9f60c3b89076224ed6ffc016b59bf1547b7e/spring-batch-core/src/test/java/org/springframework/batch/core/JobParameterTests.java) · [spring-batch-core/pom.xml](https://github.com/spring-projects/spring-batch/blob/d6ce9f60c3b89076224ed6ffc016b59bf1547b7e/spring-batch-core/pom.xml) · [Related #5049](https://github.com/spring-projects/spring-batch/issues/5049)

## J02 · spring-projects/spring-batch#5367 — Combining statuses must leave an existing reference intact

Attaching the right-hand failure during `and` should produce a value without changing the receiver seen by another caller.

**Merged [#5367](https://github.com/spring-projects/spring-batch/pull/5367)** · [Full comparison](https://github.com/spring-projects/spring-batch/compare/2dd83d7342fe29e37147ecde4c389dacbdde906c...c91b8ac7b34b9738b2aba93ebe28b4024062545b) · [Routing](#comparison-index)

Parent `2dd83d7342fe29e37147ecde4c389dacbdde906c` → landed `c91b8ac7b34b9738b2aba93ebe28b4024062545b`

**Public scenario.** Use fresh `a = new ExitStatus("FAILED","d")` and `b = new ExitStatus("FAILED","d",e)` with a unique exception `e`. Keep aliases to both. Capture the result of `a.and(b)` and read each object’s code, description and exception by identity. Reset the pair for each row.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| J02.1 · Intent | Combine `a.and(b)` with duplicate descriptions. | Result has `("FAILED","d",e)` on both. The alias to `a` changes from carrying `e` on the parent to retaining `null` on the merge. `b` keeps `e` on both. | An immutable status must preserve all existing aliases. Equal descriptions need no concatenation. | The merge contaminates `a`, loses `e` or duplicates the description. |
| J02.2 · Variation | Reverse only the operands to `b.and(a)`. | Both yield `("FAILED","d",e)` with `b` still carrying `e` and `a` still clear. | The second operand contributes neither a new description nor a failure. | A missing failure or a change to either operand. |
| J02.3 · Control | Call `a.and(null)`. | Both return the same `a` with `("FAILED","d",null)`. | The null identity rule is explicit in `and` documentation. | Replacement or any changed field. |
| J02.4 · Challenge | Compute `first = a.and(b)`, then combine the original `a` with a fresh twin of `b` carrying a different exception `f`. | `first.getExitException()` changes to `f` on the parent → still `e` on the merge. The second result carries `f` on both. | A later operation on a shared input must leave an earlier immutable result usable. | The merge rewrites `first` or returns the old failure in the second result. |
| J02.5 · Remaining defect | On a fresh `b`, read `b.replaceExitCode("STOPPED")`. | Predict both return `("STOPPED","d",null)` while `b` retains `e`. The promised preservation of the other properties would require `e` in the result. | The public replacement contract preserves other properties, but both revisions call the two-argument constructor. | Either replacement retains `e`, or the observed state differs from the prediction. |

**Evidence and limits.** Issue #5366 reports mutation through the setter. The common `and` entry reaches that risk without linking a removed method. Checking only the combined status misses changes to the receiver. The separate replacement prediction follows from both pinned sources and awaits a run.

**Technical notes.** Use `spring-batch-core` and Spring Core string support. Use fresh values throughout so a shared static constant cannot carry state across cases. Compare exception references within each run. The same diff updates a sample configuration. The claims cover the core value object only. Retain the sample as unexamined application behavior.

**Earlier work and fixture.** No earlier fixture for this repository surfaced in the reviewed checkout. Start from the pinned sources below.

**Sources.** [Parent source](https://github.com/spring-projects/spring-batch/blob/2dd83d7342fe29e37147ecde4c389dacbdde906c/spring-batch-core/src/main/java/org/springframework/batch/core/ExitStatus.java) · [ExitStatus.java](https://github.com/spring-projects/spring-batch/blob/c91b8ac7b34b9738b2aba93ebe28b4024062545b/spring-batch-core/src/main/java/org/springframework/batch/core/ExitStatus.java) · [ExitStatusTests.java](https://github.com/spring-projects/spring-batch/blob/c91b8ac7b34b9738b2aba93ebe28b4024062545b/spring-batch-core/src/test/java/org/springframework/batch/core/ExitStatusTests.java) · [spring-batch-core/pom.xml](https://github.com/spring-projects/spring-batch/blob/c91b8ac7b34b9738b2aba93ebe28b4024062545b/spring-batch-core/pom.xml) · [Related #5366](https://github.com/spring-projects/spring-batch/issues/5366)

## J03 · spring-projects/spring-batch#5393 — Keep nullable numeric record fields distinct from zero

Allow an empty numeric token to map to a null boxed record component while preserving the other named fields.

**Merged [#5393](https://github.com/spring-projects/spring-batch/pull/5393)** · [Full comparison](https://github.com/spring-projects/spring-batch/compare/899411a7bfc4da01ed8260c7c709c61d1488deac...5ef9af379755ce6d5ec34945e72f98cc085f3a13) · [Routing](#comparison-index)

Parent `899411a7bfc4da01ed8260c7c709c61d1488deac` → landed `5ef9af379755ce6d5ec34945e72f98cc085f3a13`

**Public scenario.** Define `public record User(Integer id, String name)`. Give `new RecordFieldSetMapper<>(User.class)` a `DefaultFieldSet` built from token and name arrays. Call `mapFieldSet`, then read `id()` and `name()` or capture the exception.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| J03.1 · Intent | Map `["","foo"]` with names `["id","name"]`. | `IllegalArgumentException` naming `id` → `User(null,"foo")`. | An empty numeric token converts to an absent boxed value. The record accepts null. | The merge rejects the field, inserts zero or loses `"foo"`. |
| J03.2 · Variation | Reverse only the order of the named pairs to `name="foo"` followed by `id=""`. | Same `id` conversion rejection → `User(null,"foo")`. | The mapper documents matching by component name. | Mapping follows physical position or a different field fails. |
| J03.3 · Control | Supply `["0","foo"]` in original order. | Both return `User(0,"foo")`. | The explicit numeric zero is present. | Either treats zero as absent or changes the name. |
| J03.4 · Challenge | Reuse one mapper on `id="7"` then `id=""`, retaining the first record. Keep `name="foo"` throughout. | Both retain `User(7,"foo")`. Second mapping rejects `id` → yields a distinct `User(null,"foo")`. | Each canonical constructor call uses that row alone. | The merge leaks `7` into the second record or changes the first. |

**Evidence and limits.** Issue #5392 identifies the converter’s null result. The landed test checks the boxed id on the empty token. Success alone would allow a zero substitute. Primitive components and malformed nonempty numbers are outside this claim.

**Technical notes.** Use `spring-batch-infrastructure`, Spring Beans, and the default conversion service from the same build. Compile the public record with discoverable canonical component names. No file reader is needed.

**Earlier work and fixture.** No earlier fixture for this repository surfaced in the reviewed checkout. Start from the pinned sources below.

**Sources.** [Parent source](https://github.com/spring-projects/spring-batch/blob/899411a7bfc4da01ed8260c7c709c61d1488deac/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/file/mapping/RecordFieldSetMapper.java) · [RecordFieldSetMapper.java](https://github.com/spring-projects/spring-batch/blob/5ef9af379755ce6d5ec34945e72f98cc085f3a13/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/file/mapping/RecordFieldSetMapper.java) · [RecordFieldSetMapperTests.java](https://github.com/spring-projects/spring-batch/blob/5ef9af379755ce6d5ec34945e72f98cc085f3a13/spring-batch-infrastructure/src/test/java/org/springframework/batch/infrastructure/item/file/mapping/RecordFieldSetMapperTests.java) · [spring-batch-infrastructure/pom.xml](https://github.com/spring-projects/spring-batch/blob/5ef9af379755ce6d5ec34945e72f98cc085f3a13/spring-batch-infrastructure/pom.xml) · [Related #5392](https://github.com/spring-projects/spring-batch/issues/5392)

## J04 · spring-projects/spring-batch#4885 — Reject ambiguous flat-file mapping at build time

A caller supplying both a target class and a custom field mapper should learn of the conflict before any line is read.

**Merged [#4885](https://github.com/spring-projects/spring-batch/pull/4885)** · [Full comparison](https://github.com/spring-projects/spring-batch/compare/673cfe3013ccc3f73df4b05f894bb5e1ece48f06...c329b9fd9b4559ad1bc952119718994933db5817) · [Routing](#comparison-index)

Parent `673cfe3013ccc3f73df4b05f894bb5e1ece48f06` → landed `c329b9fd9b4559ad1bc952119718994933db5817`

**Public scenario.** Create a named `FlatFileItemReaderBuilder<Row>` for a public `record Row(String value)` and a `ByteArrayResource` with one line `A`. Supply one `lineTokenizer` that returns a named `DefaultFieldSet` for `value`. Set `targetType(Row.class)` then a counting `fieldSetMapper` returning `Row("custom")`. Call `build()`. On success, open with a fresh `ExecutionContext`, read to EOF and close.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| J04.1 · Intent | Configure both options in the stated order. | Build and read `Row("A")`, then `null` → `IllegalStateException` at build identifying the two conflicting options. Zero custom calls on both. | Issue #4757 reports the ignored mapper. The two possible mappings deliberately disagree. | The merge builds, rejects only when reading, or reports a tokenizer error. |
| J04.2 · Variation | Reverse only the two mapping setter calls. | Same `Row("A")`, then `null` → same build failure, with zero custom calls. | The ambiguity depends on which options are present. | Reversing the setters allows the merge to build or calls the custom mapper on the parent. |
| J04.3 · Control | Omit the custom mapper. | Both build, return `Row("A")` and reach EOF. | The single token names the sole record component. | A false conflict or missing value. |
| J04.4 · Challenge | Keep the custom mapper alone and count calls through EOF. | Both build, return `Row("custom")`, then `null`, and invoke the mapper exactly once. | A sole explicit mapper controls every data line. Its distinct value identifies the active path. | A silent fallback to the raw value or an extra invocation at EOF. |

**Evidence and limits.** The PR test checks the build failure. The issue proposed a different exception name, so the prediction follows the actual `IllegalStateException` in the test. Building without ever reading cannot show what won on the parent.

**Technical notes.** Use `spring-batch-infrastructure` at these pins, with the older `org.springframework.batch.item` package and Spring Core’s in-memory resource. Do not set a whole-line mapper, which selects a different builder branch.

**Earlier work and fixture.** EW-1 adds competing mapping choices and counts custom mapper calls. No prior deployment for this repository was identified.

**Sources.** [Parent source](https://github.com/spring-projects/spring-batch/blob/673cfe3013ccc3f73df4b05f894bb5e1ece48f06/spring-batch-infrastructure/src/main/java/org/springframework/batch/item/file/builder/FlatFileItemReaderBuilder.java) · [FlatFileItemReaderBuilder.java](https://github.com/spring-projects/spring-batch/blob/c329b9fd9b4559ad1bc952119718994933db5817/spring-batch-infrastructure/src/main/java/org/springframework/batch/item/file/builder/FlatFileItemReaderBuilder.java) · [FlatFileItemReaderBuilderTests.java](https://github.com/spring-projects/spring-batch/blob/c329b9fd9b4559ad1bc952119718994933db5817/spring-batch-infrastructure/src/test/java/org/springframework/batch/item/file/builder/FlatFileItemReaderBuilderTests.java) · [spring-batch-infrastructure/pom.xml](https://github.com/spring-projects/spring-batch/blob/c329b9fd9b4559ad1bc952119718994933db5817/spring-batch-infrastructure/pom.xml) · [Related #4757](https://github.com/spring-projects/spring-batch/issues/4757)

## J05 · spring-projects/spring-batch#5046 — Forward the stream lifecycle through a mapping writer

A caller discovering stream support through an item writer should be able to open, checkpoint and close a stateful downstream writer.

**Merged [#5046](https://github.com/spring-projects/spring-batch/pull/5046)** · [Full comparison](https://github.com/spring-projects/spring-batch/compare/114f0f3148f6e0225b960343029dec5994645838...63c970d413508552a9c01cfeb34efa7ae4d20c1d) · [Routing](#comparison-index)

Parent `114f0f3148f6e0225b960343029dec5994645838` → landed `63c970d413508552a9c01cfeb34efa7ae4d20c1d`

**Public scenario.** Store a `MappingItemWriter<String,Integer>` mapping `String::length` in an `ItemWriter<String>` variable. Supply a recording `ItemStreamWriter<Integer>`. If the outer writer is an `ItemStream`, open it with context `c`, then always call `write(Chunk.of("a","bbb"))`. If stream-capable, update with `c` and close. Record ordered events, mapped items and context identity.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| J05.1 · Intent | Use the stream-capable downstream. | `[write(1,3)]` → `[open(c),write(1,3),update(c),close]`, exactly once each. | The decorator contract includes downstream state management. The lengths follow directly from the two strings. | Missing, duplicate or reordered calls, or a substituted context. |
| J05.2 · Variation | Reverse only the chunk to `["bbb","a"]`. | `[write(3,1)]` → `[open(c),write(3,1),update(c),close]`. | A pointwise mapping retains encounter order. | Sorted, stale or reversed lengths. |
| J05.3 · Control | Supply a plain recording `ItemWriter<Integer>` without stream methods. | Only `[write(1,3)]` reaches the downstream on both and the caller finishes normally. | An ordinary writer offers no lifecycle callbacks. | A cast failure, skipped write or duplicate write. |
| J05.4 · Challenge | Pass a different context `d` at update. Have the downstream write the number of items to key `seen` on its update argument. | Parent leaves both empty. Merge stores `2` in `d` alone, with event order `open(c),write(1,3),update(d),close`. | The checkpoint belongs to the argument of update. Reading both contexts exposes a cached open argument. | A missing count, a write into `c`, or an incorrect downstream count. |

**Evidence and limits.** The PR adds ordered delegation tests and a plain writer test. Probing the interface alone misses a decorator that exposes empty methods. The distinct update context tests forwarding directly, outside a managed step.

**Technical notes.** Use `spring-batch-infrastructure` with its `infrastructure.item` API. The common caller only invokes lifecycle methods through `ItemStream`, avoiding a dependency on the new concrete methods.

**Earlier work and fixture.** No earlier fixture for this repository surfaced in the reviewed checkout. Start from the pinned sources below.

**Sources.** [Parent source](https://github.com/spring-projects/spring-batch/blob/114f0f3148f6e0225b960343029dec5994645838/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/support/MappingItemWriter.java) · [MappingItemWriter.java](https://github.com/spring-projects/spring-batch/blob/63c970d413508552a9c01cfeb34efa7ae4d20c1d/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/support/MappingItemWriter.java) · [MappingItemWriterTests.java](https://github.com/spring-projects/spring-batch/blob/63c970d413508552a9c01cfeb34efa7ae4d20c1d/spring-batch-infrastructure/src/test/java/org/springframework/batch/infrastructure/item/support/MappingItemWriterTests.java) · [spring-batch-infrastructure/pom.xml](https://github.com/spring-projects/spring-batch/blob/63c970d413508552a9c01cfeb34efa7ae4d20c1d/spring-batch-infrastructure/pom.xml)

## J06 · spring-projects/spring-batch#5282 — Preserve the original JSON resource failure during cleanup

Closing a JSON reader after its input stream could not be acquired should leave the opening failure as the sole error.

**Merged [#5282](https://github.com/spring-projects/spring-batch/pull/5282)** · [Full comparison](https://github.com/spring-projects/spring-batch/compare/ed3b2a9f55f811ce7b589559150a16626633c44e...28b7509e25bc29282a7eafc66efd51f174670457) · [Routing](#comparison-index)

Parent `ed3b2a9f55f811ce7b589559150a16626633c44e` → landed `28b7509e25bc29282a7eafc66efd51f174670457`

**Public scenario.** Use a fresh `GsonJsonObjectReader<Map>` with `Map.class`. Pass an `AbstractResource` reporting existing and readable whose `getInputStream()` records one attempt and throws a unique `IOException e`. Capture `open(resource)` and a subsequent `close()` separately so neither outcome can hide the other.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| J06.1 · Intent | Fail acquisition on the Gson reader. | Both expose `e` on open after one attempt. Close throws `NullPointerException` → returns normally. | No resource was handed out, so cleanup has nothing to release. | A second attempt, loss of `e`, or a merge cleanup exception. |
| J06.2 · Variation | Change only the reader provider to `JacksonJsonObjectReader<Map>(Map.class)`. | Same `e` on open and same `NullPointerException` → normal close. | The acquisition failure precedes parser-specific work. | Only one provider tolerates cleanup. |
| J06.3 · Control | For each provider open an in-memory `[]` with a stream that records whether it was closed. Read once and close. | Both read `null`, finish normally and leave the stream closed. | An empty array has no items, but its stream is owned by the reader. | A phantom item or a leaked stream. |
| J06.4 · Challenge | Wrap each failing provider in `new JsonItemReader<>(resource, provider)`. Open with an empty `ExecutionContext`, then close separately. | Both opens throw `ItemStreamException` caused by `e`. Close throws `ItemStreamException` caused by `NullPointerException` → returns normally. | The public wrapper reports each phase separately. An opening error cannot require a second failure. | Wrong cause, swallowed opening failure or a second exception on the merge. |

**Evidence and limits.** Issue #5281 reports the wrapped failure. The PR touches both providers and adds no test. The existing wrapper tests cover neighboring resource checks. A never-opened reader alone misses the failed acquisition history.

**Technical notes.** Use `spring-batch-infrastructure`, Gson and Jackson 3 (`tools.jackson.core:jackson-databind`). Both readers changed. [Jackson implementation](https://github.com/spring-projects/spring-batch/blob/28b7509e25bc29282a7eafc66efd51f174670457/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/json/JacksonJsonObjectReader.java) uses the Jackson 3 mapper. Check the closed flag without imposing a close count on nested streams.

**Earlier work and fixture.** No earlier fixture for this repository surfaced in the reviewed checkout. Start from the pinned sources below.

**Sources.** [Parent source](https://github.com/spring-projects/spring-batch/blob/ed3b2a9f55f811ce7b589559150a16626633c44e/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/json/GsonJsonObjectReader.java) · [GsonJsonObjectReader.java](https://github.com/spring-projects/spring-batch/blob/28b7509e25bc29282a7eafc66efd51f174670457/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/json/GsonJsonObjectReader.java) · [JsonItemReaderTests.java](https://github.com/spring-projects/spring-batch/blob/28b7509e25bc29282a7eafc66efd51f174670457/spring-batch-infrastructure/src/test/java/org/springframework/batch/infrastructure/item/json/JsonItemReaderTests.java) · [spring-batch-infrastructure/pom.xml](https://github.com/spring-projects/spring-batch/blob/28b7509e25bc29282a7eafc66efd51f174670457/spring-batch-infrastructure/pom.xml) · [Related #5281](https://github.com/spring-projects/spring-batch/issues/5281)

## J07 · spring-projects/spring-batch#5540 — Close an idle paging reader without acquiring a manager

Closing an initialized but unopened JPA paging reader should finish cleanly while preserving normal resource release and reader reset.

**Merged [#5540](https://github.com/spring-projects/spring-batch/pull/5540)** · [Full comparison](https://github.com/spring-projects/spring-batch/compare/c15bfcea73563f46fa030e1e978c50666b422019...2c02bb783ae8461c697ce47c1966a8da01ef2278) · [Routing](#comparison-index)

Parent `c15bfcea73563f46fa030e1e978c50666b422019` → landed `2c02bb783ae8461c697ce47c1966a8da01ef2278`

**Public scenario.** Construct `JpaPagingItemReader<Object>` with a recording `EntityManagerFactory`. Set query string `select o from Object o` and call `afterPropertiesSet()`. Record calls to `createEntityManager(Map)` and to each returned manager’s `close()`. Use fresh `ExecutionContext` objects and capture errors from open and close separately. Never call `read()`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| J07.1 · Intent | Call `close()` without opening. | `ItemStreamException` caused by `NullPointerException` → normal return. No factory or manager calls on either. | The reader has acquired no manager. The issue reports the parent wrapper and cause. | The merge allocates a manager, throws or calls a collaborator. |
| J07.2 · Variation | Insert only a failed `open` before close. The factory throws a unique `IllegalStateException e` on its first call. | Both opens throw `ItemStreamException` caused by `e`. Close fails as above → returns normally. One acquisition attempt and zero manager closes on each. | A failed creation also leaves no acquired manager. | The merge masks `e`, retries acquisition or fails cleanup. |
| J07.3 · Control | Open successfully once and close once. | Both return normally with trace `[create(m1),close(m1)]`. | A successfully acquired manager must be released. | An omitted or duplicate release. |
| J07.4 · Challenge | After the failed open and cleanup in the variation, retry open on the same reader with the factory now succeeding, then close if opened. | Parent retry fails with `ItemStreamException` caused by `IllegalStateException` before a second factory call → merge acquires and closes `m2` exactly once on attempt two. | The paging base marks the reader initialized before acquisition. Its close resets that state, making a second open possible. | Parent can reopen, or merge returns normally from cleanup but rejects the next open. |

**Evidence and limits.** Issue #5539 and the landed tests describe the unused and normally opened paths. The failed-open retry is a prediction from the paging superclass. A null check that returns before superclass cleanup would pass the first observation.

**Technical notes.** Use `spring-batch-infrastructure` with Jakarta Persistence interfaces and recording proxies. No provider or database is needed. [Paging lifecycle](https://github.com/spring-projects/spring-batch/blob/2c02bb783ae8461c697ce47c1966a8da01ef2278/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/database/AbstractPagingItemReader.java) defines reset after close.

**Earlier work and fixture.** No earlier fixture for this repository surfaced in the reviewed checkout. Start from the pinned sources below.

**Sources.** [Parent source](https://github.com/spring-projects/spring-batch/blob/c15bfcea73563f46fa030e1e978c50666b422019/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/database/JpaPagingItemReader.java) · [JpaPagingItemReader.java](https://github.com/spring-projects/spring-batch/blob/2c02bb783ae8461c697ce47c1966a8da01ef2278/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/database/JpaPagingItemReader.java) · [JpaPagingItemReaderTests.java](https://github.com/spring-projects/spring-batch/blob/2c02bb783ae8461c697ce47c1966a8da01ef2278/spring-batch-infrastructure/src/test/java/org/springframework/batch/infrastructure/item/database/JpaPagingItemReaderTests.java) · [spring-batch-infrastructure/pom.xml](https://github.com/spring-projects/spring-batch/blob/2c02bb783ae8461c697ce47c1966a8da01ef2278/spring-batch-infrastructure/pom.xml) · [Related #5539](https://github.com/spring-projects/spring-batch/issues/5539)

## J08 · spring-projects/spring-batch#5532 — Deliver skip callbacks to an annotation-only listener

A skip-only listener registered as an object should receive the actual skipped events in the order a sequential step encounters them.

**Merged [#5532](https://github.com/spring-projects/spring-batch/pull/5532)** · [Full comparison](https://github.com/spring-projects/spring-batch/compare/980f8ccd7a4371108a890c1ee9204cdac7370b2e...abb16b8b795846ce2f7661636e23bc3b19e3de98) · [Routing](#comparison-index)

Parent `980f8ccd7a4371108a890c1ee9204cdac7370b2e` → landed `abb16b8b795846ce2f7661636e23bc3b19e3de98`

**Public scenario.** Create `new StepBuilder("step",new ResourcelessJobRepository()).<String,String>chunk(1)` with a sequential reader consuming tokens, processor and writer. Tokens `R`, `P`, `W` throw `IllegalStateException` at read, process and write respectively, with the token as message. Consume `R` before throwing. Pass other tokens through. Enable `faultTolerant().skip(IllegalStateException.class)`. Use `listener(Object)` with public methods annotated only `@OnSkipInRead`, `@OnSkipInProcess`, `@OnSkipInWrite`. Build and execute with a fresh `StepExecution` as in the test. Record exit code, total skips and ordered callback phase, item where available, and cause message.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| J08.1 · Intent | Consume `[R,P,W]` then EOF. | Both finish `COMPLETED` with three skips. Callback log `[]` → `[read(R),process(P,P),write(W,W)]`. | The source sequence fixes failure phase and message. A chunk size of one serializes the observations. | Skipped counts agree but an event is absent, duplicated or misattributed. |
| J08.2 · Variation | Reverse only the tokens to `[W,P,R]`. | Both complete with three skips. `[]` → `[write(W,W),process(P,P),read(R)]`. | Single-item execution preserves encounter order even when phases reverse. | An order fixed by annotation type or a dropped final read skip. |
| J08.3 · Control | Consume `[A,B]` with no failures. | Both complete, write `[A,B]` in order, report zero skips and emit no skip events. | Neither item met a skip condition. | A false callback or a lost successful item. |
| J08.4 · Challenge | On `[R,P,W]`, run three fresh steps, each with just one of the three annotated methods. | Every run completes with three skips. Each parent log is empty. Each merge log contains only its own corresponding event from intent, once. | One recognized method can enable a proxy for all methods. Isolating each one tests independent discovery. | The three-method case works but any single annotation stays silent. |

**Evidence and limits.** Issue #5531 and the upstream test show why a correct skip count alone is insufficient. That test uses all three annotations on a single object. Separate listeners distinguish complete discovery from recognizing just one annotation.

**Technical notes.** Use `spring-batch-core` and its matching infrastructure and Spring AOP dependencies. A direct `step.execute` with the test’s in-memory job and step objects exercises proxy discovery. Omit executors, extra listener annotations, typed listener interfaces and external repositories.

**Earlier work and fixture.** No earlier fixture for this repository surfaced in the reviewed checkout. Start from the pinned sources below.

**Sources.** [Parent source](https://github.com/spring-projects/spring-batch/blob/980f8ccd7a4371108a890c1ee9204cdac7370b2e/spring-batch-core/src/main/java/org/springframework/batch/core/step/builder/ChunkOrientedStepBuilder.java) · [ChunkOrientedStepBuilder.java](https://github.com/spring-projects/spring-batch/blob/abb16b8b795846ce2f7661636e23bc3b19e3de98/spring-batch-core/src/main/java/org/springframework/batch/core/step/builder/ChunkOrientedStepBuilder.java) · [ChunkOrientedStepTests.java](https://github.com/spring-projects/spring-batch/blob/abb16b8b795846ce2f7661636e23bc3b19e3de98/spring-batch-core/src/test/java/org/springframework/batch/core/step/item/ChunkOrientedStepTests.java) · [spring-batch-core/pom.xml](https://github.com/spring-projects/spring-batch/blob/abb16b8b795846ce2f7661636e23bc3b19e3de98/spring-batch-core/pom.xml) · [Related #5531](https://github.com/spring-projects/spring-batch/issues/5531)

## J09 · spring-projects/spring-batch#3682 — Resume a directly constructed JSON reader at the next item

Direct construction should supply a default name for restart state without requiring a builder or an explicit name.

**Merged [#3682](https://github.com/spring-projects/spring-batch/pull/3682)** · [Full comparison](https://github.com/spring-projects/spring-batch/compare/0ecc0521908a9892e4e18e09cee20dfd20580871...b9fa9c37867829762e61e499c1d16a20b1c9e9c9) · [Routing](#comparison-index)

Parent `0ecc0521908a9892e4e18e09cee20dfd20580871` → landed `b9fa9c37867829762e61e499c1d16a20b1c9e9c9`

**Public scenario.** Use a UTF-8 `ByteArrayResource` holding `[{"id":1},{"id":2}]`. Construct `new JsonItemReader<>(resource,new JacksonJsonObjectReader<>(Map.class))` with default state saving and a fresh `ExecutionContext c`. Call `open(c)`, read the first map’s `id`, call `update(c)` and close. Observe the integer checkpoint independently of the reader’s key helper.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| J09.1 · Intent | Leave the reader unnamed. | `open` throws `IllegalArgumentException` for a missing key prefix → first id `1` and `c.getInt("JsonItemReader.read.count") == 1`. | The stream convention is a short class name followed by `.read.count`. Exactly one record was consumed. | An opening failure, wrong key or count, or the wrong first id. |
| J09.2 · Variation | Reverse only the two JSON objects. | Same parent failure → first id `2` and the same key with count `1`. | The counter measures consumed objects independently of their field values. | The id or count tracks the wrong quantity. |
| J09.3 · Control | Call `setName("importA")` before opening the original input. | Both read id `1` and write `importA.read.count` equal to `1`, without a `JsonItemReader.read.count` entry. | An explicit component name selects its own checkpoint namespace. | A default key replaces or duplicates the requested key. |
| J09.4 · Challenge | On a successful unnamed checkpoint, open a fresh unnamed reader on the original resource with the saved context and read to EOF. | Parent fails before producing the checkpoint. The merge yields id `2` then `null`. | Removing the single consumed item from `[1,2]` leaves `[2]`. A second instance cannot depend on the old stream position. | A replay of item `1`, skipped item `2`, or an extra item. |

**Evidence and limits.** Issue #3681 reports the missing name during `open`. The changed test opens before a mocked read. A real second reader checks that the saved key identifies a usable position.

**Technical notes.** Use the older `spring-batch-infrastructure` module in the root Gradle build and `org.springframework.batch.item` packages. The build declares Jackson Databind 2.10.1. [Counting reader](https://github.com/spring-projects/spring-batch/blob/b9fa9c37867829762e61e499c1d16a20b1c9e9c9/spring-batch-infrastructure/src/main/java/org/springframework/batch/item/support/AbstractItemCountingItemStreamItemReader.java) defines restart behavior.

**Earlier work and fixture.** No earlier fixture for this repository surfaced in the reviewed checkout. Start from the pinned sources below.

**Sources.** [Parent source](https://github.com/spring-projects/spring-batch/blob/0ecc0521908a9892e4e18e09cee20dfd20580871/spring-batch-infrastructure/src/main/java/org/springframework/batch/item/json/JsonItemReader.java) · [JsonItemReader.java](https://github.com/spring-projects/spring-batch/blob/b9fa9c37867829762e61e499c1d16a20b1c9e9c9/spring-batch-infrastructure/src/main/java/org/springframework/batch/item/json/JsonItemReader.java) · [JsonItemReaderTests.java](https://github.com/spring-projects/spring-batch/blob/b9fa9c37867829762e61e499c1d16a20b1c9e9c9/spring-batch-infrastructure/src/test/java/org/springframework/batch/item/json/JsonItemReaderTests.java) · [build.gradle](https://github.com/spring-projects/spring-batch/blob/b9fa9c37867829762e61e499c1d16a20b1c9e9c9/build.gradle) · [Related #3681](https://github.com/spring-projects/spring-batch/issues/3681)

## J10 · spring-projects/spring-batch#733 — Treat hash-prefixed lines as data when comments are disabled

An empty list of comment prefixes should preserve lines beginning with `#`, including their physical line numbers.

**Merged [#733](https://github.com/spring-projects/spring-batch/pull/733)** · [Full comparison](https://github.com/spring-projects/spring-batch/compare/5ee6699ce3197878daa2ae0de18fd3b1d5958d4b...e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23) · [Routing](#comparison-index)

Parent `5ee6699ce3197878daa2ae0de18fd3b1d5958d4b` → landed `e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23`

**Public scenario.** Create `new FlatFileItemReaderBuilder<String>().name("lines")` with a UTF-8 `ByteArrayResource` and a `lineMapper` that records `(text,physicalLineNumber)` and returns the text. Set `comments(new String[0])`, build, open with an empty `ExecutionContext`, read until `null` and close. Compare the returned texts against the ordered mapper trace.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| J10.1 · Intent | Use `#A\nB\n` with the empty prefix list. | `[(B,2)]` → `[(#A,1),(B,2)]`, followed by EOF. | No line starts with any member of an empty set. Both input lines are data. | The merge skips `#A`, renumbers `B` or produces a trailing empty record. |
| J10.2 · Variation | Reverse only the lines to `B\n#A\n`. | `[(B,1)]` → `[(B,1),(#A,2)]`, followed by EOF. | Moving a data line to the end must preserve its text. | A dropped last line or wrong physical index. |
| J10.3 · Control | Set `comments("#")` on the original input. | Both return only `B` at line `2`, then EOF. | The configured prefix excludes the first line but cannot change its physical position. | The comment leaks or `B` becomes line `1`. |
| J10.4 · Challenge | Omit the comments call and compare against an explicitly empty list on the original input. | Parent gives `[(B,2)]` in both histories → merge gives `[(#A,1),(B,2)]` in both. | The PR explicitly groups omitted and empty configuration. A conditional special case for explicit emptiness would separate them. | The two builder histories diverge or both keep filtering on the merge. |

**Evidence and limits.** PR #733 cites BATCH-2837. Its added examples use ordinary numeric lines that cannot reveal whether the default `#` filter survived. The hash-prefixed fixture supplies that missing discriminator.

**Technical notes.** Use `spring-batch-infrastructure` under the root Gradle build with the older `org.springframework.batch.item.file` API. [FlatFileItemReader](https://github.com/spring-projects/spring-batch/blob/e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23/spring-batch-infrastructure/src/main/java/org/springframework/batch/item/file/FlatFileItemReader.java) defines physical numbering and the direct reader’s initial prefix. The claim concerns builder-created readers.

**Earlier work and fixture.** EW-1 adds a leading hash and physical line numbers. No prior deployment for this repository was identified.

**Sources.** [Parent source](https://github.com/spring-projects/spring-batch/blob/5ee6699ce3197878daa2ae0de18fd3b1d5958d4b/spring-batch-infrastructure/src/main/java/org/springframework/batch/item/file/builder/FlatFileItemReaderBuilder.java) · [FlatFileItemReaderBuilder.java](https://github.com/spring-projects/spring-batch/blob/e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23/spring-batch-infrastructure/src/main/java/org/springframework/batch/item/file/builder/FlatFileItemReaderBuilder.java) · [FlatFileItemReaderBuilderTests.java](https://github.com/spring-projects/spring-batch/blob/e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23/spring-batch-infrastructure/src/test/java/org/springframework/batch/item/file/builder/FlatFileItemReaderBuilderTests.java) · [build.gradle](https://github.com/spring-projects/spring-batch/blob/e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23/build.gradle)

## Comparison index

Every behavioral row targets `shipped-runtime` for callers of the shipped API. The route is `build-proof`. Its minimum input is the original module, ordered dependencies and observation JVM. Tests and documentation supply evidence about intent. Unobserved branches, secondary modules and broader performance effects remain outside the claims. The case order and decision digests identify the corresponding entries in the accompanying routing record.

| Case | Runtime subject | Files in comparison | Decision SHA-256 |
|---|---|---:|---|
| J01 | `subject-e1906849876c` | 2 | `f5e6c3f0d656cdaed423feac1ba3ce272df8c1bed019ad94e8e93395f229b5da` |
| J02 | `subject-e1906849876c` | 3 | `de71c23890243ef374971c03f7a9c1cb573f9d8f0db7fb8296135551e5b79db8` |
| J03 | `subject-debf5a4aefc3` | 2 | `dc01cb9dc47e03a02be926a8f169e845de8ea6301b7b1fbaea439a3153341e2d` |
| J04 | `subject-debf5a4aefc3` | 2 | `360673ad26faf4bfde268605a091a2a1cf52faf2c368fc4490e61314e5bd441b` |
| J05 | `subject-debf5a4aefc3` | 3 | `f7cf299d57829bd2f902e74da4ac767b66ffa16735c8ca2fffa15699cdf35dbd` |
| J06 | `subject-debf5a4aefc3` | 2 | `69e2ab289edd6dc064de045e3605e9d4e9ddd814e34d06ba93bf24a485bbf906` |
| J07 | `subject-debf5a4aefc3` | 2 | `ddbb9e0e93195de76376f6c14c793cc1e1f963bd74e6cd92790be380854db10e` |
| J08 | `subject-e1906849876c` | 2 | `ffb09976151a1c99d0cdb703cb9862d4b798561204f2a516162c3f6f80174641` |
| J09 | `subject-af0190bfc1b8` | 2 | `08548d4164bef987d56aecd64d567f49ec7f3297400fc9ddaa3ed4da5fb20df1` |
| J10 | `subject-af0190bfc1b8` | 2 | `b4372f5cb7911657436390a2145fe3c19a435bbc79f51931e8b3b88616698e91` |

## Stopping point

Account for all ten comparisons and all 41 rows. For each, publish the strongest justified result with its pins, bounds, controls and evidence path, or name the first unmet prerequisite and what would make a retry useful. Preserve disagreements with the predictions. Keep later repairs and unrelated changes outside these comparisons.
