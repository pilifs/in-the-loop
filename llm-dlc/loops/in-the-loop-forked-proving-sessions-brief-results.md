> **Retired (2026-12-22, changes `lkvtvkxt` and `zqpnmsmw`):** this page names `brief_queue.py families`, `fork_record.py`, `proof_line.py`, `proving.py` and 2 more, which are no longer in the repository. See [`llm-dlc/retired.md#families-and-rounds`](../retired.md#families-and-rounds) and [`llm-dlc/retired.md#assembly-line`](../retired.md#assembly-line) for what replaced them and the last commit that has them.

# Start a family's proving session as a compacted fork of its parent: results

The brief is [`in-the-loop-forked-proving-sessions-brief.md`](in-the-loop-forked-proving-sessions-brief.md). One agent worked on it on 2026-12-06 in the workspace `in-the-loop-foundation-domain-streams`, on `ozwnknqz` ("Ask for the next turn for the family in-the-loop-forked-proving-sessions", the line's tip then), with three workers of its own in side workspaces (the clients' fork and compaction; views that narrow only when asked; the record of past forks) and the queue's part done in the main one. It is the queue's entry `in-the-loop-forked-proving-sessions`; the watcher lands it.

## Stopping point

The brief's outcome: a family's proving session "starts as a **fork of the parent brief's own session, compacted before its first case**, instead of a fresh session that knows nothing. The fork is disposable: it is thrown away at the end of its life, and the parent session, which is never written to by a case, is what persists."

**All eight items are built and tested on stand-in `claude` and `codex` executables, the replay was run read-only, and nothing has run live.** No model was called, no session, job or spend was started, no family's settings were changed, no parked or dead-lettered entry was released, and the Kafka 30-PR brief was not touched. Forking is off everywhere until a family's settings say `members.domain.session=parent-fork`: the default stays `fresh`, and a case that is not in a family proving session runs as before. What the stand-ins could not show is under *Not verified*, and the first live fork is the watcher's to read closely.

**The line.** Three commits on `ozwnknqz`:

| Change | What it holds |
|---|---|
| `vzwmmonkwtkr` | The clients: a Codex fork (`agent_client.py fork`), `--compact-first` for a fork on both clients, what a copy is still owed kept in the run's record |
| `wlzqvvwtpwuw` | The queue (`parent-fork`, the life, flags, the fork over a narrowing view), views that narrow only when asked, the record of past forks with the library's seeded record, `families forks`, and the pages |
| this page's commit | This page and the finding |

The whole change passed `python3 lib/tools/test_costs.py run --changed` once, before it was committed in these slices (67 of 67 test files); the slices were not each run alone. Every commit's `check` reported 0 errors and the three warnings it reported before this run (three sources that wait for a person's answer). What is left is in [VF-124](../../verification/findings.md).

## What each family resolves to

Read from the live queue's file and this machine's run records on 2026-12-06, by `brief_queue.py families forks` run from this line against the default checkout, read-only (`brief_queue.read`, `fork_view`, `single_run.fork_source`, `agent_client`'s binding): no model call, nothing written. On the live queue forking is off for every family (`members.domain.session=fresh`), there is no proving session, no flagged session and no entry held by policy; the columns say what `parent-fork` would resolve to as the settings stand.

| Parent brief | Client, model, effort | Its session | What the first case of a round would fork |
|---|---|---|---|
| `in-the-loop-concurrency-proof-library` | Codex, `gpt-6.2-astra`, max | `c3caedf3-7925-4cdf-aaa2-f3c5885dabb1`, Codex thread `01a20c2d-af08-7933-a0ff-b6cdac9c99e4`, bound in `~/code/in-the-loop-foundation-domain-streams` | **that session's thread**: the copy is a new thread bound to the proving session `in-the-loop-concurrency-proof-library/codex`, compacted before its first text |
| `in-the-loop-lean-live-hardening-5` | Codex, `gpt-6.2-astra`, max | none yet; its first domain leg will run in `c3caedf3` (`session=c3caedf3…`) | `c3caedf3`, once the brief has run a leg in it |
| `apache-kafka-30-pr-project-affinity` | Codex, `gpt-6.2-astra`, max | none yet; `c3caedf3` by `session=previous` | `c3caedf3`, once it has run a leg. Not set and not changed here: its rounds 4 and 5 wait for the user's decision |
| `proof-follow-ups` | Codex, `gpt-6.2-astra`, max | none yet; `c3caedf3` by `session=previous` | `c3caedf3`, once it has run a leg |
| `in-the-loop-concurrency-transfer-10` | Claude Code, `claude-fable-5-2`, xhigh | none yet; `2dca147d-9441-4ae8-ae79-418de6a68614` by its session setting | `2dca147d`, once it has run a leg: Fable xhigh forks. Its Opus setup is as it was |
| `pr-first-attempt-evidence` | Claude Code, `claude-fable-5-2`, high | none yet; `2dca147d` by `session=previous` | `2dca147d`, once it has run a leg |
| `in-the-loop-continuous-merged-pr-verific` | Claude Code, `claude-fable-5-2`, high | none yet; `2dca147d` by its session setting | `2dca147d`, once it has run a leg |
| `in-the-loop-forked-proving-sessions` (this brief) | Claude Code, `claude-fable-5-2`, high | `2dca147d-9441-4ae8-ae79-418de6a68614`, whose transcript is found for the checkout `~/code/in-the-loop-foundation-domain-streams` | **that session**, the Fable family the brief asks the replay for: a case of it would fork `2dca147d` |

Four more briefs on the queue would follow the same Fable session (`in-the-loop-proof-storage-current-drive`, `in-the-loop-proof-storage-two-drives`, `in-the-loop-promotion-log-throughput` at high, `in-the-loop-lean-kernel-check` at xhigh); none delegates rounds today.

Three things a reader of the table should know:

- **`proof-follow-ups` is an Astra parent.** The brief lists it among the Fable parents; the queue has it on Codex `gpt-6.2-astra` at max, continuing `c3caedf3`. The user confirmed on 2026-12-06 that the queue is right and the brief's list was wrong, so it is reported with the Astra parents and nothing was changed.
- **"None yet" is not a fallback in practice.** A brief delegates its first round from its own first domain leg, so by the time a case starts the brief has the session the table names. A case that did start before any leg of its brief starts fresh, and its record says so.
- **A family's cases take the parent's model and effort** unless the family sets them, so the Fable families above fork at high and transfer-10 and the Lean kernel check at xhigh.

## What the acceptance tests show

The brief's twelve bullets, in its order. Every test runs on stand-in executables in made-up repositories; "the queue" is the real `brief_queue.step` and the real dispatcher with the client's start stood in.

| # | Acceptance | Where it is shown |
|---|---|---|
| 1 | The first turn forks the parent and compacts the copy before the first text, in that order, for each client | `test_single_run.py`: a Claude Code run copies the parent's transcript, compacts the copy and only then sends its first text; a Codex run sends `thread/fork`, then `thread/compact/start` on the new thread in the same connection, then the first `exec resume`. `test_agent_client.Forking` for the Codex request and its answers; `test_forked_proving.TheFirstTurnForksTheParent` for the queue asking for exactly that start (`--fork PARENT --compact-first`) |
| 2 | The parent's transcript or thread and its binding are byte-identical afterwards | The same tests hash the parent's transcript, the parent's thread log and the parent's binding file before and after. The stand-in's fork writes a log of the shape Codex 0.174 writes (a `history_base` that points into the parent's log, none of its lines), so the comparison is not true by construction |
| 3 | A second case of the round continues the fork | `TheFirstTurnForksTheParent`: the second case's start names the fork's session and no fork, it waits until the first case's turn has ended, and it gets the turn text, not the first text |
| 4 | The next round forks afresh under `round` and continues under `brief` | `test_forked_proving.TheForksLife`: under `round` the fork is closed at the seal and round 2's first case forks the brief's session as it then is; under `brief` round 2 continues the one fork, which is closed when the brief ends. Each case's receipt row carries the life it ran under (`forkLife`) and the session it ran in (`effective.fork`) |
| 5 | With forking on, a case runs on the parent's client, and a member setting naming another client is refused at `families set` | `TheFirstTurnForksTheParent` (client, and model and effort unless the family sets them) and `AnotherClientIsRefusedWhileForkingIsOn`: `families set` refuses the client in either order of the two settings and says why; a round's declaration that names another client for a forked member is refused before anything is submitted |
| 6 | A parent with no session yet, or a flagged parent, falls back to a fresh session with a recorded reason | `WhenThereIsNothingToFork`: each starts fresh, and the reason is in the run's record, the proving session's row and the case's receipt. Also there: a session no copy can be made of on this machine, and a brief that changed its client since the round was released (the case is blocked, nothing starts cold) |
| 7 | A fork case under a declared narrowed view runs in the full checkout and its receipt says so | `AForkCaseAndItsView`: the start is given nothing to hide, the entry keeps its declared view with `notApplied`, the receipt row says `checkout: whole` with the reason and `forkOf` the parent's session, and the view's hint files and previous report are in the case's comparison as paths in the whole checkout |
| 8 | For a stand-in fork with two case turns: the record's facts are filled from the records, the fork's story is appended at each turn's end, and the parent's curation step runs at the round's return | `test_fork_record.AForkWithTwoCaseTurns` on the record itself, and `test_forked_proving.TheRecordOfTheFamilysForks` through the queue: each landing writes the turn's facts and takes the story the fork left in its case folder, and the brief's restart text after the seal tells it to curate, with the command that marks it done |
| 9 | The next fork's first text names the record, and for a new brief the earlier briefs' records of the same parent session | `test_fork_record.WhatAForkIsTold` and `TheFirstTurnForksTheParent`: the first text names the family's record, says the three things, says which checkout is the fork's own and that the brief's is not to be edited; the first fork of a new brief is given the records of the briefs its parent session served before |
| 10 | A question fork of a past fork session runs on the same client, leaves the past session byte-identical, is refused for a flagged session, and is recorded in the entry | `test_fork_record.Questions`, `QuestionsAfterTheReview`, `AFlaggedSession`: for each client; the past transcript or thread log is hashed before and after; the question and the gist of its answer are a row of the asked session's entry and a turn of the asking case's run |
| 11 | The seeded record of the concurrency library's rounds 1–3, built read-only, names each case's session and outcome | `test_fork_record.TheSeed` on made-up records and `TheLibrarysRecord` on the committed ones: [`forks/in-the-loop-concurrency-proof-library.md`](forks/in-the-loop-concurrency-proof-library.md) is what `fork_record.py seed` gives from the line's records, names the four sessions the rounds' cases ran in (two flagged by the provider, with their mark and nothing of their content) and the three cases that never had one |
| 12 | Views: a case under `assisted-assets` that does not ask to narrow runs in the whole checkout with its hints and previous report recorded; a view that asks still narrows; a member under a view that does not narrow may join a proving session; a new declaration with the `fork` mode is refused; the sealed receipts of rounds 1–3 still read | `test_worker_view.AViewNarrowsOnlyWhenItAsksTo` (twelve tests, one of them reading the three committed receipts as they were sealed, one holding every declaration on the line to its plan digest), `test_round_handoff.py` for the shared session, and the existing narrowing tests, which now ask with `narrow: true` |

## What was built

**1. Fork at the start, for both clients** (`brief_queue.py` at `domain-start`, `proving.py`, `single_run.py`, `agent_client.py`, `feature-loop.sh`). When a case of a forked family session takes a turn and its proving session has no session, the queue starts it as a fork of the session the parent brief's last domain leg ran in. Claude Code: the loop copies the parent's transcript into the proving workspace's project folder and resumes the copy under a new id. Codex: `agent_client.py fork --client codex --session NEW --of PARENT --of-cwd FOLDER` sends `thread/fork` to the app server and binds the new thread to the proving session; the parent's binding is read and never written. The cases follow the parent's client, and its model and effort unless the family sets them; `families set` and a round's declaration refuse another client. A parent with no domain session starts its cases fresh, on record.

**2. The copy is compacted before its first case** (`single_run.py start --fork S --compact-first`). Codex: `thread/compact/start` on the new thread, in the fork's own connection. Claude Code: the loops' compaction, on the copy. A fork whose compaction fails stands, the run says so, and the first cycle starts on the copy as it is; what a copy is still owed (its compaction, the run's first text) is kept in the run's record until a leg has done it, so a restart finishes it.

**3. The setting and the life** (`rounds.py`, `round_handoff.py`, `proving.py`). `members.domain.session=parent-fork`; `family` and `fresh` mean what they did. `members.domain.forkLife=round|brief`, `round` when unset. A `round` fork is closed when its round seals and the next round's first case forks the brief afresh; a `brief` fork serves every round and is closed when the brief ends. Each case's receipt row says which life it ran under and which session it ran in.

**4. A fork case works in the whole checkout** (`round_handoff.fork_over_view`, `bind`, `effective`). Under a view that asks to narrow, a fork case keeps its session: the view is recorded as declared with `notApplied` and the reason, the receipt says `checkout: whole`, the case is labelled `assisted` with `forkOf`, and the view's named assets reach it as paths.

**5. The record of a family's past forks** ([`fork_record.py`](../tools/fork_record.py), [`fork-record-template.md`](../fork-record-template.md), `llm-dlc/loops/forks/FAMILY.md`). One committed page a family: the parent's section, then one entry per past fork session whose facts the queue writes from its own and the runs' records at each landing, seal, flag and end. A fork writes its story into `fork-story.md` in its case folder at the end of each case turn and the queue takes it into the entry; the brief is told to curate when a round is back (`fork_record.py curated`). A new fork's first text names the record, says the three things, and for a brief's first fork names the records of the briefs the same parent session served before. `fork_record.py ask` forks a past fork session on its own client, puts one question, throws the question session away, records the question and the gist in the entry and counts its cost in the asking case's run; a flagged session is never asked and its entry carries its summary only. The library's record is seeded from rounds 1 to 3.

**6. Flags and failures** (`proving.flag_of`, `proving_start`). A flagged parent is not forked: the first case starts fresh and its receipt says why. A fork the provider flags is closed with its workspace as proving sessions are, and the round's next case forks the parent again. The stopped case stays held by policy.

**7. Where it runs.** The fork runs in the proving session's workspace; its first text names that checkout as its own and says the parent's workspace, whose paths its inherited conversation names, is not to be edited.

**8. Narrowed checkouts are off by default** (`rounds.py`, `worker_view.py`, `brief_queue.py`). Any view, the ordinary one included, may name assets with their roles, and the case's comparison names its hints and previous report from them. A view hides nothing unless it says `narrow: true`; the narrowing code is unchanged behind that word. A member under a view that does not narrow may share a proving session. A new declaration with the view mode `fork` is refused. Declarations on the line keep their plan digests, and the sealed receipts of rounds 1 to 3 read as committed.

Also built, because the watcher needs it before it turns forking on: **`brief_queue.py families forks [KEY]`**, which says for each brief what the table above says, including a member that would be refused as the settings stand, and starts nothing.

The rules are in [`llm-dlc/specification.md`](../specification.md#families-and-rounds) (*A forked proving session*, and the views table), ownership and the new record in [`ARCHITECTURE.md`](../../ARCHITECTURE.md), practice in [`llm-dlc/operating-notes.md`](../operating-notes.md), what a delegating brief and a fork are told in [`llm-dlc/project-proof.md`](../project-proof.md), and VF-122 says what changed in what a proving session is.

## Decisions taken in the build, for you to confirm or overturn

- **A `blind` member keeps a session of its own under `parent-fork`.** The brief says the fork wins over a narrowed view. `blind` is not a statement about a checkout: it says the worker knows nothing of the earlier work, which a copy of the brief's own session cannot be. So a blind member is resolved as a member with a fresh session and its kind's own settings, and a round that names the fork for one is refused. This is the reading that leaves the Kafka brief's blind arms what they are until you decide.
- **A session of an entry held by policy before the queue kept its list of flagged sessions counts as flagged** (the two stops of 2026-12-06 among them), read from the queue's own record of which session a stopped run worked in.
- **Several agents of one kind stay Claude Code only** (`FORKING_CLIENTS`): the Codex fork is used for proving sessions and questions alone.
- **`blind` and `assisted-assets` views still need a snapshot when declared**, also when they do not narrow: the snapshot is what pins the assets.
- **A session that begins fresh where a fork was asked for is told so, and why, without the id of the session that was not copied.** The reason on record names a flagged session; the first text of the session that begins in its place says "the session of the brief NAME is flagged" and no id.
- **A question is counted in the run that asked it, and in no other.** A question asked outside a case's open turn (no `--case`, or a case that does not hold its session's turn) is recorded, is in no run's cost, and `fork_record.py check` notes it.
- **A question fork never deletes what may be a session's only transcript.** If the original of a transcript it copied changes or disappears while the question is asked, the copy stays and the ask says the question session is not gone (exit 1).
- **The record is refreshed by the queue only while no brief of the family is at work**, since the brief curates the same file in its own workspace; what was put off is written at the next landing.

## The independent review, and what it changed

When the eight items were built and their tests passed, three reviewers that had not seen the build each read one part of the change (the clients' fork and compaction; the queue, the life and the views; the record of past forks) with the brief beside it, and were asked to reproduce what they claimed on scratch copies. They found 30 defects and a number of tests that could not fail. All are fixed. For each fix, the fix was taken out on a scratch copy of the tools and the tests run: every one of them now fails at least one named test (63 for the record, 17 for the clients, 16 for the queue).

| Part | Found | The kinds of defect |
|---|---|---|
| The clients (`single_run.py`, `agent_client.py`, `feature-loop.sh`) | 6, and one guard asked for | A leg that ended after the copy was made and before its compaction was followed by a restart that never compacted the copy and sent the continue message, never the first text. The Codex fork and its compaction ran under the machine's defaults, not the run's model and effort (reproduced on the real app server, with made-up threads and no turn). A server that died after the fork's answer was reported as a failed fork though the copy stood. An interrupt during the fork step ended with an unbound variable. The compaction's cost was recorded as unknown on a premise Codex 0.174 does not hold to. The guard: the fork step now records whether the parent's log changed (`fork.parentLog`) |
| The queue (`brief_queue.py`, `proving.py`, `round_handoff.py`, `rounds.py`, `proof_line.py`) | 9 | A fork over its compaction point under `handover=new` was replaced by a cold session. A life changed between two rounds left a receipt that disagreed with itself. A session held by policy before the list of flagged sessions existed could be forked. A fork of a brief that was abandoned while a case worked in it was never ended. A `blind` member was given the fork. Two versions of a session's row kept by a merge of the queue's file were read as two sessions. The record was refreshed under a brief that was curating it. A question's cost was counted after the seal had added the costs up. A closed workspace lost the name of the session it replaced |
| The record (`fork_record.py`) | 15 | The reason of a provider's flag, which quotes a person's account of what the session was reading, was printed into the committed record. A question fork could copy over, and then delete, the asked session's own transcript and still say `unchanged`. A killed `ask` left the copied transcript and the question session behind and recorded nothing. `ask` put the question when the queue's file could not say whether the session was flagged. The gist was checked for values to redact after it was cut. A question's cost was counted in every run of its case, and a cost that was no number counted. An entry the parent removed came back with all its stories. A story could leave a code block open over the rest of the page, or write an entry's marker. A marker quoted in the parent's own text damaged the entry for good. The Codex thread asked was the first any run named. `curated` before the round was known to be back marked nothing. A session that began fresh was told it was a fork |

Two things the review changed that a reader of the brief would not expect:

- **A forked run owes its first text until a first cycle was answered**, whatever its kind (`forkOwes` in the run's record, settled by the loop's `first-text` event). This also holds for a several-agents fork started without `--compact-first`: a restart after a leg that ended before the first text used to send the continue message, and now sends the first text.
- **The dispatcher ends a fork that is past its life only when a turn has landed or a case asks for a start** (`proving.overdue`, `proving.renew`), never under a case that has a turn open in it.


## Left as they are, on purpose

- **The Claude Code fork's turn text** still says a watcher "watches this run from outside", as every loop's text does. It is true of the fork's run and was the brief's parent's words too; whether a fork reads it oddly is for the first live round.
- **`fork.parentLog: changed` cannot say who wrote.** A parent that is itself at work while its copy is made changes its own log. The step says what it saw in plain words and does not fail for it.
- **A compaction's cost** is read as the copy's first priced call since the fork; a call of the copy that ended in the same second would be taken with it (the pricing's existing behaviour for a turn).
- **The settings Codex takes with a fork** (`model`, and the effort and the loop's settings as `config`) were probed on the real server with the keys the loops already pass on a command line; no other key was tried.
- **`FORKING_CLIENTS` is Claude Code only**: a several-agents kind does not fork on Codex.
- **What an ask keeps while it runs** (the client's output, which holds the answer, and a note of what it made) is in `llm-dlc/loop-summaries/fork-questions/`, which `.gitignore` covers. After an ask that was killed outright it stays until the next ask in that checkout removes it.
- **The reviewer's restart reproduction** (`repro_restart.py`, in scratch) was not run again after the fix, because without `ITL_NOTIFY=off` it writes to attached terminals; the same sequence is a test in `test_single_run.py` and `test_feature_loop.py`.

## Not built

- **Messaging work into a running turn, and a session that chooses among waiting cases:** the hardening brief's. A proving session still takes one case a turn in the queue's order.
- **Nothing enforces the story or the curation.** A turn that lands without a story is said in the record and by `fork_record.py check`; a brief that does not curate is told again at the next round.
- **A hand-run `single_run.py start --fork` of a flagged session is not refused**: the queue refuses a flagged parent, and `single_run.py` does not read the queue.
- **Nothing was decided for the Kafka brief's rounds 4 and 5.**

## Not verified

- **Nothing ran live.** No fork of a real session, no compaction of a real copy, no first text read by a model, no question fork, no story written by a fork, no curation by a brief.
- **Codex, on the real app server:** the request and answer shapes of `thread/fork` and `thread/compact/start` were probed on Codex 0.174 in a scratch `CODEX_HOME` with made-up threads and no turn (the fork is on disk at once, a second process resumes it, the parent's log is unchanged, `model` and `config` in the request are honoured). Not shown: `exec resume` of a thread the app server made and compacted, what the first cycle of a compacted copy costs, and a parent thread that predates 0.174 (`c3caedf3` may be one): the fork step records whether the parent's log changed (`fork.parentLog`) and says so in plain words, and does not fail for it.
- **Claude Code:** the copy and its compaction run on the loops' own paths, which the stand-in follows; the size of a compacted copy of a long session, and what the fork makes of the turn text's "watches this run from outside", are not known.
- **The seeded record** was built from the line's records and was not read by a fork.

## What waits

**For the watcher, at the landing.** Nothing here changes a family's settings. After the landing:

1. `python3 llm-dlc/tools/brief_queue.py families forks` prints the table above from the queue as it then is. Read it before setting anything.
2. For each family that delegates: `python3 llm-dlc/tools/brief_queue.py families set KEY members.domain.session=parent-fork` and `... members.domain.forkLife=round`. The Astra parents are the concurrency library, Lean hardening-5, proof-follow-ups and Kafka 30-PR; the Fable parents are pr-first-attempt-evidence and continuous (high) and transfer-10 (xhigh; its Opus setup stays). Kafka's waits for the user's decision on its rounds 4 and 5. A family whose members name another client is refused with the reason: clear `members.domain.client` first, or leave the family as it is.
3. The first live fork is the concurrency library's next round. What it is read for is item 2 of [VF-124](../../verification/findings.md): above all `fork.parentLog` for `c3caedf3`, the copy's model and effort, the parent's next leg, the story and the curation.

**For the user.**

- The decisions under *Decisions taken in the build*, and the two changes the review brought.
- What the Kafka brief's rounds 4 and 5 become: its blind arms keep sessions of their own under `parent-fork` as built, and its views no longer narrow unless their declarations say `narrow: true`.
- Whether a missing story or a curation not done should hold anything. Today neither does.
- Five side workspaces of this run and the one before it are still on the machine, each with nothing that is not on this line: `rwf-setup`, `rwf-records`, `fps-client`, `fps-views`, `fps-record`. Forgetting them and removing their folders is done at the user's word.
- `check` warns of three sources that wait for an answer (`pipeline.py sources`), as it did before this run.

**For a later brief.** Messaging work into a running turn and a session that chooses among waiting cases (the hardening brief); a refusal in `single_run.py` itself for a hand-run fork of a flagged session; a several-agents fork on Codex.
