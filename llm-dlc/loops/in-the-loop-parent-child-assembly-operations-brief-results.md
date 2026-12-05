# Let a product brief delegate a round of proofs and evaluate what comes back: results

The brief is [`in-the-loop-parent-child-assembly-operations-brief.md`](in-the-loop-parent-child-assembly-operations-brief.md). One agent worked on it on 2026-12-05 in the workspace `in-the-loop-foundation-domain-streams`, on `klpuollq` (`3491ea21`, `develop` after the formal-verification-opportunities run landed). It had no setup phase and submitted no verification job. The finding that records it is [`VF-NEW-parent-child-rounds`](../../verification/findings.md), numbered when this lands.

## Stopping point

The brief ships "when a single product queue entry can delegate, release capacity, receive a complete round once, make a product change, reassess, and conclude under the one-family policy", with increments 1 to 3 and 5 shipping even if increment 4 stays blocked.

**Reached on 2026-12-05, on stand-ins, with one thing said plainly: nothing here has run live.** No model session, no job and no spend was started for it, as the brief asks, and the queue's own code runs in the default checkout only after this line is landed. Every count under *Simulated* is of made-up cases worked by stand-in runs through the queue's real `next`; every count under *Observed* is read from this machine's real records and changes none of them. Increment 4 is built in part and not blocked: what it enforces, what it only detects and what it leaves open are in *What a worker may see*.

- one product entry delegates two rounds, holds no session and no slot while each is out, is started again once for each seal in its own session, and stops (*Simulated*, 1);
- the queue works one family at a time, with business as usual and a second brief waiting their turn by the queue's order (2);
- two disjoint siblings run together, a second writer of one resource waits, and a stale declared write holds its landing whole (3);
- what a worker under a declared view could see is enforced in its checkout and reported from its logs (4);
- Kafka's queued brief delegates instead of asking for five requeues, and its plan as committed is five rounds of 6, 6, 6, 12 and 12 (5).

## What was built

**1. Families** ([`families.py`](../tools/families.py)). Every entry belongs to a family: a brief is its own, a standalone pull request is `bau`, a delegated case inherits its parent's, and a family may be named for a brief before it begins. One family is active. Its turn ends when it is drained after its round's last landing (for `bau`: the entries queued when the turn began, or `bauQuantum` of them), and the next turn goes to the ready family that stands first in the queue's order; a family passed over `familyPassLimit` times goes first. A family that waits for a person, the budget or a stalled prerequisite gives its turn up early. A word for a run of a parked family is refused as stale. A brief's exclusive span keeps other briefs from a turn between two of its rounds. `brief_queue.py families` says who is active and why each other family waits.

**2. The runner's family gate** ([`jobs/family_gate.py`](../../jobs/family_gate.py), `jobs/pipeline.py`). The queue writes the gate beside the drain mark; a queued job labelled with a parked family is left waiting with the reason, and a job with no family is never held. A worker's scope carries its family, so its jobs carry the label.

**3. Rounds** ([`rounds.py`](../tools/rounds.py), [`round_handoff.py`](../tools/round_handoff.py)). `brief_queue.py delegate FILE` stages a declaration for the parent's own run. The third handoff word, `await-round` (`single_run.py answer` or `handoff`), and the landed declaration release it. Each membership gets its queue entry and an immutable record; the round's one results receipt is written when every member has a landed report or a recorded disposition; the brief is then started again, once for that seal, in its own run and session, or in a fresh session with the change recorded when the session is gone. A release, a seal or a return that is cut off is finished by the next `next` and done once. An observed review runs nothing; a question reported already, mismatched pins and a changed sealed plan are refused with what differs; a blocked, refused or budget-stopped member returns with its reason and stays in the denominator.

**4. Safe parallel work.** A position may wait for others (`after`) and declare what it writes beyond its case (`writes`). The dispatcher admits one writer at a time for an overlapping scope and goes on to every compatible entry behind the one that waits. At the landing, the `declared` row of `PHASE_RULES` admits a declared file only when the line has not changed it since the phase began.

**5. Views** ([`worker_view.py`](../tools/worker_view.py)): see *What a worker may see*.

**6. Kafka's handoff.** The queued copy of [`apache-kafka-30-pr-project-affinity-brief.md`](apache-kafka-30-pr-project-affinity-brief.md) now delegates: its hand requeues, its hand-made second arm and its own isolation-building work are gone, and it says how to declare a round, what comes back, how two arms are two views, and how to seal its scoring notes. Its plan is data beside it, [`rounds/apache-kafka-30-pr-project-affinity/forecast.json`](rounds/apache-kafka-30-pr-project-affinity/forecast.json), with round 1 as an example declaration. **The analysis copy under `~/code/scripts/analysis/` is the user's and is unchanged.**

**7. History, read as a family.** `brief_queue.py rounds project --batch ID` and `rounds project PARENT` read an older batch or brief as a family would hold it and write nothing.

## Simulated: the stand-in evidence

All in process or in throwaway repositories. `python3 lib/tools/test_costs.py run --changed` passed before each commit.

| Increment | Test file | What it shows |
|---|---|---|
| 1 | `llm-dlc/tools/test_round_handoff.py`, `WhoAPieceOfWorkIsFor` (6) | default families and who assigned one; a conflicting assignment refused; a repeated declaration; a changed sealed plan refused with the slot and field that differ; two arms with their own entries, folders and workspaces; mismatched pins and an already reported question refused and kept in the denominator; an observed review with one execution counted once across two families; status with family, round, positions and what may be done next |
| 2 | `ABriefDelegatesTwoRoundsAndConcludes` (3), `RestartsAndRecovery` (4), `ARoundThatDoesNotComeBackWhole` (4) | generate, setup, domain and landing for each case of two rounds, the brief returned to after each, a final stop; the queue cut off after the parent landed, after the last case reported, after the receipt was written, and between the return and its record: each finished by the next call, once; the saved session gone: a fresh session, recorded; a blocked case returned with its blocker; an abandoned round; a budget stop under `seal`, with the evaluator waiting for the budget |
| 3 | `OneFamilyAtATime` (8), `WithMoreThanOneProductAgent` (1), `WhatASiblingMayWrite` (2); `jobs/test_family_gate.py` (4); `test_phase_outputs.py` (2 new) | never two families or two briefs at work; the next turn by the queue's order; `move` changes it; a `bau` turn bounded by its cohort or quantum; early park and return; the exclusive span; a parked family's job left waiting by a real runner and started when the family is active; two disjoint siblings at once, a same-resource writer held, a third progressing; a stale declared write refused whole; two siblings' test-cost observations in one projection |
| 4 | `llm-dlc/tools/test_worker_view.py` (8), `test_phase_outputs.py` (1 new) | a real jj workspace made to hold only a blind and an assisted view, with planted lines unreachable by a search of it and the worker's own files still committed; a real `single_run.py generate` to its landing under a view; a sealed note as a digest until its round's seal; each detected route reported for the arm that took it; a clean pair; an unread log and an unnarrowed checkout as exposures; an unavailable asset and a fork with no fallback refused before generation |
| 5 | `KafkasCampaignOnStandIns` (2), `HistoryReadAsAFamily` (2) | below |

**The Kafka plan, as committed** (`python3 llm-dlc/tools/rounds.py forecast llm-dlc/loops/rounds/apache-kafka-30-pr-project-affinity/forecast.json`, which starts nothing): five rounds of **6, 6, 6, 12 and 12** memberships, **30** unique comparisons, **42** first-attempt memberships, 12 paired comparisons, **six** evaluator phases and **five** automatic handoffs. The test checks every row of the brief's six tables against it.

**The same plan worked by stand-ins** (42 made-up cases, 126 stand-in phases, in one process): five receipts with denominators 6, 6, 6, 12 and 12, all reported; 42 membership records; rounds 4 and 5 with six clean pairs each under a blind and an assisted view; the brief at work six times in one session, with five `await-round` handoffs and five seals, never beside a case and never beside another family; a final stop.

**Matched cost totals of that stand-in campaign** (made-up prices: $0.25 a case phase, $2.00 an evaluator phase):

| Source | Cases | Evaluator | Total |
|---|---:|---:|---:|
| The five round receipts, added up | $31.50 | (not theirs) | |
| `families costs`: 126 case executions and the brief's run | $31.50 | $12.00 | $43.50 |
| The cents the stand-in runs reported | | | $43.50 |

Each execution is counted once by its run, and an observed review adds a reference and no execution.

## Observed: this machine's history, read and not changed

`brief_queue.py rounds project`, run on 2026-12-05 against the default checkout's queue. The queue's file was not written (its modification time is from before the reads).

| What | Positions | Outcome | Executions of the line | Cost on record |
|---|---:|---|---:|---|
| Batch `ad6115c7…` (the twelve first attempts of `java-pr-proof-transfer-20`) | 12 | 9 reported, 3 withdrawn (Spring #37234, jsoup #2595, Resilience4j #2510) | 30 | $274.25 reported by 177 turns |
| `java-pr-proof-transfer-20`, what its own run submitted | 8 | 6 references to reviews that were landed, 2 entries still queued (Commons Lang #1519, Reactor #4440) | 0 | its own runs: $109.30, 21 turns |
| `pr-consumer-evidence`, what its own run submitted | 2 | 2 references | 0 | its own run: $52.17, 3 turns |
| Entry 49, `guided-java-pr-calibration-10` | 10 | 10 references: its run published each review itself | 0 | its own runs: $15.07 estimated, 8 turns, one run with no cost on record |
| Entry 47, `verification-intake-fast-follow-10` | 0 on record | the queue holds no entry that names its run as submitter | 0 | its own runs: $12.61 estimated, 7 turns |
| Entry 46, `in-the-loop-vf097-lessons` | 0 on record | the same | 0 | its own run: $26.78 estimated, 1 turn |

The batch stays held (`dead-letter-holds.json`), its three withdrawn first attempts stay withdrawn, and nothing of it was reopened, rerun or relanded. For every one of these the projection lists what a round would have recorded and history did not: no declared view (each worker ran from the line as it stood, so by today's names these are ordinary, exposed attempts), no membership record, and no seal. Entries 46 and 47 predate the record that names a submitting run, so their submissions cannot be read back from the queue: that is said, not guessed. The entry numbers are the live queue's on 2026-12-05.

## What a worker may see: what is enforced, what is detected, what is open

The brief asks to say which was built. For a member under a declared view (`blind`, `assisted-assets`):

- **Enforced before generation.** Its comparison names exactly its view's hints and no earlier report. Its checkout holds only its view: the workspace is made sparse by `single_run.py start`, so the project's other cases and shared files (unless at the snapshot or listed as assets), the other arm of its pull request, the parent's round records and brief copies, and its siblings' phase files are not on its disk; the earlier-work lookup and any search read that checkout. Every phase starts a session of its own. A view whose asset is not on the line with the named digest refuses its member.
- **Evaluator-only material: sealed, which is the first of the brief's two options.** `worker_view.py seal` keeps a note's text off every commit and puts its digest on the line; the queue publishes the text in the commit that seals the round. This covers what the evaluator seals. It does not cover the brief itself, a round's declaration (its positions and decision) or the published reviews, which are on pushed commits as before.
- **Detected after the fact, not closed:** the repository's history, the other checkouts on the machine, a fetch of this repository's pages, and other sessions' logs. The receipt lists a hidden path or another session's id that a member's session named in a command, a read or a fetch, any line of 60 characters or more of a hidden document or a sealed note in its log, and a log that could not be read.
- **Not built:** a file-system and network boundary around a worker's session, and a member started as a fork of a named session (it takes its view's fallback). Both are under *What is not built yet* in `ARCHITECTURE.md`.

**Remaining exposure for Kafka.** Its transfer arms are therefore *enforced in the checkout and at submission, detected elsewhere*. A pair whose receipt shows an exposure is reported as assisted or unpaired and stays in the denominator. Two exposures are not detectable by these means and are named here: a worker that reads this brief's text from the user's analysis copy outside the repository is caught only by the brief's own lines appearing in its log, and a worker that reasons from what its model already knows of a merged upstream change is not caught at all. Children run under the tools of the line they are admitted on; a position whose arms ran under different tool revisions is reported as not a pair, and pinning a round's children to one revision is not built.

## What is left, and for whom

- **The first live round.** Nothing here has run with a real client. The watcher's first `await-round` should be a small round, read with `brief_queue.py rounds` and `families` at each step. The sparse checkout is proven with a real `single_run.py generate` in a throwaway repository, not with a real case's setup and domain phases: if a phase needs a file its view hides, the phase will say so, and the fix is the view or `worker_view.hidden`.
- **The user's analysis copy of the Kafka brief** differs from the queued copy now. It is theirs to update.
- **`CLAUDE.md`** names none of this. A line for it is proposed in the finding; the file is the user's.
- **Unbuilt, by decision of scope:** pinned tool revisions for a round's children; cases at work beside their evaluating brief; a product brief as a delegated member; a sandbox around a worker.
