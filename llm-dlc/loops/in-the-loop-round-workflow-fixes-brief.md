---
queue.kind: product
queue.setup: none
---
# Fix what the first live delegated round broke

## Outcome

The first live round of delegated proofs (the concurrency library's round 1, 2026-12-05 to 2026-12-06) came back with 0 reports of 3. None of its failures was a proof failure. The plumbing around it also cost hours that day: a finished phase sat unlanded for over an hour, twice; a hold the user set did not stop the queue starting another brief; and the queue's own commits leaked the user's home path three times, each fixed by rewriting history during a live run.

After this brief, a round fails only for reasons that belong to its cases. Concurrency transfer-10 is held until this lands: its ten delegated cases would meet the same faults. Each fix is shown by replaying the day's own failure on the records already on this machine.

## What happened, as replays

1. **A setup landed before its record existed** (backlog #19, Jackson Core #1825). The setup run ended at 16:15 with its rebuild task job still out. The job passed a minute later, but the next `next` landed the setup (`setup-land`) instead of continuing it. The notes step then failed on an empty `## Setup record`, and the entry was dead-lettered. After the reboot the same case failed the same way again, and the concurrency library recovered the record by hand from three passing task receipts.
   - Continue a setup whose own jobs came back, as `continued: jobs-1` already does for a pin job.
   - Check whether the narrowed worker view played a part. The first narrowed worker reported a pipeline-status command hitting a read-only database. If `jobs/setup.py record` cannot run under the view, the view must give it what it needs.
2. **An observed review could not be found** (kafka-owner--protocol-1, Kafka #24425). The member was refused because the review it was to observe "is not on the landed line as named, reported for this question". Kafka #24425 has published reviews on the line. Find the reported review by what identifies it (the PR, both revisions and the assessment key), not by a name. When none matches, say what was looked for and what is there.
3. **The queue wrote absolute home paths into what it commits** (backlog #18; three times on 2026-12-05/06). Blocker texts from `single_run.py` name files by absolute path. `brief_queue.py` quotes them in commit messages, and the trace manifests copy commit bodies. `check` raised an ERROR each time, and each fix was a history rewrite during a live run.
   - Have the tools write repository-relative paths, or `~`.
   - Refuse an absolute home path in a commit message before the commit exists, not at checkpoint time.
4. **A finished phase waited unlanded** (2026-12-05, twice). Jackson's generate ended at 15:08 and Kafka #24425's setup ended at 16:48 (status 0, no jobs needed). Each sat for over an hour, until someone looked. The rounds view still read "last progress 14:42" after phases had landed.
   - Let a phase that ends wake the watcher.
   - Have `rounds` say "ended, not landed for N min".
   - Count phase landings as progress.
5. **A hold did not hold** (2026-12-06 02:37). The user had set `holdAfter` on the concurrency library so that nothing new would start before a drive install. The queue judged the round stuck after 10 minutes, gave the turn to transfer-10's family, and started its setup in the same `next` that sealed the round. To give the turn back, the watcher had to put transfer-10 on the dead-letter list, which is meant for blocked work.
   - A hold a person sets stops the queue from starting anything new, in any family, until it is lifted.
   - Add a way to park a family until a named condition (an entry landing, a person's word), so that turn order is changed without the dead-letter list.
   - When the stuck-round switch moves the turn, it says so and names what it started.
6. **A filter stop inside a round** (kafka-owner--callback-ownership-1, 2026-12-06 02:30). Per the user's policy (VF-061) the case is recorded, held, and neither retried nor rerouted. Make the round's seal and the parent's restart say this plainly ("held by policy after a provider filter stop"), so the parent brief replaces the position or works without it, rather than reading it as a blocked case.

## Acceptance

Each fix gets the cheapest test that fails on today's code, tagged in `lib/tests/costs.json`. Then replay, read-only, on this machine's records:
- Jackson #1825's setup is continued rather than landed, and its record is written.
- kafka-owner--protocol-1 finds Kafka #24425's reported review.
- No commit message or manifest written by the queue carries an absolute home path.
- A phase that ends is landed, or flagged, within minutes.
- The 02:37 sequence, replayed against a stand-in queue, starts nothing while the hold is set.
- A parked family resumes when its condition is met.

Report what each replay showed.

## Ownership

- **Leave to their owners:**
  - VF-121's other cases (source grants, a person's self-committing commands, the trace trailer step racing a checkpoint, backlog #17) go to the next operations brief;
  - the release writer's lock, retries and throughput go to `in-the-loop-promotion-log-throughput`;
  - storage goes to the two storage briefs.
- **Don't re-run round 1's cases,** and don't release transfer-10. The watcher releases it once this lands.
- **Update `ARCHITECTURE.md` and `llm-dlc/specification.md`** (*Families and rounds*) wherever what a hold, a park or a round's seal means changes.

## No setup phase

Queue this without a setup phase. The work is in this repository's queue and run tooling, and its replays use the records already on this machine.
