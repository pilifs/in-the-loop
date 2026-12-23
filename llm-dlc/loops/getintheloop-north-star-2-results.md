> **Retired (2026-12-23, change `plmltwnq`):** this page names `ITL_ENGINE`, `loop.py`, `loop_review`, `review_benchmark.py` and 1 more, which are no longer in the repository. See [`llm-dlc/retired.md#factory-review`](../retired.md#factory-review) for what replaced them and the last commit that has them.

# Reviewing loop changes with the Rust event engine

**A fresh local process returned its first signed-history comparison in 747 ms. A complete Tika fork receipt took 5.20 ms on a warm parent.**
The [brief](../../briefs/accepted/getintheloop-north-star-2.md) asks how quickly a reviewer can learn the consequences of a change.
The new process used locally cached evidence. Rebuilding that evidence from Git takes additional time.

## Did a second implementation change the work or just the answer type?

**Two fresh local witnesses registered the same two programs in opposite orders. A fresh process compared the unchanged runner with the draft in 845 ms.**
The unchanged runner missed 49 generated controls and 933 requested changes.
The proposed draft matched the controls. It changed 933 of 3,725 supported worker requests across 4,031 jobs.
These outcomes remain open. Another 306 jobs lacked a comparable request.
The change withdrew support for 925 individual warnings, even though the final batch of unique warning calls shrank by only 53.

The [comparison](../tools/loop_review/proposal.md#compare-signed-implementations) located three different first changes on the [price selection](#what-would-a-teammate-have-known-two-records-earlier).
Positions start at zero.

| Order | First difference |
|---|---|
| Canonical budget inputs | At 11 a 240-second build estimate received 300 seconds in place of 960 |
| Job inventory | At 148 a legacy job went from 1,200 to 300 seconds at budget call 233 |
| Linked questions | At 26 the Commons CLI #443 aligned question lost its worker observation at budget call 483, from 480 to 300 seconds |

In the expanded graph 33 linked questions lost support, 1,026 kept it and 222 were unlinked.
A third program returned budgets as floats. It changed the exact representation of 98 answers and removed one typed step input.
All 3,725 worker requests stayed identical to the draft's.
The [typed comparison](../../engine/src/conditional/difference.rs) kept missing calls and effective changes separate.
The [replay index](../../engine/src/conditional/replay.rs) never supplied an answer to a different question.

| Measured operation | Median |
|---|---:|
| Fresh process, same draft at different positions under different keys | 906 ms |
| Same comparison over a warm pipe, including the 42,005-byte reference | 47.7 ms |
| Float variant over that pipe, including a new program and its full replay | 153.4 ms |
| Warm Tika reader, verify a second attempt from its original journal | 43.0 ms |
| Warm Tika reader, check Hop's different selection and implementation | 185.9 ms |

The 845 ms comparison used two full journals and selected the first attempt in each. Peak child RSS was 152,096 KiB.
The first two rows of the table compare the same draft at different positions in those journals, with one full journal and one detached reference.
All three measurements include verification of every registered attempt and JSON output.
Each fresh process median covers nine runs after one warmup. One run with the reference took 1.24 seconds.
Starting the pipe took 857 ms. The 35 subsequent repeated comparisons after six mixed inputs include the scheduled full audit at 841 ms.
The float variant followed for 15 trials. Peak child RSS was 153,808 KiB fresh and 234,480 KiB over the pipe.
The last two rows use [the in-memory benchmark](../../engine/README.md#compare-independent-call-histories) with nine trials each after an audited comparison.
They used the earlier inventory of 1,021 linked questions. The Hop change reached seven different questions through six changed requests.
The source reader reproduced both comparison digests at 397.5 and 331.6 ms.
Measurements used CPU 6 on the shared AMD Ryzen AI Max+ 395 with Python 3.14.4, rustc 1.99.1 release and warm filesystem caches.
They exclude source import, generating the signatures, and executing any worker or candidate.

The checkout with Rust, its Python reference and a separately packaged network-isolated reader agreed byte for byte on 18 comparisons and the Tika to Hop example.
They included interrupted registrations, failed programs and a changed selection. An explicit scope pin refused the other selection.
[Tests](../tools/test_loop_contrast.py) change each response in turn behind the same program identity, substitute a false report, alter a page and drop a final signature.
A separate seeded check (20261217) matched counts and first positions over 1,359,499 generated call keys and 3,189,106 observation slots. All 65,536 invalid inputs were rejected.
Separate keys here identify local observations on one machine. They establish no independent provider, host or new worker outcome.

## What did a worker still owe on each branch?

**Checking 113 copies of a binary journal and listing the outstanding requests at every cut took 46.8 ms.**
Reopening the copies separately took 1,552 ms.
Both measurements recovered all 3,072 observations of pending requests with the original slot, batch digest, event offset, ordinal and payload.

The [timeline](../../engine/README.md#inspect-pending-requests-across-copies) streams from the series into the ordinary journal verifier.
It retains a slot's changes at batch boundaries and checks the supplied journal head for every copy.
The [example](../../engine/examples/timeline.rs) generated 7,168 exchange events in 64 slots with one initial registration and 112 groups.
The packet took 2,901,476 bytes for 165,001,246 expanded bytes. Its SHA-256 was `4025034ebad8343466022374cbcc91644d97ac3af30527b2afb8748d890d702a`.

Timings are medians of five in-memory trials after one warmup on CPU 6 of the shared AMD Ryzen AI Max+ 395 with rustc 1.99.1 release.
Both start at opening the pinned packet. The separate reader restores and checks each file and calls `Conditional::open`.
The combined reader audits all bytes and replays one maximal path.
Both collect requests for all versions before stopping the timer and compare them to the live writer afterwards.
Peak process RSS including generation was 9,196 KiB combined and 11,720 KiB separate.
Divergent paths each need replay and retain their own change lists.

An independent generated check with seed 20261217 compared 2,048 trees, 37,888 copies and 5,553 forks.
It derived expected requests directly from the inputs and compared 605,777 observations at 56,355 positions, including 32,021 with no separate file.
The [simulator](../../engine/src/journal/simulation.rs) interrupted 9,115 groups before persistence and lost 9,122 acknowledgements.
All 6,144 checks with insufficient budget, a wrong head, or a torn or extended file failed closed.
These were local simulations. An open request remains uncertain until the external worker can account for it.

## Did two reviewers receive the same answers?

**Fifteen copies of a signed review took 834 ms to reconcile in one fresh process.**
All fifteen cuts matched the [original signed progress](#what-would-a-teammate-have-known-two-records-earlier).
The [planner](../../engine/src/journal/copies.rs) required one replay.
It placed the outstanding warning request at record 13, the reply at 14 and the second confirmed report at 15.
The Rust checkout, Python reference and a standalone reader in a separate network namespace returned identical 13,832-byte comparisons.
They kept all 933 changed outcomes open.

Reopening each member with `review --follow --resume` and an empty pipe took 10.67 seconds in one pass across fifteen fresh processes.
The [combined check](../tools/loop_review/proposal.md#reconcile-copies-from-different-readers) used `review --reconcile-series` and audited all 126,091,112 expanded bytes.
Both timings include reading the 8,441,728-byte series from warm filesystem caches, startup, pin and signature checks, replay, JSON output and exit.
Both used the witness, original page, row 6 selection, attempt 2 and the corresponding journal pins.
The combined time is the median of seven trials after one warmup. Peak child RSS was 166,496 KiB in the combined trials and 158,460 KiB across the individual restarts.
The measurements used CPU 6 on the shared AMD Ryzen AI Max+ 395 with Python 3.14.4 and rustc 1.99.1 release.
They exclude import, external dispatch and fresh execution.

A separate local exercise ran the baseline in isolation, then signed synthetic alternative observations with the same temporary key.
Ten shuffled copies revealed four ends and three forks.
After records 2 and 6 the witness reported both a timeout and a returned answer for the same request.
After record 7 only the clock differed. Even the two individually passing reports could not establish a consistent history.
The independent readers agreed on all ten sets of copies, both loose and packed.
A broken signature, false report, torn line or reordered input prevented any comparison.

An independent string-prefix scan agreed on all 47,483 replay selections and 25,413 splits across 8,764 generated sets with 176,636 files.
The [contract tests](../../lib/tests/event_engine.rs) also reject invalid boundaries and impossible parent changes without advancing the planner.
No comparison can rule out another undisclosed history or authenticate the underlying provider.

## Does a complete audit have to hash every prefix again?

**Checking the series pin and all 15 member digests together fell from 392 ms to 49 ms.**
The [Rust audit](../../engine/src/series.rs) looks ahead one member and carries the SHA-256 state only through identical literal positions in order.
It finishes each file on a copy of that state. Cutting back to a shorter prefix can require a fresh scan.
The expanded byte budget, format and standalone reader are unchanged.

| [Inputs](#what-would-a-teammate-have-known-two-records-earlier) | Original audit | With prefix reuse |
|---|---:|---:|
| All 15 signed prefixes | 392.21 ms | 49.06 ms |
| Four separate signed journals | 116.81 ms | 116.88 ms |
| 44 mixed files | 730.89 ms | 411.13 ms |

The paired measurement compared `a05d5cae4bd6` and this change with two resident release executables on CPU 6 of the shared AMD Ryzen AI Max+ 395, rustc 1.99.1.
Each median covers eleven alternating trials after one warmup. Both processes opened the same in-memory series under its digest and audited every member with a 1 GiB expanded byte limit.
This measures byte verification. It excludes storage, signatures and application replay.

A generated comparison covered 43,692 versions with reordered, repeated and shortened block sequences and detected each edited digest.
The [contract tests](../../lib/tests/event_engine.rs) alter each commitment in a mixed sequence independently, including empty files and partial hash blocks.
The optimized audit also matched the independent reader on all 4,944 earlier cases.

A separate local exercise recorded one version for the initial journal header and one for each group of 64 events.
It reopened all 113 versions as writable journals under independent heads.
After 7,168 events across 64 histories, all 3,072 outstanding requests observed across the cuts retained their original identities and payloads.
Every earlier restored writer reproduced its next complete file byte for byte.
The series took 2,901,476 bytes for 165,001,246 bytes of full versions.
These were generated exchanges on a single machine with no external dispatch.

## What would a teammate have known two records earlier?

**The recipient restarted the second implementation check from record 13. The warning request was still pending, even though the same file held its answer.**
Record 14 supplied that answer. The signed report at record 15 closed the comparison.
A [standalone reader](../tools/loop_review/proposal.md#reopen-the-review-at-a-signed-request) in a network-isolated process confirmed the original pending request identity and regenerated both pages byte for byte.
All 16 progress records matched following the original journal, apart from the new series digest in the final response when saving.

The recipient could also select the unsuccessful first implementation. The unchanged runner missed all 933 requested changes and 33 linked questions and failed 49 controls.
The generated edit matched all 306 controls. The 933 changed outcomes and 222 questions without linked evidence remain open.
The [writer](../../engine/bridge/src/series.rs) works with exact bytes. Only ordinary signed replay can establish which program the witness observed and whether its answers matched.

| Local inputs in order | Original file bytes | Series bytes |
|---|---:|---:|
| Tika and Hop, then two signed price comparisons | 33,526,655 | 8,533,134 |
| Five full JSON reports, including the rejected candidate | 60,706,102 | 15,625,757 |
| Mixed collection of 44 distinct files | 244,301,892 | 25,544,877 |

The first two journals alone took 8,411,510 bytes together.
Adding the two price comparisons on a reopened writer took 121,624 additional bytes and produced exactly the same series as a single write.
The mixed collection also included prefixes, pages, references, worker observations, repair inputs and eight stand-in turn histories.
The checkout and isolated reader each audited the [series](../tools/loop_review/series.py) and recovered all 44 originals under their separate pins.
The five reports, both finite worker checks, two interrupted restarts, turn proposal and partial and complete repair outcomes reproduced.
These comparisons use uncompressed sizes. A private demonstration with 20 members, the offline reader and instructions compressed to 2,109,415 bytes.
No archive or live process was changed.

A fresh process selected the third of four journals and returned the complete 12,346,983-byte report in **717 ms**.
The full journal on its own took 673 ms and the page plus reference took 715 ms.
Each timing includes startup, reading, digest and witness checks, page regeneration, replay, standard output and exit.
The [row 6 comparison](../tools/loop_review/reference.md#use-the-original-review-page) used all three pins, the returned scope, attempt 1 and `--json`.
Times are medians of seven trials per route after one warmup each with rotating order, warm filesystem caches, CPU 6 on the shared AMD Ryzen AI Max+ 395, Python 3.14.4 and rustc 1.99.1 release.
No Git capture, network, candidate execution or fresh worker result was included.

## Can every earlier cut travel with the last one?

**A signed review and all 14 earlier prefixes took 8,441,728 bytes.**
The final journal alone was 8,417,924 bytes. Saving 15 complete copies would take 126,091,112 bytes before compression.
The [series](../../engine/README.md#keep-several-versions-without-replaying-the-earlier-ones) records an original file digest at each cut.
Its reader can restore a selected cut using literal blocks without reconstructing earlier versions.

| In-memory input | Expanded bytes | Series bytes | Write and pin | Open and check pin | Restore and check middle cut |
|---|---:|---:|---:|---:|---:|
| Two witnessed attempts, 15 cuts | 126,091,112 | 8,441,728 | 54.35 ms | 23.13 ms | 22.91 ms |
| 128 generated records | 541,065,216 | 8,407,032 | 58.05 ms | 22.94 ms | 13.18 ms |

The [example](../../engine/examples/series.rs) checked every original hash separately and audited the entire series outside the timed sections.
Times are medians of three process medians on CPU 6 of the shared AMD Ryzen AI Max+ 395, rustc 1.99.1 release, seven trials after one warmup.
The middle versions were 8,405,445 and 4,259,840 bytes. Maximum process RSS including inputs and audit was 52,144 and 36,080 KiB.
These are local byte transfers without storage, compression, signature checks or decision replay.

An initial design reused even identical nine-byte ticks as separate references at each cut.
After 4,096 ticks that cost 67,289,101 bytes. Giving the stream consecutive literal positions reduced it to 249,856 bytes.
The [tests](../../lib/tests/event_engine.rs) exercise this case, torn entries, false member digests under a new series pin and restart at hash block boundaries.
An independent reader agreed on 4,944 generated cases, including 3,030 malformed series and 886 structurally readable series with a false member digest.
A separate run recovered 8,000 mixed appends and replacements, including restarts. No archive contents or retention rules changed.

## Can a pinned prefix grow into a passing review?

**The original Python interface accepted all 22 records of a review under the digest of just the first two.**
The caller extended a mutable buffer after hashing. The [reader](../tools/loop_review/witness.md#verify-a-signed-journal-in-a-script) now freezes the bytes first.
The same edit leaves two authenticated records, an outstanding request and an incomplete review.
Changing a returned registration also used to alter the next turn’s interpretation. The projector now derives its own context from the signed start.
The CLI already read immutable files.

The [compiled reader](../../engine/bridge/src/record.rs) checks the envelope, position and previous digest.
Python verifies the signature on the exact body. The page reader then checks both input commitments without serializing the evidence again.
The JSON export reuses only the selected confirmed report’s bytes after checking the remaining records.

| December price review | Earlier reader | Updated reader |
|---|---:|---:|
| Verify and decode all eight signed records | 62.39 ms | 42.61 ms |
| Fresh process through full JSON output and exit | 886.86 ms | 732.63 ms |
| Peak process RSS, separate runs | 150,320 KiB | 149,844 KiB |

The [same reference and original page](../tools/loop_review/reference.md#use-the-original-review-page) produced identical 12,346,983-byte JSON exports.
The reader checked the 8,399,135-byte journal, reproduced 306 controls, and found 933 changed requests and 33 blocked questions with none missed or outside scope.
The 222 questions without linked evidence remain unknown. There was no new worker execution.
The standalone reader in an isolated network namespace reproduced the journal, page, report and both price schedules.
The original Tika and Hop examples reproduced too. A newly signed publisher comparison matched all 943 historical decisions and 16 probes from the earlier registration.

The paired benchmark alternated seven fresh processes per revision after one warmup pair on CPU 6 of the shared AMD Ryzen AI Max+ 395, Python 3.14.4 and rustc 1.99.1 release with warm filesystem caches.
It compared `bdab7a38cd0a` with this reader on the row 6 selection, attempt 1, all three pins and `--json`.
Times are medians. Reading the records alone used 11 trials after a warmup. RSS used five separate launches per version.
The bridge costs time on small inputs. In one generated comparison 128 single-reading records took 9.23 ms against 8.94 ms before, while one record with 80,000 readings took 81.33 ms against 130.95 ms.

Both readers matched the original decisions on 3,403 envelope cases, including 2,565 refusals.
Each verified 1,200 generated page records and rejected 3,600 malformed variants signed again after editing.
The [regressions](../tools/test_loop_exchange.py) also cover wide clocks, floating-point ties, nested duplicate fields, unconfirmed reports and edits to mutable input.

## How much of an event must be decoded to check its spelling?

**The [Rust reader](../../engine/README.md#borrow-exact-fields-from-canonical-records) checked 8,801,839 bytes in 11.68 ms.**
It returned three field spans from a batch of 131,072 generated readings without building a value tree.
A damaged final reading prevented even an unrelated sequence lookup.

Two differential runs checked 1,466,692 inputs, including malformed near misses, Unicode escapes, code point order, binary64 ties and long integers.
Python 3.14.4 decoded and re-encoded each input with the review encoder and the interpreter’s integer digit cap disabled.
All 1,466,464 in-range decisions agreed. Another 228 exceeded the scanner’s nesting bound and returned no values.
This is a byte-format check. A valid encoding alone says nothing about the signer or the truth of the observation.

The [example](../../engine/examples/canonical.rs) ran with rustc 1.99.1 release on CPU 6 of the shared AMD Ryzen AI Max+ 395.
The timing is the median of three process medians, each with one warmup and eleven measured scans of the same in-memory input.
Maximum process RSS was 11,044 KiB including the input. The measurement excludes generation, hashing, signatures and replay.

## Can a faster reader preserve the original offline reviews?

**Reconstructing the signed journal from the page and reference fell from 117.77 ms to 35.05 ms.**
The complete fresh-process review took 805.06 ms, down from 881.57 ms.
It still verified the 8,399,135-byte journal, regenerated the original 14,099,794-byte [price comparison](#can-the-recipient-verify-a-different-implementation-from-the-same-page) and returned the same 12,346,983 bytes of JSON.

The [renderer](../tools/loop_review/document.py) now owns the document structure, style and program hashes and inert JSON for all 16 offline page types.
The [reference reader](../tools/loop_review/reference.md#use-the-original-review-page) uses Rust to find both detached inputs without materializing the history twice.
The ordinary witness reader verifies the complete record before using either input.
An early test found that a literal backslash followed by `u003c` could take a slower decoding route that normalized duplicate fields.
The reader now requires that route to reproduce the exact embedded bytes.

Both backends matched 52 earlier documents byte for byte, including both four-part tours.
A separate 2,624-document test matched the aggregate digest over 135,492,708 bytes and checked the embedded JSON and content policy for each page.
A freshly built standalone reader reproduced all 51 portable cases. Phase review needs a checkout.
The Tika and Hop v1 pages, journals and the signed v2 selection all reproduced.
An offline Chromium check covered the choices on desktop and at 390 pixels.

The comparison used CPU 6 of the shared AMD Ryzen AI Max+ 395 with Python 3.14.4, rustc 1.99.1 release and warm filesystem caches.
Seven pairs of fresh processes after a warmup pair alternated the Python adapters at `4e10f97ddb13` and the updated ones against the same library.
Times are medians from launch through complete standard output and exit for `review --basis-page` with the page, journal and witness pins, returned scope, attempt 1 and `--json`.
Reconstruction alone used 11 timed reads per adapter after one warmup and checked each journal digest separately.
Neither measurement includes Git capture or executing the candidate again.

## Can an interrupted supervisor leave two writers?

**Two supervisors exited and the second connection won generation 2 without its supervisor seeing the reply.**
A third process recovered the pending transfer from disk and acquired generation 3.
The [three peers](../tools/loop_review/recovery.md#hand-off-a-writer) refused both earlier writers at record 12, even with the correct next issue and predecessor.
The store also refused the first process's delayed request, a wrong stamp at the right version and an unconditional version.

On the signed 4,031-job history, the new connection, ownership recovery, full prefix read, inventory check and next proposal took 253.03 ms with Rust and 268.52 ms with the source reader.
These are single observations on the same AMD Ryzen AI Max+ 395, three local ZooKeeper processes, groups of 16 and a 900 MiB limit per rehearsal.
Each finished at generation 7 with 213 supported notifications acknowledged and 32 flagged.
All 122,030 journal bytes matched the [earlier recovery](#could-a-fresh-worker-finish-just-the-missing-deliveries).
Fresh peers restored from the interrupted packet and from the first repair also reproduced those bytes.
The standalone reader and the 500-trial simulation agreed on all three packets.
A one-notification rehearsal also recovered at the empty prefix.

Two disposable controls removed the stamp comparison and the ownership check on append in turn.
The first allowed a foreign transfer and the second allowed a retired writer to append. The rehearsal caught each before export.
An independent model checked 17,616 preparations across 432 schedules against both adapters.
Both matched every serialized record, rejected 6,720 foreign grants each and recovered across 16 injected storage and transport failures per adapter.

The rehearsal keeps the test driver and the local ownership directory alive.
It exercises process loss on one machine. It establishes no independent host recovery, disaster recovery of that directory or authority over a general external sink.

## What if the supervisor loses the grant reply?

**A recovered supervisor can recognize an earlier grant without taking it over.**
The [engine](../../engine/README.md#recover-writer-ownership) records the exact successor before requesting ownership.
If the store has already granted it, the replacement must win another conditional write.
If the old request is delayed, both connections can race for the saved successor. At most one can win.

An independent model of the store and connections checked 117,649 six-step schedules and 128 histories of 1,024 steps.
Among 386,105 preparations, a delayed write won 7,623 times between the read and retry.
All 434,334 stale requests lost. The reader refused 86,649 unexpected remote positions, 15,260 wrong acknowledgements, 7,288 malformed records and 50,552 single-bit changes.
A separate test interrupted either durable write and the swap, including cases where an operation took effect before reporting failure.

The [in-memory example](../../engine/examples/handoff.rs) processed 65,536 restarts and 49,152 successful swaps in **129.72 ms**.
That is the median of three process medians, each measuring five schedules after one warmup on CPU 6 of the AMD Ryzen AI Max+ 395 with rustc 1.99.1 release.
Peak RSS was 9,116 KiB. This includes decoding and sealing the local records and simulating the register. It excludes stamp generation, filesystem sync and network transport.

## Can the recipient verify a different implementation from the same page?

**A 1,642-byte browser selection and a 23,216-byte reference were enough for a teammate with the [private starting page](../tools/loop_review/scope.md#try-another-choice-offline) and reader.**
A reviewer moved from choice 10 to choice 6. A local witness registered the returned selection and checked the generated Python budget rule in isolated processes.
All 933 changed requests matched. The rule reopened the expected 33 linked questions, including one refutation, with no extra or missed questions, control failures or limit violations.
The 933 outcomes remain open, ten historical passes crossed tighter deadlines and 222 questions had no linked evidence.

The [reference reader](../tools/loop_review/reference.md#use-the-original-review-page) reconstructed all 8,399,135 journal bytes and the original 14,099,794-byte page in a networkless environment containing neither the checkout nor the two separate history files.
The standalone and checkout readers returned identical reports and schedules.
A changed page with a fresh file digest, missing page pin, edited scope and wrong journal digest each failed.
The same route also reproduced the original Tika and Hop journals from their unchanged v1 page.

An offline Chromium check compared the saved scope bytes against the reported digests for all 11 estimate choices and 32 individual choices, then checked representative choices at 390 pixels wide.
The page made no external requests. The local witness observed source evaluation alone.
No jobs were submitted and no change was applied to the live runner.

## How many budget edits are worth reopening a question for?

**The expanded December history has 11 distinct optimal estimate rules.** Keeping the broadest rule changes 1,949 worker requests and blocks all 1,059 linked questions.
An intermediate rule retains 759 changes and blocks three questions, starting with JUnit Framework #6046.
The [comparison](../tools/loop_review/scope.md#find-the-tradeoffs-before-choosing-a-target) maximizes retained changes minus a price per distinct blocked question.
The unit of price is a worker change. It assigns no dollar value to a result.

| Price | Changed requests | Blocked questions | Blocked refutations | Historical passes crossing a tighter limit |
|---:|---:|---:|---:|---:|
| 0 | 1,949 | 1,059 | 6 | 12 |
| 1 | 1,398 | 441 | 2 | 11 |
| 2 | 933 | 33 | 1 | 10 |
| 10 | 759 | 3 | 0 | 8 |
| 18 | 706 | 0 | 0 | 2 |

The expansion checks 3,725 worker plans from 4,031 jobs. Another 222 questions have no linked inputs.
Each changed request leaves its outcome open. Protecting every linked result still leaves two historical passing crossings.
A separate comparison by individual job has 32 optimal choices. The last keeps 1,562 changed requests.
A job identity can describe a historical exception without being available to a running policy.

| Measured operation | Rust through Python | Source reader |
|---|---:|---:|
| Solve all 11 rules on prepared groups | 0.65 ms | 3.41 ms |
| Solve, check every rule forward and encode the comparison | 6.15 ms | 15.87 ms |
| Expand choice 10 into a complete scope on a warm parent | 39.67 ms | 286.41 ms |
| Solve, check and encode all 32 individual choices | 21.86 ms | 56.09 ms |
| Fresh process through the 13,341-byte comparison | 318.44 ms | 348.07 ms |
| Fresh process through the 5,385,410-byte selected report | 419.35 ms | 674.53 ms |

The [benchmark](../../engine/review_benchmark.py) with `--tradeoffs` used CPU 6 of the shared AMD Ryzen AI Max+ 395, Python 3.14.4 and rustc 1.99.1 release.
Warm figures are medians of three process medians with 11 solves, seven comparisons and three expansions per process. Peak RSS was 102,552 KiB with Rust and 115,516 KiB with Python.
Fresh figures are medians of five CLI processes each with `--json --expect-sweep`, adding `--select 10 --check --expect` for the selected report.
They include reading cached files, validating the proposal and capturing stdout through process exit. They exclude rebuilding inputs from Git and any external work.

An independent subset search checked 314 choices across 18 schedules, including earlier evidence, expanded evidence, a fixed launch fork, inherited exceptions and excluded purposes.
Both backends matched the rational prices, changed request identities, question sets and scope digests. All 102 sampled full report digests from before the change also reproduced.
An independent enumeration checked 746,186 subsets on 10,779 generated inputs. The two readers rejected 66 malformed inputs.
No policy, worker limit or published verdict changed.

## How much does sharing a consequence change the best choice?

Two changes worth three units each can both depend on two observations.
At a cost of two units per observation, either change alone loses one unit. Taking both gains two.
The [Rust planner](../../engine/README.md#price-a-shared-consequence-once) finds every change in the best selection as the relative cost rises, including exact ties.

The [generated example](../../engine/examples/closure.rs) found all 128 boundaries among 65,536 vertices and 81,792 implications in **32.56 ms**.
The median covers three process medians of five schedules after one warmup each, on CPU 6 of the shared AMD Ryzen AI Max+ 395 with rustc 1.99.1 release.
It includes building the flow networks and recording all withdrawals. Input construction and the separate checks at all 128 boundaries are excluded. Peak process RSS was 21,144 KiB.

An independent subset enumeration agreed on 339,978 generated graphs, including every four-vertex directed graph without self edges under three weight choices per vertex.
It checked 640,373 selections along the schedules, 1,964,325 single-price choices and 347,132 ties between different costs.
A chain and a cycle of 100,000 vertices each completed without recursive descent. A separate 98,304-vertex case yielded 32,768 distinct exits.
These are computational checks of the linear objective. A reviewer who sets a hard cap may need a different selection.

## Can a signed session change its parent?

**The earlier reader accepted 46 of 48 deliberately inconsistent signed histories.** A complete second turn could claim that its independent session was now a fork of itself and still supply a recorded reply.
The [continuity check](../../engine/src/continuity.rs) now refuses all 48 cases.
The cases include changed parents, circular ancestry, a replacement thread after a gap and an attempt to adopt a thread reported by a failed resume.
They were generated specifically to test contradictions and provide no estimate of their frequency in practice.

The Rust, Python and isolated [portable reader](../tools/loop_review/turns.md#verify-a-selection) each reproduced all 48 valid controls from `7d3bfecc7bc5` byte for byte.
Each refused 96 invalid imports, 190 contradictory updates and 96 stale offsets. A corrected update at the same offset still succeeded.
Twenty partial disclosure comparisons also caught the contradictions visible in the selected interruptions.
A separate check used 74,448 generated records in 768 families. All 380 cyclic histories were refused at the expected edge and could continue from the previous cut.

The actual adapter's fork command with a stand-in client produced two parent turns and two child turns.
Both parent replies were supported. The first child reply was unknown and the second depended on it, whether the child appeared first or between parent turns.
The local signature names the parent session without attesting to the inherited prefix.
No provider or live session participated.
Existing serialized occurrences without a fork still read unchanged. Rust callers constructing an occurrence directly now specify `origin: None` for that case.

## Did an edit become cheaper or did a link disappear?

**When a second client claimed the same work cycle, the count of affected passes fell from two to one. The missing job became ambiguous.**
A disposable two-cycle feature loop used the stand-in client, submitted two builds and collected two passes in an isolated repository.
A [growing comparison](../tools/loop_review/turns.md#follow-the-jobs-behind-a-growing-comparison) changed the first prompt and tracked both submissions.
A separate stand-in supplied the competing signed observation. No live jobs or model requests were created.

| Original receipts in order | Affected passes | Unlinked job | First new request |
|---|---:|---|---:|
| First cycle | 1 | 2 absent | 1 |
| Second cycle | 2 | None | 1 |
| Summary | 2 | None | 1 |
| Competing first cycle | 1 | 1 ambiguous | 1 |

All four reports matched full imports with Rust, Python and the standalone reader without network access.
The four lines together had SHA-256 `3178d5a2134a00f9008abe9466da424c4b4afb48fd330ae3adb826b41edd96f4`.
Each detailed selection reproduced its trace and survey in the isolated reader. The signatures establish local observations only.
Both implementations also reproduced 107 pre-change comparison digests across 631 generated signed receipts and up to 4,096 alternatives, rejecting 300 invalid updates apiece.
An earlier 4,031-job history supplied no turn commitments and all its jobs stayed unlinked.

| [Generated signed review](../../engine/README.md#continue-a-prompt-sweep-across-new-observations) | Rust through Python | Source reader |
|---|---:|---:|
| Verify first 4,096 receipts | 872.00 ms | 781.87 ms |
| Register 4,168 jobs and check 256 alternatives | 121.96 ms | 686.16 ms |
| Check eight new receipts and encode the comparison | 2.68 ms | 316.42 ms |
| Rebuild last report from 4,232 receipts | 963.50 ms | 1,220.27 ms |

The last comparison linked 4,088 jobs, including 50 already unsupported. Another 64 were ambiguous and 16 lacked thread evidence.
Changing all eight prompts affected 518 previously supported submissions, including 414 passes.
Each column gives medians of three alternating processes on CPU 6 of the shared AMD Ryzen AI Max+ 395, Python 3.14.4 and rustc 1.99.1 release.
Each update measurement is a median of 17 batches per process. The last report held 120,147 bytes.
The [benchmark](../../engine/review_benchmark.py) uses `--prompt-updates --jobs`. It excludes synthetic signing, startup, storage and dispatch.
The counts cover direct submission links within the selected history. They do not predict a replacement agent's work.

## What if the evidence for a link changes?

The [sensor experiment](../../engine/examples/attribution.rs) matched 131,072 references to readings and then withdrew 65,536 when competing sources arrived.
The [Rust comparison](../../engine/README.md#retract-links-as-evidence-changes) processed 1,048,576 events across 1,024 edits and an unedited control in **95.96 ms**.
The loss count for each edit rose from zero to 128 and then fell to 64. Half those references belonged to the tagged subset.
All counts matched the expected results at 16 cuts.

These are medians of three process medians after one warmup and five measurements each on CPU 6 of the shared AMD Ryzen AI Max+ 395 with rustc 1.99.1 release.
Registration took a separate 6.42 ms. Replay includes generating each input and reading the loss counts, excluding assertions, signatures, I/O and dispatch.
Peak process RSS was 33,604 KiB. These were generated readings.
A scalar implementation agreed on 13,293,433 decisions and 1,038,416 reference checks at 2,173 cuts across 160 generated histories.
All 93,621 invalid pushes were refused.

## Can a teammate recover between the two worker exits?

**The simulated and observed deliveries for job 003296 matched at all three cuts.**
The [three-peer rehearsal](../tools/loop_review/recovery.md#compare-a-repair-with-the-simulation) stopped a fresh process inside the hard link operation that published the fifteenth file.
Another process recovered from the same 3,006-byte checkpoint and found only the sixteenth file missing.
A separate restore on fresh local peers started from the intermediate packet, reused all 15 files, created one and reproduced the entire 122,030-byte journal.

| Checked packet | Events | Acknowledged | Visible files | Outstanding group |
|---|---:|---:|---:|---|
| First interruption | 13 | 96 | 110 | 14 visible, 2 missing |
| First repair | 13 | 96 | 111 | 15 visible, 1 missing |
| Completed | 28 | 213 | 213 | None |

The [first repair](../tools/loop_review/recovery.md#compare-a-repair-with-the-simulation) had digest `807240d19691f05387a5d1b502eddd0102f0cc21b2c5bd077b82a11ca26e29a8`.
Both backends reproduced all three packets. An isolated zip reader with no network returned identical JSON for each comparison and marked the first two incomplete.
In a one-request rehearsal the last file was already visible at interruption. Neither replacement created a file, and the two incomplete packets were identical.
The peers shared one machine and the supervisor remained available. The import signature covers the historical review alone.

The [compiled exporter](../../engine/src/delivery.rs) and the source reader agreed with an independent encoder on 5,205 packets across all 64 widths, including 768 staged writes and 1,191 checkpoint restores.
Both refused 1,728 invalid inventories. Deliberately constructing new checkpoint pins around inconsistent payload heads or byte counts exposed two missing checks at export.
The exporter now refuses those inputs as well as mismatched transport digests and pending identities. These controls supplied replacement pins deliberately.

The median cost of `Partition.packet` for the first interruption dropped from 2.06 to 0.54 ms and for the full delivery from 3.48 to 0.94 ms.
Issuing 213 generated requests one per batch with escaped job names took 1.87 ms to export, previously 9.44 ms.
These are medians of three alternating process medians with two warmups and 21 timed exports per process on CPU 9 of the shared AMD Ryzen AI Max+ 395, Python 3.14.4 and rustc 1.99.1 release.
The clocks cover an existing partition and in-memory inventory through a detached Python object. Disk reads, consensus and final JSON encoding were excluded.

## What if the replacement worker also disappears?

**The [repeated interruption experiment](../tools/loop_review/recovery.md#interrupt-the-replacement-too) reproduced the original interrupted and completed packets for job 003296.**
At the selected cut, 14 of 16 files were already visible. One replacement could fill one hole and disappear. Its successor would have to discover the last missing file independently.
The 122,030-byte journal from the earlier three-peer exercise matched the uninterrupted control before the experiment started.

On the 213 supported deliveries from 4,031 jobs, 500 trials of 14 batches each included 14,000 worker restarts, 7,033 absent writes and 6,967 lost replies.
The first replacements found 53,178 visible outputs and filled 6,984 of 53,322 holes before exiting.
Their successors found 98 batches complete and restored the remaining 46,338 files.
All 14,000 duplicates and 7,000 conflicting files were rejected.
With seed 42, width 16 and the earlier peer journal, the v3 report digest was `4dc80b83070644a15c53b1d12b008323fa8cf19e7ab905bddb81ae82737d2866` on both one and four cores.
These are simulated interruptions of deterministic file delivery. No peer, actual notification or external action participated.

| Single-batch experiment | Earlier implementation | [Checkpointed implementation](../../engine/src/delivery/experiment.rs) |
|---|---:|---:|
| Peer journal, 213 deliveries, width 16, 500 trials | 716.15 ms | 72.35 ms |
| Generated, 125 deliveries, width 1, 256 trials | 262.95 ms | 8.63 ms |
| Generated, 2,000 deliveries, width 64, 200 trials | 1,011.25 ms | 114.92 ms |

These medians of three process medians used CPU 8 on the shared AMD Ryzen AI Max+ 395, rustc 1.99.1 release and seed 42.
Each process warmed up once and timed five calls including control construction and result generation, excluding plan decoding and report encoding.
Against revision `f8d903befd29`, 1,206 reports and expected errors covering all 64 widths matched byte for byte.
An independent generator checked 15,620 additional trials of the repeated mode across 44,484 batches, with identical results on one and four cores.

From Python 3.14.4 process start through checked JSON output, the signed review took 320.34 ms for the original experiment and 611.21 ms for the repeated one.
Both used CPUs 3 through 6 and locally cached files. These are medians of five alternating pairs after one warmup pair.
The original signed simulation digest remains `f3526b916ee1521ec5bea1a64c3ec0570507d6680f333d01daf97edad6abe4af`.

## How much history does another crash test have to replay?

The [reservation experiment](../../engine/examples/restarts.rs) completed 1,024 trials in **102.03 ms** after 1,115,192 committed events.
It took 97.98 ms after 1,032 events and 96.65 ms after 66,592.
Each [trial](../../engine/README.md#interrupt-a-continuation) restored eight pending reservations, interrupted a group of excessive charges, restarted, checked all eight request identities, interrupted the valid settlements and compared the final snapshot byte for byte with the control.
The four combinations of absent writes and lost replies occurred equally often.

These are medians of three process medians on CPU 6 of the shared AMD Ryzen AI Max+ 395 with rustc 1.99.1 release, one warmup and five measured passes.
Timing includes reconstruction, both submissions and assertions. It excludes building the control and capturing its checkpoint, which took 33 µs at the last cut.
Peak process RSS including the 81,458,529-byte prefix was 82,536 KiB. All stores were in memory.

A separate differential exercise covered 864 histories with one to nine slots across reservations, exchanges and a rule that can settle and reissue multiple effects at once.
The interrupted branches matched 744,588 decisions and 1,416,477 outstanding request identities and payloads against independent controls.
The checks included 3,208 checkpoints taken while another append was staged and 30,906 checkpoint rotations.
All 38,886 partial frames and 41,478 invalid positions or slots were refused.

## Will the smaller regression still catch the same mistake?

**The [shared reducer](../../engine/README.md#keep-a-regression-small-without-moving-the-first-failure) kept the first difference on Caffeine #1990 when 10,859 publisher calls were reduced to 83.**
The [return-value-only edit](../tools/loop_review/controls.md#check-an-edit-to-the-publisher) retained an established verdict on question q1 where the complete comparison returned open.
It failed two reduced checks. The reference passed all 83. The reduction kept seven historical pairs with their omission checks, five separate worker pairs and two simulations.
Both checkout backends and a network-isolated zip reader generated identical regression files from the two new local exchanges.
The earlier Tika comparison still generated the original case digest `38b8500876c3af724c969cbdb7e0bb9a8e987496a6ed7887a9eb63cfa4e827e6` and matched all 79 checks.
These are private experiments. No rule or published verdict changed.

From 4,031 jobs and 213 notifications, the [runner comparison](../tools/loop_review/impact.md) reopened 535 receipts and reproduced the original 35,273-byte case, SHA-256 `aa857958163b633917aa0832720e89c7c47b1083d127ed9b8bb7986b25d7a7ec`.
It covered 380 budget calls, 72 step calls and 413 warning calls.
Selection from precomputed call sets, including grouping and counting distinct inputs, took 3.37 ms through Rust and 3.48 ms through the source implementation.
These are medians of three process medians over 21 alternating pairs after a warmup. The small difference gives little evidence of a speed advantage on this corpus.

Against the preceding selectors both backends matched all 5,098 generated runner reductions and 1,256 publisher selections, including 3,315 first differences on omissions.
Ten direct tests also distinguished Boolean, integer, floating-point and signed-zero results. The ordinary witness reader already restricts verdicts and side judgments to strings.
The [Rust example](../../engine/examples/regression.rs) reduced 196,608 groups with 131,072 labels and 1,048,576 witness events in 27.25 ms.
Every one of the 106,496 retained groups and 32,768 first witness positions matched its expected index.
This is the median of three process medians after a warmup and five timed reductions each, excluding input construction and assertions. Peak process RSS was 54,908 KiB.
Both measurements used CPU 6 on the shared AMD Ryzen AI Max+ 395 with rustc 1.99.1 release and Python 3.14.4.

## How soon does a reviewer learn the effect of the next eight turns?

**A [growing comparison](../tools/loop_review/turns.md#keep-comparing-while-the-run-grows) checked eight new signed receipts and encoded all 256 alternatives in 2.59 ms.**
In the small stand-in example a proposed prompt initially cost one reply. Three turns later it cost three.
All three reports matched full replays byte for byte, including through the standalone reader with the network disabled.
The combined three lines had SHA-256 `8051b992b53a9e2e437d2477790bb2e7d15454297dc11b2a23a09dc45bec5a10`.
A batch for a different order of alternatives, a stale parent and a floating-point offset were each refused. The next valid batch still produced the original result.

| [Signed comparison](../../engine/README.md#continue-a-prompt-sweep-across-new-observations) | Rust through Python | Source reader |
|---|---:|---:|
| Verify the first 4,096 receipts | 885.04 ms | 805.83 ms |
| Prepare and cross-check all 256 choices | 64.52 ms | 547.79 ms |
| Check eight new receipts and encode the sweep | 2.59 ms | 261.06 ms |
| Rebuild the final 4,232-receipt sweep | 942.68 ms | 1,149.87 ms |

Each column gives the medians across three alternating runs on CPU 6 of the shared AMD Ryzen AI Max+ 395, Python 3.14.4 and rustc 1.99.1 release.
Each run measured 17 updates and reported their median. The first and last matched full imports. The last report was 111,257 bytes.
The synthetic sessions were independent at first. Later shared runs joined them in pairs.
The source reader kept compact inputs and replayed each candidate at each cut. Both readers checked new signatures only once on the incremental path.
The measurements exclude receipt generation, signing, startup and I/O. The comparison omits job links and issues no request.

In a separate signed differential test, each reader agreed with a scalar implementation on 653,032 individual decisions across 48 cuts.
The six generated selections included retries, missing context, interrupted replies, shared launches and up to 4,096 alternatives.
Both readers refused 144 invalid inputs apiece and preserved earlier results. The original eight-turn journal and report pins still reproduce.

## Can a comparison keep up as independent histories meet?

The [streaming example](../../engine/README.md#follow-alternatives-as-observations-arrive) processed 1,048,576 synthetic events across 1,024 alternatives in 53.86 ms.
The 1,024 chains joined in pairs halfway through. Each alternative changed one different initial input.
Every count and first change agreed with the analytic result at all 16 cuts. The process used 2,624 KiB peak RSS.
This is a median of three process medians on CPU 6 of the shared AMD Ryzen AI Max+ 395 with rustc 1.99.1 release.
Each process ran a warmup and five trials. Timing includes creating the input slices, propagating the changes and extracting all summaries in memory.
It excludes the assertions, receipt verification, storage and dispatch.

A separate scalar implementation with one set of blocked keys per alternative matched all 916,855 checked summaries.
It processed 446 generated histories containing 1,169,647 events and 88,568,382 individual comparisons, including read-only forks, missing results and repeated keys.
All 2,350 invalid offsets or alternative indices were refused without advancing the stream.

## Can a teammate inspect the whole threshold survey offline?

The [handover page](../tools/loop_review/sessions.md#check-every-threshold) now shows the 19 ranges alongside five detailed choices, including both sides of the changed worker comparison.
The original page for this selection was 515,953 bytes with ten individual choices and no range preview.
With five details, the complete range summaries and only one copy of the shared job observations, the page is 207,030 bytes.
The checkout and the standalone reader generated identical files, SHA-256 `4d5d5c0e667a35331ab74eda1f05f17aee48d3f731cda4aea34d7f55cb9883c5`.

Offline Chromium at widths of 390 and 1,250 pixels traversed all ranges in both directions, rejected 38 invalid entries across the two widths and made no additional requests.
The isolated reader checked the 57 distinct commands for endpoints and interior values against the summaries. All four detailed proposal pins matched.
Both layouts exported the original 443,240-token regression case byte for byte from the ordinary review.
They also exported a generated choice above 2⁸⁰ without losing the one-token difference. The standalone reader reproduced that case.

At a later revision, `2bf542a84cc1`, 22 more journal events and seven more jobs left the 57,943 boundary unchanged.
All 23 original ranges across both phases reproduced through the earlier position. The saved event 2099 snapshot resumed through event 2533 and matched a complete replay.
The new jobs increased the count linked to unique starts from 127 to 134. All seven lacked a comparable handover, raising the unassessed count to 84.
The later domain comparison from event 1068 matched across readers with digest `0e52e68f007bdd4b8d628ab24b6d034d4f6ca4cfde7b941ef5be1621500afe57`.

## Which session settings preserve a worker comparison?

**57,943 tokens was the earliest domain handover threshold that kept the changed verification warning supported from event 1068.**
The [survey](../tools/loop_review/sessions.md#check-every-threshold) covered 999,001 thresholds from 1,000 through 1,000,000 in 19 decision ranges.
One more token at the boundary restored access to the recorded start for 13 jobs. The historical pass that prompted the warning was among them.

| Threshold | First change | Preserved handovers | Changed | Dependent starts | Unknown starts | Linked jobs blocked | Historical passes blocked | Lost warning changes |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 57,942 | 1076 | 34 | 6 | 36 | 103 | 38 | 23 | 1 |
| 57,943 | 1144 | 35 | 6 | 35 | 103 | 25 | 15 | 0 |
| 310,943 | none | 74 | 0 | 0 | 105 | 0 | 0 | 0 |

The proposal allows domain changes. Even the first passing choice leaves 25 jobs blocked and 77 without comparable handovers.
Of 4,031 jobs, 127 linked to unique starts, 3,874 had no link, 14 had ambiguous legs and 16 were preparation work.
The comparison checks direct submission context on the December history at `73efcaffb19e`. It makes no prediction about worker results, costs, changed launch order or other prerequisites.

The Rust checkout, independent source implementation and isolated zip reader produced the same 8,623 bytes including the final newline.
The survey pin is `d25cbf7372d861c829a9d88fc1788994a181206276a0abb762819acbd09b73b8`.
The 57,943 selection reproduced the previous complete report digest. Scanning both phases from the beginning produced 23 ranges from 48 possible intervals.
An independent control merged two ranges with identical totals but different decisions. The full audit caught the missing boundary.
A separate control changed equality only at one observed count. Both readers rejected that rule.
The reader now rejects non-Boolean dispatcher overrides that could suppress the baseline check. Snapshots containing a distinct third session bind the revised validator and need a fresh replay.

| December comparison | Rust through Python | Python reference |
|---|---:|---:|
| Fresh CLI process with saved session history | 66.51 ms | 90.76 ms |
| Fresh CLI process with time history and receipt too | 227.12 ms | 289.51 ms |
| Open a prepared survey including the two job files | 179.09 ms | 231.17 ms |
| Select and serialize both sides on that survey | 5.03 ms | 4.77 ms |

Fresh-process medians cover complete JSON through exit, seven alternating pairs after one warmup pair with warm filesystem caches.
The [benchmark](../../engine/review_benchmark.py) uses a decoded session history, five preparations and 21 pairs of full reports. Each pair checks its bytes.
Run `python3 engine/review_benchmark.py --handovers STARTS HISTORY RECEIPT` with the [three files](../tools/loop_review/sessions.md#follow-the-fork-into-a-worker-decision) in order.
Both measurements used CPU 6 on the shared AMD Ryzen AI Max+ 395, Python 3.14.4 and rustc 1.99.1 release. They exclude Git capture.

Both implementations agreed with 30,635 scalar comparisons across 3,610 generated histories, including 1,555 starts with three distinct sessions and 303 intervals beyond 64 bits.
Five adjacent ranges differed despite equal counts and first change. Both readers rejected 41 invalid inputs apiece.
On 512 generated starts across 64 contexts with 513 distinct ranges, the script took 9.97 ms through Rust and 1,279.03 ms through the reference.
These are medians over seven alternating pairs after a warmup pair on CPU 11. They include validation and exclude importing the library, generating the inputs and encoding the final response.

## How many alternatives can a single replay cover?

**The [Rust survey](../../engine/README.md#find-every-threshold-that-changes-a-decision) found and counted 100,001 distinct outcomes of a threshold change over 100,000 events in 18.44 ms.**
The [example](../../engine/examples/thresholds.rs) interleaves 100 independent chains of 1,000 events each. Every new limit in a chain is stricter than its predecessor.
Every range matched its analytic counts and first change. Seven also matched full replay.
The time is the median of three process medians on CPU 6 of the shared AMD Ryzen AI Max+ 395, rustc 1.99.1 release, one warmup and five timed trials per process.
It includes building the ranges and projecting two counts and a marker in memory. It excludes input construction, serialization and the comparisons.

A separate differential test compared 74,088 short histories and 6,000 generated histories with scalar replay and an independent set of changed contexts.
All 183,277 ranges and 660,788 outcome entries agreed across 452,114 scalar comparisons.
Earlier changes hid 44,506 possible boundaries. Keeping only distinct aggregate counts would also hide real decisions when two occurrences exchange outcomes.
A larger test with 100,000 six-step histories including forks and joins produced 300,001 ranges and 1,400,000 entries.
The median was 150.01 ms for the ranges alone and 191.97 ms including four counts and the first marked position, with peak process RSS of 174,620 KiB.
Those runs used CPU 9 on the same host, seven processes after a warmup. Each measured the ranges first and checked them before measuring the complete survey.
These are synthetic comparisons of one integer predicate on fixed inputs. They make no predictions about newly requested work.

## Can the previous writer commit at the current position?

**The previous writer reread the current position and submitted the correct next record. The [three-peer store](../tools/loop_review/recovery.md#hand-off-a-writer) refused it.**
In a disposable control with only the generation check removed from the transaction, the same writer received `COMMITTED 13`. The rehearsal stopped before export.
The full test also refused an observer's append, a different registration and a delayed initial grant after restarting every peer.
Both interrupted writes first appeared in a fresh transaction log entry. Neither caller received success while isolated.

| Local rehearsal | Position at handoff | Checkpoint bytes | Visible files reused | Missing files restored | Catch up from one record |
|---|---:|---:|---:|---:|---:|
| Original proposal, groups of 16 | 12 | 3,006 | 14 | 2 | 15.47 ms |
| Warning threshold 1.2, groups of 64 | 2 | 9,531 | 46 | 18 | 21.96 ms |

These are individual Rust-backed rehearsals. Catch-up includes opening a new partition, reading the checkpoint, a fenced read on an existing connection and checking the local output directory.
Each reached generation six without changing the historical journal bytes. The independent [delivery reader](../../engine/examples/delivery.rs) still reproduced all 426 withheld-output comparisons across the two journals and rejected 96 damaged files or incorrect pins.
The same supervisor controlled the entire experiment on one machine. Ownership of the live factory did not change.

## Could a fresh worker finish just the missing deliveries?

**A fresh interpreter used a 3,006-byte [checkpoint](../tools/loop_review/recovery.md#restart-from-an-outstanding-issue) at record 13 to recover the interrupted notification for job 003296.**
It reused 14 visible outputs and created the two missing files. The acknowledgement became uncertain after majority loss.
After the majority returned, the driver verified that acknowledgement, discarded its writer and recovered from the checkpoint plus just that one record.
The new writer reproduced the original checkpoint at position 14 and finished all 213 supported notifications on the 4,031-job import.
All three restarted ZooKeeper peers, fresh peers restored from the logical backup, the source reader and the 500-trial simulation reproduced the same 122,030-byte journal, SHA-256 `6ca8970692bd0010a59db5b037a2351198807d4210a5cc35c562131faa85a3ad`.
These are local processes in an isolated network namespace. No production inbox or remote host took part.

| Group width | Records | Rust full stream | Rust checkpoint and final acknowledgement | Python full stream |
|---:|---:|---:|---:|---:|
| 1 | 426 | 3.877 ms | 0.724 ms | 9.813 ms |
| 16 | 28 | 1.547 ms | 0.719 ms | 3.825 ms |
| 64 | 8 | 1.418 ms | 0.756 ms | 3.338 ms |

These [inbox benchmark](../../engine/README.md#follow-a-conditional-store) medians use a later checkpoint immediately before the final acknowledgement.
Eleven alternating pairs after a warmup on CPU 6 include importing the decoded plan and checking every output commitment in memory.
They exclude interpreter startup, storage, network, inventory collection and the independent comparisons of every result.
The reference reader reconstructs even a checkpoint from the beginning.
On a separate generated plan with 4,031 **supported** requests in groups of 16, the native adapter took 29.18 ms in full and 12.18 ms from the checkpoint.
Those are medians of three process medians on CPU 9, with one warmup and nine alternating pairs per process.
Both experiments used Python 3.14.4 and rustc 1.99.1 release on the shared AMD Ryzen AI Max+ 395.

Across 36 generated plans and 278 cuts each reader reproduced 970 checkpoint restarts, 278 full reads and 1,068 continuations.
They exchanged checkpoints byte for byte and each rejected 8,360 invalid cases including incorrect inventories and resealed frame edits.
The [regression tests](../tools/test_loop_inbox.py) also check masked transport errors and callbacks retained past the fence.

## How much journal does a restarting writer need?

**A [conditional writer](../../engine/README.md#restart-a-conditional-writer-from-a-record-stream) recovered 256 outstanding sample requests in 1.35 ms from the penultimate checkpoint.**
The [clock example](../../engine/examples/pending.rs) checked 204,544 events in 200 frames over 512 slots.
Replaying all 29,866,498 bytes took 165.12 ms. The alternative used a 74,755-byte snapshot and one 138,467-byte record with 896 events.
Every pending effect ID, payload, committed byte count and final snapshot pin matched the uninterrupted writer.
These are medians across five release processes on CPU 6 of the shared AMD Ryzen AI Max+ 395 with rustc 1.99.1.
Times include reconstruction through a writable partition in memory. They exclude generating the observations, storage, fencing, final comparisons and checking external outputs.
The host has to trust the checkpoint pin independently. The fast restart cannot detect corruption in skipped records.

On 18 generated ledgers across three seeds, 6,930 restarts preserved 68,275 pending reservations across the comparisons.
All 6,840 next proposals and confirmations matched synchronous execution.
The engine rejected 16,416 invalid starting cuts, 23,256 damaged, misplaced or combined records and 6,840 wrong ends.
In a separate process with a 32 MiB address-space limit, a synchronous writer and streaming reader processed one million inputs over 50,000 groups.
They retained only the latest store record of a 138,236,853-byte journal. Their final snapshots and next settlement frames agreed.

## What happens if the first launch never gets a thread?

**Both readers previously rejected a failed start followed by two successful observations numbered 1, 1, 2.**
Omitting the first observation made both replies appear reusable. The [continuity rule](../../engine/README.md#check-missing-predecessors) now retains all three, with one unknown decision and two dependent replies.
The [observer test](../tools/test_loop_recorder.py) interleaves a different session whose reply stays usable.
The generic engine still requires distinct positions by default. The factory's client binding and retry behaviour are unchanged.

Six local stand-in sessions failed one, two or three times before binding. Each then completed two turns, with or without a further interruption.
Testing those six sequences with signed failures and again with only the initial registrations gave 54 observations across 12 comparisons.
The checkout and network-isolated zip reader produced identical surveys and journal traces. No reply carried over and no request was issued.
Incremental publication and following interruption packets produced the same selection as a single import.

An interruption packet can hide the successful retry between two failures.
An exhaustive assignment of possible hidden positions agreed with both readers on 13,340 generated arrangements of up to five interleaved streams.
It found room for all the implied retries in 3,914 cases and rejected 9,426. An intervening visible turn cannot supply that space and two missing retries cannot share one position.
This is a necessary check on disclosure coverage. The parent remains unverified until disclosed.

## How much of the reader needs to start?

**A fresh standalone reader returned the four-job comparison in 105 ms, down from 336 ms.**
The [command parser](../tools/loop.py) used to load capacity analysis, JVM controls, graph queries and prompt review even when the user requested a handful of time decisions.
With `-X importtime` on `select --help`, the number of imports under `loop_review` dropped from 72 to 13.
The reader still contains the full portable command set.

| Fresh process through complete JSON and exit | Previous parser | Selected command |
|---|---:|---:|
| Checkout with Rust | 91.78 ms | 69.04 ms |
| Standalone Python zip reader | 335.65 ms | 105.16 ms |

Each number is the median of 11 measurements after one warmup, alternating order on CPU 6 of the shared AMD Ryzen AI Max+ 395 with Python 3.14.4 and warm filesystem caches.
The source-only checkout took 63.53 ms with the new parser. All runs verified the same two pinned proposals and returned the same 8,458 bytes as the isolated reader below.
All 40 command help requests, general help, missing command and unknown command checks reproduced the previous output and exit status in both distributions, accounting for the executable path.
The signed review, interactive map and recovered inbox also matched across the checkout and the source-only reader.

## What remains after two reviewers protect different jobs?

**Four original decisions were enough to verify both proposals and identify job 227 as the first remaining crossing among 4,031 jobs.**
On the [1.51× review](../tools/loop_review/sharing.md#find-the-first-crossing-after-two-proposals) the two proposals covered jobs 221 and 224, and 222 and 224.
The reader checked both roots, counted the overlap once and found that two of five crossings remained.
With only the three edited jobs available it requested the missing range 225 through 256. With job 227 added it needed no further disclosures.
The four-row selection was 4,231 bytes and the two proposals together were 3,340 bytes. The full package was 1,845,387 bytes.

The isolated portable reader produced the same JSON as both checkout modes, SHA-256 `ff57d3da5ee11cdbfeb3ac0350bbe259b4dfba692d930da8a90bef457e7e1d20` on this signed import.
The owner checked the three-job proposal by full replay and restored it to the original Git history.
Extending protection to job 227 left job 1665 as the last crossing. That proposal also reproduced in full and restored.
One more step recovered the exact original five-job proposal.
All five were historical non-passes. The three-job proposal left 1,946 changed requests open and 306 unknown decisions.
The runner sees identical inputs on other jobs with different requested limits. Any rule on those inputs alone would still differ from this proposal on at least three jobs.

| Median time on this import | Rust with Python adapter | Source reader in checkout |
|---|---:|---:|
| Query a prepared disclosure and reproduce both proposals | 0.460 ms | 0.448 ms |
| Decode and verify the four-row answer and both proposals from memory | 0.997 ms | 0.957 ms |
| Start a fresh process, read the files, verify and return JSON | 80.70 ms | 77.50 ms |

The [selection benchmark](../../engine/review_benchmark.py) used three alternating process pairs, 31 queries per process and preloaded local data.
The command timings used nine more processes per mode after one warmup, including shutdown with a warm filesystem cache.
The standalone zip reader took 318.78 ms in the same experiment. These small queries include more bridge work than the native traversal saves.
All timings used CPU 6 on the shared AMD Ryzen AI Max+ 395 with Python 3.14.4 and rustc 1.99.1.

A separate generated comparison combined 524 proposals in 216 groups across 72 signed imports.
All 1,080 queries matched full replay, including 304 empty answers and 307 matches on edited positions.
The two readers rejected 10,058 missing or extra openings, mistyped counts and wrong pins between them.
These checks establish consistency with the supplied observations. Only the full review audits the publisher's hidden labels.

## Which retry is first after editing the projection?

**Eight records and 106 hidden nodes sufficed to check both roots and find the earliest remaining retry in a 100,003-event lease journal.**
The [example](../../engine/examples/evidence.rs) relabelled seven of the 25 selected retries. The first remaining match was offset 8,665.
On a prepared sparse view, deriving the new root, counts and shared selection took 34.50 µs. Rebuilding the candidate index took 52.73 ms.
These are medians across three release invocations on CPU 6 of the shared AMD Ryzen AI Max+ 395 with rustc 1.99.1.
Each process timed 101 queries and one rebuild using precomputed commitments.
The timings exclude history replay, authenticating the disclosure, checking the result, transport and storage.

A separate Rust client tried eight edits on 1,048,576 records, removing four initial matches.
The first remaining match at offset 65,536 needed nine openings and 127 hidden nodes.
The sparse query took 41.42 µs and the dense query took 41.63 µs with nine label counts.
These are medians of three processes on CPU 9, with ten warmups and 101 alternating pairs per process.
Across 3,300 generated histories and 13,200 queries, all matches and openings agreed with complete rebuilds.
The client rejected 11,176 incomplete disclosures, 21,093 modified records or paths and 12,068 invalid edit or count inputs.
Every sparse parent still accepted an append after the comparison. These are projection tests on local generated histories.

## What could a worker acknowledge if one output were missing?

**A [standalone Rust reader](../../engine/README.md#reopen-a-replicated-delivery-outside-the-factory) reopened the journal recovered from three peers and forked it once per delivery.**
The original journal acknowledged 213 outputs in 14 groups.
Withholding just the output for job 003296 from the seventh group made the rule refuse the acknowledgement at offset 13.
The first 96 outputs remained acknowledged. Fifteen others were visible with no acknowledgement, one lacked evidence and 101 later deliveries had no request on this branch.
The historical replies to those later deliveries were left unused.
This branch differs from the process interruption during publication, where the worker had written only 14 files in the group.

The same reader checked a second journal for a warning threshold of 1.2 and groups of 64.
Independent restoration and another 500 simulated interruptions with seed 18 reproduced that second journal, SHA-256 `3f7220bdbcd1295387dd92581107f90d28df0b5418ef09f18f256f2d5b3816e9`.
Replaying it against the original policy stopped before export.
Both journals covered 213 effects. Across 426 edits, each refusal identified just the removed output during reconciliation and preserved the state before the edit.
The reported counts and original effect positions all matched an independent enumeration of the two logical packets.
The reader rejected 96 incorrect pins, absent effects, truncated or extended files and altered frames, including changes supplied with recomputed digests.
These are local experiments on recorded requests. The reviewer's independent check of the signed import and its projections supplies the trusted file digest.

## Can a teammate replay the bytes that survived the loss of a leader?

**Three local peers, a fresh ensemble restored from the interrupted delivery, and 500 simulated interruptions produced the same 122,030-byte engine journal.**
The [rehearsal](../tools/loop_review/recovery.md#check-the-replicated-frames) now sends the Rust writer's original frames to the peers.
A separate Python reader checked each input, decision, request and state against the numbered inbox.
Both checkout modes and a network-isolated standalone reader returned byte-identical JSON.
The isolated reader rejected a one-byte edit, a truncated digest and trailing data. The edit also stopped the simulator before export.

The signed December review contains 4,031 jobs. Only the 213 supported deliveries entered this experiment, including 32 flagged notices.
The worker disappeared while publishing job 003296. Recovery reused the 14 visible files in its batch and created only the two missing files.
The store rejected an append at the wrong predecessor, a reconnect using another header and a duplicate first record claiming another origin.
A delayed reader retried the exact request after it had committed. The duplicate reply and a second fenced read led to the same pending effects as the first reader.
The loss of a majority prevented a successful reply. The stored acknowledgement was present after quorum returned.

| Operation on the shared host | Elapsed |
|---|---:|
| Median of 13 ordinary batches, including publication | 176 ms |
| Elect and verify the earlier prefix after killing the isolated leader | 702 ms |
| Recover after losing a committed reply and killing the second leader | 525 ms |
| Restart the three peers and audit their journals and inventory | 1,353 ms |
| Restore the interrupted prefix on fresh peers and complete all deliveries | 2,520 ms |

These timings describe one Rust run and one restoration on the same AMD Ryzen AI Max+ 395, with a local filesystem, ZooKeeper 3.8.4, JDK 17 and 16 notices per batch.
The eight reconnect reads checked three new records and skipped 100 already checked records in total. Cold reads started at the header.
The source-only run and its restoration reproduced the same final frame digest. The logical packet digests beginning `0a2f67554cd1` and `6c77547e62f1` still match the prior rehearsal.
The complete binary file has SHA-256 `6ca8970692bd0010a59db5b037a2351198807d4210a5cc35c562131faa85a3ad`.

With that file as the required control, seed 42 simulated 510 absent writes and 490 lost replies, rejecting 1,000 duplicates and 500 conflicts.
Its report digest was `f3526b916ee1521ec5bea1a64c3ec0570507d6680f333d01daf97edad6abe4af`.
[Contract tests](../tools/test_loop_inbox.py) cover invalid cuts, partial inventories and different batch widths.
A separate differential check compared 111 generated plans, 1,696 frames, 871 lost replies and 433 recoveries. Both readers agreed and rejected 48,900 malformed operations between them.

The peers were disposable processes on a single host. This checks local recovery and reproducibility. It establishes neither independent machine availability nor external receipt of a notification.
The live watcher did not use this journal.

## What happens while a group is waiting for confirmation?

**The [conditional writer](../../engine/README.md#commit-a-batch-to-an-external-store) keeps the previous committed state and pending requests visible until the whole proposed frame is confirmed.**
A failed check cannot settle a request. An empty fenced read can race a write, so the exact proposal remains available.
The [contract test](../../lib/tests/event_engine.rs) compares a three-account batch with synchronous commit, a pending snapshot plus its tail, and restart from all the frames.
It rejects every nonempty proper prefix of the second proposal. The original effect ID survives a mismatched settlement.

An external Rust client generated 201,271 events in 9,510 batches over exchanges, deliveries and a rule replacing several outstanding effects together.
It simulated 4,758 lost replies, 561 cancellations, 183 snapshots during a pending write and 54 full reopens across seeds 20261217, 42 and 0.
The two paths agreed on decisions, pending IDs and payloads, state and all 37,862,632 journal bytes.

With four requests and four replies on four fixed slots per frame, staging and confirming took 21.46 µs per group on eight slots and 21.94 µs on 262,144 slots.
Synchronous commit took 21.47 µs on both. Each trial wrote 1,024 groups to preallocated memory and checked the decisions.
These are medians of seven processes on CPU 9 of the shared AMD Ryzen AI Max+ 395, each with three warmups and nine alternating pairs using the release library and rustc 1.99.1.
Initialization, comparing the complete journals, network, persistence and external execution are excluded. This measures the local cost of separating preparation from confirmation.

## How much of a long session must a late edit replay?

**A late edit on one million lease ticks replayed 256 transitions in 2.97 µs after 4.69 ms of checkpoint preparation.**
The [replay index](../../engine/README.md#retain-state-for-late-edits) can keep intermediate states independently for each slot.
Editing several inputs uses the latest state before each affected slot's first edit. The index computes and owns every copy.

| Events per checkpoint | States retained | Preparation | Transitions per edit | Edit latency |
|---|---:|---:|---:|---:|
| No checkpoints | 0 | 0 | 1,048,576 | 4,520.84 µs |
| 4,096 | 255 | 4.41 ms | 4,096 | 18.36 µs |
| 256 | 4,095 | 4.69 ms | 256 | 2.97 µs |

The [experiment](../../engine/examples/edits.rs) replaced one tick 217 positions from the end and checked every subsequent decision, effect and the final state against complete replay.
These are medians of three release invocations on CPU 6 of the shared AMD Ryzen AI Max+ 395 with rustc 1.99.1.
Each invocation warmed up three times and measured 15 edits per interval. Building the index took a separate 6.34 ms median.
Timings include collecting the suffix and exclude input generation, verification, persistence and dispatch. For a single edit, preparing checkpoints can cost more than it saves.

The [prompt index](../../engine/src/turns/forks.rs) retains a state every 256 turns on long components while the map has at most 32 blocked contexts.
On one synthetic session of 131,072 decoded requests, editing each of the last 128 prompts separately took 69.38 ms together, down from 138.85 ms at `8906e3ad34f4`. The index took 529 ms to prepare, previously 501 ms.
Across 512 sessions of 256 turns each, the same queries took 66.01 ms, previously 66.49 ms. No checkpoints were needed there.
These are medians across three alternating process pairs, five warm batches each, including the Python script interface and its regular full audits. Both builds returned identical changes.

Two independent Rust clients exercised the [contract](../../lib/tests/event_engine.rs) with 218,400 generated fork comparisons and 520 forks after restoring a 13-slot journal at event 1,479 of 5,003.
Two lost acknowledgements, two interruptions before writing and two restarts left the same journal bytes. All 509,000 observed decisions and 4,664 effects on the restored forks matched full replay.
These are local simulations. The cached states confer no authority to recover a writer.

## Which prompt edits can run together?

**Comparing 256 alternatives on 4,096 signed turns took 3.47 ms on a warm selection.**
The [script and command](../tools/loop_review/turns.md#choose-which-edits-to-keep) let a reviewer remove individual changes from a combined fork, compare consequences and share just the selected proposal.
On the eight-turn example, edits 2 and 5 together retain three replies and need one fresh request. Edits 4 and 5 also retain three but need two fresh requests.
The interrupted turn and its dependent remain visible in both cases.
The checkout and a network-isolated standalone reader reproduced all eight alternatives, their exported forks and the original journal.
Changing even an unselected alternative in the pinned comparison prevented export.

In a separate three-turn stand-in capture, the first work cycle and the second each submitted one passing job.
Editing the first prompt lost context for both jobs. Editing only the second lost one. Changing the summary left both links intact.
All eight combinations matched the isolated reader. With the 4,031-job December history the same test reported 4,031 unlinked submissions and 158 missing results.
These are consequences for recorded observations. A new response could lead to different work.

| Single synthetic session, 9,402,075 bytes | Rust with script adapter | Source-only algorithm |
|---|---:|---:|
| Verify 4,096 signed observations from memory | 862.81 ms | 790.41 ms |
| Build the index and compare 256 proposals | 41.15 ms | 301.34 ms |
| Repeat the batch on the same index | 3.47 ms | 259.66 ms |
| Individually enumerate all 526,336 changed decisions | 203.24 ms | 355.23 ms |

Run the [prompt benchmark](../../engine/README.md#count-alternative-prompt-edits-together) with `--prompt-sweep`.
Medians across three alternating process pairs on CPU 6 of the shared AMD Ryzen AI Max+ 395, Python 3.14.4 and rustc 1.99.1.
Each process timed seven warm sweeps and three batches of individual comparisons. Both readers returned choices digest `52c812a20205c2543e82fda5241a2e8eb2df880d9f4aa638b4497ae438a63595`.
The first import remains slower through the bridge on these short turns. No signing, startup, disk I/O, job matching, final report encoding or external work is timed.

The [independent Rust example](../../engine/examples/frontiers.rs) checks 4,096 sets of three edits on 65,536 vertices with 131,069 edges and 1,048,576 observations.
Each earliest edit blocks both later edits, and a quarter of the observations have a second label.
Median time after one warmup was 72.93 ms over seven trials on the same core. The process peaked at 16,456 KiB RSS.
Each count matched the known suffix size. Construction and comparison to the expected counts are outside the timing.

The [graph and transition tests](../../lib/tests/event_engine.rs) include duplicate paths, interrupted requests, overlapping edit sets, and gaps.
Across 27 generated signed histories, 4,635 alternatives agreed with independent replay, including 3,081 with job evidence.
The histories included 120 gaps, 181 interruptions and 95 unconfirmed starts. A separate 2,051-turn chain matched all 66 alternatives beyond the full reply survey limit.
Prerequisite replay, which shares the counters, matched the original scheduler at 138,252 polls under 492 cases of missing evidence.

## Which disclosures did the reviewer check?

The script accepted a claimed reply opening for turn 777 of the eight-turn selection.
Reusing a proposal dictionary also let an edit at turn 4 overwrite the label of an earlier result computed for turn 2.
The [comparison](../tools/loop_review/turns.md#review-a-selection-from-a-script) now keeps the proposal it evaluated and verifies local files for each disclosure.
Both the checkout and the standalone reader accepted a stand-in prompt and its proposed replacement, then refused the replacement with one newline added.
The original eight-turn report, coordinated fork and recovered journal still matched their pins.

The [job link tests](../tools/test_loop_lineage.py) also reject a numeric zero in the withheld flag and contradictory pairs of private session and thread commitments.
Four comparisons of a disposable two-job capture agreed across both checkout algorithms and a network-isolated reader.
An independent stand-in run found a limit before a thread starts. A retry can reuse attempt number one.
The reader still refuses to order those two receipts together. Establishing continuity would require an observer identity for the failed attempt.

## How much of a signed turn must Python decode?

**Opening, checking, editing and exporting a 49,000-tool turn took 41 ms**, down from 182 ms with the previous release build.
The [script](../tools/loop_review/turns.md#review-a-selection-from-a-script) now keeps the original signed frames while the [Rust reader](../../engine/src/stream.rs) consumes projected events as they decode.
For a separate 100,000-event turn with paired calls, Python decoded 2,419 bytes of JSON and encoded 3,224. Previously it decoded 7,602,271 and encoded 15,203,086.
The verifier still checks the entire signed body and the original assessment. No caller may use a partial stream as a completed response.

| Synthetic signed turn, 98,004 events | Previous checkout | Streaming checkout | Source-only algorithm |
|---|---:|---:|---:|
| Verify 884,274 bytes of ordinary activity | 26.60 ms | 4.98 ms | 25.98 ms |
| Open, verify, edit and export that turn | 56.91 ms | 6.40 ms | 46.21 ms |
| Verify 7,450,278 bytes including paired tool calls | 83.95 ms | 33.53 ms | 134.08 ms |
| Open, verify, edit and export that turn | 182.12 ms | 40.99 ms | 197.06 ms |

Run [the benchmark](../../engine/README.md#check-a-long-turn-stream) with `--read-turn`.
The table gives medians of three alternating runs per reader, seven warm trials per process on CPU 6 of the shared AMD Ryzen AI Max+ 395, Python 3.14.4 and rustc 1.99.1.
The baseline used the code at `fcc6dfb28aff` with its original unpack, history, compare and pack functions.
Each fork required a fresh reply and had to reproduce the expected child bytes.
The comparison starts in memory and excludes key generation, signing, process startup, disk and actual tool or model calls.
For many short turns the cost barely changed. In three alternating `--turn-updates` trials, importing 4,096 turns and selecting interruptions took 829 ms before and 823 ms after. Adding eight took 1.63 and 1.62 ms.

The native and standalone algorithms agreed on 474 accepted and 1,061 rejected generated turn cases, including correctly signed noncanonical inputs, overflow, 127-bit clocks and all eleven interruption reasons.
They also agreed on 3,909 fork cases, including 3,884 refusals. Changing a valid proposal commitment can produce a new fork. Altering a signed observation requires a new signature.
The [regressions](../tools/test_loop_recorder.py) exercise both layers. An isolated reader reproduced the eight-turn journal and the coordinated report beginning `4b2cbfe048ab`.
These signatures identify local observations only.

## When can a signed answer reuse a warning?

**A candidate changed one limit from positive to negative zero and passed the implementation check.**
On a synthetic one-job challenge, the worker request digest changed. The [source review](../tools/loop_review/impact.md) correctly withheld the warning but missed the difference from the proposal.
The direct verifier accepted the signed answer and credited the warning and its inbox flag.
Both routes now report the discrepancy for either a job or a step. The direct verifier rejects the candidate and neither route credits a warning or a flag.
Both still accept integer zero for a worker limit of positive floating-point zero. A missing ceiling permits a warning check in isolation.

The [comparison tests](../tools/test_loop_conditional.py) also cover generated controls, precision loss, call regressions and repair.
The [collection tests](../tools/test_loop_budget_sweep.py) reject a string such as `"false"` for a receipt flag and a missing position with zero reported skips.
Both readers kept the partial and complete repair audit digests, beginning `74821f552fce` and `511abb332ed8`.
The 4,031-job source review reproduced `0a4f00e1a15cbf27e33783091c83e631e7c3800f88a83bea94cd2bb03a598ffc`, including 158 unknown jobs and all 71 generated checks.

## What work was submitted in the turns a prompt edit reaches?

**Editing the first of two work prompts lost the context behind two passing job submissions.**
A [private review](../tools/loop_review/turns.md#which-jobs-came-from-the-affected-turns) now links a signed work cycle to jobs recorded with the same run, leg, cycle and observed thread.
Reviewers can inspect each job by position in the pinned capture, then follow a lost reply to the first changed prompt.
The result describes recorded work. It makes no prediction about the worker under a new prompt.

In a network-isolated disposable checkout, a stand-in Codex client submitted a job on each of two work cycles.
Both jobs ran and were collected. A third signed turn summarized the work using cycle two's number.
Both original replies supported the job links. Changing the first prompt called for one fresh reply and blocked the second.
Including or omitting the summary preserved both job links.
The checkout's Rust and Python readers and a separate isolated reader agreed on all four comparisons and the recovered journal.
The [browser](../tools/loop_review/turn_page.py) exposed the lost submissions and the earlier blocker at desktop and phone widths.

Two generated studies exercised 10,959 projected turns and 21,776 job references.
Both implementations linked 10,340 references, counted 2,097 new losses under the selected edits and kept 586 references to ambiguous work cycles unlinked.
The counts agreed with the forward reply survey. The [regression](../tools/test_loop_lineage.py) covers several jobs per turn, a summary reusing a work coordinate, conflicting threads, a missing result and a reply already unsupported on the baseline.

The 4,031-job December capture reproduced its original digest and supplied zero turn markers.
The review reported all 4,031 jobs unlinked and 158 results missing.
During the stand-in exercise a stale native library made recorded clocks appear invalid. Capture now checks the local build before classifying any job.
No live turn capture was enabled and no historical job was assigned to a turn by inference.

## How long before a teammate can see the next interruption?

**Adding eight signed turns and emitting the updated proof took 1.59 ms** on a prepared 4,096-turn selection.
The [private producer](../tools/loop_review/turns.md#produce-updates-as-receipts-arrive) verifies each signed turn once.
The engine now checks new links and updates the labelled tree in the same operation.
A rejected batch leaves the previous order, commitments and reserved identities available for the corrected batch.

| In-memory operation | Rust with script adapter | Portable algorithm in checkout |
|---|---:|---:|
| Import first 4,096 turns and select 512 unconfirmed starts | 851 ms | 766 ms |
| Verify eight more turns, select one new start and encode the update | 1.59 ms | 10.49 ms |
| Recompute the last update from all 4,232 receipts | 838 ms | 782 ms |

Run `ITL_ENGINE=rust python3 engine/review_benchmark.py --turn-updates` and repeat with `ITL_ENGINE=python`.
These are medians of three invocations on CPU 6 of the shared host, each timing 17 updates of eight turns and taking the median.
The [benchmark](../../engine/review_benchmark.py) uses fresh local signatures on synthetic records across 64 sessions.
It excludes key generation, signing, file I/O and transport. The native bridge added overhead to full imports.
Each last response matched complete replay byte for byte. Combining the packets recovered all 529 unconfirmed starts.

In a separate generated history both readers agreed on 179 complete turns, 40 interrupted turns, 38 starts without a close and 33 context gaps.
Thirty malformed inputs or invalid positions left the original selection usable.
A network-isolated standalone producer returned the same five updates as the checkout on the eight-turn example.
The combined report still has digest `90e65e47de599faaf28d5a419db15bb9062f81649a7ed7c8ba90228483a515af`.
A caller supplying an independent projection can no longer suppress an interruption by relabelling it complete.
These are local observations. The projection cannot establish the completeness of a session or the provider's identity.

## Which turn submitted a job?

**A job made from an earlier specification could name the earlier submitter, including on a retry with no session.**
The [job writer](../../jobs/README.md#which-turn-submitted-a-job) now refreshes the attribution on each single submission.
An observed work cycle supplies leg and cycle numbers when both the systemd scope and the checkout match.
The result keeps that record. The private snapshot and review readers agree on the turn and a digest of the submitting session.
The viewer’s public job schema stays unchanged.

In network-isolated disposable checkouts, Codex, Claude and Antigravity stand-ins each ran two cycles in leg 13.
All six jobs retained their original submitter through execution and collection.
The Rust and source readers reproduced identical timing receipts without gaps or violations.
All 18 dry runs with a different scope, missing scope or different checkout omitted the turn.
The [tests](../../jobs/test_formats.py) also check both job formats, templates and resubmission.
The [snapshot tests](../tools/test_viewer_snapshot_jobs.py) reject an embedded cycle of `true` or `1.0` substituted for the integer `1`.

This exercised synthetic cgroups and stand-in clients.
The marker is local metadata and depends on the client passing it through.
It cannot authenticate the client or recover missing historical turns.
The 4,031-job capture at `73efcaffb19e` remained byte-identical, with digest `ab848359caa081aa2b141839c4ac8627619205ff726a496146321381c06725d7`.
The pinned runner comparison reproduced 3,873 preserved decisions and 158 unknowns, with no changed result across 71 generated checks.
The first integration run caught two problems.
The inventory reader no longer recognized unchanged admission rules, and the format test sorted level 10 before level 2.
The [reader](../tools/loop_review/capacity.md#recognize-a-runner-after-a-collector-change) now checks the attribution-independent part of the reviewed program separately from the runner digest.
The [format check](../../jobs/test_view.py) orders levels numerically and checks that both job schemas require leg and cycle together.

## Can two different edits pass the same preview?

**The five crossing jobs in the December 1.51× proposal gave 31 distinct ways to protect at least one job and only five distinct sets of totals.**
Ten proposals shared a single set of counts.
The [indexed proposal](../tools/loop_review/sharing.md#check-the-exact-edited-decisions) distinguished all 31.
For each nonempty subset, both readers calculated the same root on just the requested rows and on the five-row view.
Rebuilding from the full 4,031 decisions agreed in every case.

An isolated reader with only the 5,496-byte selection and publisher fingerprint returned a 1,709-byte proposal.
Its digest matched direct extraction and a combination of overlapping selections.
Using that digest with the first job alone failed before output.
When given the full package, the isolated reader and both checkout modes returned identical decisions and receipts.
The owner reproduced the parent from Git, restored the original IDs and verified the child receipt against the source history.
Its report digest was `74a2641cc0ebd1d3f2134e237be99226991bdaf9c671699672314a385d3ef2ac`.
No crossing remained. There were still 1,944 changed requests with no supported outcome and 306 unassessed jobs.

| Local comparison | Rust with Python adapter | Portable algorithm in checkout |
|---|---:|---:|
| Propose on the prepared five-job view | 0.214 ms | 0.196 ms |
| Decode, verify, replay, propose and encode | 0.864 ms | 0.772 ms |
| New process, check selection and proposal pin, emit JSON | 82 ms | 74 ms |
| New process, check full package and patch, emit 4,087,887 bytes | 422 ms | 446 ms |

The [selection benchmark](../../engine/review_benchmark.py) uses 31 in-memory trials for the first two rows.
The last two rows give the medians of seven invocations on CPU 6 with cached local files, including interpreter startup and reading the complete response.
Reconstruction from Git took another 4.5 seconds in a separate check.
At five jobs the native bridge costs more than the source calculation saves. The larger operation here is replaying and encoding the entire cohort.

## What can a reviewer change without the rest of the journal?

**A reader with seven records from a 100,003-event lease history calculated the exact revised root in 34 µs.**
The [experiment](../../engine/examples/evidence.rs) changed the labels for those seven positions on a prepared view.
The [engine](../../engine/README.md#revise-a-disclosed-projection) calculated both label totals and the root for the entire range.
The root matched a complete rebuild from the revised records, which took 53 ms.
These are medians across three release invocations pinned to CPU 6, with 101 warm edits and one rebuild per invocation.
The timings start with the record digests in memory and exclude journal replay, application work and signatures.

The [contract tests](../../lib/tests/event_engine.rs) cover every subset of seven positions, the high label bit, contradictory totals and attempts to change hidden records.
A separate generated comparison across 3,072 histories checked 12,288 alternatives against a complete rebuild and an independent recursive tree.
All roots and counts matched. The original views still answered their earlier queries.

## Could the same publisher disagree with itself?

**Yes.** In a [two-question test](../tools/test_publisher_history.py), the prediction was the number `1` and the observation was the boolean `true`.
The original reader reproduced a refutation. The same finite rule in the candidate process left the question open.
The [admission check](../tools/loop_review/finite_calls.py) now refuses this comparison before releasing the report or running the candidate.
It also checks equal-looking parent and fix predictions, nested effects, signed zero, missing fields and conflicting self-control inputs.

The original publisher regression still matched 10,859 calls across 117 assessments.
A fresh local recording of the [Tika proposal](../tools/loop_review/controls.md#reopen-one-question) matched the pinned program, inputs and answers for 10,875 calls.
An independent network-isolated reader reproduced both signed reports. The proposal preserved 942 eligible decisions, reopened one as intended and left 338 outside scope.
The 28 retained examples reproduced all 79 reduced calls. The generated patch passed its application check in the checkout and stayed private and unapplied.
The live publisher, canonical assessments and original candidate bytes remain unchanged.

## What happens when teammates edit prompts on the same run?

**Two proposals that separately lost five and four replies lost six together.**
Eight signed stand-in observations connected four sessions through three runs.
[Combining proposals](../tools/loop_review/turns.md#combine-prompt-edits-on-one-history) on turns 1 and 2 retained replies 3 and 6.
Both proposed requests were independent. Turns 4, 5, 7 and 8 depended on turn 1 after the paths joined.
Adding a third edit on turn 5 changed only its own proposed receipt. It could neither issue a request nor keep the historical answer.

The native and source readers matched an independent reachability check across all 6,561 combinations of editing, preserving or omitting a proposal at each turn.
For 207 combinations they also matched every survey and journal comparison.
The 20,635-byte three-edit fork was identical whether proposed directly or combined from separate files.
A network-isolated reader reproduced the results from the original signed receipts. Checks for mismatched pins, inputs, openings and conflicting proposals rejected 23 cases.
The reports, pages, journals and shared files contained none of the private test prompts or opening nonces.
Offline Chromium displayed the two forks at widths 390 and 1,250 pixels and followed the blocked proposal to its cause.
The original eight-turn example, survey and journal digests reproduced. These are observations of a test client. No provider authenticated the exchanges.

The [script benchmark](../../engine/README.md#compare-several-prompts-on-a-warm-parent) made 128 proposals over 16,384 decoded synthetic turns.
Each changed eight prompts across four sessions. All 128 ordered results were identical in both readers.

| Reader | Prepare once | Compare 128 proposals |
|---|---:|---:|
| Release Rust library through Python | 80.12 ms | 9.85 ms |
| Python source | 63.23 ms | 538.36 ms |

Batch times are medians of seven trials after one warmup on CPU 6.
The Rust measurement includes the periodic full scans. Both exclude signature verification, journal hashing and rendering.
The [reproducible example](../tools/loop_review/turns.md#reproduce-a-coordinated-review-without-private-openings) tests the complete reader separately.

## What does a coordinated change cost?

**Changing 16 inputs on eight independent histories replayed 1,021 of 1,048,576 events in 58 µs.** Full replay took 10.49 ms.
The [lease experiment](../../engine/examples/edits.rs) changes two ticks on each selected slot. Each slot sees all its edits together.
The warm [index](../../engine/README.md#change-several-inputs-together) preserves global event order and emits proposed effects only.
All final states and the checksums of ordered observations agreed with complete replay.

| Slots edited out of 8,192 | Events replayed by index | Warm index | Full replay |
|---:|---:|---:|---:|
| 1 | 130 | 5.22 µs | 13.08 ms |
| 8 | 1,021 | 58.49 µs | 10.49 ms |
| 64 | 8,197 | 1.96 ms | 9.76 ms |
| 2,048 | 262,031 | 6.59 ms | 10.51 ms |
| 8,192 | 1,048,576 | 10.97 ms | 5.05 ms |

Index construction took 8.14 ms once after decoding. Values are medians of 31 alternating pairs after five warmups in a release build on CPU 6.
Timings include collecting the observation checksums. They exclude preparing the tapes, checking final states, storage, authentication and dispatch.
A broad edit scans the tape directly to avoid merging thousands of cursors. Complete replay still wins when every slot changes.

An independent Rust client compared the full sequence of decisions, effect lists and final states on all 109,788 nonempty proposals through six events on three slots, with two different starting offsets.
It also checked 10,000 random proposals at seeds 42 and 20261217.
Invalid inputs, including repeated or unordered offsets, invoked no transition.
The [journal test](../../lib/tests/event_engine.rs) checks the same edits from a full import, a snapshot cut and a separately retained tape.

## Can a reader recover the same requests after an interrupted exchange?

**All 15 resume points reproduced the same remaining updates and final decision in both readers.**
The [expanded Tika comparison](../tools/loop_review/scope.md#sign-a-comparison-covering-the-additional-measurements) registered two implementations before asking each three rounds of questions.
The unchanged checkout missed all seven targets. The generated rule changed five requests, reached the seven targets and matched all 76 generated controls.
Another 1,052 linked questions retained support and 222 lacked worker links.
The six outstanding request IDs matched the exact signed start records. No intermediate update reported final success.

A separate network-isolated reader reproduced the review. A 36,566-byte reference and the locally reconstructed December inputs reproduced all 8,412,485 original bytes.
With an empty home directory and no cached inputs, reconstruction and comparison from local Git took 10.65 s.
An offline browser at widths 390 and 1,250 pixels showed all seven Tika questions and returned identical selections.
The evidence pin in the page’s replay command now selects the expanded input automatically.
The standalone reader reproduced the report using that exact command with networking disabled.
In a disposable checkout copy, the resulting patch reproduced the selected comparison and all 848 regression receipts.
An additional source edit failed the checkout comparison and prevented sharing.
These local signatures cover the source comparisons. The five changed worker requests still need separate evidence. The live runner and published verdicts are unchanged.

The [conditional feed](../../engine/README.md#follow-signed-exchanges) checks an event and its settlement before the writer appends the signed line.
An early completion read previously consumed the native cursor. The next correct record now works.
Injected sync errors released neither a new request nor a settlement and prevented further appends.
An independent Rust client used seeds 42 and 20261217 on 256 synthetic streams.
It compared 33,780 confirmed records with direct replay and checked 11,381 cancellations and 641,820 invalid operations.
A separate rule checked multiple effects, overlapping issues and settlement with reissue.

On CPU 6, the [clock experiment](../../engine/examples/pending.rs) staged and confirmed 204,544 predecoded records over 512 slots in **12.84 ms**.
Direct acceptance took 15.79 ms. These are medians of eleven alternating pairs in a release build.
All decisions, final states and 256 outstanding requests agreed. The host supplied synthetic confirmations.
The measurement excludes hashing, signatures, storage and external work.
Separate file tests recovered tracked requests after an uncertain final group, rejected conflicting and extra events and retained exclusive write ownership.

## Can a policy review miss dependent measurements?

**The two [Tika requests](../tools/loop_review/examples/tika-prepared.json) affect three questions.** The JVM import counted only the detector.
The [expanded review](../tools/loop_review/paths.md#check-the-other-finite-measurements) follows the registry and its control on the same worker.
All three lose support together. A proposal to reopen the detector alone misses its target.
A proposal to reopen the base assessment by job reaches exactly these three questions. Grouping by purpose and estimate misses all three.

The additional publisher paths change which inputs a reviewer must protect.
With the resolver-only edit, 720 requests change without a measured deadline crossing.
Protecting every linked path requires 142 original requests, five more than the JVM-only view found.
The remaining 578 can still change. All 1,059 linked questions retain support and 222 lack worker links.
The admission, timing and publication policies in the factory remain unchanged.

An independent reader joined the original publication inventory and its supplemental links by assessment and question.
It checked 2,562 worker citations across 4,215 vertices and compared forward and reverse reachability with all 317,700 linked outcomes in 300 proposals.
The earlier signed question positions and the three direct claim comparison pins reproduced.
A separate network-isolated process matched the entire sweep and regenerated the shared Tika page.
In 1,635 generated graphs the only change from the earlier dependency comparison was the treatment of 19,843 empty support sets.
These observations now remain unknown. All 192,210 generated claim results agreed with earlier replay.

The [warm benchmark](../../engine/README.md#connect-changes-to-downstream-observations) evaluated 1,209,300 job comparisons in **213.27 ms** with the release library, including sampled independent audits.
The source-only reader took 11.76 s in one run. Both reproduced the same sweep digest.
With the release library a fresh Python process took **557 ms** from invocation through reading the entire JSON result.
That is the median of seven processes after one warmup. All used cached inputs and reproduced the same bytes.
For the resolver proposal alone, reusing the [Rust projection](../../engine/src/dependencies/impact.rs) reduced median dependency comparison time from 2.48 to 1.58 ms over 31 alternating pairs.
The experiment ran on CPU 6 after import and preparation. The sweep timing is the median of seven runs. It excludes serialization of the final report.

## Can a teammate follow new interruptions privately?

**One signed interruption and its proof took 2,535 bytes. The original eight-turn stand-in fork took 20,275 bytes.**
The [offline reader](../tools/loop_review/turns.md#follow-interruptions-without-the-full-selection) identified turn 6 and withheld the other seven receipts.
The disclosed frames identify the local signer and establish an unreadable or unsupported event.
The projection pin covers ordering and the supplied labels. Verifying the hidden classifications still requires a full import.
No provider authenticated these observations.

The producer verified the first three turns and then the prefixes ending at turns 5, 6, 7 and 8.
The five packets took 231, 444, 2,464, 373 and 444 bytes respectively. Only the third contained signed frames.
The Rust and source adapters emitted identical bytes. A separate network-isolated process received the standalone reader and the five packets with their root pins.
It reconstructed the direct selection and report exactly and rejected a missing prefix and a wrong report pin.
The original prompt, survey and recovered journal pins also reproduced.
A later close cannot replace an already committed unconfirmed start in this projection.

In the [synthetic lease journal](../../engine/README.md#follow-only-new-matches) the reader held 24 selected retries at event 98,304.
Of 1,699 further events, one matched. The update needed 13 hidden nodes. The full selection at 100,003 events needed 280.
Producing and accepting the update took **12.27 µs** against **115.36 µs** to select and verify all 25 retries.
These are medians of 31 release trials on CPU 6, starting with prepared commitments.
They exclude transfer, journal verification, record hashing and authentication of the two root pins.
Each updated view returned the same canonical proof as the complete index.

An independent Rust client at seeds 20261217 and 42 checked 2,994 growing and 590 repeated cuts across 128 streams.
It rejected 40,895 malformed or stale updates and checked 123,917 answers against fresh selections, first matches and hidden bounds.
A synthetic path ending at position `u64::MAX - 1` worked without a table of that size.
Cross-reader comparisons exposed a stale hidden node counted twice after a silent update.
Both readers now collapse fully hidden ranges. The [regressions](../tools/test_loop_selection.py) cover that boundary and retyped, omitted and substituted evidence.

## Can one admission history drive both resource reviews?

**The [Rust index](../../engine/README.md#compile-a-history-of-admissions) compiled 100,000 reverse-ordered claims and returned all decisions in 19.87 ms.**
The synthetic [occupancy experiment](../../engine/examples/occupancy.rs) included 699,972 peer links, one exact charge per claim and a reduction on all three limits.
The first seven claims still fit. The other 99,993 exceeded every proposed limit.
The release binary ran on CPU 6 of an AMD Ryzen AI Max+ 395. The median covers eleven trials on decoded records.
Peak resident memory for the whole three-part experiment was 59,256 KiB.

On the [4,031-job history](../tools/loop_review/capacity.md#reproduce-the-comparison) the two commands reproduced the earlier report digests.
The comparison used the same release library, scope and decoded data with the previous and current adapters.
The measurements include Python translation and assembly of the full report and exclude Git import, decoding and final JSON serialization.

| Review | Previous preparation and first report | Current preparation and first report | Further report |
|---|---:|---:|---:|
| Eight workers | 12.21 ms | 11.71 ms | 0.41 ms |
| Eight workers, 12 CPUs and 48 GiB with verified sources | 32.84 ms | 29.49 ms | 1.53 ms |

First reports are medians of 31 alternating trials per adapter after warmup. The [warm benchmark](../../engine/review_benchmark.py) used 31 trials on the same CPU.
The 300 original proposals, 300 paired comparisons and example counterproposal retained their pins.
A contradictory baseline or arithmetic outside the supported range still uses scalar replay.
A null worker previously crashed one reader. It now leaves the same unknown position as an absent worker.
Both readers refuse clocks that would silently lose precision.

[Worker](../tools/loop_review/admissions.md#check-the-bounds-against-generated-schedules), [capacity](../tools/loop_review/capacity.md#check-with-known-release-times) and counterproposal simulations now require the same index when the library is loaded.
Rust, Python and the standalone reader agreed at seed 42 over 500 schedules per experiment.
Only the simulation source digests changed. In particular, 364 clock-based adjustments still missed conflicts outside scope.
Partial-history reports and proposals requiring the whole-rate rounding correction also identify the revised adapter sources.

An independent enumeration at seed 20261217 checked 6,000 reports per reader, 423,048 decisions, 14,294 missing workers and 166,519 subsets across 17,786 simultaneous groups.
All individual outcomes and all 18,000 minima agreed.
Another comparison at seeds 42 and 20261217 checked 960 mixed inputs and source requirements including 240 intentional refusals.
After accounting for the adapter source pins, all 620 previously readable complete comparisons retained their report digests.
These are checks of recorded demand. No job was reassigned and no live budget changed.

## How quickly can a writer restart with pending work?

**A fresh process reopened the segmented journal and printed all 256 outstanding sample requests in 7.10 ms.**
The [same workload](../../engine/README.md#bound-writable-restart-by-rotating-segments) produced 204,544 events across 512 slots.
A full export matched all 29,866,498 bytes of the single-file journal.
The active generation held a 74,755-byte checkpoint, 138,844 bytes of prologue and tail, and an 88-byte selector.
A separate network-isolated process recovered identical request IDs, ordinals and payloads without the archived segment mounted.

| Local recovery | Median through process exit | Peak resident memory |
|---|---:|---:|
| Single file, full replay | 173.90 ms | 3,260 KiB |
| Single file, authenticate prefix and resume at checkpoint | 78.29 ms | 3,448 KiB |
| Segmented writer, authenticate checkpoint and replay active tail | 7.10 ms | 3,196 KiB |
| Read-only replica with checkpoint and tail | 2.40 ms | 3,260 KiB |

Each mode ran in eleven fresh processes after one warmup, rotating the order on CPU 6 with cached files and a release build.
Timing includes startup, recovery, printing and exit. It excludes acquiring the independent pins and reconciling external effects.
The one measured rotation took 101.02 ms including checking the outgoing segment, snapshotting outstanding work, switching and syncing.
That cost occurs on the writer. Earlier bytes require a [full audit](../../engine/src/journal/segments.rs).
Changing a sealed byte left checkpoint restart available and failed the full audit.

An independent Rust client compared 192 prefixes against uninterrupted replay across four schedules.
It checked 1,887 effect identities during 91 rotations, abandoned 31 prepared generations and rejected 3,164 stale-generation operations.
All 1,742 single-bit edits and 1,741 truncations across the selector, active prologue, checkpoint and tail were refused.
Twelve worker processes were killed, six after staging and six after activation.
All 18 concurrent opens and 12 stale pins were refused. Every continuation acknowledged the original request and reached the same head.
These checks exercise process loss on one filesystem. They leave power failure and independent host recovery open.

## Can the Rust engine follow a replicated delivery through failures?

**Seven reconnects transferred two new records and skipped 88 previously checked records.**
The [local rehearsal](../tools/loop_review/recovery.md#exercise-the-cluster) used three disposable ZooKeeper peers, the [earlier signed import](#did-the-simulation-predict-the-recovery) and 16 requests per batch.
The isolated leader lost its proposal. A committed request survived the next leader loss despite a missing reply.
The worker exited before and after linking job 003296. Fourteen files in that batch were visible and the [cursor](../../engine/src/journal/sequence.rs) identified exactly two to restore.
With a single peer the acknowledgement could not be confirmed. After majority recovery it was present.
The peers refused changed bytes at an occupied position, a wrong predecessor at the next position and an incorrect read boundary.

The first version made an additional read before the minority append and the write did not reach the leader log within the test window.
That prevented the test from establishing whether an in-flight acknowledgement could succeed.
The revised client uses its last confirmed predecessor and commits the head digest with the immutable record.
The driver then observed the actual write on the isolated leader before checking that confirmation failed.

Full readback through all three members after disk restart took 1,151 ms including startup.
Restoring the 13-event interruption on fresh peers and finishing took 2,438 ms.
The Rust and source rehearsals, fresh restorations, 500-trial simulation and isolated reader reproduced the prior 28-event journal, with 213 acknowledgements and 32 flags.
These are single-host observations. The original factory inbox was untouched.

The [in-memory benchmark](../../engine/README.md#follow-a-conditional-store) compared an empty suffix with rebuilding the same prefix from the plan.
Values are medians of 31 trials on CPU 6 including the 213-file digest inventory already in memory.
The checks exclude consensus, storage and transfer.

| Retained events | Rust reconnect | Rust rebuild | Source rebuild |
|---:|---:|---:|---:|
| 425 | 0.100 ms | 1.330 ms | 2.260 ms |
| 27 | 0.100 ms | 0.999 ms | 0.986 ms |
| 7 | 0.107 ms | 0.951 ms | 0.878 ms |

Generated comparisons at seeds 20261217 and 42 covered every width from 1 to 64, 8,757 requests and 1,588 snapshots.
The [regressions](../tools/test_loop_inbox.py) check retyped and extra records, incorrect counts and digests, partial inventories and an invalid last acknowledgement.
A concurrent export check held the pre-append packet together while another thread confirmed a request.

## How early can the runner check for a stall?

**At 2×, all five failed crossings remain and no passing step newly crosses on the later December history.**
This still leaves 1,949 changed requests without a matching worker outcome.
The elapsed-time comparison permits 1.502× through 2.204×.
Asking whether there was room for an entire stall window gives incompatible bounds of 1.335× and 1.204×.
Both original Git trees reproduced the [selected 2× comparison](../tools/loop_review/window.md#start-with-the-reader-alone).
No live threshold changed.

The [budget index](../../engine/src/budget/sweep/window.rs) found the boundaries for 3,001 choices on 4,031 jobs with 5,793 comparable steps.
Of these jobs 3,725 could be assessed and 306 remained unknown.
The [benchmark](../../engine/README.md#search-a-grid-of-earlier-thresholds) ran on CPU 6 with the release bridge.
The prepared comparison includes checks at the boundaries of every exposed step.

| Criterion | Prepared Rust-backed reader | Prepared source reader | Rust-backed CLI, both histories | Source CLI, both histories |
|---|---:|---:|---:|---:|
| Elapsed time | 0.410 ms | 2.215 ms | 197 ms | 247 ms |
| Room for a stall | 0.439 ms | 3.689 ms | 186 ms | 196 ms |

Prepared figures are medians of 31 trials. CLI figures are medians of seven fresh processes after a warmup per mode, including loading the cached example, checking its pin and emitting the full JSON.
The full sweep agreed on request, stage and passing crossing counts at every tick.
Ten historical CLI outputs matched their previous bytes in the Rust, Python and standalone readers.
A separate seed 20261217 check covered 6,400 generated steps, two purpose scopes, both criteria and 44 scalar comparisons.
An additional mixed-type test caught a source cache reusing the preceding job’s numeric representation at a boundary.
Both readers now render the original operand type. Affected custom proposals may need regeneration.

## How quickly can a reviewer check exceptions for published questions?

**The four choices in the [claims comparison](../tools/loop_review/claims.md#follow-a-refutation) took a median 173 ms, down from 491 ms with the previous walker and fork handling.**
Both versions used the release engine and the same decoded December evidence, starting at parent receipt verification and ending at the complete comparison digest.
A fresh CLI process took 303 ms with Rust and 612 ms with the source reader, including reading the cached files, checking both pins and returning 2,241,714 bytes of identical JSON.
Each comparison ran on CPU 6 with seven alternating trials per implementation after one warmup. Reconstructing the Git evidence is separate.

* The first review linked 990 of 1,281 questions. Setup alone accounted for 151 blocked questions. Restoring 230 requests recovered all 990 direct links.
* [Following earlier work](../tools/loop_review/claims.md#challenge-the-exceptions-with-earlier-evidence) exposed another 31 blocked questions. They depended on four changed requests. Restoring three left five questions blocked by one measuring job.
* The earlier three claims digests and the [300-policy path comparison](../tools/loop_review/paths.md#compare-many-time-policies) reproduced in the checkout and isolated source reader. The claims comparison retains its narrower inventory. Full upstream coverage still requires the path review.

At seed 20261217 the previous walkers and both current readers agreed on 2,220 generated claims trials covering 192,210 question occurrences and 1,635 path trials covering 132,983 linked outputs.
[Typed input checks](../tools/test_loop_budget_sweep.py) now reject a Boolean timeout even with a recomputed receipt. [Phase forks](../tools/test_loop_phases.py) reject negative blocked time and a proof duration encoded differently from the matching time record.
A fresh Git import retained the time and shared-session digests across 4,031 jobs and 6,178 steps.

## Can teammates answer a new question with only the rows they have?

**Two overlapping disclosures reproduced all five crossing jobs and a proposal that removed those crossings on full replay.**
The [offline reader](../tools/loop_review/sharing.md#combine-disclosures-without-the-package) had two packets totalling 10,138 bytes, a publisher fingerprint and no checkout, network or full package.
The 5,496-byte result and its 2,701-byte first crossing matched direct extraction byte for byte in the isolated reader and both checkout modes.
Job 224 occurred in both inputs. Jobs 100 and 4030 were disclosed to the reader but absent from the result.
The second packet alone lacked the first crossing. The reader identified the missing range of jobs 221 through 222 and wrote nothing.
The publisher checked the returned proposal on all 4,031 jobs. No cancellation or new worker outcome follows from this observation.

The [engine](../../engine/src/evidence/disclosure.rs) also bounds the number of occurrences of each label on hidden paths.
An intentionally signed claim of two violations was plausible with only the root. Disclosing the sibling of the only violating leaf made the claim impossible.
The [regression](../tools/test_loop_selection.py) rejects that claim and checks that unrelated or redundant corrupt input invalidates a combination.

In the [selection benchmark](../../engine/review_benchmark.py), two packets covered just the five crossings, with one overlap and 8,198 bytes between them.
Over 31 in-memory trials on CPU 6, decoding, checking the signature, replaying the inputs and preparing the view took a median 0.603 ms in the Rust-backed reader and 0.604 ms in the source reader.
Reselecting from either view took 0.009 ms. These times exclude startup, transfer, writing and rechecking the output.
A separate audit of the 1,845,387-byte decoded package took a median 153 ms in three Rust-backed trials.

## How much journal does a teammate need to recover pending work?

**The offline reader recovered 256 requests from 213,222 bytes of checkpoint and suffix, 0.71% of the complete synthetic journal.**
A process isolated from the checkout, network and earlier journal received the 74,755-byte tracked checkpoint, 138,467 bytes of successor frames and two independent pins.
Its output matched the original IDs, ordinals and payloads from a full replay of all 204,544 events.
The [example](../../engine/README.md#share-a-checkpoint-and-only-later-frames) took a median 2.47 ms in eleven fresh local processes after one warmup on CPU 6.
This includes startup, reading cached files, verifying the snapshot and frames, printing the inventory and process exit.
Peak resident memory reached 3,116 KiB. File transfer, snapshot creation and external reconciliation are separate.

A second Rust client checked 6,555 combinations of initial checkpoint, intermediate head and final head.
The largest checkpoint was 3,241,827 bytes. All 9,336 single-bit edits and 1,167 truncations on the small checkpoint and suffix were rejected.
The writable restart tests still checked the original journal, including 531 surviving last appends and 531 absences.

The [read-only view](../../engine/src/journal/snapshot.rs) can follow more frames with each new trusted head.
A state-only checkpoint can seed offline forks separately.
The snapshot pin vouches for the earlier projection. Only a full audit checks the omitted events.
The reader cannot issue effects or take over the writer.

## Can an embedded history bypass the recording checks?

The previous receipt and page readers accepted three malformed histories after their digests were recomputed.
One supplied a numeric live flag, one supplied a numeric preview flag and one inserted a poll that should have elicited a missing measurement.
Both backends now [reject all three](../tools/test_loop_budget_sweep.py) through raw import, receipt replay, admission replay and embedded page validation.
Projected step positions also have to be distinct positive integers in order. Omissions for skipped steps remain valid.

A new import from the December Git revision with its recorded source bindings matched the full time and shared-session pins, covering 4,031 jobs and 6,178 recorded steps.
The four admission and cutover comparisons kept their prior digests in Rust, Python and the standalone reader.
Across both engine settings the 227 loop tests and eight runner and publisher history tests passed.

## How low can a planner budget go?

**225,704 tokens kept all 17 observed decisions. At 225,703 the revised planner would have stopped at request 14.**
At 252,237 it would have admitted request 15. That request has no observed answer or charge.
The two accounts with measured requests retained 68,333 charged tokens in the unchanged interval.
The other two reports stopped before any measurement.

The [interval report](../tools/loop_review/model-budget.md#compare-every-ceiling) covers all exact integer ceilings below 2⁵³.
The checkout verified operator sources, reports, seals and attachments.
The Rust adapter and an isolated standalone reader reproduced the same 17 intervals and all three existing review digests.
Across both boundaries of every interval, with unchanged and changed prompts at each measured position, the previous reader agreed on 710 complete reports and 412 refusals to edit an unreachable prompt.

The [ledger](../../engine/src/resources/ledger.rs) uses one transition for journal events and the historical index.
A simulated lost reply left both reservations recoverable with the original amounts and IDs.
A stale charge and an excessive charge left them open. A duplicated settlement after another lost reply charged once.
A separate comparison checked 27,602 queries across 500 generated accounts at seed 191217.

On CPU 6 the [release example](../../engine/examples/ledger.rs) built an index of 200,001 synthetic observations in 0.684 ms.
For 300 proposals, scalar replay took 18.907 ms and indexed lookup 0.013 ms.
Enumerating 28,574 distinct intervals took 0.192 ms. These are medians of eleven in-memory trials, excluding storage, import, output verification and process startup.

## Which published questions would lose their evidence?

**A change to resolver deadlines produced zero new crossings and still blocked all 1,021 linked questions.**
[Policy 98](../tools/loop_review/paths.md#compare-many-time-policies) changed 720 requests and reached 956 more jobs and 51 launches.
Keeping just the cited workers helped none of the questions. Keeping 137 upstream requests as well restored all 1,021.
The other 260 questions remain unknown under this inventory. The separate publisher comparison still checks its 38 supplemental links.
Under policy 100, 14 questions lost support only at publication.

A [Rust study](../../engine/src/dependencies/impact.rs) compared 300 policies on 4,031 jobs, 4,215 vertices and 1,021 linked questions.
The [benchmark](../../engine/README.md#connect-changes-to-downstream-observations) used CPU 6 of the same shared host.
Seven warm trials took a median 271 ms including six scalar audits. One source-only trial took 12,252 ms.
Seven fresh processes after one warmup took a median 515 ms including the locally cached imports, digest checks and JSON output.
These timings exclude reconstruction from Git and any new execution.

The standalone reader in a network-isolated process without the checkout reproduced every byte of the comparison.
It also matched a four-policy fork of the selected receipt with an edited phase launch.
Reopening the saved resolver receipt gave the same HTML as the original selection.
The earlier ordinary and shared-session path reports, signed comparison map and two publisher comparisons retained their pins.

## Which signed request was interrupted?

**A reader resumed a Tika comparison at record 13 with one outstanding request and verified the remaining 3,906 bytes.**
The [feed](../../engine/src/journal/feed.rs) identifies that request by the digest of the signed start, sequence 12 and ordinal zero.
The start commits to the program and the exact questions. It does not establish whether a process ran.
The writer supplies a link after sync. The offline reader verifies the signature before advancing the same Rust rule.
A missing answer leaves the request open. A recorded failure settles it.

An isolated standalone reader with no network, source checkout or candidate program reproduced the last four progress updates from the trusted prefix and two successor records.
The [tests](../tools/test_loop_exchange.py) interrupt each of the nine requests in a three-attempt repair separately.
A fresh signed warning proposal also reproduced across the two readers. Its generated patch passed `git apply --check`.

The [progress stream](../tools/loop_review/proposal.md#follow-a-review-as-records-arrive) now includes `pendingRequest` while an answer is outstanding.
Removing that field reproduced every earlier progress byte in the repair, Tika and Hop streams.
The original signed files, final reports and prefix digests retain their identities.
The new Tika and Hop progress digests are `29766fe8ebd4a066bf98766809a2d183905d05b2dfe4c1923bc616a561fedf14` and `3e4206f69cb4a761675d576be9643066ae02e5ad2c7454d0db762dcdc919ad5b`.
The [nine-trial benchmark](../../engine/README.md#follow-signed-exchanges) on CPU 6 took a median 585 ms for Tika and 479 ms for Hop, including signature verification and progress encoding.
The source reader took 957 ms and 736 ms. The journals were in memory. These times exclude startup, receipt transfer and separate worker evidence.

## Can a checkpoint remember the exact work still owed?

At `7da8183d112f` the [tracked writer](../../engine/README.md#recover-pending-effects) saves the original issuing positions and ordered payloads alongside state.
The synthetic sample journal had 204,544 events across 512 slots in 200 commits and occupied 29,866,498 bytes.
Its 74,755-byte checkpoint at commit 199 retained 128 open groups.
The final 896 inputs left those groups open and added 128 more.
All three readers printed the same 256 IDs and payloads with SHA-256 `4abfa2ea69c419a00a24ff8d4bc952b7bcc4820a340ece6495a6b558da0d4b0a`.

| Writable restart | Median | Peak resident memory across timed trials |
|---|---:|---:|
| Project all decisions | 172.51 ms | 3,148 KiB |
| Authenticate all frames and replay the tail | 83.50 ms | 3,316 KiB |

The [example](../../engine/examples/pending.rs) ran in separate release processes on CPU 6 of the shared Ryzen host.
Each method had one warmup and five alternating timed trials with cached files, including lock, sync and request formatting.
The trusted snapshot pin vouches for the earlier projection. Full replay remains necessary to audit those decisions.
A separate Rust client checked 567 combinations of checkpoint and final head, 531 surviving final appends, 531 absences and 531 wrong attempts.
It also rejected 13,704 single-bit changes, 1,713 truncations and 300 incomplete successor frames on a small fixture.

## How much of a proposed capacity change can be justified?

At `046a881e4be7` the [paired sweep](../tools/loop_review/capacity.md#compare-each-proposal-with-its-relaxation) compared 300 combinations of worker, CPU and memory limits on 4,031 recorded jobs.
Covering visible demand outside tests raised a limit on 292 proposals.
For 8 workers, 12 CPUs and 48 GiB the returned limits were 10 workers, 24 CPUs and 60 GiB.
The minimum number of conflicts dropped from 127 to 15 and the minimum outside tests from 27 to zero.
All 3,275 jobs outside tests still lacked enough evidence to establish preservation.

The [benchmark](../../engine/review_benchmark.py) with `--protection` reproduced all 600 summaries and every outside coverage count against scalar comparisons.
The prepared review took a median 132 ms over seven trials including sampled scalar checks. One timed source-only comparison took 3,325 ms.
The full Rust-backed CLI took a median 326 ms over five fresh processes including the cached import, pin checks and JSON output.
All timings used CPU 6. Git reconstruction and physical scheduling are outside the measurement.
The ordinary report, fork and original sweep still match their pins.
The [500-schedule calibration](../tools/loop_review/capacity.md#require-evidence-of-preservation) changed only its source inventory.
It again found 5,211 conflicts hidden by incomplete reservations, with no false claim of preservation.

## What can a fresh worker attachment establish?

At `e7640e2a891f` the [shared step check](../tools/loop_review/observation.py) rejects a Boolean or floating-point zero as a process exit, a Boolean index, invalid wall times and loosely typed stop flags.
The generic branch, handover check, Tika test counts and Hop measurements all reproduced from their original collector commits.
The two standalone attachments for Tika and Hop matched their retained bytes. The four Hop observations retained their finite replay digest.
The [earlier failed job](../tools/loop_review/branch.md#bring-an-attempt-back) still records zero executed tests and one skip.
Its first blocker was the missing debugger interface in the prepared JDK. A verified debugger-capable JDK in the job's prepared inputs would justify another attempt.
No failed job was resubmitted.

## Which poll first needs a new observation?

**A 0.5-second threshold would have requested a stop on poll 6. At 0.72 seconds the same history runs out of evidence on poll 5.**
All three jobs passed in a disposable factory repository.
The [runner](../../jobs/README.md#observe-an-earlier-threshold) used a 0.4-second stall window, a 0.5-second preview and optional poll recording.
Two steps had an effective live threshold of 300 seconds. The explicit timeout on the third excluded it from preview.

* The quiet step ran for 2.428 seconds. Its preview stopped after two samples at 1.018 seconds. The worker continued to the twelfth poll, at 2.228 seconds.
* At 0.72 seconds the next measurement would have been at 0.818 seconds.
  Neither arm measured that poll. The [review](../tools/loop_review/progress.md#open-the-first-missing-measurement) named its exact position and kept the outcome open.
* The step producing output ran for 1.632 seconds and reached eight polls. Both policies at the original preview setting agreed on continuing.
  Recording poll times adds no worker measurements. A changed stop or missing request blocks later changed steps of the same job.

The Rust [timeline](../../engine/src/timeout/timeline.rs) at `4cbe0f249c2e` replays both original arms, indexes measurements by occurrence and searches the ordered clock for each subsequent request.
The [script adapter](../tools/loop_review/stalls.py) at `dabfc071ce37` reports a one-based poll number, elapsed time and sample count.
A recorded reading with no CPU value still answers a measurement request.
A short clock can rule out a stall while leaving a particular sample unobserved.
The complete-clock review identifies that missing request explicitly.
When a complete clock is unavailable the review keeps its original interval and duration bounds.

**Sharing.** A 4,061-byte signed import covered the three jobs.
For multipliers 0.01 through 3.00 in steps of 0.01 with a 0.1-second floor, 600 step thresholds changed.
Of these, 296 still agreed on stopping, 20 requested an earlier stop and 284 needed a fresh observation.
The native and source readers reproduced the same sweep, selected decisions and HTML.
A process isolated from the network, checkout and original jobs verified the pinned selection at 0.72× from the trusted reader, public package and policies alone.
Chromium opened the first missing sample and first earlier stop at widths of 390 and 1,250 pixels with no page errors or horizontal overflow.
The signature attests to the local import. It cannot establish that the worker disclosed every idle poll.

**Independent checks.** A separate scalar calculation stepped through 1,031 generated histories at seed 741921.
It checked 12,706 polls, 3,771 observed readings including 739 with missing CPU and 223 clocks continuing after an earlier preview stop.
It matched all 19,870 threshold trials including 8,416 same decisions, 694 earlier stops, 1,517 continuations at a live stop and 9,243 missing requests.
The 4,031-job historical sweep, four signed stall comparisons, the earlier tour and both workflow recovery comparisons retained their original digests.

## How quickly can a reviewer explore a long clock?

A separate synthetic job on 16,000 polls used a 2,400-second threshold and an earlier 600-second observer.
The live rule sampled 27 times and the preview 87 times.
The same 300 proposals used for [historical timing](../tools/loop_review/README.md#compare-many-time-policies) now exposed 251 unmeasured requests.
The other 49 agreed on continuing. Both readers produced answer digest `1f7a4d5e7ce2c4db5bbbcac16a2820475aa9efc65aa4e48f0704f44a779fbada`.

| Operation | Elapsed |
|---|---:|
| Prepared native sweep including the Python call, median of 31 | 1.98 ms |
| One scalar source sweep including full report construction and hashing | 2,224 ms |
| New process reading the cached file, checking the clock, sweeping, auditing six choices and writing JSON, median of seven | 161 ms |

These runs used CPU 6 on the shared Ryzen host during testing.
The prepared comparison excludes decoding, indexing and scalar checks.
The full command uses an unsigned synthetic history in the file cache. It excludes Git import, signing and new work.

<details>
<summary>Reproduce the synthetic clock after building the release engine</summary>

Run from the checkout root.

```sh
out=$(mktemp -d "$HOME/.cache/in-the-loop/clock.XXXXXXXX")
PYTHONPATH=llm-dlc/tools ITL_ENGINE=rust python3 - "$out" <<'PY'
import sys
from pathlib import Path
from loop_review import digest, encode, files, rules
import pipeline

out = Path(sys.argv[1])
live = pipeline.StepProgress(2400, 3600, 600)
preview = pipeline.StallPreview(600, 3600, 600, polls=True)
for i in range(1, 16001):
    t = i / 5
    decision = preview.poll(live, t, lambda: (t / 2, i))
    assert decision is None
step = dict(index=1, timeout=2400, explicit=None, wall=3200, journal=live.journal(),
            stoppedFor=None, overranTimeout=live.overran)
step["preview"] = rules.preview(step, dict(preview.record(), timeout=600), 3600, 600)
job = dict(id="progress", contextSha256=digest(b"complete polling example"), purpose="test",
           estimate=600, explicit=None, timeout=2400, ceiling=3600, stall=600, wall=3200,
           ratio=5.33, warning=True, status="passed", steps=[step])
files.save(out / "clock.loop", dict(schema=files.HISTORY, revision="0"*40, sourceGaps=0, jobs=[job]))
(out / "policies.json").write_bytes(encode([dict(multiplier=i / 100, allow=["all"]) for i in range(100, 400)]))
PY
ITL_ENGINE=rust taskset -c 6 python3 engine/review_benchmark.py --progress "$out/clock.loop"
ITL_ENGINE=python taskset -c 6 python3 engine/review_benchmark.py --progress "$out/clock.loop"
ITL_ENGINE=rust taskset -c 6 python3 llm-dlc/tools/loop.py diff "$out/clock.loop" \
    --sweep "$out/policies.json" --progress \
    --expect-sweep 389afa7897a4ff3c2442789417fc8191ada48470cce0fce4d3e17b8fd41ddc92 >"$out/answers.json"
```

</details>

The separate [decoded lease experiment](../../engine/README.md#measure-replay) ran 10 million uniform events across 262,144 histories on this release build.
The median of five trials was 512.785 ms on CPU 6 and 114.717 ms with four owners on CPUs 6–9.
The longest chain had 70 events. Each trial reproduced all 9,707,653 requests and the same final state against scalar execution.
This timing excludes decoding, persistence and output verification.

## Can a writer restart without replaying every decision?

At `e61a6cfc4e85` the [local writer](../../engine/README.md#restart-a-writer-at-a-snapshot) locks the file and checks every frame hash and parent link up to an independently pinned snapshot.
It reruns all subsequent transitions, verifies the requested head and end of file, and syncs before resuming.
The same path can resolve a single uncertain append, retaining the original effect identities.
Earlier decisions depend on the trusted snapshot. Auditing those decisions or recovering outstanding effects still requires full replay.

On five [storage runs](../../engine/README.md#measure-local-persistence) with 100,000 events, 4,096 slots, 98 batches and 672 events after the cut, median writable restart fell from 108.21 ms to 60.69 ms.
Both verified the same 21,162,444-byte file. Read-only catch-up from the 501,430-byte snapshot took 4.05 ms and skipped the earlier frame bodies.
These were release builds on CPU 6 with a warm file cache and the snapshot in memory. All five journal files matched the pre-change SHA-256.
An independent Rust client compared all five cuts of a 2,354-byte clock journal.
It reproduced 15 writable restarts, 10 lost responses and 10 absent appends.
It rejected all 18,832 single-bit changes, 2,353 invalid truncations, four independently resealed earlier frames, a trailing byte and 2,495 snapshot byte mutations.
This checks local recovery under cooperative file locking. It does not establish durability across power loss or failover between hosts.

## Can an older proposal keep the checked journal?

The [runner policy](../../jobs/timeout_policy.py) at `63c4950c622e` detaches sample rows and validates limits, sample shapes, byte ranges and the final poll before comparing values.
A Boolean equal to a numeric timestamp could previously pass as that final poll.
The [source comparison](../tools/loop_review/impact.md#what-the-reader-checks) checked the same 4,031 jobs with both implementations.
All 3,873 assessed jobs were preserved, including 169 partial assessments.
There were 158 unknowns, no violations and no differences on 71 generated checks.
Only the code identity and answer commitment changed in the report.
The original report starts with `39b256285c82`. The new one starts with `0a4f00e1a15c`.

The [checkout check](../tools/loop_review/scope.md#bring-the-selection-into-the-checkout) first caught the changed report digest.
It now checks the original report and complete receipt selection independently and compares the local program's three rounds of typed answers.
It reproduced all 535 baseline receipts. An older Tika draft applied in a disposable checkout retained the new journal and reproduced 834 receipts with five changed requests.
The shared page verified against the actual local answers. An additional source comment blocked sharing.
A fresh combination of two proposals reproduced in the standalone reader and passed `git apply --check`.
A combined review created with the older implementation reproduced byte for byte on the original checkout, the updated checkout and the portable reader.
The historical runner audit retained digest `511abb332ed8671b9cb882dea60828b2fbcf1ca5bc6921ddd878b74071c15587`.
A direct witness check still refused the old source identity against the newer module.

**Verification.** The four selected runs passed 500, 502, 3,120 and 2,939 tests respectively. The selections overlap.
Two JVM fixture tests in the third selection skipped because the checkout had no release `jvmcontract` binary.
They require that binary for a future run. No new formal proof was attempted.
All 84 Rust engine tests, the bridge and digest tests and two documentation tests passed in debug and release.
Both readers passed 214 Python loop tests. The worker oracle matched all 2,873 synthetic events.

## Can a teammate check just the first change?

**The first changed worker request took 2,696 bytes to share. All 1,949 changed requests together took 974,603 bytes.**
The original [1.51× review](../tools/loop_review/README.md#compare-many-time-policies) covered 4,031 jobs at `73efcaffb19e`.
The first changed request was job 149. The first of the five new threshold crossings was job 221.
Positions follow the numbered import in job ID order.

[Open the first crossing](../tools/loop_review/sharing.md#open-just-the-first-crossing) with `select --first --match crossing`.
The [index](../../engine/src/evidence.rs) at `626c10c14085` uses the same prefix search for a label as for a difference between histories.

* An isolated process with just a trusted standalone reader, the publisher fingerprint and a 2,701-byte selection checked job 221 and 12 sibling commitments.
  It refused the genuine opening for job 222 in its place, a response containing all five matches and a singleton presented as a complete result.
* The recipient returned a 398-byte proposal for one exception. The owner checked the full signed import against the pinned Git source and restored the original job IDs.
  All 4,031 job rows agreed on the compared decisions across both representations. Job 222 became the first of four remaining crossings.
  There were 1,948 changed requests, 306 unknowns, no new passing crossings and no baseline violations.
* A second signed review changed one of 213 linked inbox decisions. Its first-match response was identical to the previous 2,763-byte full selection for that label.
  A 441-byte exception left all 213 inbox decisions supported and unchanged.
* The native and portable readers agreed on all 511 nonempty combinations of labels on each of the two indexes.
  There were 944 hits and 78 negative answers. Both readers refused a later genuine match in all 752 queries that had one.

The publisher supplies the labels on undisclosed jobs. Their combined masks are visible, sometimes down to one neighbour.
Only the owner replayed every job when preparing the index. The selection grants no disclosure or execution authority.

In the [selection benchmark](../../engine/review_benchmark.py), the full audit and index build took 142 ms with the Rust library, including the Python adapter and signature check.
For the first crossing, median selection took 0.016 ms and independent verification 0.308 ms over 31 trials.
The source reader took 0.009 and 0.259 ms on the same query. The chief savings here are the amount disclosed and the work the recipient can skip.

## Which proposals could have stopped a worker earlier?

**Two policies had the same five crossings. Only one left a step with time to stall.**
In a [sweep of 300 proposals](../tools/loop_review/progress.md#compare-stops-across-many-proposals), both 2× and 2.01× preserved 1,776 jobs and changed 1,949 requests. The declared scope covered all job purposes.
Another 306 jobs lacked evidence. No baseline violations or out-of-scope changes appeared.
None of these jobs supplied complete polling journals.

| Proposal | Changed steps | Too short | Unresolved | Dependent |
|---|---:|---:|---:|---:|
| 2× | 3,398 | 3,396 | 1 | 1 |
| 2.01× | 3,398 | 3,398 | 0 | 0 |

The unresolved step was a Spring build with 3,000.728 seconds on the clock.
At 2× the first sample could occur just after 2,400 seconds and a full 600-second window could fit.
At 2.01× the first possible sample moves past 2,412 seconds.
Even when the clock excludes a stall, the comparison keeps the changed worker outcome open.

[The Rust comparison](../../engine/src/timeout/comparison.rs) at `f92f098b20c0` checks both recorded decisions on a shared clock before retaining the interval of reusable thresholds.
The [script adapter](../tools/loop_review/stalls.py) at `e32a8e93e195` supplies measured inputs and renders the historical receipt.
On eight signed experimental jobs, setting the threshold exactly at 0.601154 seconds lost the first sample of job 4.
The portable reader reproduced all four selected reports, the earlier tour and both Spring proposals byte for byte.
A separate comparison across 68 generated policies on 384 jobs matched all 19,331 changed steps including 127 earlier stops, 15 previews still running at the live stop and 9,393 dependent steps.

| Measurement | Elapsed |
|---|---:|
| Prepared Rust sweep, median of 31 batches | 13.22 ms |
| Full Python reference, one batch building each detailed report and receipt | 27.46 s |
| Fresh CLI process through all 169,768 bytes of the checked sweep | 768 ms |
| Fresh CLI process through all 8,883,407 bytes of selected proposal 101 | 909 ms |

The [benchmark](../../engine/README.md#compare-whole-policies) used CPU 6 on the shared Ryzen AI Max+ 395 with a release build and warm files.
The first two paths do different amounts of work. Both produced the same ordered answers over 1,019,400 changed steps.
The CLI timings at `25c23a110f46` are medians of seven processes with output through a pipe and other tests running.
They include replay of the first, last and every 64th choice with the scalar reader.
The selected proposal also went through the full review. The measurements exclude the earlier Git import.
A detached interpreter independently regenerated the complete sweep without the Rust library.

## Would replay catch a change to a recovery acknowledgement?

**An interrupted setup with no acknowledgement stayed unresolved across both polls.**
The [workflow driver](../../verification/replay/README.md#check-the-first-difference) and time policy audits now compare exact observations in order.
The worker reports the running queue format. The driver derives the expected interrupted states from the recorded start, the reviewed defaults and the original uninterrupted run.
No golden observations changed.

```sh
python3 verification/replay/replay_workflows.py --verify-sources
python3 llm-dlc/tools/loop.py simulate --workflows --json \
  --expect d00cf0f6df0e9155996f054fc7f8db57f3cb779b1bc44c06a196450c1a01b76c
python3 llm-dlc/tools/loop.py simulate --workflows --recovery \
  --expect f21e7b4c1c48f88a87cd85f3317af940fba58536a35984ab357c5277534935cc
```

At `25c23a110f46` both readers matched all 62 checkpoints in 27 cases and returned byte-identical comparisons.
The original source projections matched `85ea1051ae3a`. Both historical failures agreed with the new runs at interruption and diverged on the first poll.
Both readers rejected 1,876 individual changes to the five recovery cases.
In a separate disposable checkout the hold command returned Boolean false instead of numeric zero.
The drivers independently reported `architecture-hold/1` and verified the same 1,362-byte comparison.
The isolated worker ran the real queue and controller with a stand-in launcher. It contacted no model.

On [two generated histories](../../engine/README.md#verify-the-first-difference) of 100,000 entries each at `b6427d66b19a`, both readers identified 99,988 equal observations before the first change.
Building both indexes once took 767 ms with Rust and 832 ms with Python.
The warm checked comparison took 0.074 ms with Rust and 5.05 ms with Python.
The Python reader decoded and verified the 2,058-byte result in 0.061 ms.
Both full roots and the experiment identity need independent pins. A comparison by itself supplies no attestation of execution.

## Does the signature cover the decision that was checked?

A direct script call could once pass a row with numeric zero in place of the Boolean `open` flag and obtain a signed projection.
The normal CLI had already checked its input. The shared [signing path](../tools/loop_review/bundle.py) at `043268d1ea7a` now reproduces the source receipt before generating any private openings.
The owner repeats this check for a numbered child before restoring private job IDs.
[Tests](../tools/test_loop_selection.py) change a flag, a step time, job identity, count, parent or inbox independently.

* A freshly signed index on the 1.51× history returned the same first crossing. After a separate reader proposed the exception, restoring the result from Git produced the identical private receipt across both imports.
* A [Tika scope](../tools/loop_review/scope.md#bring-the-selection-into-the-checkout) used the original identities. The checked draft changed five worker requests, reached exactly the five targets and matched all 76 generated checks.
* A [numbered warning review](../tools/loop_review/proposal.md#return-to-the-checkout) changed one flag with zero unexpected differences. All 71 generated checks agreed.
  Both private patches passed `git apply --check` and remain unapplied.
* The map of the signed review and its interactive question forks reproduced in a detached reader. The two expanded publisher comparisons and the 500 simulated worker restarts retained their earlier digests.

## How fast is the underlying event loop?

The [lease and retry workload](../../engine/README.md#measure-replay) at `626c10c14085` used 10 million decoded events, 262,144 histories, 32 bytes per input and 64 bytes per slot.
Each of five measured trials checked every decision, proposed intent and final state against a scalar execution after timing.
These release runs used the same shared Ryzen host during testing. Each owner preserved order within a run.

| Distribution | Longest chain | Intents | CPU 6 | CPUs 6–9 |
|---|---:|---:|---:|---:|
| Uniform | 70 | 9,707,653 | 558 ms | 102 ms |
| Half of inputs directed to one run | 4,999,951 | 4,883,577 | 272 ms | 82 ms |

Median uniform throughput on a single owner was 17.9 million events per second.
Peak resident memory including input, oracle and observation buffers was 523 MiB for the uniform single-owner run and 511 MiB for four owners.
The skewed input generated fewer intents. The times exclude preparation, parsing, disk, verification and external execution.

The six selected test runs passed 234, 2,997, 3,044, 431, 3,049 and 2,926 tests respectively. These selections overlap.
All 81 engine tests, the bridge and digest tests and both documentation tests passed in debug and release.
Both readers passed 208 Python loop tests. The original runner oracle matched all 2,873 simulated events.

## Can a teammate reopen the original prompt decisions?

**The original journal stayed byte-identical when the reviewer edited turn 2. Only the replay receipts at turns 2, 3 and 5 changed.**
The [eight signed stand-in observations](../tools/loop_review/turns.md#check-a-recovered-prompt-edit) supported six original replies.
The candidate requested one new answer. It could still use the replies at turns 1, 4 and 8.
The independent interruption at turn 6 and its dependent turn 7 stayed unresolved.

```sh
ITL_ENGINE=rust python3 llm-dlc/tools/loop.py turns --example --trace \
  --expect db5adc3190d110a19a261789937cd4cd1ec252ce4fb7a794bce77916f4d507ed
```

At `193838d72230` the [engine](../../engine/src/turns/trace.rs) recovered the original binary journal before making a [single edit](../../engine/src/journal/comparison.rs).
An edit after the first group also used a snapshot at the preceding group boundary.
The reader checked the final baseline state against full recovery and every proposed receipt against replay from the start.
The [offline page](../tools/loop_review/turn_page.py) selected exactly those three changed receipts.
At 390 and 1,250 pixels, a browser with networking disabled followed turn 5 to its blocker and found turn 2 by its proposed receipt digest.

* The native reader and the portable reader produced the same 4,568 bytes with SHA-256 `10583132e537cb0b88dcc3eb0da6c83dfc2851883563b5cbd2118d50725968a4`.
  A separate Rust client read each file with `journal::history`, recovering six supported replies and no requests for new work.
* The Rust client rejected changes to a reply, an effect and a blocked context even after recomputing the frame hash and supplying the resulting head.
  The first two diverged at offset zero. The third diverged at the state check after that group.
  The detached reader refused each file, a truncated journal and extra trailing data.
* A fresh local test client completed two turns and interrupted the third. A prompt edit at turn one left one proposed request and two dependents.
  A new network-isolated Python process verified the signed fork, original journal and comparison. No provider was contacted.
* On 75 generated selections with 9,992 total turns, both implementations agreed on the original projections and all 66 supported edits.
  The engine refused nine edits behind gaps or earlier interruptions.

On 16,384 synthetic turns across 128 sessions, the [journal benchmark](../../engine/README.md#reproduce-a-prompt-journal-outside-rust) produced 9,301,857 identical bytes and compared an edit at turn 16,382.
Median time over seven trials was 204 ms with Rust including recovery and 199 ms with Python reconstructing the projection.
The native path does additional work to check the snapshot. These similar times show no speed advantage for this full audit.
The test starts with commitments and cold decisions in memory. It excludes files and signature verification.
The original adapter signatures cover the supplied observations alone. The extra file is private, reproducible and disposable.

## Does selecting one policy reproduce the whole report?

**A prepared review of 4,031 jobs took 13.27 ms with Rust and 36.81 ms with the reference reader.**
The [comparison](../../engine/src/budget/sweep.rs) at `b0bac3ced577` drives both the policy sweep and the individual decision display.
The [adapter](../tools/loop_review/timing.py) at `95b760bc2684` also supplies the baseline for a source review.
The v1 report binds numeric types. For a tie between a computed timeout, a floor and a ceiling, Rust records which operand supplied the value so that the adapter can restore its original representation.

The proposal used twice the duration estimate, a 300-second floor and a warning threshold of one. The reviewer declared changes to verification jobs intentional.
The history at `73efcaffb19e` supported 3,725 budgets and 3,852 warnings with zero baseline violations.
The joint edit left 1,698 decisions unchanged, 71 intended changes, 1,944 surprises and 318 unknowns.
The 1,949 changed requests need new observations. Five jobs crossed a threshold and none of the five had passed.
The original cohort has step durations and no recorded polling journals.

| Median on the decoded history unless specified | Rust | Python |
|---|---:|---:|
| Prepare and produce the first detailed comparison | 29.51 ms | 35.61 ms |
| Evaluate again on the same preparation | 13.27 ms | 36.81 ms |
| Evaluate again and compute the complete receipt | 49.45 ms | 68.81 ms |
| Fresh interpreter through the last byte of JSON and digest check | 176 ms | 184 ms |

The [benchmark](../../engine/README.md#compare-whole-policies) used CPU 6 on the shared Ryzen AI Max+ 395 with a release build, warm files and other tests running.
The first three rows used 11, 31 and 11 trials. The complete report was 8,033,358 bytes with digest `059c5190d8933b6598ab3233bfa9eec3099a10e2e2fbd1ce2ba7d5f55cb198d1`.
The last row used five processes for `diff HISTORY --multiplier 2 --warning 1 --allow verify --json` through a pipe, including reading the capture and excluding Git import.
The CLI parses both terms as floats. Its output including LF was 8,033,363 bytes. Both readers agreed on the body digest `ba1a636c0f8e63a7132777370f0480de3bc0665ef08a711056f0f3bc65c9abcb`.
Under heavier concurrent load that measurement was 225 ms with Rust and 231 ms with Python. Most of the improvement is in repeated comparisons.

The [300 policies](#which-budget-changes-avoid-a-new-crossing-on-a-historical-pass) retained their original sweep digest.
The prepared batch took 4.85 ms over 31 trials compared with the earlier 4.44 ms.
Both drivers and a separate portable reader reproduced the selected policy, a parent edit and its purpose exception byte for byte.
Generated comparisons matched 514 complete reports across 23,254 job decisions, including 706 violations and 768 reproduced step journals.
Additional checks caught a literal empty gap marker changing to null and a missing status being counted as a non-pass.
The [regressions](../tools/test_loop_budget_sweep.py) keep those inputs on the original reader as well as signed zero and values outside the lossless projection.
The signed question map, interactive forks, stall tour, two expanded publisher comparisons and four admission comparisons retained their earlier digests.

With the [pinned capture](../tools/loop_review/README.md#change-a-rule), these commands repeat the two measurements for each reader.

```sh
for mode in rust python
do
    ITL_ENGINE=$mode taskset -c 6 python3 engine/review_benchmark.py --budgets "$out/factory.loop"
    ITL_ENGINE=$mode taskset -c 6 python3 engine/review_benchmark.py --journal
done
```

The selected suites passed 227 tests for the engine change, 2,987 for the adapter and 590 for journal replay.
The selections overlap. Both drivers passed the same 200 Python tests.
All 76 engine tests, the bridge and digest checks and both documentation tests passed in debug and release.
All 27 workflow cases matched. The interruption checks left an unconfirmed setup unresolved.

## Why keep the receipt from a failed Spring job?

**Withholding one failed result hid an unexpected change and left three more decisions unresolved.**
The proposed policy requires every prerequisite pass to have been collected by admission.
Only changes to verification jobs are in scope. The following events are from 14 December, in UTC.

| Time | Event |
|---|---|
| 22:04:55 | The [named prerequisite](../../verification/results/2026/12/14/20261214-210208-spring-04-batch-pin-pin-ab234cff/result.json) failed. |
| 22:07:36 | Its [replacement](../../verification/results/2026/12/14/20261214-210208-spring-04-batch-pin-pin-58372473/result.json) passed. |
| 22:07:52 | A [resolution job](../../verification/results/2026/12/14/20261214-210208-spring-04-batch-pin-released-j09-8294d25f/result.json) requiring the original job was admitted. |
| 22:08:26 | The collector recorded the replacement's pass. |

The sole earlier pass had finished 16 seconds before admission. Waiting for its collection would have changed the gate.
The 34-second interval describes the recorded run. It cannot predict when that job would start under a new rule.
The original failure matters because it excludes a second possible pass.
Removing its receipt or just its index entry in separate in-memory imports gave the same four unresolved admissions.

With [the saved December input](../tools/loop_review/admissions.md#open-the-review), reproduce that case with the checkout or the offline reader.

```sh
python3 llm-dlc/tools/loop.py admissions "$out/jobs.loop" --collect-before all --allow verify \
  --losses result --focus 20261214-210208-spring-04-batch-pin-pin-ab234cff \
  --expect ab2968162b1f294a9d25dc32c6c3a4857d21332f20d7d2e483f5fa6427b06642
```

The [loss simulation](../tools/loop_review/admissions.md#which-missing-evidence-could-hide-a-surprise) at `4ff29b4e417c` covers all 479 results relevant to the 281 admissions among 4,031 jobs.
The baseline reproduced 85 gates. It found three intended changes, five surprises and six dependent changes. The other 196 admissions lacked clocks.
Losing any one of 32 results hid at least one surprise. Those results comprise the five affected consumers, 26 passing providers and the earlier failure above.
Across all 479 scenarios, 45 hid a changed or dependent decision.

Three of the 13 shared indexes also hid surprises when withheld individually.
The [December 5 index](../../verification/results/2026/12/05/index.json) mattered to 53 of the 85 supported gates.
Reimporting the Git tree in memory with each of the 13 indexes omitted in turn reproduced every prediction.
An unrelated missing entry retained all 85 gates.
The [partial reader](../tools/loop_review/admissions.md#review-an-incomplete-import) at `e57fbd67bf04` requires a positive gap count to be fully explained and prevents a partial comparison from passing `--check`.
The simulations hold declarations fixed. A separate import without the December 15 index lost one declaration and stopped since an unknown job could replace any prerequisite.

Initially, rewriting the number of reported gaps to zero let the reader treat a missing Spring index entry as complete.
It credited 85 admissions when the evidence supported only 77.
At `de080ce1eaea`, both readers check every pair against the inventory, including a reported zero.
They rejected the altered count, an omitted source list and a stripped inventory in independently rehashed test files.
This checks consistency within the disclosed material. The reviewer still needs a trusted input digest or a separate import.

The [Rust projection](../../engine/src/precedence/baseline.rs) at `c04731fd5efb` checks the same chronology for admission and dependency reviews.
A contradictory provider clock can no longer establish a gate.
A result that finished after admission and before execution can no longer supply a direct declaration.
The [tests](../tools/test_loop_gates.py) distinguish both cases from a missing clock.
The engine and the Python reference agreed on 23,594 decisions across 1,100 generated cohorts, each checked with and without the additional declaration links.
A separate test with repeated indexes matched 1,691 losses against fresh reconciliation.
A 4,103-scenario synthetic run crossed the 4,096-scenario batch boundary. Every summary matched the expected coverage and nine selected rows also matched individual replay.
The original scheduler independently replayed all 492 scenarios, covering 138,252 prerequisite decisions per policy.
Every summary matched, both with and without the time proposal.
Two network-isolated local processes, one using Rust and one the standalone reader, returned identical JSON.
A second import at `0f2fbeba6f18` retained all scenario rows with 4,038 jobs and changed the enclosing digests.
The existing time protection, cutovers and start-time review digests all reproduced, as did the signed question map and the expanded worker comparisons.

| Median on the 4,031-job history | Rust | Python |
|---|---:|---:|
| Prepare the decoded admission evidence | 21.85 ms | 50.97 ms |
| Compare 479 individual result losses from that preparation | 5.80 ms | 154.13 ms |
| New process through all 148,739 bytes of JSON | 212 ms | 380 ms |

The [benchmark](../../engine/README.md#measure-the-effect-of-losing-evidence) used CPU 6 on the shared Ryzen AI Max+ 395, release mode and a warm file cache.
The first two rows use eleven trials and include source inventory checks in preparation and bridge conversion where applicable.
The sweep checks every 32nd scenario against ordinary replay.
The earlier preparation at `4ff29b4e417c` took 8.13 ms with Rust and 34.55 ms in Python when it trusted the reported zero gaps.
The last row used seven new interpreters per mode, concurrent tests, the saved file and `--expect` through a pipe. It excludes the Git import.
On the [synthetic chain](../../engine/examples/prerequisites.rs), checking 50,000 uses of one line of 50,000 alternatives took a median 3.20 ms over eleven trials on the same core, excluding decoding and storage.

## Can a missing clock hide a late release?

**Three claims previously passed both occupancy reviews despite an impossible order.**
On a clock measured in seconds, the first finished at 10. The second had already dropped the first and started at 12, with no recorded admission.
The third reported admission at 5. That puts the second admission both at or after 10 and at or before 5.

The [occupancy ledger](../../engine/src/resources/occupancy.rs) at `ad152677dc95` keeps each active claim and the lower bound from all observed releases.
The [regressions](../../lib/tests/event_engine.rs) reject the third claim even after losing the second batch's acknowledgement and recovering the writer.
A separate fork at 10 is consistent with those clocks.
An independent finite search over partial clocks and membership histories agreed on 11,371 cohorts, including 8,556 refusals.
On CPU 6 the [synthetic experiment](../../engine/examples/occupancy.rs) checked 699,972 peer links on 100,000 predecoded claims in 4.15 ms.
Building the separate 100,000-row delayed-start projection took 14.88 ms.
Both are medians of eleven single-thread trials. They exclude persistence and JSON conversion.
One input that would have produced 2,001,000 peer links stopped at the bridge limit of two million and returned no partial projection.

The [worker](../tools/loop_review/admissions.md#change-the-worker-ceiling) and [joint capacity](../tools/loop_review/capacity.md) commands at `6210db72d20d` reproduced their December pins, including the 300 proposals and the returned counterproposal.
The import at `73efcaffb19e` has no sequenced claim snapshots.
Both reviews linked 1,223 peers using clocks. With source checks, 83 starts conflicted individually and at least 127 conflicted after counting simultaneous starts.
These are lower bounds with the other reservations held fixed.
A partial import now retains the gap count and explicit quarantines. It cannot pass the preservation check.

| Time on 4,031 jobs | Worker ceiling | Workers, CPU and memory |
|---|---:|---:|
| Prepare and compare with Rust | 11.60 ms | 33.38 ms |
| Prepared comparison with Rust | 0.42 ms | 2.64 ms |
| Prepared comparison in Python | 12.07 ms | 4.24 ms |
| New Rust-backed process through complete JSON | 193 ms | 230 ms |

The [benchmark](../../engine/review_benchmark.py) used CPU 6 of a shared Ryzen AI Max+ 395, release mode and a warm filesystem cache.
The decoded comparisons used one capacity import, with 11 fresh preparations and 31 warm queries per mode.
At `804ef262844e` the new-process medians of seven trials include startup, checking the history and report digests, and collecting JSON on a pipe, with concurrent tests.
Those used each command's original input, so the worker-only history omits the extra version inventory.
Neither measurement includes rebuilding the history from Git.

On 500 generated schedules per command, the original readers agreed on all 2,000 reports across retained claims and clock-only observations.
A separate exercise called the real runner's fit and start methods 2,000 times with simulated clocks, headroom and releases, substituting the claim store, host memory reading and worker thread.
Dropping every thirteenth receipt left 1,847 admissions. All 1,847 decisions agreed with the runner check at six workers, twelve CPUs and 28 GiB, including 1,669 conflicts.
The experiment changed no live settings and started no jobs. A [smaller regression](../tools/test_loop_reservations.py) checks the missing charge through to a counterproposal.

## Do the observed limits transfer to later jobs?

The [landed cohort](../tools/loop_review/capacity.md#recognize-a-runner-after-a-collector-change) includes 4,038 jobs.
The seven later results initially had unrecognized runner code.
Their program changed collection and resolver submission.
The admission path and workload bytes still matched the reviewed version.
Independent syntax comparisons confirmed the match. A separate mutation exercise changed admission or workload code in 52 ways, each of which broke the contract match.
All 14 edits confined to the excluded definitions retained it.

The [version reader](../tools/loop_review/capacity_versions.py) at `af3e375b7a9b` recognizes the capacity path in those seven revisions.
Their runner digests must still match the full inventories at those revisions.
The local import changed only the seven version entries.
There were 1,121 source matches, 28 mismatches and 2,731 unavailable sources.
All seven new observations remain unknown at the proposed limits for lack of exact reservations.
The later report still identifies 83 conflicts and establishes at least 127.
A detached reader reproduced the report digest `4cfd713d9a5898c53008a264df999a34b45e7374f0653b8b2cfa79c6b376c2b1`.

The [counterproposal](../tools/loop_review/capacity.md#return-a-counterproposal) retained 10 workers, 24 CPUs and 60 GiB.
Eight individual conflicts remained and at least 15 including ties.
None was established outside the declared scope, but 4,030 individual decisions were still unknown.
The later reader rejected the older counterproposal even though it proposed the same limits.
The script API also rejects a different review parent or scope and checks the full parent before using its charges.
The 500-schedule calibration changed only the counterproposal reader digest.
All 5,211 hidden conflicts in 364 adjusted plans remained visible when checked against the complete inputs.

## How quickly can a signed turn close?

At `804ef262844e` the [turn recorder](../../engine/src/stream/recorder.rs) checks each batch against the same stream rule used during verification.
It exports the projected event list once. The observer signs that list after the client returns.
On a synthetic turn of 98,004 signals, most of the work moved before the last signal.

| Projected turn | Whole list | Batches of 256 |
|---|---:|---:|
| Last signal through canonical closing event | 57.79 ms | 11.52 ms |
| Generate signals through canonical closing event | 85.35 ms | 85.11 ms |
| Process peak memory | 65.91 MiB | 56.64 MiB |

These [measurements](../../engine/README.md#check-a-long-turn-stream) used the median of three alternating process pairs on CPU 6 of the same host under concurrent tests.
Each process checked seven trials against the same digest. They exclude signing, disk and external execution.
Separately, the opt-in observer signed a synthetic stream with 49,000 tool pairs.
Closing, signing, syncing and writing the reply opening took 55 ms on one run.
Reading and verifying the 7,450,158-byte file took 101 ms with Rust and 155 ms with Python, medians of five.
Both rejected a changed event.

At 100,002 signals a boundary test found that the original observer retained a message commitment from the prefix when the final reply fell outside it.
The interrupted turn had no reply opening. Both recorders now clear every projected message on overflow.
The [signed checks](../tools/test_loop_recorder.py) and separate boundary runs confirmed completion at 99,999 and 100,000 and interruption at 100,001 and 100,002.
Both implementations matched the projected bytes and assessments on 2,213 generated turns with 1,016,566 signals.
A network-isolated reader also verified three fresh stand-in attempts. It reproduced two recorded replies and an interrupted third attempt.
Editing the first prompt required a fresh response and invalidated both continuations.
All keys were local. No provider was contacted or authenticated.

## Can a reviewer propose a fix from just five jobs?

**The five crossings of [choice 52](#which-budget-changes-avoid-a-new-crossing-on-a-historical-pass) took 5,496 bytes to disclose from a 1,845,387-byte numbered import.**
A reader with no access to the checkout, full package or network verified all five and returned a 450-byte exception proposal.
The [owner](../tools/loop_review/sharing.md#review-only-the-crossing-jobs) replayed all 4,031 jobs, opened one record separately and checked the proposal against Git.
The restored receipt matched the full browser fork byte for byte, with SHA-256 `4ba7c34df6fdfd22943982e24dc907a9c4d9b03579d7285da721b1b930f5a9bf` including its final LF.
That fork removes all five crossings and leaves **1,944 worker outcomes open**. No job was dispatched.

| Work on the same five decisions | Rust checkout | Source reader |
|---|---:|---:|
| Verify full decoded package and rebuild index | 147.38 ms | 146.35 ms |
| Extract from prepared index | 0.020 ms | 0.010 ms |
| Read selection bytes, verify signature and replay | 0.485 ms | 0.486 ms |
| Fresh interpreter through checked JSON on a pipe | 91.8 ms | 308.0 ms |

The [selection benchmark](../tools/loop_review/sharing.md#index-and-selection-format) at `6fccb4987986` ran on CPU 6 of a Ryzen AI Max+ 395 with a warm filesystem cache and concurrent tests.
Medians cover three full audits and 31 in-process queries per mode.
The fresh process comparison used 11 trials per command, a checkout and an isolated Python zipapp respectively.
Startup includes different loading and packaging costs. The in-process results show little difference in verification time between the two implementations.
The savings come from verifying a smaller selection.

The [index](../../engine/src/evidence.rs) returned 24 hidden subtree commitments.
The reader verified the exact requested set against the publisher's labels and reported how many decisions stayed hidden.
A valid disclosure of job 000221 alone passed a request for that job and failed a request for every crossing.
Both readers rejected an edited step duration and wrote no proposal.
A query for baseline violations returned zero rows and a 1,474-byte selection.
Labels on hidden ranges and aggregate counts remain publisher claims. The local key attests only to this import.
A [regression](../tools/test_loop_selection.py) makes a violation outside the selection visible and returns failure.
An independent bottom-up implementation agreed on 2,222 queries, including empty answers, and the native verifier rejected 23,576 altered or malformed cases.
On six synthetic jobs across 36 policies, all 2,268 nonempty subsets matched ordinary replay and all 1,312 returned proposals matched the full child counts.

The [warning example](../tools/loop_review/examples/test-only.json) exercised a different query on a review with an existing parent.
Selecting `inbox-change` isolated job 003296 in 2,763 bytes.
The standalone reader checked its opening separately and returned a 441-byte patch.
Full replay and Git reconciliation confirmed no changed flags among 213 linked notifications.
All 3,852 assessed decisions were preserved and 179 remained unknown.

The same index followed a [lease journal](../../engine/examples/evidence.rs) from 98,304 to 100,003 synthetic events with a three-node consistency path.
Every retry in the first 16 slots matched a full scan, 25 in total.
On the release build at `a19146c5ad74`, selection and verification took 113 microseconds for prepared record commitments, median of 31 on CPU 6.
The incremental projection took 2.28 ms for the last 1,699 events, including encoding and hashing.
This exercise excludes signing, storage and journal recovery. The ordinary journal and effect identifiers stayed unchanged.

## How much history needs to travel for a second review?

With the reader at `d1652ca63343`, the [capture update](../tools/loop_review/recheck.md#transfer-just-the-changed-evidence) from `76d884bd4061` to `73efcaffb19e` was **1,526,893 bytes**, 27.2% of the 5,606,128-byte target.
The [Rust comparison](../../engine/src/revisions.rs) classified 2,296 unchanged records, 1,164 changes confined to references and 571 additions.
Independent checks on 100 generated pairs agreed on all 15,673 positions in the unions.

The seven named exceptions and the purpose rule produced one identical update.
A network-isolated zipapp with only the update, original capture, respective policy receipt and target pin reconstructed the full target bytes twice.
Both rechecks matched the direct comparison. The purpose receipt also matched [the original result](../tools/loop_review/examples/keep-resolution.json).
The separate [transfer study](../tools/loop_review/fit.md) still found 194 blocked questions, including three caused only by changes on earlier jobs.
Its wider repair retained all 1,021 linked questions and left 260 unknown.

| Fresh recheck of the seven named exceptions | Full later file | Update |
|---|---:|---:|
| Checkout with Rust | 588 ms | 591 ms |
| Source-only zipapp | 787 ms | 779 ms |

These are medians over nine alternating trials on CPU 6 during the changed suite, from interpreter launch through reading the full comparison JSON.
The input comparison alone took 54.9 ms on two decoded captures and 30.2 ms when the reconstruction shared untouched records, medians of 13 trials.
The command still checks the full target digest and replays every decision, so the transfer saves bytes with similar end-to-end local latency.
Updates are private, unsigned and require an independently supplied target digest.

## Which budget changes avoid a new crossing on a historical pass?

**1.51× was the first of 300 tested multipliers with no newly crossing historical pass.**
The [batch review](../tools/loop_review/README.md#compare-many-time-policies) held the 300-second floor, explicit timeouts and runner ceilings fixed.
Every choice still changed 1,949 worker requests. Their outcomes remain open.
The 4,031-job import at `73efcaffb19e` supported 3,725 original budgets and 3,852 warnings, with 306 unknown jobs for these edits and zero baseline violations.
The history has no step progress journals. Crossings compare recorded elapsed times with the thresholds and cannot predict stalls.

| Multiplier | Newly crossing jobs | Of which passed |
|---:|---:|---:|
| 1.00 | 17 | 12 |
| 1.50 | 6 | 1 |
| 1.51 | 5 | 0 |
| 2.50 | 1 | 0 |
| 2.51 | 0 | 0 |

The [prepared Rust index](../../engine/README.md#compare-whole-policies) processed 1,209,300 job and policy pairs in 4.44 ms including the script bridge, median of 31 trials.
A fresh process on CPU 6 of a Ryzen AI Max+ 395 took **375 ms** (median of 11, 338–471 ms) with a warm filesystem cache.
That includes the history pin, six full audits, checking the sweep digest and writing 122,034 bytes to a pipe.
The standalone reader checked all 300 by full replay in 11.5 seconds in one run and produced identical JSON.
The sweep digest was `39d85395e3a312e04a07292cde63aef4f38485c484a60a588bfef2a9c7de24c8`.
Both the unprojected history and the separate signed notification review reproduced ordinary selected receipts.

A further 5,760 generated comparisons covered missing observations, mixed budget and warning edits, signed imports, baseline disagreements and numeric boundaries.
All 13 fields agreed with full replay. On the 213 linked notifications, clearing one inherited job exception restored one changed flag.
Clearing the declarations and both exception lists exposed 24 unexpected differences.
These were review forks. No runner setting or inbox state changed.

### Can the reviewed edit run in the checkout?

Two independent forks started from [choice 52](../tools/loop_review/README.md#compare-many-time-policies).
An offline reviewer kept the original limit on each of the five crossing jobs.
Chromium at widths of 390 and 1,250 pixels returned identical exception files.
The child covered all five crossings and left 1,944 changed requests.
Clearing its job exceptions with `--reset keep-job` restored the original counts.
The reader verified the child and the restored comparison, retaining their distinct parent digests.

The other fork tested the 1.51× rule without exceptions through a [signed implementation review](../tools/loop_review/proposal.md#follow-a-review-as-records-arrive).
The generated implementation agreed on all three rounds and all 71 generated controls.
Its review assessed 3,873 jobs on at least one input, including 169 with only partial evidence.
This includes 148 jobs with a warning input but no comparable budget. They remain unknown in the budget sweep.
The changed requests withheld 1,940 historical warnings and left 187 of 213 linked inbox decisions unresolved.

To repeat the implementation comparison, continue in the same checkout with the selected receipt and a new private directory.
The import and witness use fresh local keys, so the signed file digest changes each time.

```sh
trial=$(mktemp -d "$HOME/.cache/in-the-loop/clock.XXXXXXXX")
python3 "$tool" verify "$out/factory.loop" "$out/choice.json" --draft-rule "$trial/runner_time.py"
python3 "$tool" propose --private "$trial/material" --intent "$out/choice.json" \
    --candidate "$trial/runner_time.py" jobs/timeout_policy.py --check --out "$trial/signed.loop" > "$trial/record"
issuer=$(awk '/witness fingerprint/{print $NF}' "$trial/record")
journal=$(awk '/Review file SHA-256/{print $NF}' "$trial/record")
python3 "$tool" review --follow --expect-witness "$issuer" --expect "$journal" < "$trial/signed.loop"
python3 "$tool" draft-patch "$trial/signed.loop" --expect "$journal" --out "$trial/inspect.patch"
git apply --check "$trial/inspect.patch"
```

The patch retained 456 historical receipts covering the typed calls. The generated regression file had SHA-256 `41ebe47b8cb0b84d97d01d8156d4b760fa62936a01e34ef9af8687c69edc4839`.
The test applied the patch to private copies of the rule and regression, mounted them over a read-only checkout in an isolated network namespace and ran [the runner tests](../tools/test_runner_history.py) and `review --check-runner`.
Both engine modes passed all three tests and reproduced the signed answers.
The experiment changed no live rule and ran no historical worker jobs.

## What is the next missing piece of a signed review?

The [stream reader](../tools/loop_review/proposal.md#follow-a-review-as-records-arrive) reports the next request, answer or report while the pipe stays open.
The local witness and the offline reader share [one exchange rule](../../engine/src/exchange.rs).
Stopping after the last answer in the repair example leaves a report outstanding.
Supplying the final signed record after the pinned prefix closes the third attempt with all three discrepancies fixed.

| Signed review | Records | Registration | Remaining bytes | After registration | Total | Source-only total |
|---|---:|---:|---:|---:|---:|---:|
| Tika | 15 | 399 ms | 20,981 | 217 ms | 621 ms | 949 ms |
| Hop | 8 | 418 ms | 10,493 | 107 ms | 519 ms | 744 ms |

The [benchmark](../../engine/README.md#follow-signed-exchanges) ran nine trials per reader on CPU 6 of a Ryzen AI Max+ 395.
Each column gives its own median. Timers cover in-memory input, signatures, comparison and progress encoding.
They exclude startup, obtaining the signed journal, time waiting for records and separate worker attachments.
The two registrations occupied 8,341,734 and 8,336,388 bytes respectively.

A separate pipe test waited for each update before sending the next signed record.
The native command, isolated network-free zipapp and a restart at the first frame produced identical streams.
The Tika progress SHA-256 was `2a8f51df9b3826491df89640ee0f76811864cfc2acde9e14391eaccbbdbef5e3`.
Hop gave `67679622c96a1edd30a8b44a9c1ec87c2131348030595818daaa8462cf41f76c`.
Full reports, summaries and evidence stayed byte-identical to the prior reader at all 53 prefixes of four signed reviews. Both subsequent audit comparisons also matched.
[Regression tests](../tools/test_loop_exchange.py) cover incomplete selections, wrong pins and omissions at restart.
The signatures describe local process observations. They cannot establish provider identity or disclosure of every registration.

## How fast can a reviewer follow a growing journal?

The [incremental reader](../../engine/README.md#follow-a-growing-journal) loaded 98,304 synthetic lease events across 65,536 slots in 128.51 ms.
Eleven updates each brought 128 events in two batches touching 16 slots.
Median time to check and retain an update was **104 microseconds**, against 123.48 ms to reread the entire history.
The first transfer was 23,346,310 bytes. All eleven updates together needed another 190,795 bytes.

The [comparison](../../engine/examples/follow.rs) ran in memory on CPU 6 of a Ryzen AI Max+ 395 in release mode.
It checked every slot, input, decision, effect, effect ID and group head after each update.
Both views reached 99,712 events with state checksum `fe4f85cc35788bdb`.
[Tests](../../lib/tests/event_engine.rs) cut a two-frame update at every byte and tried a fork with a different parent.
Every refusal left the old view usable. A snapshot with no later groups could also advance and serve indexed edits.
The measurements exclude storage, network, acquiring trusted pins and any outside work.

## Did the simulation predict the recovery?

**The simulated interruption and final journal matched the three-peer experiment byte for byte.**
The [rehearsal](../tools/loop_review/recovery.md#exercise-the-cluster) used a local signed test-only warning review of the 4,031-job history, 16 requests per batch and three isolated ZooKeeper processes on one host.
It interrupted job 003296, the first changed flag. The [Rust simulation](../tools/loop_review/recovery.md#simulate-worker-interruptions) used seed 42 with 500 trials.
The input signature covers the review. These are observations of a disposable sink.

| Point | Events | Files | Acknowledged | Journal SHA-256 |
|---|---:|---:|---:|---|
| Worker interrupted | 13 | 110 | 96 | `0a2f67554cd1ccb141ab21fd75eace52910e1753da9292b895503e3379f7d7f8` |
| Recovered | 28 | 213 | 213 | `6c77547e62f11b5f58f9482c976812d164954b693c41d1414c18c5af4a958ee7` |

The isolated leader's first proposal disappeared. A committed request whose reply was lost survived the next election.
After the worker stopped, 14 files from the interrupted batch were visible. Recovery created the two missing files.
When the leader lost its majority the client received an uncertain outcome. After quorum returned, the acknowledgement was present.
The disk restart and readback through all three members took 1,154 ms. A separate restoration on fresh peers recovered the interruption in 1,250 ms and produced the identical final file.
These are single observations. The experiment cannot establish availability across independent hosts.

The [prepared verifier](../../engine/README.md#verify-several-cuts-of-one-delivery) and the previous independent reader agreed on every result row across 1,104 cuts, including partial inventories.
The offline reader also verified the comparison inside an isolated network namespace.
A fully rehashed change to an issued job still failed against its original plan.

| Batch size | Events | Prepared Rust check | Prepared Python check |
|---|---:|---:|---:|
| 1 | 426 | 0.929 ms | 3.814 ms |
| 16 | 28 | 0.570 ms | 1.730 ms |
| 64 | 8 | 0.559 ms | 1.604 ms |

Medians cover 31 complete packet checks on CPU 6, including returning all 213 rows.
Preparing the decoded review and checking the first packet took 25–28 ms in both modes. Signature verification and startup are separate.

## How many notifications can a reviewer account for?

The [private inbox audit](../tools/loop_review/sharing.md#check-notification-coverage) counted all 4,031 jobs and every notification file at `73efcaffb19e`.
3,803 jobs were outside assembly delivery. Of 228 scoped jobs, 10 lacked a current attempt and five more lacked both a verified seal and a notification.
The five attempts finished on 1 December, before the first recorded notifications. The evidence cannot establish a delivery failure.
All 213 files matched current attempts, including three with integration conflicts.
The workspace at `7fcad2581637` added seven unscoped jobs and gave the same coverage for scoped jobs.

Native and source-only capture produced identical audit JSON, SHA-256 `d5d6197c49ea3d2043075e9c30cbeff7f409006f523cd19747e04931282bfcec` at the older revision.
An existing signed package verified against Git. The detached reader and the local Git check both reproduced a new one.
The historical time and inbox digests stayed unchanged.
[Regression cases](../tools/test_loop_inbox.py) include duplicated destinations, missing and superseded attempts, altered alerts, invented conflicts and a mistyped attempt number.

A fresh import used 10,679 Git path reads, one per distinct path, down from 12,195.
Three warm filesystem trials per implementation on CPU 6 gave median import times of 3.80 seconds before and 3.38 seconds after, including the new coverage account.
These were consecutive sets of in-process imports with local Git and read counting enabled. They exclude writing files, signing and isolated replay.

## What does a worker still owe after restart?

The [new recovery path](../../engine/README.md#recover-pending-effects) checked 204,544 synthetic clock inputs across 512 slots in 200 groups.
It found the same 256 unsettled requests as the full history, including the issuing frame, offset, ordinal and elapsed time.
The last group contains refused polls and samples against earlier outstanding polls.
Both readers printed SHA-256 `4abfa2ea69c419a00a24ff8d4bc952b7bcc4820a340ece6495a6b558da0d4b0a`.

| Reader | Median peak RSS | Median time |
|---|---:|---:|
| Full history and selection | 23,568 KiB | 174.56 ms |
| Locked resume with pending requests | 2,932 KiB | 173.93 ms |

Nine alternating pairs used new release processes on CPU 6 with the same warm 29,866,498-byte file.
Linux VmHWM covers the whole process. The timers run from parsed arguments through printing the requests and dropping the history or writer.
Both paths reread every frame. The resumed writer also locks and syncs the file.

Every one of the 500 [signed inbox simulations](../tools/loop_review/recovery.md#simulate-worker-interruptions) now checks the original committed positions of the recovered outputs against the uninterrupted control.
The trials restored 3,721 missing outputs and reused 3,828 visible outputs across interrupted batches.
The report retained SHA-256 `e849afdfdc028ca1b42e5dd91f7a1bfb20635c31cef8528f74fabfb682a675ad`.
The detached reader verified all 213 supported outputs in the final simulated inventory. No external delivery took place.

## Can a one-second step have a poll at 100 seconds?

The previous raw reader counted that poll as a verified journal. It also accepted integer zero for a false overrun flag and skipped an integer truncation marker.
[The shared checks](../tools/loop_review/progress.md#check-the-original-clock) now refuse all three.
The native, portable and detached commands agreed on 12 fixtures.
A well-typed wrong overrun was still a baseline violation, and a missing or truncated journal still counted as unchecked.
For jobs with missing estimates, the previous raw reader could also preserve a warning without checking a required sample.
The new reader rejected 24 omitted samples across eight cohort sizes from 127 through 385 jobs, including both sides of the batch boundaries.
All four chapters in the signed stall tour retained the prior page digest `f18c44bb845160f03520b41196f77755a4c1fd0b9865cdf4ca5ab69350354dba`.

For a synthetic job with 512 standalone steps, the projection now uses four native calls.
Each step had one poll at 301 seconds, a 300-second threshold, 7 CPU seconds and 12 output bytes.
On CPU 6 the median Rust-backed projection fell from 3.89 to 1.91 ms over 31 alternating warm trials against `ece109af8616`.
The portable path took 1.65 ms with one sample per step. The single-step native median rose from 15.8 to 17.1 microseconds.
The timers include detaching sample rows and exclude signing and final encoding. The projected bytes matched on every trial.
The live runner and frozen v1 sources stayed unchanged.

## Which replies would a prompt edit cost?

The [offline survey](../tools/loop_review/turns.md#which-prompt-should-i-revisit) lists the original replies each independent change would invalidate.
The eight signed stand-in turns support six replies. Changing the second prompt loses replies 2, 3 and 5.
Starting over and changing only the fourth loses 4 and 8. The interrupted turn and its continuation were unavailable before either edit.
Native, source-only and detached readers agreed on SHA-256 `bbdc110fd7e8bcda732cf0c7b8ff9377947393d748897911a9f1b02525672bd8`.
An offline Chromium check followed the affected replies and returned to the blocking turn at 1,250 and 390 pixels.

Across all 255 nonempty selections in review order, the readers agreed on 1,024 turn positions.
432 replies could be reused, 464 had a signed reply but insufficient earlier context, and 128 came from interrupted observations.
These counts repeat turns across selections. The page distinguishes the two reasons a reply can be excluded.
A separate edit at each position could propose 560 fresh requests, including changes at interrupted turns whose earlier context was intact.
The remaining 464 edits stopped before a request could be proposed.

On 175 generated selections with joins, interruptions and missing context, the Rust graph agreed with independent scalar replay on 12,255 supported edits across 13,175 positions.
The [warm benchmark](../../engine/README.md#measure-the-consequences-of-a-prompt-change) measured 1,024 independent edits of synthetic commitments on CPU 6.

| Sessions | Lost reply pairs | Rust median | Portable median |
|---|---:|---:|---:|
| 256 interleaved | 2,560 | 0.985 ms | 224.754 ms |
| One shared context | 524,800 | 38.491 ms | 281.692 ms |

The 11 trials include building the survey and returning all pairs through the script interface.
They exclude startup, signature checks and presentation. The dense result itself is about 2.1 MB in JSON.
The survey limits the quadratic output to selections of at most 2,048 turns. Ordinary comparisons keep their original coverage.

## Can a missing turn explain this parent?

Attempt three can follow an omitted second attempt. It cannot name the first attempt as that missing parent.
The [engine](../../engine/src/continuity.rs) reserves each omitted parent's commitment and rejects a conflicting claim even when it appears later in a different session.
A genuinely missing predecessor still leaves the resume unsupported.
[Newly signed controls](../tools/test_loop_evidence.py) exercise all three cases with the local test adapter's request format.

The native and standalone checks agreed on 14,000 generated selections of five interleaved streams.
1,410 had continuous context, 4,488 had gaps and 8,102 were invalid.
The eight signed stand-in turns kept the [original report digest](../tools/loop_review/turns.md#open-a-fork-from-a-teammate) in both modes and the detached reader.
The checks use the supplied local signatures and cannot establish provider identity or discover omitted histories.

## How much of a history does one edit need?

On a verified 100,000-event journal with 4,096 independent slots, 128 clock edits needed **3,204 transitions** with the [index](../../engine/README.md#recheck-only-the-slot-an-edit-can-reach).
Full replay needed 12,800,000.
Every decision and proposed request on the edited slot from its change onward matched, as did every final slot state.
This uses the synthetic lease workload and assumes unchanged routing. A shared budget or conversation has to stay together.

Across five release runs of the [storage example](../../engine/README.md#measure-local-persistence) with `100000 1024 --review` on CPU 6, median index construction took 0.684 ms.
The median total for all 128 edits was 0.457 ms indexed and 97.615 ms with full replay.
These times start on decoded, verified inputs and exclude the final comparisons.
Opening the warm file and verifying through the first late edit took 111.27 ms from the beginning and 4.19 ms from the pinned in-memory snapshot.
All five 21,162,444-byte journals kept SHA-256 `b5175ba7647f9eed1ef3d12d08ada2cec6c2a128c7d7d249d07eb719c911e9a3`.

## Could the worker have seen its input yet?

Four consumers began before their resolver finished. They started 0, 2, 6 and 0 seconds after the recorded bundle receipt, while the resolver still had 196, 52, 168 and 34 seconds left respectively.
The receipt and the recorded handoff support all four uses. A tie alone would leave their order unknown.
The [scheduler](../../jobs/pipeline.py) can admit a verified local generation while archive transfer is still pending.
The review cannot infer which operation occupied those remaining seconds.

Both dependency imports from `73efcaffb19e` retained their original digests.
Of 936 declared inputs across 934 jobs, the [importer](../tools/loop_review/supply_capture.py) matched 752 through conclusions and 25 through output receipts from 394 resolvers.
158 inputs lacked a consumer receipt and one lacked a layout.
The command check now binds the literal resolver arguments, working directory and actual successful step. Live runner permissions stay unchanged.

In 777 separate simulations I removed the producer start and placed its receipt one microsecond after the consumer started.
The previous reader added all 777 dependencies with a missing-clock warning.
The [Rust check](../../engine/src/precedence/handoffs.rs) and standalone reader both rejected every contradiction before adding any readiness edge.
The [regression](../tools/test_loop_supply.py) compares the two implementations across all 256 combinations of four clocks with values missing, earlier, tied or later.

## Recovering the same changed notification 500 times

The [seeded failure experiment](../tools/loop_review/recovery.md#simulate-worker-interruptions) took **553 ms** on four cores for the complete signed comparison and 500 trials.
The test-only warning at `73efcaffb19e` supplied 213 supported notifications from 4,031 jobs.
The first trial stopped at job 003296 with 96 acknowledged, 14 visible without acknowledgement, two still pending and 101 unissued.
The standalone reader checked both that prefix and the recovered 28 events, 213 outputs and 32 flags.

At seed 42 and width 16 every batch saw interruptions.
The engine resolved 490 lost replies and 510 absent writes, rejected 1,000 duplicates and 500 conflicting outputs, and preserved the complete control journal and all effect identities.
Across interrupted batches it reused 3,828 visible outputs and supplied 3,721 missing ones.
The sink held only simulated commitments. The publisher signed the inputs. No real inbox, device or cluster participated.

| Input | CPU 6 | CPUs 6–9 | Peak process RSS |
|---|---:|---:|---:|
| 81 generated requests | 383.14 ms | 164.90 ms | 32,012 KiB |
| 1,845,685-byte signed import | 1,106.54 ms | 552.97 ms | 65,888 KiB |

Each time is the median of nine fresh processes on the same virtualized Ryzen AI Max+ 395 with warm local files, release Rust and Python 3.14.4.
The timer includes startup, input checks, simulation, reference reconstruction of both shadow journals and JSON collection through exit.
It excludes making the package, writing optional outputs and verification by the second reader.
The complete reports matched across CPU layouts.
Separately, 1,104 prefixes at widths 1, 16 and 64 matched the Python writer at `7fe844afedb0` byte for byte.

## Interrupting a prompt edit

The [Rust simulator](../../engine/README.md#interrupt-the-writer-in-memory) interrupted each of eight stand-in turns both before writing and after persisting the frame in memory.
All **16 trials** reproduced the complete edited journal, effect IDs and state, with head `4a8be5ed991e300109f389594dd48992cf530b31ce9378b401f21519f51150b4`.
The [Python reader](../../engine/turn_oracle.py) independently checked the signatures and supplied both sets of expected answers.
Only turn two needed a fresh reply. Turns three and five depended on it. Turn six was already unsupported, and seven depended on six.
The original file retained its digest. No model ran.

In a separate multi-input test, nine partial writes across a frame's length, payload and digest all stopped recovery.
The writer also rejects raw line breaks in rule metadata, outcomes and touched states.
The 100,000-event storage run still reproduced the original journal bytes.

## Comparing every eligible launch

[The survey](../tools/loop_review/fork.md#compare-all-launches) compares independent edits to the same 178 launches.
One change to Commons Codec #434 reaches 262 previously available paths through only three passing jobs.
The ordinary cohort links 136 available and 513 incomplete questions. Adding reconstructed choices and prior receipts gives 599 available and 50 incomplete.
Both leave 632 of the 1,281 questions outside this projection. Only 223 of 4,031 jobs have linked launches.

| Evidence | Eligible launches | Reach any question | Reach an available question | Warm survey | New process |
|---|---:|---:|---:|---:|---:|
| Ordinary | 112 | 87 | 59 | 100.20 ms | 211.26 ms |
| Including round evidence | 155 | 121 | 110 | 132.14 ms | 246.17 ms |

The [benchmark](../../engine/review_benchmark.py) ran on CPU 6 with the release bridge.
Warm medians cover 11 complete surveys including baseline checks, both graph directions, periodic full forks and canonical output encoding.
A separate run checking **every** eligible launch against a full fork took 2.11 s and 3.25 s respectively. All 267 sets of worker IDs and question positions matched.
The scalar reader produced identical surveys in 100.01 ms and 139.28 ms warm.
The gain here comes from checking many edits together. Both paths still spend time on evidence binding and full fork comparisons.
New process medians cover nine calls through `fork --survey --json`, including reading local caches and collecting all output through exit.
The detached reader reproduced both reports byte for byte.

In a separate simulated evidence loss, removing the generation settings from jsoup #2615 left all 22 affected paths incomplete before the setup brief edit.
The earlier reader reported only ten of them as already incomplete.
Both the full fork and the survey now keep all 22 gaps.
[Regression tests](../tools/test_loop_phases.py) also reject impossible totals, charges unrelated to a launch and planner answers with mismatched JSON types.

## The same launch edges behind two reviews

The [Rust graph](../../engine/src/dependencies.rs) now explains changes by their original source, the input that carried them and the first marked decision along that path.
The [phase comparison](../tools/loop_review/phase_replay.py) uses that operation for missing and changed requests.
The [combined worker review](../tools/loop_review/path_graph.py) extends the exact graph the fork checked.
A launch import that tries to supply its own proposed answer or brief comparison is now rejected. The [phase page](../tools/loop_review/phase_page.py) uses canonical object order.

Both Rust and source-only readers reproduced **1,679 complete report digests** from `4feb22bd`.
The ordinary projection had 667 comparisons and the round projection had 1,012.
They covered the baseline, each generation, each distinct admissible effort choice, stage-wide efforts and identical and changed frozen briefs.
The two jsoup pins, earlier Commons Collections edit and both phase effort comparisons also reproduced.

The [shared-session example](../tools/loop_review/rounds.md) retained the two earlier Pulsar jobs.
Changing the Resilience4j launch blocked 12 linked questions, nine at publication alone.
In a separate worker budget comparison, keeping only cited jobs left 168 blocked questions.
Keeping the upstream requests as well cleared all 168.
Both publisher comparisons retained their digests, including the 38 supplemental links.
The isolated reader reproduced the complete signed question map and fork responses byte for byte.

## A first decision inside the last committed batch

A reviewer can now [fork inside the tail](../../engine/README.md#fork-inside-the-verified-tail) of a trusted snapshot.
On a 100,000-event synthetic history a clock edit at offset 99,664 took **4.18 ms** to its first decision from the snapshot and **108.68 ms** from the full history.
The [comparison](../../engine/examples/storage.rs) checked every retained request and its identity, the remaining 336 events on both branches and all 4,096 final slots.
Five runs on CPU 6 of the same host reproduced the 21,162,444-byte journal and state checksum `112d14d69f31eea0`.

These are medians with a warm filesystem cache. The full comparison ran first.
Both timings include verification through EOF. The second used a 501,430-byte in-memory snapshot at offset 99,328 and retained 672 events.
It trusts the separately held snapshot pin for the earlier state. An audit of those bytes still requires the complete history.
A small history can cost less to replay from the start. With nine events across the same 4,096 slots, one trial took 0.17 ms from the beginning and 3.90 ms from a snapshot.

## Keeping the exact requests a rule emitted

An adversarial rule serialized a request for 10 but returned 11 from its copy operation.
The [writer](../../engine/src/journal.rs) now moves the original values into each receipt.
[An effect without a copy operation](../../lib/tests/event_engine.rs) survived commit, uncertain append recovery and history replay with the same offsets and ordinals.
A separate [raw JSON case](../../engine/bridge/src/lib.rs) exposed an input and a snapshot that both passed the round trip but broke the line boundaries used by recovery.
The writer now rejects both before issuing a receipt or pin, and escaped newlines still work.

The 100,000-event [storage workload](../../engine/README.md#measure-local-persistence) produced the same 21,162,444 bytes as before both changes.
The eight-turn journal reproduced digest `a2d9e256430a5edcca7a06de26f7e3a5262461340eb754c2ed2af6a227cea41c` and the same first change at turn two.

## A fork before the study was published

The [5 December example](../tools/loop_review/fork.md#fork-a-revision-before-the-study-was-published) previously stopped because the study charges had yet to be committed.
An edit to the frozen Commons Collections setup brief now identifies one changed launch and one dependent launch, leaving 29 unknown.
It blocks reuse of eight passing jobs and five question paths. All five already lacked launch evidence.
The review attributes no invocation settings, completion or cost to those missing observations.
The checkout and a separate source-only process reproduced report `bc24877229ca8abd399f8d7dff37477bf3e4a36d802e8b3833d574979b52606d` and identical HTML.

The [same local reader](../tools/loop_review/pinned.py) now checks earlier plan and handoff versions without a 32-change cutoff.
In a lookup for the 75th version of `jobs/pipeline.py` at the December reference, it matched `43608e123157` in five Git calls. The old lookup missed it after 65 calls.
All 51 handoffs and 120 plan bindings in the original cohort retained their digests.
The two [effort comparisons](../tools/loop_review/phases.md#compare-effort-settings) and both jsoup forks reproduced their pinned reports.
A fresh local reconstruction with the recorded December source bindings reproduced the exact 4,031-job history, 178 launches and dependency projection.

## Reviewing an edit that extracts a private helper

The [scope check](../tools/loop_review/impact.md#what-the-reader-checks) used to reject a docstring edit yet admit a missing or duplicate warning rule.
The [regressions](../tools/test_loop_conditional.py) check 20 unsupported edits, including altered polling, sampling and replay, and five distinct supported source packages.
The check assumes trusted, pure Python source.

A local candidate changed two docstrings and moved the warning predicate into a private helper.
Its original and revised programs had different digests. Isolated execution produced identical decisions and summaries on all 4,031 job rows, with 169 partial observations.
The source and answer identities changed as expected. The detached reader reproduced the revised report byte for byte.
The reference regression file, the one-second step edit and both signed consequence comparisons retained their pins.
The live runner and frozen v1 source files remain unchanged.

## Replaying a candidate's own follow-up questions

The [conditional planner](../../engine/README.md#replay-conditional-calls) now drives the three rounds of questions in a [runner source review](../tools/loop_review/impact.md).
One historical warning can be shared by many jobs, each with a different reason to keep or withhold it.
The same number as an integer and a float can require two step calls while both represent the same worker limit.
Previously an integer step limit of `2**55 - 1` could even be reported as preserved against `2**55` after rounding.
The [reader](../tools/loop_review/conditional.py) now rejects that conversion before asking for warnings.

The December baseline reproduced 3,873 of 4,031 jobs, including 169 partial observations. Another 158 remained unknown.
The unchanged rule regenerated the original 535-receipt regression file byte for byte.
The test-only warning change flagged one Pulsar job. A separate one-second step edit withheld 14 warnings and blocked 19 of 1,021 linked JVM questions, including one refutation.
Its original [report digest](../tools/loop_review/impact.md#check-published-jvm-observations) matched and the native and scalar readers produced identical HTML.
The portable reader also reproduced the warning edit's HTML and the signed question map.

Against the previous reader, 1,332 generated comparisons covering 35,336 job rows and 84,852 steps matched in every question, reply and report byte.
Both paths rejected 348 malformed replies in the same round.
The [regressions](../tools/test_loop_conditional.py) exercise partial evidence, repeated input types, stale answers, signed zero and lossy limits.

On CPU 6 of the shared host, the [benchmark](../../engine/review_benchmark.py) replayed 415 budget questions, 77 step questions and 445 warning questions including controls for Tika's second edit.
Across three alternating pairs of 11 trials each, the median of the warm medians was **31.60 ms** with Rust and **57.51 ms** with the scalar reader.
Each result reproduced source report `7b53b58736a8b9fb94a73bfe41848fd548a25205b66d949ea71cdbe4397ccbaa`.
This excludes initial verification, final report encoding and path traversal.

Five fresh processes before the migration took a median 856.15 ms to the first Tika answer. Five after it took 746.53 ms (743.78–762.44 ms).
These were separate runs with local inputs already cached. Each verified the signed parent and worker evidence and produced the same reply bytes.
The warm Tika and Hop edits took 1.52 ms and 1.39 ms with periodic full comparisons enabled.

## Keeping effects bound to their receipts

Editing a proposed inbox request could change the shadow plan, and editing an exported packet could change pending work under the same head.
The [adapter](../tools/loop_review/outbox.py) now retains the accepted bytes privately and returns independent copies.
The [Rust journal](../../engine/src/journal.rs) lends out committed receipts and heads through shared references.
Two compile-time tests reject attempts to edit either one.

For 213 synthetic notifications in batches of 1, 16 and 64, the earlier and current writers returned identical packets at **1,104 cuts**.
These included the empty history, each request, each visible file and each acknowledgement.
Rust and the standalone transition agreed on every output state.
The [mutation test](../tools/test_loop_engine.py) also edits the original plan, recovered input, pending list and acknowledgements.
These checks used local memory and exercised no live delivery.

## Checking a journal before acknowledging it

A test decoder that changed negative zero into positive zero could obtain a snapshot pin that failed on recovery.
The [writer](../../engine/src/journal.rs) now compares re-encoded bytes directly with the bounded buffer and retains the separate value check for skipped fields.
The [regression](../../lib/tests/event_engine.rs) rejects both a faulty snapshot and an entire batch containing one such input, then recovers the last accepted head.

Five alternating pairs of the [storage workload](../../engine/README.md#measure-local-persistence) on CPU 6 produced ten identical files for 100,000 lease events across 4,096 slots in 98 groups.
Median commit time was 573.42 ms before the check and 560.52 ms with it. Local sync latency varies.
The 501,430-byte snapshot took 3.20 ms before and 4.01 ms with the extra check.
Every full replay and 672-event catch-up produced state checksum `112d14d69f31eea0`.

## Comparing a small edit on a large prefix

After one million synthetic lease events, a reviewer can borrow the parent and replay two different suffixes without cloning its entire 16 MiB state table.
The [sparse branch](../../engine/README.md#compare-two-small-edits-to-a-warm-prefix) copies only the slots receiving events.
The [comparison](../../engine/src/branch.rs) requires the same parent and final offset, and includes slots reached on just one side.
Both paths still check every input. A late change can produce a different request even when the state later converges.

| 256-event suffix | Full copy and replay | Sparse fork and replay |
|---|---:|---:|
| One repeated slot | 742.41 µs | 2.90 µs |
| 256 distinct slots | 784.90 µs | 26.90 µs |

The [benchmark](../../engine/examples/branches.rs) checked all 262,144 final states, every decision and every request for each trial and verified that the parent was unchanged.
The figures use the median of three runs of 31 alternating pairs on CPU 6, excluding input preparation, validation of the results and teardown.
Dense replay was faster on the remaining 255 scattered events after paying for the initial copy.

The [eight-turn example](../../engine/examples/turns.rs) now compares original and edited branches of the recovered journal.
Its cold replay control still produced the same state.
The [storage workload](../../engine/README.md#measure-local-persistence) reproduced the same 21,162,444-byte file, and the timeout oracle matched all 2,873 events across 38 steps.

## Choosing when a collection rule would take effect

The [December comparison](../tools/loop_review/admissions.md#compare-all-start-times) has 4,031 jobs and 281 consumer admissions.
Of those, 85 had enough evidence to reproduce the original prerequisite gate.
They give 55 distinct start times. The remaining 196 have no admission clock.

With only verification changes in scope, **none of the 55 starts** for the all-jobs rule both changed a gate and avoided surprises and lost time changes.
Restricting the rule to verification jobs produced **12 starts** meeting those conditions.
The earliest was 9 December at 09:58:01 UTC. That alternative preserved 83 decisions, changed two within scope and left 196 unknown.
Both changed jobs had passed historically. The comparison cannot predict the outcome of waiting for collection.

The native and standalone readers returned identical JSON for both sets of 55 alternatives.
They reproduced the original baseline, proposal, two-exception repair and HTML page.
An additional 13,200 report comparisons on 1,200 generated histories included 968 ties at collection, 564 replacement links and 905 recorded contradictions.
Every report matched the [v1 reader](../tools/loop_review/admission.py).
The [gate tests](../tools/test_loop_gates.py) check equal instants across zones, microsecond separation, missing clocks, hidden changes and invalid evidence.

On the same shared host and CPU as the budget measurement, a new process took a median **334.30 ms** with Rust and **358.43 ms** with Python over five alternating pairs.
This times the second command in the comparison through receipt of all 18,824 bytes via a pipe, including the parent time check on cached inputs.
The 55 comparisons on a prepared history took 1.005 ms with Rust and 12.814 ms with Python, including two scalar checks on the native path.
One detailed comparison on that warm input took 0.500 ms with Rust and 0.236 ms with Python.
Here conversion and reassembling individual explanations cost more than a scalar walk.
Warm numbers are medians of three runs of eleven calls after one warmup, excluding the terminal and output encoding.
The [Rust rule](../../engine/src/precedence.rs) also recovered its ordered state from a snapshot plus later decisions.

## Recovering a lost append acknowledgement

The [turn example](../../engine/README.md#fork-a-prompt) discarded the reply to a successful local write.
Using the previous head and submitted inputs, the [journal](../../engine/README.md#resolve-an-uncertain-append) recovered all eight decisions without a second append.
The resulting file matched the earlier run byte for byte, SHA-256 `a2d9e256430a5edcca7a06de26f7e3a5262461340eb754c2ed2af6a227cea41c`.
The fork still needed a fresh reply at turn 2 and retained the recorded replies at turns 1, 4 and 8.

[Failure tests](../../lib/tests/event_engine.rs) injected an error after persistence, checked recovered effect identities against a full audit and restored a snapshot taken immediately after recovery.
They also exercised an absent batch, a competing writer, signed zero, a changed rule, a torn frame, damaged bytes and an extra append.
This result assumes an intact local file and an independently retained pre-submit head.
It says nothing about whether a worker already performed a requested action.

## Comparing 300 local resource proposals

A fresh process took **239 ms** to compare 300 sets of worker, CPU and memory limits on the 4,031-job [December capacity import](../tools/loop_review/capacity.md#compare-hundreds-of-proposals).
Five alternating measurements on the same host and CPU as the budget comparison gave medians of 239.02 ms with Rust and 1,601.67 ms with the Python reference.
These timings include interpreter startup, checking the cached 7,007,818-byte local file, preparing the index, running the comparisons and receiving the complete 193,398-byte JSON response through a pipe.
They exclude preparing the input grid, rebuilding the history from Git and comparing the returned bytes.
All ten responses were identical. The native path also checked ten summaries through the scalar reader during each sweep.

Eight alternatives had no established conflict outside tests.
Every alternative had between 3,832 and 4,031 unknown decisions, including 28 runner source mismatches.
There were no complete reservation snapshots on this historical pin.
The original eight-worker, twelve-CPU and 48 GiB proposal still identifies 83 individual conflicts and at least 127 including simultaneous starts.
Raising ceilings to cover visible demand elsewhere leaves at least 15 conflicts and all 3,275 protected jobs unconfirmed.
The original capacity, counterproposal and worker-only report digests reproduced.
Both readers rendered identical capacity and worker pages.

The [gate](../../engine/src/resources.rs) uses the same admission test in the journal and the batch index.
The [tests](../../lib/tests/event_engine.rs) check 256 simultaneous groups by enumerating every subset.
Another differential run compared 360,100 positions on 320 generated schedules per generator, with claims, missing reservations and coarse clocks.
The [regressions](../tools/test_loop_reservations.py) include an impossible claim order across missing clocks and a rounding error that overstated a minimum by one.

In the separate [storage experiment](../../engine/README.md#measure-local-persistence), full recovery of 100,000 events fell from 134.18 to 105.68 ms.
The first fork after recovery rose from 4 to 44 microseconds.
Both versions produced identical journal files across five paired trials.

## Checking a signed observation

The [local writer](../tools/loop_review/exchange.py) syncs the new directory entry, signs a single encoding of each event and appends the exact bytes that were signed.
A write or sync failure stops further appends. Tests cover a failed directory sync, late file sync failure, short writes and a writer that makes no progress.
For one synthetic 4,270,009-byte registration and response sequence, the same signing key and clock gave identical old and new file bytes across five pairs.
The tests exercise software failures. No power failure was induced.

The [stream decoder](../../engine/README.md#check-a-long-turn-stream) reads projected events directly into the Rust input array.
Median assessment time for 98,004 generated events went from 65.83 to 36.55 ms, including Python encoding and result conversion.
Peak process memory fell by about 13 MiB. The assessment digest was unchanged.
On 5,000 generated streams, the engine and the source-only reader agreed on 287 completions and 4,713 interruptions.
The signed example and the opt-in stand-in client reproduced the prompt change and blocked its dependent replies.

## Restricting a verified change

The [benchmark](../../engine/review_benchmark.py) restored and verified the original signed comparison on 4,031 jobs, checked the separate test packet and returned a Tika proposal over the local pipe.
The three fresh native processes took 853, 825 and 804 ms.
The same checkout, interpreter and pins with the Python reference took 1,106, 1,047 and 1,069 ms.
These are local observations on a shared host with the evidence in the filesystem cache.

| Operation | Rust with script adapter | Source-only reference |
|---|---:|---:|
| First reply from a new process | 825 ms | 1,069 ms |
| Open parent in an existing interpreter | 768 ms | 1,013 ms |
| Complete fork report and receipt | 5.11 ms | 113.95 ms |
| Tika proposal, five linked questions | 1.53 ms | 3.01 ms |
| Hop proposal, two linked questions | 1.40 ms | 3.00 ms |

Each column uses the median of three alternating invocations on CPU 6 of a virtualized AMD Ryzen AI Max+ 395 on 16 December 2026, with rustc 1.99.1 release.
Within each invocation the benchmark takes the median of five receipt trials and 21 proposal trials per example.
The parent measurement excludes interpreter startup and the separate packet.
The [Rust fork index](../../engine/src/budget/forks.rs) checked the recorded and proposed limits before restoring 465 of 470 changes.
The [adapter](../tools/loop_review/budget_forks.py) streamed every row into the receipt, including the 306 jobs without comparable plans.
Each complete report and receipt matched full replay byte for byte. The five remaining worker requests need new observations.
The standalone reader also reproduced the four [interactive replies](../tools/loop_review/forks.md) and the 129-case planner page exactly.
Both expanded publisher checks retained their original digests.

The [queue journal reader](../tools/viewer_snapshot/watcher_history.py) now binds positions to their source bytes before the three projections use them.
Local Git reproduced the 2,511-event session report and both December inputs, including the shared continuations.
A missing listed event blocks review, and the viewer identifies the missing file.

## Following an edit through shared sessions

The [session comparison](../tools/loop_review/sessions.md) reproduced the original 179 starts and 74 handovers.
Changing the threshold to 400,000 tokens first diverged at event 2,099 and left eight later decisions dependent.
Restarts from that event and from the earlier December 11 snapshot matched full replay.
The native and standalone readers produced identical HTML, including seven alternative views.
On the same host and CPU, computing those views together took 5.37 ms with the engine and 9.11 ms with the scalar reader.
Each result is the median of three 21-trial medians on the decoded history, excluding HTML rendering.

The [causal rule](../../engine/src/causal.rs) shares propagation with prompt forks.
It can follow a change from one context into another without changing a read-only parent.
Across 2,000 generated histories with 71,695 starts, every restart matched the scalar reader byte for byte.
The separate worker comparison could link 127 of 4,031 jobs to unique starts.
It reproduced the two recorded threshold results with 41 and 25 blocked jobs respectively.
The remaining jobs have no such attribution.

Two generated cases exposed errors that these historical inputs missed.
An already exempt job can still carry a different request when a recorded negative zero is compared with a computed positive zero.
Such an edit now goes through full replay and keeps that request in its summary.
When a run leaves one session and forks a second to create a third, the first session can lose support while the second stays read-only.
Both readers now enforce that distinction and reject old snapshots that skipped the dependency.

## Rebuilding runner code identities

The [runner inventory reader](../tools/loop_review/runner_inventory.py) rebuilds the code identities used by admission, capacity and time reviews in batches.
On the 299 distinct runner commits named by the December result files, all three projections matched their previous outputs.
Rebuilding worker identities used 333 Git calls and 20,935,392 output bytes, down from 2,413 calls and 446,000,814 bytes.
This comparison counts the local read commands and their standard output for the sorted commit list.
It excludes finding the list and opening the repository.
The capacity importer already batched these reads and now shares its pass with admission checks.
The [admission comparison](../tools/loop_review/admissions.md) and [capacity report and fork](../tools/loop_review/capacity.md) retained their original digests.
Only 85 of the 281 admissions with explicit prerequisites have the clocks needed to reproduce their gate.
The capacity report still has 28 source mismatches.
A match establishes the reported source identity under a known file layout. It cannot establish that the machine executed those bytes.

## Previous startup measurement

The [benchmark](../../engine/review_benchmark.py) opened the same Tika registration three times on CPU 6 of the shared virtualized AMD Ryzen AI Max+ 395 host.
Each new process verified the journal, checked the separate test packet and returned the same first proposal through the local pipe.
The three times were 1.037, 1.097 and 1.098 seconds. This earlier version exceeded the one-second target.

A separate benchmark measured opening the parent in an existing interpreter, then 21 edits per example with automatic full audits.
The figures below are medians of three invocations per path on 16 December 2026, using the release build and rustc 1.99.1.
The parent measurement excludes interpreter startup, the separate test packet and import from Git.

| Operation | Previous checkout on the same CPU | Current checkout with Rust | Current Python reference |
|---|---:|---:|---:|
| Verify parent and prepare the first query | 1,308 ms | 991 ms | 1,017 ms |
| Sweep 470 edits | 0.597 ms | 0.602 ms | 0.771 ms |
| Tika, five linked questions | 2.12 ms | 1.52 ms | 3.16 ms |
| Hop, two linked questions | 3.00 ms | 1.38 ms | 2.89 ms |

The [witness reader](../tools/loop_review/witness.py) checks framing and signatures against one canonical encoding.
The [time review](../tools/loop_review/scope_review.py) reuses exact row bytes within a single comparison.
No earlier trust verdict or candidate answer is cached.
The [minimum search](../../engine/src/cover.rs) counts overlapping effects once and reports exhaustion without returning an uncertified plan.
The script reuses the selector index and clock observations of the verified parent.
The two full comparison digests and the 2,483 links in the sweep were unchanged.

The 4,031-job benchmark has no step progress journals.
For [compressed timeout replay](../../engine/src/timeout/history.rs), the scalar runner and the engine agreed on 2,873 events across 38 synthetic steps.
The tests also check both arms on shared clocks, including a missing measurement that independent replays would accept.
The signed eight-job example retained all nine journals, and the standalone reader regenerated the [four chapters](../tools/loop_review/progress.md) byte for byte.
A nonempty zero-second override bypasses the raw step rule. The generated numeric-zero control still tests that rule directly.
All these checks are offline. The runner keeps sole authority over sampling and termination.

## What runs

Build the [engine and Python adapter](../../engine/README.md#use-the-engine-from-python) once in a trusted checkout.
With the library installed, the existing review commands use Rust in the same process.
Use `ITL_ENGINE=rust` to require that path.
The standalone reader stays source-only and supplies an independent check.
The factory retains scheduling, dispatch, process control, publication and signing authority.

* The [stream rule](../../engine/src/stream.rs) checks the optional observer’s event order, tool requests and completion.
  The reader verifies the signed records and runs the same rule.
  On the [eight-turn example](../tools/loop_review/turns.md), changing turn 2 leaves three supported replies, one fresh request, three dependents and one unknown.
  The verifier made no model call.
* The [dependency graph](../../engine/src/dependencies.rs) follows prerequisites, prepared inputs, phase launches, shared continuations and worker results.
  The [budget index](../../engine/src/budget.rs) handles repeated edits on exact purpose and estimate classes.
  A selected guard must account for every occurrence.
  Forward sweeps and reverse reachability check one another with the supplied observation inventory.
* [Pinned recovery](../../engine/src/journal/snapshot.rs) restores state from authenticated pages and checks every later decision, effect and touched state to the requested head.
  A snapshot skips earlier frame bytes. A full scan remains necessary to audit those bytes, recover all historical effects or resume writing.
* [Delivery](../../engine/src/delivery.rs) separates requested, visible and acknowledged effects.
  The [inbox reader](../tools/loop_review/outbox.py) checks the original framing and the output commitments.
  A visible file after interruption still needs acknowledgement.
  A missing file cannot establish whether an external action ran.

## Measurements from the first engine integration

The [benchmark](../../engine/review_benchmark.py) restores the signed Tika comparison on the December cohort.
It covers 4,031 jobs, 4,215 graph vertices and 1,021 linked questions out of 1,281.
It checks the full reply on each timed fork against an audited result.
The sweep is a graph query over 470 individual request changes with 2,483 links.
It does not run a worker or infer a different worker result.

| Operation | Rust with Python adapter | Python reference |
|---|---:|---:|
| Restore and verify parent, prepare first query | 1,372 ms | 1,390 ms |
| Sweep 470 edits | 0.612 ms | 0.772 ms |
| Tika, five linked questions | 2.08 ms | 4.97 ms |
| Hop, two linked questions | 3.25 ms | 6.16 ms |

These are medians of three invocations per implementation on CPU 6 of a shared virtualized AMD Ryzen AI Max+ 395 host, rustc 1.99.1 release, 16 December 2026.
Each invocation times 21 warm requests per case with automatic full audits still enabled.
The native Tika medians ranged from 2.06 to 7.64 ms.
The parent measurement excludes interpreter startup and import from Git.
Profiling found repeated JSON encoding of reports, parent rows and receipts among the largest costs.
The source-only and Rust paths use the same original time rules and historical digests.

The [expanded publisher comparison](../tools/loop_review/consequences.md) also reproduced its original digest with 38 additional links.
The Tika detector change still reaches other questions.
The separate Hadoop choice reproduced its pinned result through the shared session path.
These checks retain the correction to the [first run’s](getintheloop-north-star-results.md) narrower analysis.

The [predecoded synthetic lease workload](../../engine/README.md#measure-replay) took 429 ms for 10 million events on one core, the median of five trials.
The longest history held 70 events and the run emitted 9,707,653 intents.
Every decision, intent and final state matched the scalar execution.
This excludes parsing, disk and dispatch.
On a separate local storage experiment with 100,000 inputs in 98 groups and 4,096 slots, median full recovery took 134.47 ms.
The 501,430-byte snapshot in memory plus a 672-event tail took 4.58 ms, across three runs with a warm filesystem cache.
All final states matched. Snapshot disk I/O is excluded.

## What changed for earlier evidence

The [projection scheduler](../tools/writer_projections.py) keeps experimental policy receipts out of project review intake.
Replaying five historical test receipts produced zero review triggers. Removing the marker in the test produced four.
Existing assessments and change records remain intact.
The [publisher regression](../tools/loop_review/publisher_history.py) reads 234 pinned files and matched 10,859 calls covering 943 finite decisions in 117 assessments.
The [occurrence tests](../tools/test_loop_evidence.py) cover mixed retained and fresh attempts, unknown citations, typed inputs and refinements to queue lineage.

The changed-test run from the starting revision through the graph and stream migration passed 175 targets with 3,065 tests executed and two skipped.
A separate delivery run passed 19 targets with 415 tests executed.
The Python and Rust readers also agreed on 360 generated inbox packets including 240 deliberate corruptions.
The timeout oracle matched all 2,873 inputs over 38 steps.
The tests exercise local recovery and simulation. No live failover or provider attribution was established.

## Reproduce

Use the checkout with its December history, Python cryptography dependency and cached Rust dependencies.
The commands read local evidence and generate no new verification work.

```sh
cargo build --release --locked --offline --manifest-path engine/Cargo.toml
cargo test --locked --offline --manifest-path engine/Cargo.toml
ITL_ENGINE=rust PYTHONPATH=llm-dlc/tools python3 -m unittest test_loop_engine test_loop_evidence test_loop_phases
ITL_ENGINE=rust python3 llm-dlc/tools/loop.py fork --survey
ITL_ENGINE=rust python3 llm-dlc/tools/loop.py fork --rounds --survey
ITL_ENGINE=rust python3 engine/review_benchmark.py --launches
ITL_ENGINE=rust python3 engine/review_benchmark.py --startup
ITL_ENGINE=rust python3 engine/review_benchmark.py --calls
ITL_ENGINE=python python3 engine/review_benchmark.py --calls
ITL_ENGINE=rust python3 engine/review_benchmark.py --follow
ITL_ENGINE=rust python3 engine/review_benchmark.py --compare
cargo run --release --offline --locked --manifest-path engine/Cargo.toml --example follow
cargo run --release --offline --locked --manifest-path engine/Cargo.toml --example evidence
cargo run --release --offline --locked --manifest-path engine/Cargo.toml --example occupancy
ITL_ENGINE=rust python3 engine/review_benchmark.py --record whole
ITL_ENGINE=rust python3 engine/review_benchmark.py --record batches
ITL_ENGINE=rust PYTHONPATH=llm-dlc/tools python3 -m unittest test_loop_reservations test_loop_inventory test_loop_recorder
ITL_ENGINE=rust python3 engine/review_benchmark.py
ITL_ENGINE=python python3 engine/review_benchmark.py
ITL_ENGINE=rust python3 llm-dlc/tools/loop.py consequences --expect ba88a9dd972be83e841fed7d9639ea52a6bfe88d8c1b1bc59e43a3f5e614df7e
ITL_ENGINE=rust python3 llm-dlc/tools/loop.py consequences --pick llm-dlc/tools/loop_review/examples/hadoop-keep-resilience.json --check --expect c0813e69d1d57686e7702ba20c2f0fb7d69791e2f927f283f7c0177cb1212b77
python3 llm-dlc/tools/loop.py publisher
```

## Where the work stands

The checkout uses the compiled core for comparing independently signed implementations, reconciling signed histories, versioned review transfer, signed record validation, runner and publisher regression selection, growing prompt comparisons, complete handover threshold surveys, replicated inbox rehearsal, supervisor handoff, writable snapshot recovery, complete poll replay, signed evidence selection, ordered workflow comparisons, stall decisions, history comparison, incremental turn capture, signed exchange order, coordinated prompt edits and launch forks, prerequisite decisions, evidence loss simulations, dependency queries, conditional requests, ordinary budget reviews and time policy sweeps, prompt journal recovery, indexed budget selection and receipt replay, minimum planning, compressed time observations, occupancy reconstruction, resource comparisons and delivery verification.
Pinned histories reproduce through the script interface.
A corrupt snapshot, changed effect, missing dependency or incomplete delivery cannot silently become a supported result.
The independent portable path remains available.
The original factory and historical publication policy are unchanged.

The factory remains authoritative for worker scheduling, sampling and termination.
Full poll recording stays off by default and has been exercised on disposable workers. The occupancy rule checks observed admissions, without forecasting a different queue.
Independent provider witnessing and recovery across separate hosts remain open.
No new formal proof was attempted.
