# Make setup remember, build callers from what setup resolved, and keep held work from holding a run

## Outcome

The runs of 2026-12-02 and 2026-12-03 (`in-the-loop-pr-intake-routing`, `in-the-loop-vf097-lessons`, `verification-intake-fast-follow-10`) reached their results. But they repeated hand work, and lost time, in six places:
- settings that made a setup task ready were left in one case's record;
- callers were assembled by hand and missed classes setup had already resolved;
- waits held a finished run open;
- the runner ran older code than the jobs it was given;
- the queue kept generation entries for reviews already published;
- a long-continued session compacted mid-work.

After this brief, the product does each of these itself, records it where the next run reads it, and has a test that fails on today's code. Update `ARCHITECTURE.md`, `llm-dlc/specification.md`, `llm-dlc/operating-notes.md`, `jobs/README.md` and the `/run-setup` skill in the same commits. Update VF-097 (items 15, 17, 19 and 20) and the other findings you touch, item by item.

## Order and scope

This runs after `verification-intake-fast-follow-10` and before `guided-java-pr-calibration-10`, which is the first brief to benefit. Leave these out:
- VF-097 items 16 and 18, which are design decisions for the user: what a lock is when one tool can't be pinned, and whether an entry that only stamps a build may be set aside in binding. Write what each would take.
- VF-100's redaction policy changes.
- VF-101's remaining small items.
- Reusing segments between a session's snapshots.
- The monitor checker's signature support.

## 1. Setup that remembers (VF-097 item 15)

- **Settings that worked stay in one case's record.** 46 built per-repository build profiles (`jobs/profiles/`) for the next setup to start from and add to. 47's setup then fixed Caffeine #2010 with `-Plint=false -x downloadCaffeine` as judgment J14 in `verification/setups/verification-intake-fast-follow-10/setup-record.md`, not in `jobs/profiles/ben-manes/caffeine.json`. Spring Boot (buildSrc tests failing offline) and Micronaut Core (`:micronaut-<folder>` project names) have no profile at all, though both causes are facts about the repository. Micronaut's resolution needed a 16 GiB cap after failing at the default. Make a setting that readied a task go into its repository's profile, with its reason, revisions and judgment, in the same commit as the record. Have `setup.py record` flag any case-level setting that no profile holds. Let a profile carry what a task needs to run, memory included.
- **A build task that downloads by itself (item 15).** Caffeine's `downloadCaffeine` opens a Maven Central URL from the build's own JVM, outside dependency resolution, so no door can serve it. A profile can state flags and environment, but it can't lay a pinned file where a task expects it. Add prepared files to readiness: fetched by checksum from the sources the machine allows, then laid at a stated path or served on loopback. The task then runs instead of being skipped, and skipping stays a recorded alternative.

## 2. Callers built from what setup resolved

- **Class paths written by hand miss what setup already had.** In 44, all six of Tika's caller observations threw `NoClassDefFoundError`: the class path the run wrote left out a dependency of the MIME registry reader, though its exact JAR was in the sealed readiness bundle. In 47, Caffeine's setup kept the changed JCache JAR but not its sibling core JAR, and the run had to ask setup again mid-run to tell the two runtime configurations apart.
- Take a caller's runtime class path from the readiness receipt's resolved runtime scope, for the module and the sibling modules it needs at the same revision. An extra JAR is declared and recorded as the exception. When a brief names a runtime observation, have setup keep the runtime closure of each changed module, not only the changed JAR.

## 3. Held work is visible and doesn't hold a run (VF-097 items 17 and 19)

- **Waits on jobs held by design.** In 46, after the agent had declared the brief done, two background `pipeline.py wait --batch … --timeout 7000` calls held its cycle open. Their batches held jobs that "stay queued by design": withheld landed-tests jobs, and a job that needed the run's line landed. `single_run.py unhang --dry-run` found nothing, and the watcher ended the waits by hand with SIGTERM. Make `wait --batch` return when every job left in it is held (readiness withheld, a newer runner needed, waiting on landing), naming the reason for each. Have `unhang` recognize a batch wait over held jobs.
- **A job the runner can't read (item 17).** A job naming a field the runner's line didn't know (`resources.disk`) stayed `queued` with no reason in `view`, and `resubmit` had no way to drop the field. Have `view` and `status` say why such a job isn't admitted, and give `resubmit` a way to drop a field.
- **Item 19.** `wait --batch` returned "settled: 1 finished" at once for a row whose job had been asked for again and was still queued. Reproduce it and fix it.

## 4. A run's line and the long-lived runner (VF-097 items 17 and 20)

- The runner at work runs the watcher's line, the one before the run's. So 46's new job field was unknown to it, and its disk floor measured nothing until 46 landed. Since 45, the uploader records its code and hands over after a landing; the runner does neither. Have the runner record its code version. Have a job state the job format it needs. Make `view` and `status` name a mismatch. Have the runner hand over to the landed code between admissions, as the uploader does.

## 5. The queue around the Proof Workflow

- **Generation entries for reviews already published.** 44's `prove` calls left three entries (`pr-tika-3543-5accb438a674`, `pr-tika-3543-51f1643fc7a5`, `pr-lucene-16982-da3f03d2e39e`). Their reviews the run had already published (`review.json` state "reported"). When the queue reaches them, each would start a generation run that repeats that work. Make a `prove` from inside a run record the run as the entry's generator, or mark the entry reported when its review lands, so the queue never generates it again. If the rule settles the three existing entries, say so. If not, list them for the user: removing them is the user's.
- **Reconcile work that 47 finishes before the watcher reaches it.** Its ten-URL submission is intentional. The same PR can also have several assessments on the same pins. Match a queued entry to a landed `review.json` in state `reported` by canonical PR URL, parent SHA, landed SHA and assessment key (including the original, with no key). Check the watcher's landed line before dispatch through either queue mode. A review present only in the run workspace is still awaiting landing. Preserve the batch positions, first attempts and receipts. A reported review may still contain open proof obligations.
- At handoff, list the entries from 44 and 47 by name and assessment. Identify the landed report for each completed entry and the next step or blocker for each outstanding one. Check 47's JUnit #6307 original alongside its `documentation-1` source disposition, and its Caffeine `original-core-1`, Micronaut `processor-path-1` and Codec `strict-hex-1` reassessments against their own reports. The watcher can repeat this check for 49 at its scheduled hold. Leave manual removal and resumption to the user.
- **A handover recorded into a conflict.** When 44's landing failed with a conflict, `brief_queue.py next` still recorded its handover commit into the conflicted merge (`osmnwwrl`). Make `next` refuse to record anything while the line has an unresolved conflict, and say so.

## 6. Long-continued sessions

- Fable session `2dca147d` was continued across three briefs, then compacted mid-cycle at 585,691 tokens (06:27Z on 2026-12-03), with nothing committed since the cycle began. At a handover, when the session to continue is near its compaction point, compact it there rather than mid-cycle. Alternatively, say so and start a new session under a queue setting.

## Acceptance

Each item gets the cheapest test that fails on today's code (unit before tool; stand-ins for builds, remotes and runners), tagged in `lib/tests/costs.json`. Then replay these as jobs within the runner's budgets:
- **Caffeine:** a setup of a Caffeine PR starts from its profile with no flag set by hand, and `downloadCaffeine` runs against the prepared file.
- **Spring Boot and Micronaut:** their profiles hold what 47's setup found. A stand-in setup that needs a setting no profile holds is flagged by `setup.py record`.
- **Callers:** Tika #3543's observation and Caffeine #2010's two runtime configurations get their class paths from receipts, with no JAR listed by hand.
- **Held work:** for a batch with a withheld job and a job naming a field its runner doesn't know, `wait --batch` returns at once with both reasons, and `unhang` recognizes a stuck batch wait. Item 19 is reproduced and fixed.
- **Runner version:** a stand-in runner on an older line names the format mismatch and hands over after a landing.
- **Queue:** a `prove` from a run's workspace leaves no generation entry for a review the run publishes. `next` refuses on a conflicted line.

- **Queue reconciliation replay.** Start with an existing queued original and a named reassessment on the same PR and pins. Publish the original in a run workspace, then land it. Show that the watcher starts zero sessions for that original after landing, that the unfinished reassessment remains eligible, and that a second check makes no further change. Exercise the reverse case too, where only the named assessment has reported. Use a stand-in dispatcher with the queue free to start work for these checks. Repeat with the queue held and verify that reconciliation starts nothing and preserves the hold.

Never run a real promotion, push or upload a real log in a test.

## No setup phase

Queue this without a setup phase. The work is in this repository's tooling. Its replays reuse the inputs, locks and receipts of the setups already on this machine, and its only new outside fetch is the prepared file for `downloadCaffeine`, by checksum from an allowed source.
