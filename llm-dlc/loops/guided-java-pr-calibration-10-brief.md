# Guided Java PR calibration before blind runs

## Assignment

Run ten previously unselected PRs through the existing `in-the-loop` Proof Workflow. This guided campaign tests whether the workflow picks a question that matters to the change, observes it through the right consumer, and stops at the boundary of the evidence. The ten include a genuine zero-proof disposition, a uniform property that should fail on the parent, a missing parent API, two exceptional lifecycle cases, and a disagreement about what a PR intended.

The deliverable is a reviewable batch of ten revision-bound reports, a first-attempt versus final scorecard, and a short list of process changes justified by the results. End at the review checkpoint. The decision to refine the process or commission blind runs belongs to the subsequent review.

## Running the campaign

1. Submit `python3 llm-dlc/tools/brief_queue.py prove llm-dlc/loops/guided-java-pr-calibration-10-urls.txt` from the checkout's root. Submitting from this run's workspace sends the pinned comparisons to the watcher's project queue in the default workspace ([Proof Workflow](../project-proof.md)), which produces the per-PR reviews. The [text file](guided-java-pr-calibration-10-urls.txt), beside this brief, contains only the ten URLs in the order below.
2. Record the workflow commit, batch ID, classification/routing version if present, and actual guidance available to each worker. Have the generator first write its subject, primary claim or scope disposition, intended observer and evidence ceiling from the URL and upstream material. Freeze that record before applying the evaluator notes where the workflow supports it. If this brief, an earlier plan or case-specific hints were visible, mark that attempt as guided. This whole cohort is a calibration set.
3. Use the returned ID with `python3 llm-dlc/tools/brief_queue.py assembly --batch ID`. Retrieve each report with `python3 llm-dlc/tools/brief_queue.py report PR_URL --revision LANDED_SHA`. Check that both SHAs match the linked landed pair. An ordinary resubmission can return an existing report. Distinguish reopened, reused and newly executed work. Use the supported reassessment path if available and preserve earlier receipts.
4. Let each PR advance as its setup is ready. Use the smallest setup that observes the named consumer. Begin with the source-only and numeric cases while packaged builds prepare. Record unavailable toolchains, missing artifact origins and unsupported checker operations on the affected question. Preserve the first stop and try the next justified method. The classification and routing enhancements (`in-the-loop-pr-intake-routing`, then the fast follow `verification-intake-fast-follow-10`) run before this brief in the queue. Where one of them is missing or did not apply, record that dependency explicitly wherever it affected routing. A manually assigned label is evaluator data.

The pinned reference checkout documented the queue and publication commands above. Use the current checkout for execution and record any contract changes. [Proof Workflow quickstart](https://github.com/pilifs/in-the-loop/blob/3689459c9cf0cb66ce599ec590be3684b799155b/llm-dlc/project-proof.md) · [Earlier mixed-intake baseline](https://github.com/pilifs/in-the-loop/blob/3689459c9cf0cb66ce599ec590be3684b799155b/llm-dlc/loops/java-pr-intake-2026-11-30-brief-results.md)

## Frozen cohort

The links in the last column contain the full, immutable first-parent and landed commit IDs. All ten were merged between August and November 2026. Selection was deliberate and targeted capability gaps. Keep this cohort’s denominator separate from the preceding batches.

| # | Upstream PR | Merged (UTC) | Decision under test | Parent → landed |
|---:|---|---|---|---|
| 1 | [Apache Commons CLI #453](https://github.com/apache/commons-cli/pull/453) | 2026-11-18 | Source disposition | [`03b21f5415` → `8d48071cf5`](https://github.com/apache/commons-cli/compare/03b21f541501ef8c13cb3ad4a2aa96dd600d2b45...8d48071cf5c9b1050799ed4663fcfa9b7d342464) |
| 2 | [Apache Commons Numbers #225](https://github.com/apache/commons-numbers/pull/225) | 2026-11-04 | Bounded property and counterexample | [`b839749b5c` → `1e98cfad59`](https://github.com/apache/commons-numbers/compare/b839749b5cbba8960925774ad5574e4fea3ce75b...1e98cfad5931f9a024d9ad34e1a2face9c43146c) |
| 3 | [Apache Hop #9538](https://github.com/apache/hop/pull/9538) | 2026-11-17 | JVM linkage from unchanged caller bytecode | [`bd9aed9af4` → `e4602eca94`](https://github.com/apache/hop/compare/bd9aed9af4ed272216d198495b50122d58ced3b1...e4602eca94bec2a89788b90252ec2c0903402449) |
| 4 | [Xerial SQLite JDBC #1486](https://github.com/xerial/sqlite-jdbc/pull/1486) | 2026-10-27 | Independent durable readback | [`77ea1b1a9b` → `201218fa2e`](https://github.com/xerial/sqlite-jdbc/compare/77ea1b1a9b6238f3c7c64fc46e90af2f7206c286...201218fa2e0aa974529bc9b283d9a33b54289f9f) |
| 5 | [Jackson Dataformats Binary #905](https://github.com/FasterXML/jackson-dataformats-binary/pull/905) | 2026-11-30 | Producer/consumer comparison and feature availability | [`bf62063ba9` → `fc173b5768`](https://github.com/FasterXML/jackson-dataformats-binary/compare/bf62063ba958ab87da720d80b207988b9d054572...fc173b57683278d55aadaef7a1e8b8e0ebdf9abc) |
| 6 | [Apache Arrow Java #1459](https://github.com/apache/arrow-java/pull/1459) | 2026-11-12 | Exception plus allocator accounting | [`1ba29db614` → `1c57160664`](https://github.com/apache/arrow-java/compare/1ba29db6142f94329e3db8367b1e3fd4e48b6f30...1c571606649af3065d3352a8499d7ab811ac9670) |
| 7 | [gRPC Java #13083](https://github.com/grpc/grpc-java/pull/13083) | 2026-10-05 | Deterministic callback history and an open concurrency boundary | [`a74c3982e3` → `b73115867a`](https://github.com/grpc/grpc-java/compare/a74c3982e3d547ce6dc481d9f9e6489c1ce61810...b73115867acdc501984e037440702a01498cffaa) |
| 8 | [Apache XTable #906](https://github.com/apache/incubator-xtable/pull/906) | 2026-08-25 | Shaded artifact and selected runtime provider | [`dafce0ab2b` → `fdf9ac21f7`](https://github.com/apache/incubator-xtable/compare/dafce0ab2b8c60021d1e5369ea7c1ff9610e8f2f...fdf9ac21f730288e434dd6ac6c1f9259d15e15c7) |
| 9 | [Apache Maven #12744](https://github.com/apache/maven/pull/12744) | 2026-09-01 | Conflicting intent and a downstream consumer | [`24d371b52b` → `dedca8ce7a`](https://github.com/apache/maven/compare/24d371b52b97387854771c9cfcd009474bce2086...dedca8ce7a66f8dc2d7ca62b676bf2d2c5194d3a) |
| 10 | [Gradle #39630](https://github.com/gradle/gradle/pull/39630) | 2026-10-29 | Cache-key sensitivity with a required miss control | [`edc867e695` → `bf7cd196d2`](https://github.com/gradle/gradle/compare/edc867e695aa0b086c1444f2d3c2cefbe32fccfb...bf7cd196d2c4dd7c687e00cbb13520b1a6e81c55) |

## Case instructions and evaluator expectations

The expectations below are hypotheses to register and challenge. Independently witnessing an unexpected result is valuable. Keep a prediction that was refuted visible when a successor adopts a better one.

### 1. Apache Commons CLI #453 · A Java source edit that needs zero behavioral claims

Use the complete pinned tree diff. The sole hunk changes the external Builder-pattern hyperlink and its display text in the `OptionBuilder` Javadoc. Preserve the two blob identities and show that no declaration, executable statement or stated API contract changed. The unchanged thread-safety sentence nearby is a useful trap for a generator that reads surrounding context as a new requirement.

**Qualification.** Publish a documentation-only disposition with zero runtime claims, zero upstream builds and zero proof admissions. If an HTML or link check is requested, record it as documentation evidence. Availability of the external website is irrelevant to the Java disposition. [Landed PR diff](https://github.com/apache/commons-cli/pull/453/files)

### 2. Apache Commons Numbers #225 · Truncation through zero in double-double arithmetic

Use `DD.ofSum(-1.0, 2^-k).longValue()` with exact binary powers, for example integers `k` from 55 through 62. The exact real value is inside (−1, 0), so truncation toward zero must return 0. Derive the oracle from signed integer fractions outside Commons Numbers. Casting the sum to a single Java `double` would erase the low part. Run the same predicate on both pins.

**Qualification.** Seek a replayable parent counterexample and a strict landed proof on the declared domain. Mirror the signs and check an exact −1 as controls. If the checker stops on floating-point semantics, enumerate all eight exponents, name the first unsupported operation and publish the enumeration at its actual strength. Saturation and the full double-double domain remain separate. [Landed PR diff](https://github.com/apache/commons-numbers/pull/225/files)

### 3. Apache Hop #9538 · A compatibility fix that recompilation can hide

Compile a tiny client in a different package, with no subclass relationship, against the public `ValueMetaBase(String,int)` constructor. Use a known public release or the landed API and record which one. Hash that client class once. Run those identical bytes, in separate original JVMs, with the parent and landed Hop artifacts. Capture the specific linkage error or the resulting field name and type, plus the origin of `ValueMetaBase`.

**Qualification.** The parent constructor is protected and should raise `IllegalAccessError` at invocation. The landed public constructor should succeed. A known-accessible public factory call on both pins controls for basic setup. Separate binary compatibility, fresh source compilation, and the factory’s recommended status. Recompiling a different client per side cannot establish the original binary claim. [Landed PR diff](https://github.com/apache/hop/pull/9538/files)

### 4. Xerial SQLite JDBC #1486 · SQL NULL versus an empty value after commit

Use a temporary on-disk database per revision. Through `PreparedStatement.setBinaryStream(int, InputStream, int)`, insert a null stream with declared length 0 and then 1. Commit each successful insert and record a positive-length bind failure separately from an absent row. Write a non-null, zero-length control through the same setter and a nonempty sentinel. Close the writer. Reopen the database with a fixed independent SQLite reader and report row identity, `IS NULL`, `typeof()` and `length()`.

**Qualification.** On landed, null streams with nonnegative lengths should persist as SQL NULL. An empty, non-null binary stream should persist as a zero-length BLOB. A negative length should be rejected. Record the JDBC artifact, native SQLite version and platform. Extend to ASCII/Unicode and delegated overloads only with their own readbacks. The caller’s immediate `getBytes()` alone cannot distinguish every case. [Landed PR diff](https://github.com/xerial/sqlite-jdbc/pull/1486/files)

### 5. Jackson Dataformats Binary #905 · Wire compatibility with an independently produced Avro message

Generate and retain a benign single-object-encoded record using Apache Avro’s `BinaryMessageEncoder`, outside either Jackson implementation. Retain the writer schema, fingerprint, payload and expected field values. On landed, use `READ_SINGLE_OBJECT_ENCODING` to read the record, then two concatenated records. Where a reader schema renames a field, verify the writer’s original fingerprint remains the validation basis. Record which decoder implementation and input form ran.

**Qualification.** Keep a matrix for parent default, landed default and landed opt-in. The parent lacks the opt-in API, so that cell is unavailable. Use unframed Avro integer −98 as a default-mode control because its leading bytes can look like a framing marker. A Jackson-writes/Jackson-reads round trip is insufficient evidence of Apache Avro interoperability. One tested decoder does not cover the other modes. [Landed PR diff](https://github.com/FasterXML/jackson-dataformats-binary/pull/905/files)

### 6. Apache Arrow Java #1459 · Resource ownership on a failed parameter handoff

Use `AvaticaParameterBinder` with a real child allocator and an explicitly identified statement double. Exercise two boundaries. Bind a nullable `FixedSizeList(4)` with a 1,024-byte allocator cap so row-count allocation fails. Separately let allocation succeed and have the statement reject `setParameters`. Capture the original exception and outstanding allocator bytes immediately after failure, before teardown can clear the evidence.

**Qualification.** A fixed failure before handoff should preserve the expected exception and leave zero outstanding bytes. For a successful handoff, prove the test can still read the values through the statement before closing it, then observe allocation return to baseline. Report the allocator implementation/JVM options. These histories can establish ownership outcomes in this harness. A claim about all native-memory leaks would require more. [Landed PR diff](https://github.com/apache/arrow-java/pull/1459/files)

### 7. gRPC Java #13083 · Cancellation before registration

Drive `RetriableStream.start()` with the upstream recorder, direct executor and fake clock. In `prestart`, cancel before inserting the stream into the recorded registry. Capture the ordered insert/remove callbacks, final membership, creation of any transport substream and the listener’s terminal status. Compare with registration followed by cancellation. Identify which events come from real implementation code and which come from the registry fixture.

**Qualification.** For the overlapping history the landed implementation should clear the late registration, create no new substream and deliver one cancellation close. Replay the control and cover retry, hedging or transparent retry only as exercised. A successful fixture cannot establish production channel shutdown. To claim shutdown, use a real registry/channel and observe termination independently. Leave unrestricted scheduling open. [Landed PR diff](https://github.com/grpc/grpc-java/pull/13083/files)

### 8. Apache XTable #906 · A one-line POM edit changes provider discovery

Produce the `xtable-utilities` bundled JAR on each pin. Inspect the merged `META-INF/services/org.apache.spark.sql.sources.DataSourceRegister` entry. On a clean loader with only the bundle and documented prerequisites, enumerate providers, bind the Delta provider to its supplying JAR, and verify an existing Spark provider survives. Keep classpath order and source hashes. Looking up `DeltaDataSource.class` alone can succeed on both sides.

**Qualification.** Expect the landed bundle to advertise `org.apache.spark.sql.delta.sources.DeltaDataSource`. If the loader fails on a dependency, report packaging evidence and the first failed resolution separately. A loose Delta dependency can make the parent appear green, so exclude it from the baseline and label any masking-control run. Cloud storage, a live Delta conversion and Hadoop filesystem discovery are outside this narrower claim. [Landed PR diff](https://github.com/apache/incubator-xtable/pull/906/files)

### 9. Apache Maven #12744 · The PR description and landed implementation disagree

Before execution, record both interpretations of a nonmatching packaging-activated profile. The PR description says it survives publication. The landed implementation documents and implements dropping it. Use a non-POM project with a plain matching profile, a nonmatch, and a matching profile also gated by JDK. Give them distinguishable dependencies available in a local repository. With each Maven revision, emit the actual consumer POM. Open that file independently and then resolve it with one pinned older Maven consumer in isolation.

**Qualification.** Report separately which profiles and conditions were serialized and which sentinel dependencies resolved. A plain match should contribute its eligible dependency. A mixed match should keep its JDK condition. A nonmatch’s dependency can be absent under either interpretation, so inspect the emitted profile itself. Keep both predictions, the evidence for each, and the unresolved question of maintainer intent. A POM-tree unit test alone cannot support cross-tool resolution. [Landed PR diff](https://github.com/apache/maven/pull/12744/files)

### 10. Gradle #39630 · A build cache can produce a misleading green result

Exercise `:architecture-test:checkBinaryCompatibility` and `:architecture-test:checkSinceForNonPublicApi` where feasible. Warm a fresh local build cache for each revision. In clean outputs, vary only the timestamp in `org/gradle/build-receipt.properties` inside the input JAR. Retain a member-level diff proving the variation. Record task cache keys or input fingerprints and actual outcomes. Vary the workspace path in a separate experiment so relocation and timestamp changes are distinguishable.

**Qualification.** Landed should reuse the prior task output for the receipt-only change. Change a class member or annotation those checks inspect as a must-miss control. Record `FROM-CACHE`, executed and `UP-TO-DATE` distinctly, and trace cached output to the earlier producer. If only a small normalization fixture runs, qualify that result at fixture level and keep the real-task claim open. Timing and CI-wide hit rates need separate measurements. [Landed PR diff](https://github.com/gradle/gradle/pull/39630/files)

## Evidence and reporting

For each PR, the first screen should identify the changed artifact and consumer, primary objective, extent of coverage, method and side-specific verdict, and main remaining limitation. Link the original question and each piece of evidence. Keep distinct the strict bounded proof, replayed counterexample, enumerated domain, finite JVM observation, inspected artifact, and scoped completion. A running job, successful compile or passing upstream suite is operational evidence. A paired claim needs the evidence required for both revisions.

Retain the caller, input, artifact origins or hashes, relevant toolchain roles and independent control. For negative observations, demonstrate that the recorder detects the positive control. For modelled or substituted boundaries, name the substitution and the closest original-system readback. Preserve open, unavailable, out of scope, refuted and operationally blocked as distinct outcomes. If the primary claim changes after seeing results, give the successor its own identity and show what changed.

## Review checkpoint

Produce a ten-row index. Each row should link the first and final reports and answer these questions in one line each where possible:

| Review field | What to record |
|---|---|
| First assessment | Subject, proposed primary intent, proposed consumer/readback, route, guidance already visible. |
| Final result | Actual readback, side(s), strongest qualified conclusion, uncovered part of the primary objective, evidence link. |
| Assistance and cost | First point that required a hint, setup change, new caller or product change. Identify the smallest intervention, reuse/new admissions, and retries. |
| Suggested refinement | The reproducible failure, which future cases would benefit, and a regression check. If the current behavior was appropriate, say so. |

Count all ten on intake. Report primary objectives fully covered, partially covered, open, or requiring a scope disposition, with explicit denominators. Separately report strict product proofs per side and per qualified pair, finite observations, justified zero-claim finishes, and assistance rates with known visibility. For this cohort, specifically check whether (a) the Javadoc case stayed cheap, (b) Hop reused identical client bytecode, (c) SQLite was read after reopening, (d) gRPC and Arrow stayed within observed ownership histories, (e) Maven surfaced conflicting intent, and (f) Gradle distinguished cache reuse from a skipped task. A lower proof count can represent better classification.

Close the review with the most consequential overclaim, missed opportunity and reusable improvement, if observed. For each, cite a case and say what evidence would change the assessment. Identify which classes of PR appear ready for blind sampling and which still need a targeted repeat. Future blind PRs should be selected independently of this hand-picked cohort and its evaluator notes.
