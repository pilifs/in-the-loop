# Land PR campaigns cleanly, count what runs cost, and serve the inputs real projects need

## Outcome

The PR campaigns of 2026-12-03 (`verification-intake-fast-follow-10`, `guided-java-pr-calibration-10`) and the fast follow between them (`in-the-loop-run-lessons-fast-follow`) reached their results. They also showed where the product still needs a person, or quietly does less than it says:
- every campaign's landing conflicts on the reviews it publishes;
- the cost a run reports means two different things;
- the repository door refuses inputs that real builds need, and in one case made a build turn its own verification off;
- inputs a pinned revision takes from its own project's unreleased builds have no route at all;
- one readiness receipt is too large to commit;
- a commit can take a quarter of an hour.

After this brief, each of these is handled by the product itself, or refused with a clear reason, with a test that fails on today's code. Update `ARCHITECTURE.md`, `llm-dlc/specification.md`, `llm-dlc/operating-notes.md`, `jobs/README.md`, `llm-dlc/project-proof.md` and the `/run-setup` skill in the same commits. Add or update findings item by item.

## Order and scope

This runs first, before `java-pr-proof-transfer-20`. That brief's twelve first attempts run as Proof Workflow entries in clean sessions, under the parallel assembly policy (`brief_queue.py assembly --measured`), for the first time. So sections 1 and 2 matter most: many generated runs will land, and the policy's spend cap will be live.

Leave these out:
- VF-097 items 16 and 18, which are the user's decisions;
- VF-100's redaction policy changes and VF-101's remaining small items;
- reusing segments between a session's snapshots;
- the monitor checker's signature support.

## 1. A campaign's landing conflicts on its own reviews

- Three of three PR-campaign landings were taken back for a conflict, and the watcher resolved each by hand:
  - `in-the-loop-pr-intake-routing` at 03:10Z on Kafka #24425's `protocol-1` `review.json`;
  - `verification-intake-fast-follow-10` at 14:36Z on eight `review.md` files;
  - `guided-java-pr-calibration-10` at 21:16:56Z on Arrow's review files.
- The cause: a `prove` from a run's workspace commits, in the default checkout, the entry's `comparison.json`, `routing.json` and a five-line placeholder `review.md` (`46cb649f62`, `9e7c6898db`). The run then publishes the full review at the same path in its own workspace.
- Make a submission's own record a file no publication writes, or have landing take the run's side where the default side is exactly the placeholder `prove` wrote. Refuse every other disagreement as today. A replayed submission plus publication then lands with no conflict.

## 2. What a run costs, counted once

- The cost on a `turn done` line in `loop.log` is the session's running total for Claude, and the turn's own cost for Codex:
  - session `2dca147d` read $225 at the end of `in-the-loop-promotion-design`, $409 after `in-the-loop-vf097-lessons` and $514 after `in-the-loop-run-lessons-fast-follow`, of which that run's own share was about $105;
  - Codex's lines for `verification-intake-fast-follow-10` read $75.81, $0.61, $17.66 and so on.
- Anything that adds those lines over-counts a continued Claude session by everything before it. Record each turn's own cost, with the session's total beside it, and use the same meaning for every client.
- Check the assembly ledger before the first parallel wave. The measured policy charges `phaseCents` 500 against `maxSpendCents` 50000, while real phases on 2026-12-03 cost about $6 to $16 for a setup and $30 to $76 for a domain cycle. Make the ledger charge what a phase actually cost, as soon as its turns report it, and stop admitting when the real total reaches the cap. A stand-in wave whose phases cost more than `phaseCents` stops at the cap.

## 3. The door serves what builds verify

The door stages a file only when a `.sha1` beside it vouches for it, and it speaks Maven's layout only. In `guided-java-pr-calibration-10`'s setup (`verification/setups/guided-java-pr-calibration-10/setup-record.md`) that caused three problems:
- **Gradle's own verification was turned off.** Gradle #39630's `gradle/verification-metadata.xml` checks signatures, so Gradle asks for each `.asc`. Maven Central serves those with no `.sha1`, so the door withheld them (readiness `627198827963`). The setup then ran Gradle with `--dependency-verification=off` (J11). The infrastructure turned an upstream integrity check off.
- **gRPC #13083 couldn't use r8's own repository.** `r8-8.1.44.pom` at `https://storage.googleapis.com/r8-releases/raw/` has no `.sha1` (readiness `36f0613541f7`). The setup then deleted a line of gRPC's `settings.gradle` (J13).
- **Gradle's nightly baseline is an Ivy repository** (J14).

Have the door:
- stage signature files, and `.sha256` and `.sha512` sidecars, for the build to check itself, recording their digests;
- accept a file whose digest a profile or prepared-file entry pins;
- serve an Ivy-layout repository as well as Maven's.

Then make a setup that turned a project's own verification off, or edited the project's build, say so in the review that uses it, not only in the setup record.

## 4. Inputs from a project's own unreleased builds

Two of `guided-java-pr-calibration-10`'s ten cases are withheld because the pinned revision takes inputs its project never released:
- Jackson Dataformats Binary #905 depends on `tools.jackson:jackson-base` and `jackson-core` at `3.4.0-SNAPSHOT`. The fallback ladder ended at J15, and exact-sources compilation failed for want of `JsonParser`.
- Gradle #39630's two named tasks compare against the nightly distribution `gradle:gradle:9.9.0-20261024023353` (J14).

Active projects' main branches routinely do this, so it will recur in every fresh batch. Give setup a route for such an input:
- build it from its own repository at a revision chosen and recorded by a stated rule (for example, the last commit of that project at or before the pin's commit time whose version matches), and lay it as a prepared file of the case;
- or pin one timestamped snapshot or nightly by checksum from its publisher's snapshot repository, where one is still served.

Record which route was used, and say in the review that the input is a reconstruction. Sources outside the machine's list follow the usual rules; proposing one is fine, and allowing it is the user's.

## 5. A receipt too large to commit

`verification/readiness/receipts/9620d4ce5e56631fb28f2a6f07d326b98973b9b33c58e320bd4fe9e8dd8317ce.json` (XTable #906's resolution) is 196,521,154 bytes. Almost all of it is `offline.outputs`: the artifact inventories of seven archives on each side, with their shaded bundles' member maps. jj refuses to snapshot it (1 MiB for a new file), so it is on no line, and every jj command in the default checkout warns. The run read XTable's inventories from the private archive instead.

Keep large inventories out of receipts: store them as their own content-addressed records, referenced by digest, and read the same way. Bring this receipt to that form without losing what it proves, and let the stray file be resolved by the product, not deleted by hand.

## 6. Smaller things the runs hit

- **Slow commits.** In `in-the-loop-run-lessons-fast-follow`, `sync.py commit` took over ten minutes, because it synced the sessions its test runs had touched. Tests should leave real sessions' traces alone.
- **A `next` that lands new queue code runs the old code.** The `next` that landed `in-the-loop-run-lessons-fast-follow` at 17:03Z did not settle the fifteen entries that run had made settleable; the next `next` did, at 20:11Z. Re-execute after a landing that changes the queue's own code, as the uploader and runner now hand over.
- **`pipeline.py view` gives `reason: None` for blocked jobs** whose withholding `status` names. Make `view` carry the same reason.
- **The strict checker's default unwind bound hid where a proof stopped.** For Commons Codec #455, the diagnostic named `Character.toUpperCase` as the first stop. The cause was an exhausted unwinding of a 65-iteration static initializer at the default bound of 32; at 96 the proof closed. Name an exhausted unwinding, with its loop and trip count, as the first stop, and offer a bound that covers a constant trip count.

## Acceptance

Each item gets the cheapest test that fails on today's code (unit before tool; stand-ins for remotes, the door, runners and builds), tagged in `lib/tests/costs.json`. Then replay these as jobs within the runner's budgets:
- **Landing:** a stand-in submission from a run workspace, followed by its publication, lands with no conflict, and a real disagreement on the same path is still refused.
- **Cost:** `loop.log` and the queue's records show per-turn costs for a continued Claude session and a Codex session. A stand-in parallel wave stops at its spend cap by real costs.
- **Door:** Gradle #39630 resolves with its own dependency verification on. gRPC #13083 resolves from r8's repository with `settings.gradle` untouched. If either stops, the first blocker is named, and it is not the door's `.sha1` rule or its layout.
- **Unreleased inputs:** Jackson Dataformats Binary #905 and Gradle #39630 reach readiness with their unreleased inputs rebuilt or pinned, or each names its first blocker beyond this brief's scope.
- **Receipts:** XTable #906's receipt is committed in its new form, and a caller of its inventories reads the same digests as before.
- **Smaller things:** a test run leaves no session for the next commit to sync. A stand-in `next` that lands queue code settles at once. `view` names a blocked job's reason. The Codec #455 diagnostic names the exhausted unwinding.

Never run a real promotion, push or upload a real log in a test.

## No setup phase

Queue this without a setup phase. The work is in this repository's tooling, and its replays reuse the setups, locks and receipts already on this machine, through jobs.
