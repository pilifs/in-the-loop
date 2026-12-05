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

Mirrors on this machine come first: the S-batch Maven mirror, then Central, are the door's repositories. lz4-java and
xxHash have no mirror here and are cloned by the pin job from their own GitHub repositories, which no list allows:
they are warned and proposed (J6), and adding them is the user's.

## What was decided

The judgment calls are J1 to J9 in the record below. In short: only the Commons IO repair is built, and a JAR that
is not the catalog's digest fails the task (J1); the smoke uses the example's own driver and oracle (J2); the 1.15
signing key is only in the beyond-JBMC setup's keyring, which the task reads against its digest (J3); the C03/C04
caller's historical class bytes were not found, so its class is compiled from the recorded source and its digest is
new (J4); lz4-java is checked on the official vector, not its randomized upstream test (J5); the checker is built
from this repository's own git directory (J7). The first pin was blocked because the commons-codec mirror is a
partial clone without the 1.14 tree; the source now names this machine's full mirror, `commons-codec-full.git`,
which holds both release trees whole (J9). The second pin passed: the input lock is pinned, 22 entries, with nothing
cloned from outside. The four task jobs are in batch `formal-verification-opportunities`.

## Setup record

Written by `python3 jobs/setup.py record` once the jobs have run.
