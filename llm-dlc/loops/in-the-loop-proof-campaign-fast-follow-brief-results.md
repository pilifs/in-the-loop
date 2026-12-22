> **Retired (2026-12-22, changes `lkvtvkxt` and `zqpnmsmw`):** this page names `brief_queue.py assembly` and `brief_queue.py reconcile`, which are no longer in the repository. See [`llm-dlc/retired.md#assembly-line`](../retired.md#assembly-line) for what replaced them and the last commit that has them.

# Land PR campaigns cleanly, count what runs cost, and serve the inputs real projects need: results

The brief is [`in-the-loop-proof-campaign-fast-follow-brief.md`](in-the-loop-proof-campaign-fast-follow-brief.md). One agent worked on it on 2026-12-03 and 12-04 in the workspace `in-the-loop-foundation-domain-streams`, from `wmlzyvrn` (the commit that queued the brief), as the queue's entry after `in-the-loop-run-lessons-fast-follow` and in the same session. Sections 1, 2, 5 and 6 were built by four helpers of that session working in the one workspace, each on files of its own; sections 3 and 4 and the replays by the agent itself. Commits are named by jj change id.

## Stopping point

The work is done when all of this holds, and each line can be checked from this page:

- each of the brief's six sections is something the product does itself, or refuses with a clear reason, with the cheapest test that fails on the code before (*What was built* names them), tagged in `lib/tests/costs.json`;
- each replay of the brief's *Acceptance* ran as a job, and this page has its result, or the first blocker of a replay that stopped, which is not the door's `.sha1` rule or its layout (*The replays*);
- `ARCHITECTURE.md`, `llm-dlc/specification.md`, `llm-dlc/operating-notes.md`, `jobs/README.md`, `llm-dlc/project-proof.md` and the `/run-setup` skill say the same as the code, and the findings say item by item what was fixed and what is left (VF-104, VF-103).

**Reached, on 2026-12-04, with one replay still running and four jobs waiting for the landing.** Every item has its test, the stand-in replays and Codec #455 passed as jobs, gRPC #13083 and Jackson Dataformats Binary #905 are ready at `tests-run`, XTable's receipt is committed in its new form, and Gradle #39630 named, replay after replay, a first blocker that is not the door's rule or layout; its sixth request (with a Java 8 toolchain) is asked and not yet answered. Four jobs are held for a runner of this line and start by themselves once it has landed (*The replays*, last paragraph).

Not part of this work, and so no reason to continue it: VF-097 items 16 and 18, VF-100's redaction policy changes (a cache that survives a token refresh is one), VF-101's remaining small items, reusing segments between a session's snapshots, the monitor checker's signature support, and anything on the live queue.

## What was built

| Section | Before | Now | Test |
|---|---|---|---|
| 1. Landing | A `prove` from a run's workspace committed a placeholder `review.md` in the default checkout; the run published the full review at the same path; three of three campaign landings conflicted (12, 10 and 29 files) | A submission records what it wrote (`wrote`, path and digest, in `llm-dlc/loops/queue.jsonl`); a landing takes the run's side where the default side is exactly those bytes, and refuses every other disagreement | `test_landing.ASubmissionsOwnReviews`, `WhatASubmissionWrote`; `test_brief_queue.AProveFromInsideARun` |
| 2. Cost of a turn | `turn done` gave the session's running total for Claude and the turn's own cost for Codex | Every client's line gives `turnUsd`, `sessionUsd` and `basis`; a ledger a session under `llm-dlc/loop-summaries/agent-sessions/costs/` (`llm-dlc/tools/session_costs.py`) | `test_session_costs.py` (15); two tests of `test_single_run` |
| 2. Assembly ledger | 500 cents a phase against a cap of 50000, whatever the phase cost | A phase is charged a reservation while it runs (generate 1200, setup 1600, domain 7600) and what its turns reported from then on; admission stops when the real total reaches the cap | `test_proof_line.Admission` (three tests); `test_brief_queue.WhatAPhaseCost` |
| 3. What vouches for a file | A `.sha1` beside it, or nothing | Also a `.sha256` or `.sha512` beside it, or a digest the operation pins (`door.pins`, from a profile's `pins` or a prepared file); a detached signature is staged once it has a signature's shape (its first packet is a signature packet: armored or bare, or inside one compressed-data packet); a withheld receipt lists what nothing vouched for, with digests (`unvouched`) | `jobs/test_door_vouching.py` (13) |
| 3. Layout | Maven's alone | An Ivy repository the operation names (`door.ivy`, a profile's `ivy`); Gradle's init script sends Ivy repositories and the settings script's own class path to the door | the same file; the init script is shown by a real Gradle 9.9.2 against a loopback server |
| 3. What a repository holds | The door asked every repository of an operation for every path; a 403 for a missing file read as a repository that could not be asked | `door.content` (a profile's `content`): the groups a repository is asked for, as the build's own filter says, and the 4xx statuses it answers for a file it lacks | the same file (two tests, one against a loopback server that answers 403) |
| 3. What a review says | A setup that turned verification off or edited the build said so in its record alone | The task records both; the setup record's rows carry `conditions`; the review prints **Setup conditions** | `llm-dlc/tools/test_setup_conditions.py` (3) |
| 4. Unreleased inputs | No route: the case was withheld | A case's `rebuild` rows; the pin job chooses each revision by the stated rule and the lock records it (`chosen`); the task `rebuilt-inputs` builds them behind the door (`jobs/rebuild.py`) and the tree, kept by digest, answers alone at the case's door for the folders it has; record and review say *reconstruction* | `jobs/test_rebuild.py` (9) |
| 5. Large receipts | Every entry of every archive in the receipt (196 MB for XTable #906) | An inventory over 2,000 entries is a content-addressed record (`entries/DIGEST.json.gz`), named by count and digest; `readiness.py entries` reads both forms, `readiness.py slim` converts an old receipt | `jobs/test_entry_lists.py` (13) |
| 6. Slow commits | A test could rewrite the checkout's own traces; a rotated literal re-read every session with no word of why | `sync.py` under test refuses (`ITL_UNDER_TEST`); stand-in clients first on the tests' `PATH`; `lib/tools/tests_leave_nothing.py`; a commit names the rotated literal | `test_kept_from_tests.py` (6), `test_literals_note.py` (5), `test_tests_leave_nothing.py` (4) |
| 6. `next` after landing queue code | Ran the old code to its end | Hands over to the landed code (`pipeline.code_digest`, `brief_queue.py code`) and settles at once | `test_brief_queue.ANextThatLandsTheQueuesOwnCode`, `TheHandoverToTheLandedCode` |
| 6. `view` | `reason: None` for a blocked job | The reason `status` names | `test_view.TheReasonUnderItsName` |
| 6. Exhausted unwinding | The first stop named whatever the cut-off path reached | The loop, its trip count and the bound that covers it are the first stop; the worker may retry once at an offered bound | `lib/tests/loops.rs`; `test_exhausted_unwinding.py` (9) |
| Found by the replays: the runner's line | A job on a ready bundle failed on a runner whose code was older than the operation's words, with a failure that said nothing of the case | Job format level 4: an operation's `door.pins`, `door.ivy`, `door.content` and a tree beside the base make the job that needs it a level-4 job, which an earlier runner holds for the landed one | `jobs/test_view.py` |
| Found by the replays: tests that ran | A `--tests` promise knew no line of this repository's own test runner | `jobs/evidence.py` reads them, and does not count a failed file's own output twice | `jobs/test_evidence.py` |

The route of section 4 the brief offers second, a timestamped snapshot or nightly pinned by checksum, is the ordinary pin on an address a profile names. Gradle's nightly took it without a pin of this run's: its publisher serves a `.sha256` beside the distribution, which the door now accepts.

## The replays

All ran as jobs on the watcher's runner; their results are on the watcher's line (`python3 jobs/pipeline.py view` names the commit of each).

| Acceptance line | Job, or readiness | Result |
|---|---|---|
| Landing, Cost (both), Door, Unreleased inputs, Setup conditions, Receipts (both), `next`, `view`, unwinding on stand-ins | `20261203-234007-proof-campaign-replays-on-stand-ins-land-88216930134f`, eleven steps | **passed**, every step; the XTable step read 14 archives, 1,166,908 entries, digest `1cc85664…4c6` from the committed receipt |
| Codec #455 names the exhausted unwinding | `20261203-235342-proof-campaign-replay-commons-codec-455-a2b344eb7183` | **passed**, 13 of 13 checks: at `--unwind 32` both sides name `QuotedPrintableCodec.<clinit>`, its line and 65 trips, and offer 65; at 65 the fix is verified and the parent is a violation. (The first submission stopped on a slip of the script, fixed in `mmsrzoxt`.) |
| A test run leaves nothing to sync | `20261203-234019-…-70054e4c6eb0`, `20261203-235342-…-70054e4c6eb0` | The step **did what it checks** both times: 880 tests in 47 files, "the test run left nothing for the next commit to sync", exit 0. Both jobs are recorded **failed**, by the runner's reader of the `--tests` promise, which knew no line of this repository's own test runner. Fixed (`oroqwspo`); the reader is the runner's code, so the third submission (`20261204-033057-…-70054e4c6eb0`, format level 4) is held until the landing |
| gRPC #13083 from r8's repository, `settings.gradle` untouched | readiness `82e04fb3505e` | **ready at `tests-run`**. Three requests: the first asked the door nothing (the settings script's class path went past it; fixed in the init script, `qxqvnnxz`), the second withheld `r8-8.1.44.jar` alone and listed it as unvouched, the third took both r8 files by their pins and ran the landed tests offline |
| Jackson Dataformats Binary #905 with its unreleased inputs | readiness `50f09edc537b` (rebuild), `49ab5418b7bd` (landed tests) | **ready at `tests-run`**. Five inputs rebuilt from their own repositories at the revisions the rule chose, each the branch head at the fix's commit time: `jackson-bom` `5a9cbc103e9c`, `jackson-parent` `d2eda1b8c7b6`, `jackson-annotations` `8bb775f0a0e7`, `jackson-core` `f4922d00649a`, `jackson-databind` `de3cb9eb66e9`; twelve files, tree `6766416eebf0`. Two of the five were found one receipt at a time (`jackson-annotations` and its parent, at `2.24-SNAPSHOT`) |
| Gradle #39630 with its own dependency verification on | readiness `9abbf4cc3b3b`, `6ed324f44bc3`, `bf00221e80a1`, `910f2716224c`, then the sixth | **Not ready yet; each stop named, none the `.sha1` rule or the layout.** See below |
| XTable #906's receipt in its new form | committed in `tvxqnmnp` | 3,904,203 bytes from 196,521,154; same archives, entries and digest read from both forms |

**Gradle #39630, request by request**, each with verification on:

1. `9abbf4cc3b3b`: 2,144 files fetched; the nightly `gradle-9.9.0-20261024023353+0000-bin.zip` served through the Ivy door from `distributions-snapshots`, where it is still published, vouched for by its publisher's `.sha256` (the brief's second route for an unreleased input). Stopped at a second Ivy repository the profile had not named (`ajax.googleapis.com`, for jquery). Its receipt listed 14 signatures the door had turned away: 12 armored as `PGP MESSAGE` with the signature inside a compressed-data packet, 2 with no armor. Fixed: the shape rule reads the packets (`pvkrvrxm`); jquery pinned by the digest Gradle's own `verification-metadata.xml` states.
2. `6ed324f44bc3`: 950 of 993 signatures staged, 269 tasks of build-logic ran. Stopped at `com.android.tools:r8:8.5.35`, from `google()`, a repository of the build that nobody had named. Fixed: the profile names the build's three Maven repositories (`ykuvlrsq`).
3. `bf00221e80a1`: ended after 47 seconds and fifty rounds (`round-limit`). One of those repositories (CHAMP's, which the build asks for `io.usethesource` alone) answers 403 for a file it lacks; the door, standing for all repositories at once, asked it for a plugin marker no repository has, and told Gradle the repository was unavailable. Fixed: an operation says what a repository holds and which statuses mean *not here* (`door.content`, `ywosuznr`).
4. `910f2716224c`: every repository answered; 1,039 tasks at the fix in 15 minutes. Stopped at `:wrapper-main:gr8GrShadowedJar`: the gr8 plugin asks for a Java 8 toolchain. That is the build's own tool chain, beyond the door. The profile now names it (`mspzxvmt`); the sixth request is asked (readiness `2f1731b20a44`, job `20261203-224500-proof-campaign-repla-gradle-39630-landed-8bb4b9fd`) and not yet answered.

**Jobs on a ready bundle, and the runner's line.** A resolution runs `readiness.py` of the commit that asks, so the receipts above are this line's. The task jobs that run the same steps again on the ready bundle are prepared by the runner's own code, which was the line before: gRPC's failed (its init script did not send the settings class path to the door), Jackson's errored (`KeyError: 'path'` on the tree beside the base), and the leave-nothing replay failed on the promise's reader. None said anything of its case. The job format now has a level 4 for what an operation asks of the runner (`qowxysrs`), the four jobs are asked again at that level, and `view` shows them `held` with both levels: `20261204-033039-grpc-java-13083-landed-tests-on-the-prep`, `20261204-033040-jackson-dataformats-binary-905-landed-te`, `20261204-033040-gradle-39630-landed-tests-on-the-prepare`, `20261204-033057-proof-campaign-replay-a-test-run-leaves-70054e4c6eb0`. They start once this line has landed and the runner has handed over.

## The queue at handoff

Read with `python3 llm-dlc/tools/brief_queue.py reconcile --dry-run --json` from this workspace on 2026-12-04, against the watcher's queue and its landed line at `fb267ada3e2c`. The dry run takes no lock and wrote nothing. The queue held 53 pull-request entries: 41 `done`, each settled by an exact reported review (its `review.json` on the landed line), and 12 `queued` with no report and nothing to reconcile: `pr-junit-framework-6307`, `pr-spring-framewo-37234`, `pr-jackson-core-1698` and `-1693`, `pr-commons-collect-731` and `-742`, `pr-jsoup-2595` and `-2615`, `pr-resilience4j-2507` and `-2510`, `pr-commons-imaging-551` and `-558`. This run added, removed and resumed nothing.

## Found on the way

- **Signatures come in three forms under `.asc`**: armored as `PGP SIGNATURE`, armored as `PGP MESSAGE` with the signature inside a compressed-data packet (Bouncy Castle), and bare packets. A rule that reads the armor's first line turns away real ones.
- **A door that stands for every repository asks each for everything**, which the build never does. A repository that answers 403 for a missing file (a bucket that may not be listed) then ends a Gradle build. `door.content` states what a repository holds, from the build's own filter.
- **A project's own verification metadata is the best source of a pin**: Gradle states a sha256 for every unsigned file it takes. jquery is pinned that way; the two r8 files of gRPC had no such statement and are pins on first receipt.
- **The runner's line decides how a job on a ready bundle runs**, and until this run nothing said so when the difference was in an operation and not in the job (*The replays*, last paragraph).
- **The commit guard caught its author**: a commit made from a shell that still had `ITL_UNDER_TEST` exported was refused before it wrote a trace, with the reason. Run commits from a clean shell.
- **The slow commits of 2026-12-03 were mostly not the tests** (VF-104 item 7): a wrangler token refresh changed the literal set every session's cache is filed under.

## For the user

1. **Before the landing**, the watcher runs `python3 /home/filip/code/in-the-loop-foundation-domain-streams/jobs/readiness.py slim --root /home/filip/code/in-the-loop` (a dry run, exit 1 while one waits) and then the same with `--apply`: it brings the 196 MB stray receipt in the default checkout to the committed form, which resolves VF-103 without deleting anything by hand.
2. **After the landing, one more `next`**: the `next` that lands this change is still the old code. From then on a landing of queue code hands over by itself.
3. **The assembly cap before the first parallel wave.** The ledger now charges what phases cost. At about $80 a case the default cap of $500 stops a wave after about six cases; twelve first attempts need about $960. The ledger is never reset between waves (the cap and `maxStarts` 100 are lifetime totals). Raising it is yours: `brief_queue.py assembly maxSpendCents=N`.
4. **Sources to answer** (`python3 jobs/pipeline.py sources`), each a repository a pinned build names itself, used on this run's judgment and warned about: `https://storage.googleapis.com/r8-releases/`, `https://services.gradle.org/distributions-snapshots/`, `https://ajax.googleapis.com/ajax/`, `https://dl.google.com/dl/`, `https://releases.usethesource.io/maven/`, and `https://repo.gradle.org/gradle/` (already waiting from the setup before).
5. **The two r8 pins of gRPC are pins on first receipt** (`jobs/profiles/grpc/grpc-java.json`): r8's repository serves no checksum and no signature. Someone with a second source should compare the two digests.
6. **A cache that survives a token refresh** would file a session's cache under something other than the full literal set: a redaction decision beside VF-100, not built.
7. Two allow-list proposals from earlier runs still wait (`ebd90916`, `bad581b5`); this run added none.
8. One summary line on this line is 77 characters, five over the rule (`smnqmxkn`); it was left, since rewriting it would rewrite a commit that carries a trace line.

## Left

- Gradle #39630's sixth request, and whatever its next stop is. Its record in `verification/setups/proof-campaign-replays/setup-record.md` is as of this page; `python3 jobs/setup.py record verification/setups/proof-campaign-replays/request.json` writes it again from the receipts.
- The four held jobs, which need the landing and nothing else.
- VF-104's *Left open*: receipts' `bundle.files` and `fetchRun` still whole; a rebuild is of Maven projects only; no setting switches the queue's handover off.
- Not exercised on real state, by the brief's own rule: a real landing with a submission's placeholder, a real `next` handover, a real assembly wave. Each has its stand-in replay.

## Reproduce

```
python3 lib/tools/test_costs.py run --changed --from wmlzyvrn          # the tests of this line's changes
python3 -m unittest jobs/test_door_vouching.py jobs/test_rebuild.py jobs/test_entry_lists.py jobs/test_evidence.py
python3 jobs/readiness.py entries verification/readiness/receipts/9620d4ce5e56631fb28f2a6f07d326b98973b9b33c58e320bd4fe9e8dd8317ce.json --json
python3 jobs/pipeline.py view                                           # each job's state, and the commit that holds its result
python3 jobs/setup.py record verification/setups/proof-campaign-replays/request.json
```
