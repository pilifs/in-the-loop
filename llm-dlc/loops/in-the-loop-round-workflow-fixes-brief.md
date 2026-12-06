---
queue.kind: product
queue.setup: none
---
# Fix what the first live delegated rounds broke

## Outcome

The concurrency library ran the first three live rounds of delegated proofs on 2026-12-05 and 2026-12-06. Round 1 came back with 0 reports of 3, and round 2 with 1 of 2. Round 3's Reactor member was refused before it ran. Almost none of those failures was a proof failure: they came from the queue, setup and the handoff around the proofs.

The plumbing cost hours more:
- finished phases sat unlanded for over an hour;
- a hold the user set did not stop the queue starting another brief;
- twice the turn went to a brief other than the one that could use a round's results;
- the queue's own records leaked the user's home path;
- two Codex runs for single cases were stopped by the provider's cybersecurity filter.

The watcher kept the user's order by hand, putting briefs in the dead-letter list to keep them out of turn. Concurrency transfer-10 and proof-follow-ups are held there. Transfer-10 waits for the library to finish, because it continues the finished library and its ten delegated cases would meet the same faults.

After this brief:
- a round fails only for reasons that belong to its cases;
- the queue keeps the order the user set without hand holds;
- a family's case proof runs continue one long proving session per client, instead of starting fresh.

Each fix is shown by replaying the failure on the records already on this machine.

## What happened, as replays

### Setup and handoff

1. **A setup landed before its record existed** (backlog #19, Jackson Core #1825). The setup run ended at 16:15 with its rebuild task job still out. The job passed a minute later, but the next `next` landed the setup (`setup-land`) instead of continuing it. The notes step then failed on an empty `## Setup record`, and the entry was dead-lettered. After the reboot the same case failed the same way again.
   - Continue a setup whose own jobs came back, as `continued: jobs-1` already does for a pin job.
   - **The narrowed worker view plays a part.** On 2026-12-06 Jackson's round 3 reassessment (`pr-jackson-core-1825-c56f36d76d7b`) reused the first assessment's setup request and its passing receipts. It still could not write its record: the view hides the comparison and routing file that the shared request names, so `jobs/setup.py check`, `record` and `judge` cannot load the request. The watcher wrote the record from the default checkout (`zwtxuluq`). Two fixes, proposed by that run: the comparison's own `setup.case` overrides the request's comparison path, or `worker_view` keeps a reused setup's comparison and routing file visible. Either way, a reused setup request loads from a later assessment's view. The first narrowed worker also reported a pipeline-status command hitting a read-only database.
   - **The parent should not have to repair setup.** Twice the parent brief recovered a setup fault itself: it rebuilt Jackson's record from three passing task receipts, and it rewrote Reactor's handoff (item 2). Recovery belongs in setup and the queue, so that every parent doesn't have to know how.
2. **Setup ignored the plan's exact runtime pins** (Reactor Core #3707, entry `pr-reactor-core-3707-140bd9117d4d-brief`).
   - **What the plan said:** its `plan.json` pins the caller runtime and the checker to JDK 21.0.13+9 (Eclipse Adoptium, exact).
   - **What setup did:** it built the caller runtime on JDK 8, which Reactor 3.4.x builds with, and never read the plan's pins.
   - **Where it surfaced:** only at domain-start, after the setup jobs had run. The handoff check refused with "observation: needs 21.0.13+9-LTS (exact), prepared 1.8.0_512 from Eclipse Adoptium".
   - **How the library worked around it:** a corrected handoff that builds on Java 8 and runs on the verified Java 21 tree.

   The fix:
   - setup takes the plan's runtime pins as inputs (the request carries them);
   - the handoff check runs when setup lands, so a mismatch goes back to setup while its jobs are fresh.

### Rounds and the dead-letter list

3. **An observed review could not be found** (kafka-owner--protocol-1, Kafka #24425). The member was refused because the review it was to observe "is not on the landed line as named, reported for this question". Kafka #24425 has published reviews on the line.
   - Find the reported review by what identifies it: the PR, both revisions and the assessment key, not a name.
   - When none matches, say what was looked for and what is there.
4. **A landing restarted a member of a sealed round and broke the next round's pin** (2026-12-06 07:15). The `next` that landed the library ran a dead-letter recheck. That recheck did three things:
   - it rewrote the handoff of Reactor's round 2 entry, in commit `yvqoooollqvs`, "Write the setup handoff of a blocked entry again";
   - it took that entry out of the dead-letter list;
   - it started the entry's domain run, although round 2 had sealed with the entry blocked. That run was stopped by the provider's filter four minutes later (item 9).

   The rewrite also changed the `handoff.json` that round 3's view had pinned. The view names `73cd4880d213`, and the landed line held `b243cd976e78`, so round 3's Reactor member was refused and Reactor lost its round 3 attempt.

   The fix:
   - a blocked member of a sealed round stays with that round's record, and a dead-letter recheck neither releases nor starts it;
   - a member is reassessed only through a new round;
   - a file a declared view pins is not rewritten while that view is out, so a new handoff takes a new path or version.

### Turn order and landing

5. **A hold did not hold** (2026-12-06 02:37). The user had set `holdAfter` on the concurrency library so that nothing new would start before a drive install. The queue judged the round stuck after 10 minutes, gave the turn to transfer-10's family, and started its setup in the same `next` that sealed the round. To give the turn back, the watcher had to put transfer-10 in the dead-letter list, which is meant for blocked work.
   - A hold a person sets stops the queue from starting anything new, in any family, until it is lifted.
   - Add a way to park a family until a named condition, such as an entry landing or a person's word, so that turn order changes without the dead-letter list. A parked entry can be moved; `move` refuses a dead-lettered entry today.
   - When the stuck-round switch moves the turn, it says so and names what it started.
6. **A drained round's turn went to another family** (2026-12-06 05:56). The `next` that sealed round 2 gave the turn to proof-follow-ups, because `familyPassLimit` is 3 and proof-follow-ups had been passed over four times. Yet the library was the only family that could act on the seal. Proof-follow-ups' generate phase ran out of the user's order, on Astra ultra.
   - Kafka, continuous, bau and pr-first-attempt were at 5 passes, and the storage and throughput briefs at 3. So every later switch could start one of them ahead of the user's order.
   - The watcher kept the order by hand: a `families next` ask before every sealing `next`, and a dead-letter hold on whatever started out of turn.

   The fix:
   - a drained round's turn goes back to its parent brief;
   - waiting behind a round of the active family does not count as being passed over;
   - a `families next` ask is honoured at a seal, not only when the active family cannot go on.
7. **A finished phase waited unlanded** (2026-12-05, twice). Jackson's generate ended at 15:08, and Kafka #24425's setup ended at 16:48 (status 0, no jobs needed). Each sat for over an hour, until someone looked. On 2026-12-06 the rounds view still read "last progress 04:14" after four phase landings.
   - Let a phase that ends wake the watcher.
   - Have `rounds` say "ended, not landed for N min".
   - Count phase landings as progress.

### Records

8. **Absolute home paths in what the queue writes** (backlog #18).
   - **Where:** blocker texts from `single_run.py` name files by absolute path, and `brief_queue.py` copies them into commit messages, `llm-dlc/loops/queue.jsonl` and round results.
   - **Commit messages:** the trace manifests copy commit bodies, so `check` raised an ERROR three times on 2026-12-05/06. Each fix was a history rewrite during a live run.
   - **Committed files:** the same path stands in 48 lines of `queue.jsonl` on `develop` (40 on `main`, since 2026-11-24) and in round 1's results, and `check` passes them.
   - **Setup records:** `jobs/setup.py record` writes the local mirror in its "Resolved from" line as a `file://` URL under the user's home (`.cache/in-the-loop/readiness-gates/s-full-mirror/`). Jackson's and Reactor's records have it, and `check` passes it.

   The fix:
   - the tools write repository-relative paths, or `~`;
   - a commit message with an absolute home path is refused before the commit exists, not at checkpoint time;
   - `check` treats a committed file and a commit body the same way.

   Don't rewrite what is already on `develop` or `main`: list it in the results for the user to decide.

### Provider filter stops

9. **A filter stop inside a round** (kafka-owner--callback-ownership-1 at 02:30, and Reactor's stale run at 07:19). Under the user's policy (VF-061) each case is recorded, held, and neither retried nor rerouted. The round's seal and the parent's restart should say this plainly, "held by policy after a provider filter stop", so that the parent replaces the position or works without it rather than reading it as a blocked case.
10. **Prevention for single-case runs.** Both of the night's stops were fresh Codex Astra sessions, 2 to 6 minutes into a single case's domain run.
    - **What they were reading:** an upstream concurrency fix in a git mirror, alongside bytecode-inspection or class-path extraction helpers (`verification/experiments/pr-intake-routing/inspect_bytecode.py`, `jobs/classpath.py`).
    - **The contrast:** the parent session did similar bytecode and concurrency work for hours with no stop.
    - **Two hypotheses, both unproven:**
      - **How a case is presented.** A case takes an upstream fix for a race, reads the fix's diff, inspects the shipped bytecode, and builds a witness that the unfixed parent release misbehaves. The project prompt also asks it to register `Remaining defect` claims. Together that reads like vulnerability research on a published fix, though the purpose is verification. In a fresh session, it is all the conversation holds within minutes.
      - **What the code is about.** Jackson Core #1825's two proof runs on 2026-12-06 were concurrency cases too, on Codex Astra max in fresh sessions. They read the fix in the mirror and used the bytecode helpers, and ran 274 and 254 steps (30 and 44 minutes) with no stop. Kafka #24425 stopped at 108 steps and 6 minutes, and Reactor #3707 at 49 steps and 2 minutes. What separates them is the subject. Kafka's case is share-session disconnect callbacks and ownership, and Reactor's is cleanup of a current connection: network connection and session lifecycle code. Jackson's is a buffer-recycler pool.
      - **The base rate:** 13 PR proof runs since 2026-11-27, and only these two were stopped. The concurrency library's own long session did similar work in three legs with no stop.

      Weigh both and decide what to build. Some measures are worth having under either hypothesis (raw output in files, inspection summarised), so build those whatever is decided. The model routing the user chose for concurrency transfer-10 and Reactor #4440 (Fable at xhigh) is separate from this item and stays.

    Check what a case run is given against VF-061's precautions: the brief-generation template, the domain prompt (`domain-prompt-project.md`), the assisted-assets instructions, and the hint files a parent writes for its members (such as `verification/experiments/concurrency-proof-library/round-1/kafka.md`). The checks:
    - name files, steps and assessments for what they prove, not for the inspection they do;
    - keep raw bytecode, `javap` listings, diffs and hex in files, referred to by path and digest, rather than printed into the conversation;
    - let the inspection helpers write their output to files and report a summary;
    - describe a parent-revision witness and a `Remaining defect` claim by the property each revision should have, not as reproducing or hunting a bug;
    - give a parent's hint-writing the same guidance, since a parent agent writes its members' hints freely.

    Show it with a test over the prompts and briefs these templates produce, for Kafka #24425 and Reactor #3707 as written. Never send the stopped cases' material to a model to test this: the policy allows no retry of the same material.
11. **A parent cannot choose its members' model** (2026-12-06). The user routed concurrency transfer-10's proofs to Fable at xhigh, to try avoiding the filter stops. The setting reaches only transfer-10's own run.
    - **Why it stops there:** a released round member becomes an entry with the pull-requests kind's defaults (generation on Codex Astra ultra, domain on Codex Astra max), and `families set` takes only `projectShare`.
    - **The workaround today:** the watcher runs `brief_queue.py set <member>-brief client=... model=... effort=...` by hand for each member, after its generate phase lands and before its domain starts. It works only because those come in separate `next` calls.
    - **Changing the kind's defaults instead** would move every PR case.

    The fix:
    - a parent brief, or its family, declares settings for its members' phases (client, model, effort, per phase), and a released member takes them over the kind's defaults;
    - a round's declaration may override them per position;
    - the member's resolved settings show in `rounds` and `list`;
    - a member is never started on settings other than those resolved, so a missed hand step cannot happen.
12. **Case proof runs should continue one long proving session** (the user, 2026-12-06: "That was my intention before"; VF-122).
    - **Today:** every case phase starts a fresh session. The dispatcher forces it, and a round's view is `fresh` unless it is a `fork`, which still starts a new session from another one's history.
    - **What worked:** most proof successes came from long-running sessions. The 20-PR study `java-pr-proof-transfer-20` ran in one Codex session (`c3caedf3`) without delegating, and the concurrency library's legs continue that same session.

    The user's intention:
    - all the proof (domain) runs of a family's cases go to one long proving session for each client: one Fable session for transfer-10's cases at minimum, and one Astra session likewise;
    - each case reaches that session as new work, messaged to it while it runs ("ready to prove this thing"), or as its next turn when idle;
    - the session decides how to handle the work it is given: order, batching, or saying it cannot take a case.

    Build it with item 11's member settings:
    - a phase's `session` may name a proving session (the parent's own, or one kept for proving), or say `family`, meaning one per client for the family's cases;
    - the dispatcher never runs two turns of one session at once, so work for a busy session waits in its inbox;
    - each case's work and outcome are recorded against the case as they are today, so a round's seal and receipts are unchanged;
    - a case that shares a session is labelled assisted, not independent. The user prefers advancing the product to evaluation rigour, so that label is enough.

    Say how a flag the provider puts on a shared session is handled. A flagged session cannot be continued (VF-046), so the session's other cases need a way on: for example a new proving session started from the case records, not from the flagged history. The no-reroute policy for the stopped case itself is unchanged.

## Acceptance

Each fix gets the cheapest test that fails on today's code, tagged in `lib/tests/costs.json`. Then replay these on this machine's records, read-only, against a stand-in queue where a step would start anything:
- Jackson #1825's setup is continued rather than landed, and its record is written without the parent's help.
- Reactor #3707's setup request carries the plan's JDK 21 pins, and a mismatched handoff is refused when setup lands, not at domain-start.
- kafka-owner--protocol-1 finds Kafka #24425's reported review.
- The 07:15 landing leaves Reactor's round 2 entry blocked and unstarted, and round 3's pinned handoff unchanged.
- The 02:37 sequence starts nothing while the hold is set, and a parked family resumes when its condition is met.
- The 05:56 seal gives the turn back to the library.
- A phase that ends is landed, or flagged, within minutes.
- No commit message, queue record, round result or setup record carries an absolute home path.
- Jackson's round 3 setup writes its record from its own narrowed view.
- A filter-stopped member is reported as held by policy in its round's seal.
- The generated case prompts, and a parent's hint guidance, follow the precautions in item 10.
- A stand-in parent with member settings for Fable releases a member whose generate and domain phases resolve to them, with no hand step.
- Two members of a stand-in family whose domain phases name one proving session are delivered to it as work in turn, with no fresh session started and no two turns at once. Each case keeps its own record.

Report what each replay showed.

## Ownership

- **Leave to their owners:**
  - VF-121's other cases (source grants, a person's self-committing commands, the trace trailer step racing a checkpoint, backlog #17) go to the next operations brief;
  - a job marked failed by a missing tool in its reporting step (backlog #20) goes there too;
  - the release writer's lock, retries and throughput go to `in-the-loop-promotion-log-throughput`;
  - storage goes to the two storage briefs.
- **Don't re-run the rounds' cases, and don't release transfer-10 or proof-follow-ups.** The watcher releases them in the user's order: transfer-10 after the library finishes, then proof-follow-ups.
- **Don't change the pull-requests kind's defaults:** other PR cases stay where they are.
- **Update `ARCHITECTURE.md` and `llm-dlc/specification.md`** (*Families and rounds*) wherever this changes what a hold, a park, a pass, a dead-letter recheck or a round's seal means.

## No setup phase

Queue this without a setup phase. The work is in this repository's queue, setup and run tooling, and its replays use the records already on this machine.
