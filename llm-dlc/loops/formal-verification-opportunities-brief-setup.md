# Setup for the formal-verification-opportunities brief

Setup phase of [`formal-verification-opportunities-brief.md`](formal-verification-opportunities-brief.md), run on
2026-12-05 by its setup agent (Claude Opus 5.5) through `/run-setup`. One request for the whole brief:
[`verification/setups/formal-verification-opportunities/request.json`](../../verification/setups/formal-verification-opportunities/request.json).
Its steps are one script, [`step.py`](../../verification/setups/formal-verification-opportunities/step.py), with the
lz4-java smoke class [`Xxh32Smoke.java`](../../verification/setups/formal-verification-opportunities/Xxh32Smoke.java).
The brief names no `.routing.json` and no project setup request, so neither is recorded.

## What was asked

One case a task of the brief's table, each a task of the same name:

| Task | Case source and pins | Level | What its steps do |
|---|---|---|---|
| `utf8-grid` | Commons IO, repair `4f1e3e56` (built) and parent `16bcc65a` (pinned) | `tests-run` | Build the repair JAR by example 341's catalog recipe on JDK 21.0.13 and hold it to `a9c4200f…`; compile the three subjects in the recorded deployment order; drive all 5,578 histories with the example's driver; read them with its oracle; check the split é (`00e9` for stream and BOM, `fffdfffd` for separate) and the read after EOF; list the example's census, claims and receipts by digest as comparison inputs |
| `codec-stream` | Commons Codec 1.14 `af7b9475`, 1.15 `c89d2af7` | `tests-run` | Both JARs and sources through the door, held to the digests the beyond-JBMC setup checked, signatures by gpgv; each release's own `MurmurHash3Test` on its JAR; the C03/C04 caller compiled and its bindings resolved with javap; for 1.15 the class digests the kernel receipt names; the Lean 4.36.0 kernel check of `StreamHash.lean` again, against the receipt's output |
| `xxh32-stream` | lz4-java tags 1.7.1 `45639f68`, 1.8.0 `78eae489`; xxHash `e626a72b` (case `xxh32-spec`) | `tests-run` | Both published JARs through the door; the streaming template and its sources at each tag; the pinned specification; the safe streaming API on the official empty-input vector, a reset back to it, and the origin of the factory, the generated class, its superclasses and the utilities |
| `matched-checker` | this repository at `0682e7c7` | `builds` | jvmcontract built offline at the pin with the pinned Rust toolchain; the bundled CaDiCaL crate, the model set's digest, Z3 5.3.3, Bitwuzla 0.8.2, JBMC 6.11.0 and both JDK images (21.0.13+9, 25.0.5+8) by digest |

Mirrors on this machine come first: the S-batch Maven mirror, then Central, are the door's repositories. The request
names lz4-java's and xxHash's own GitHub repositories, which no list allows (J6); the pin found both in local mirrors
and contacted neither, so nothing has been fetched from them. Adding them to the list stays the user's.

## What was decided

The judgment calls are J1 to J12 in the record below. In short: only the Commons IO repair is built, and a JAR that
is not the catalog's digest fails the task (J1); the smoke uses the example's own driver and oracle (J2); the 1.15
signing key is only in the beyond-JBMC setup's keyring, which the task reads against its digest (J3); the C03/C04
caller's historical class bytes were not found, so its class is compiled from the recorded source and its digest is
new (J4); lz4-java is checked on the official vector, not its randomized upstream test (J5); the checker is built
from this repository's own git directory (J7). The first pin was blocked because the commons-codec mirror is a
partial clone without the 1.14 tree; the source now names this machine's full mirror, `commons-codec-full.git`,
which holds both release trees whole (J9). The second pin passed: the input lock is pinned, 22 entries, with nothing
cloned from outside. The four task jobs are in batch `formal-verification-opportunities`. `utf8-grid`,
`xxh32-stream` and `matched-checker` came back ready. `codec-stream` was withheld on one check of eleven: the
`MurmurHash3.java` of the signed 1.14 sources JAR differs from the file at `af7b9475` by CRLF line endings alone,
everything the claims bind having passed; the check now accepts a line-ending-only difference and says so (J10).
The first resolution after that change ran the old script, because a resolution runs on the tree of the task job
that asks for it, admitted before the change; the task job was resubmitted at the commit holding the change and the
task was resolved again from it (J11). That resolution passed, and `codec-stream` is ready at `tests-run` by receipt
`aa0973f61cbb`: the 1.14 sources check passes as "line endings only" (1,238 CRLF; the LF text has the pin's digest
`c657aa55…`), 1.15 is exact, and each release's MurmurHash3Test ran on its JAR. The batch row's own job then failed
although every check passed: the task's total of 40 tests was promised by each step, counted on that step's log, so
the 1.14 step's 25 fell short and the Lean step, which runs no JUnit, could never meet it. The row's job now holds
each step to its own count (25 and 26) and the Lean step to its output, with the readiness operation, its key and
its receipt unchanged (J12); that job, `20261205-100000-formal-verification-codec-stream-codec-s-15aa41ba`, passed
all three steps with every promise kept. Setup is complete: all four tasks are ready. The
results of all four rows are recorded in change `qrtlpznk`, which this line does not include until it is merged.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/formal-verification-opportunities/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- utf8-grid: utf8-grid at `tests-run` (fix `4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce`, parent `16bcc65a493123dfc1eeba7b3943a69acf03e47c`)
- codec-stream: codec-stream at `tests-run` (1.14 `af7b94750e2178b8437d9812b28e36ac87a455f2`, 1.15 `c89d2af770f05457fbefa5fb4713c888bf177fb2`)
- xxh32-stream: xxh32-stream at `tests-run` (1.7.1 `45639f68a3c46df4ddb17ec28ce05738272e3349`, 1.8.0 `78eae489e8163e4df56735a79dd8ef9c4f4ec056`)
- matched-checker: matched-checker at `builds` (baseline `0682e7c7e6f84df7062848ae2a5fbc3cfcd5f04f`)
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/formal-verification-opportunities/request.json`, asked by the setup agent of llm-dlc/loops/formal-verification-opportunities-brief.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/formal-verification-opportunities/input-lock.json` (pinned, 22 entries).

### What is ready, at which level, by which receipt

- utf8-grid: utf8-grid at `tests-run`, by receipt `verification/readiness/receipts/7271ba676c83ea82a54b6d703d8c1d8ebd0061615b46bf953158662feb925918.json` (1 fetch run and 1 offline run(s), 19 test(s) executed). Lock entries: `revision:commons-io@16bcc65a493123dfc1eeba7b3943a69acf03e47c`, `revision:commons-io@4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce`, `tool:jdk-21.0.13-9`, `tool:maven-3.10.0`. Job `20261205-100000-formal-verification-utf8-grid-utf8-grid-ed3aff09`: recorded-elsewhere.
- codec-stream: codec-stream at `tests-run`, by receipt `verification/readiness/receipts/aa0973f61cbb2fb0b0e051078bc5996ff88e3d256f998b6b1c13cdd6e5ec47b5.json` (1 fetch run and 1 offline run(s), 80 test(s) executed). Lock entries: `revision:commons-codec@af7b94750e2178b8437d9812b28e36ac87a455f2`, `revision:commons-codec@c89d2af770f05457fbefa5fb4713c888bf177fb2`, `tool:jdk-21.0.13-9`, `tool:lean-4.36.0`, `tool:maven-3.10.0`. Job `20261205-100000-formal-verification-codec-stream-codec-s-15aa41ba`: recorded-elsewhere.
- xxh32-stream: xxh32-stream at `tests-run`, by receipt `verification/readiness/receipts/f6a03a02680dffaf8d34e35a51987064c4059b7a2c5adb27197ef6bb8ae159ab.json` (1 fetch run and 1 offline run(s), 31 test(s) executed). Lock entries: `revision:lz4-java@45639f68a3c46df4ddb17ec28ce05738272e3349`, `revision:lz4-java@78eae489e8163e4df56735a79dd8ef9c4f4ec056`, `tool:jdk-21.0.13-9`, `tool:maven-3.10.0`. Job `20261205-100000-formal-verification-xxh32-stream-xxh32-s-9710f9f8`: recorded-elsewhere.
- matched-checker: matched-checker at `builds`, by receipt `verification/readiness/receipts/042cc9534a0f4119462b7e9003a777f0087e4535d6a7d35a229db2ee1e3d8395.json` (0 fetch run and 1 offline run(s)). Lock entries: `revision:in-the-loop@0682e7c7e6f84df7062848ae2a5fbc3cfcd5f04f`, `tool:bitwuzla-0.8.2`, `tool:jdk-21.0.13-9`, `tool:jdk-25.0.5-8`, `tool:rust-stable`, `tool:z3-5.3.3`. Job `20261205-100000-formal-verification-matched-checker-matc-ee0c81c7`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. utf8-grid: Build only the repair side (4f1e3e5) of Commons IO, by the exact recipe example 341's controls/libraries.json states (Maven, JDK 21, tests skipped), and hold the JAR to the catalog's digest a9c4200f...; the parent 16bcc65 is pinned and not built By setup agent (Claude Opus 5.5): The brief says only the latter JAR belongs to the BOM subject, and the example's workflow refuses a library JAR whose digest is not the catalog's, so a JAR that differs is no input for the run: the step fails rather than hand it over
- J2. utf8-grid: The smoke compiles each subject with JDK 21.0.13 in the order the replay receipt records (driver, original, then the Commons IO JAR for bom), drives all 5,578 histories with the example's own driver, and reads them with the example's own oracle; the split é and the read after EOF are checks of that census By setup agent (Claude Opus 5.5): These are the brief's setup checks and use only files the example already holds; no new driver, assertion or claim is written, which stays the run's
- J3. codec-stream: Fetch both Commons Codec JARs and sources through the Maven door and hold them to the digests the beyond-JBMC setup checked against Central's checksums; verify each JAR's .asc with gpgv against that setup's retained keyring (~/.cache/in-the-loop/beyond-jbmc/gnupg/pubring.kbx, read against its digest) By setup agent (Claude Opus 5.5): Alex Herbert's 1.15 signing key is held only in that keyring, not in any keys folder a setup retained, and no key may be looked up; the request's own keys folder (n01-n05) holds Gary Gregory's 1.14 key and checks the git pins
- J4. codec-stream: Run each release's own MurmurHash3Test (from its source pin, JUnit 4.12 for 1.14 and 4.13 for 1.15) against the released JAR, in a throwaway Maven project that also compiles the C03/C04 caller lib/benchmark/beyond-jbmc/extended/Incremental.java (sha256 f030f14c..., the digest the kernel receipt names) and checks with javap that start/add/end and hash32x86 resolve By setup agent (Claude Opus 5.5): The brief asks for the released tests or vectors and that both bindings resolve on each side; the historical caller's class bytes are not recorded anywhere this setup found (only its source digest), so the setup compiles them and records the class digest as new, not historical
- J5. xxh32-stream: Take the official XXH32 vector of the empty input (0x02CC5D05, seed 0), through the safe streaming API, after a reset too, as the positive per-release check; do not run lz4-java's XXHash32Test By setup agent (Claude Opus 5.5): The brief accepts an upstream test or an official vector; the upstream test needs the randomizedtesting harness of lz4-java's Ant build and compares implementations with each other, while the vector checks the released safe streaming class itself on its published JAR. The brief's finite family and independent oracle are the run's
- J6. xxh32-stream: Name https://github.com/lz4/lz4-java.git and https://github.com/Cyan4973/xxHash.git as sources, which no list on this machine allows, so the pin job clones them with a warning and proposes their folders By setup agent (Claude Opus 5.5): They are the projects' own repositories and the brief pins commits in both; no mirror of either is on this machine; adding them to the list stays the user's
- J7. matched-checker: Build the baseline jvmcontract at 0682e7c7 (the brief's queued commit) from this repository's own git directory, offline with the pinned stable Rust toolchain and a copy of ~/.cargo/registry, and record the bundled CaDiCaL crate, the model set's digest, Z3 5.3.3, Bitwuzla 0.8.2, JBMC and both JDK images; level builds By setup agent (Claude Opus 5.5): The brief asks for the checker, compiler, solvers, model set and JDK image to be pinned before any pair is measured; cargo needs no repository door, and the arms' commands themselves are the run's to choose
- J8. xxh32-spec: Pin the XXH32 specification's xxHash commit as a case without a task; the xxh32-stream task reads that mirror and keeps doc/xxhash_spec.md with its digest By setup agent (Claude Opus 5.5): A case has one source, and the specification is an input of xxh32-stream; the brief's task table has no task of its own for it
- J9. codec-stream: Pin commons-codec from this machine's full mirror ~/.cache/in-the-loop/git-mirrors/commons-codec-full.git instead of commons-codec.git By setup agent (Claude Opus 5.5): The first pin job (20261205-100000-formal-verification-pin-870daf90) was blocked: commons-codec.git is a shallow blob:none partial clone lacking 47 objects of the 1.14 tree (af7b947), so no offline step could check it out. The full mirror on this machine has both af7b947 and c89d2af with no missing objects in either tree; a local mirror needs no permission and nothing is fetched from outside
- J10. codec-stream: The codec-stream check that the released sources JAR's MurmurHash3.java is the pinned commit's file passes when the two are byte-identical or differ only by CRLF line endings, and records which, with both raw digests and the LF-normalized digests; any other difference still fails. The task is resolved again on that check. By setup agent (Claude Opus 5.5): The first resolution (20261205-054839-resolve-aa0973f61cbb-codec-stream-both-s) withheld codec-stream at the consumer stage on one check of eleven: the signed 1.14 sources JAR's MurmurHash3.java has sha256 65841f99... (46,269 bytes, 1,238 CRLF), the file at af7b9475 has c657aa55... (45,031 bytes, no CR). With CRLF read as LF they are identical (checked from the job's own kept sources JAR and the local commons-codec-full mirror; nothing fetched or built). 1.14 was released from a checkout with CRLF endings; 1.15 matched byte for byte. Everything the claims bind passed on 1.14: the JAR digest a128e4f9..., the JAR and sources signatures (GOODSIG 86FDC7E2A11262CB), 26 MurmurHash3Test tests run, the caller compiled, start/add/end/hash32x86 resolved by javap.
- J11. codec-stream: Resubmitted the codec-stream task job (20261205-100000-...-9f811d30, admitted at c7663358) at 2cd84aab, the commit that holds J10's step change, as job 20261205-061531-codec-stream-codec-stream-on-the-prepare, and resolved readiness aa0973f61cbb again from it. The work is unchanged (same work identity 9f811d30...); only the revision it runs at moved. By the setup agent (Claude Opus 5.5): A resolution job runs on the tree of the job that asks for it. The first re-resolution after J10 (20261205-060609) therefore ran the old step script at c7663358 and failed the same check in the old wording: J10's change had not been tried. 'resolve --rev' only changes the view, so the asking job itself had to move to the fixed commit.
- J12. codec-stream: The codec-stream task's own job (the batch row) holds each step to its own test count: side-1.14 at least 25 executed, side-1.15 at least 26, and the lean step (a Lean kernel check, no JUnit) to its required output alone, through the request's 'consumer' steps. The readiness operation keeps the task's total of at least 40, so its key (aa0973f61cbb) and its ready receipt are unchanged; the row's job is 20261205-100000-formal-verification-codec-stream-codec-s-15aa41ba, superseding 20261205-061531. By setup agent (Claude Opus 5.5): Resolution 20261205-061634 passed and made aa0973f61cbb ready (both sides' 11/11 and 13/13 checks, lean 5/5). The task job 20261205-061531 then failed although step side-1.14 exited 0 with 11/11 checks: setup.py tasks copies the task's 'tests.min' (40, meant for the whole task) to every step, and each step is counted on its own log, so side-1.14's 25 executed tests (26 run, 1 skipped) fell short and the lean step, which runs no JUnit, could never reach 40. The counts are the ones the passed resolution's log shows for each side (MurmurHash3Test: 1.14 26 run/1 skipped, 1.15 27 run/1 skipped).

### What a domain agent may and may not rely on

**May rely on:**

- utf8-grid utf8-grid: ready at `tests-run` by receipt `7271ba676c83`: the task ran through with no network on the base and the bundle the receipt names, and 19 test(s) executed.
- codec-stream codec-stream: ready at `tests-run` by receipt `aa0973f61cbb`: the task ran through with no network on the base and the bundle the receipt names, and 80 test(s) executed.
- xxh32-stream xxh32-stream: ready at `tests-run` by receipt `f6a03a02680d`: the task ran through with no network on the base and the bundle the receipt names, and 31 test(s) executed.
- matched-checker matched-checker: ready at `builds` by receipt `042cc9534a0f`: the task ran through with no network on the base and the bundle the receipt names.
- codec-stream: Pin commons-codec from this machine's full mirror ~/.cache/in-the-loop/git-mirrors/commons-codec-full.git instead of commons-codec.git (setup agent (Claude Opus 5.5): The first pin job (20261205-100000-formal-verification-pin-870daf90) was blocked: commons-codec.git is a shallow blob:none partial clone lacking 47 objects of the 1.14 tree (af7b947), so no offline step could check it out. The full mirror on this machine has both af7b947 and c89d2af with no missing objects in either tree; a local mirror needs no permission and nothing is fetched from outside)
- codec-stream: The codec-stream check that the released sources JAR's MurmurHash3.java is the pinned commit's file passes when the two are byte-identical or differ only by CRLF line endings, and records which, with both raw digests and the LF-normalized digests; any other difference still fails. The task is resolved again on that check. (setup agent (Claude Opus 5.5): The first resolution (20261205-054839-resolve-aa0973f61cbb-codec-stream-both-s) withheld codec-stream at the consumer stage on one check of eleven: the signed 1.14 sources JAR's MurmurHash3.java has sha256 65841f99... (46,269 bytes, 1,238 CRLF), the file at af7b9475 has c657aa55... (45,031 bytes, no CR). With CRLF read as LF they are identical (checked from the job's own kept sources JAR and the local commons-codec-full mirror; nothing fetched or built). 1.14 was released from a checkout with CRLF endings; 1.15 matched byte for byte. Everything the claims bind passed on 1.14: the JAR digest a128e4f9..., the JAR and sources signatures (GOODSIG 86FDC7E2A11262CB), 26 MurmurHash3Test tests run, the caller compiled, start/add/end/hash32x86 resolved by javap.)
- codec-stream: The codec-stream task's own job (the batch row) holds each step to its own test count: side-1.14 at least 25 executed, side-1.15 at least 26, and the lean step (a Lean kernel check, no JUnit) to its required output alone, through the request's 'consumer' steps. The readiness operation keeps the task's total of at least 40, so its key (aa0973f61cbb) and its ready receipt are unchanged; the row's job is 20261205-100000-formal-verification-codec-stream-codec-s-15aa41ba, superseding 20261205-061531. (setup agent (Claude Opus 5.5): Resolution 20261205-061634 passed and made aa0973f61cbb ready (both sides' 11/11 and 13/13 checks, lean 5/5). The task job 20261205-061531 then failed although step side-1.14 exited 0 with 11/11 checks: setup.py tasks copies the task's 'tests.min' (40, meant for the whole task) to every step, and each step is counted on its own log, so side-1.14's 25 executed tests (26 run, 1 skipped) fell short and the lean step, which runs no JUnit, could never reach 40. The counts are the ones the passed resolution's log shows for each side (MurmurHash3Test: 1.14 26 run/1 skipped, 1.15 27 run/1 skipped).)

**May not rely on:**

- revision `4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce` of commons-io is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
- revision `16bcc65a493123dfc1eeba7b3943a69acf03e47c` of commons-io is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `af7b94750e2178b8437d9812b28e36ac87a455f2` of commons-codec is pinned by its id alone: its signature is missing.
- revision `c89d2af770f05457fbefa5fb4713c888bf177fb2` of commons-codec is pinned by its id alone: its signature is missing.
- revision `45639f68a3c46df4ddb17ec28ce05738272e3349` of lz4-java is pinned by its id alone: its signature is missing.
- revision `78eae489e8163e4df56735a79dd8ef9c4f4ec056` of lz4-java is pinned by its id alone: its signature is missing.
- tag `1.7.1` of lz4-java is pinned by its id alone: its signature is missing.
- tag `1.8.0` of lz4-java is pinned by its id alone: its signature is missing.
- revision `e626a72bc2321cd320e953a0ccf1584cad60f363` of xxHash is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
- revision `0682e7c7e6f84df7062848ae2a5fbc3cfcd5f04f` of in-the-loop is pinned by its id alone: its signature is missing.
