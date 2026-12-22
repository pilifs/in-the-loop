> **Retired (2026-12-22, changes `lkvtvkxt` and `zqpnmsmw`):** this page names `brief_queue.py families`, `families.py`, `proof_line.py` and `proving.py`, which are no longer in the repository. See [`llm-dlc/retired.md#families-and-rounds`](../retired.md#families-and-rounds) and [`llm-dlc/retired.md#assembly-line`](../retired.md#assembly-line) for what replaced them and the last commit that has them.

# Fix what the first live delegated rounds broke: results

The brief is [`in-the-loop-round-workflow-fixes-brief.md`](in-the-loop-round-workflow-fixes-brief.md). One agent worked on it on 2026-12-06 in the workspace `in-the-loop-foundation-domain-streams`, on `tutzkqwr` ("Seal round 3 of in-the-loop-concurrency-proof-library", the line's tip then), with two workers of its own in side workspaces for items 1, 2 and 8, 10. It is the queue's entry `in-the-loop-round-workflow-fixes`; the watcher lands it.

## Stopping point

The brief's outcome: "a round fails only for reasons that belong to its cases; the queue keeps the order the user set without hand holds; a family's case proof runs continue one long proving session per client, instead of starting fresh. Each fix is shown by replaying the failure on the records already on this machine."

**All twelve items are built, tested and replayed, and nothing has run live.** No case of a round was run again, no session, job or spend was started, transfer-10 and proof-follow-ups were not released, and the queue's own code runs in the default checkout only once this line is landed. Each replay below read this machine's records and wrote only to copies outside every checkout; where a step would have started something, a stand-in queue stood in its place. What a replay could not show is said in its row and again under *Not verified*.

**The line.** Seven commits on `tutzkqwr`, in this order, and this page with its finding as the eighth:

| Change | What it holds |
|---|---|
| `olwrmszk` | items 3 to 7, 9, 11 and 12: the queue's turn, hold, seal and member rules, and proving sessions |
| `xukzsxst` | items 8 and 10: records that name no home, and what a case's session is given |
| `msnprnlx` | items 1 and 2: a setup that ended owing is continued, and setup is held to its plan's pins |
| `zvmwpmoz` | a home-path line committed before the rule arrived is counted, not raised (found while reading the landing path) |
| `vnnvlklx` | the first reviewer's findings: holds, parks, seals, pins and the watch |
| `sztslpsn` | the other two reviewers' findings: members and proving sessions; setup, records and case material |

Each was committed after `test_costs.py run --changed` passed (the last one: 77 of 77 test files), with `check` at 0 errors. What is left is in [VF-123](../../verification/findings.md).

## What each replay showed

The thirteen replays the brief names, in its order. "Before" is the code at `tutzkqwr`; "now" is this line.

| # | Replay | What it showed |
|---|---|---|
| 1 | Jackson Core #1825's setup is continued and its record written without the parent | **Why it was landed:** its three jobs finished at 16:07:58, 16:13:43 and 16:14:26, the turn ended at 16:15:27Z and the landing opened at 16:17:19Z; the dispatcher read "no job outstanding, none returned since the leg's end" and took the phase as ended. **Now, a stand-in dispatcher on those records:** the queue asks what the setup owes, the answer is `record`, nothing is landed and the same run is continued as leg `jobs-1`; once its page has the record the next pass lands it (two legs, one landing). **The real tools on a copy of the line as it was at 02:35Z:** `single_run.py notes` alone still exits 1 on the empty record (the entry was set aside there five times that night); the notes step now has `jobs/setup.py record` write it: three tasks ready, none withheld, the plan complete, and task for task it is the record the parent brief rebuilt by hand. |
| 2 | Reactor Core #3707's request carries the plan's JDK 21 pins, and a mismatched handoff is refused when setup lands | `expand` on a copy of its request reads the plan's pins into the case (`planPins`); with the agent's own entry taken out, it gives the task template the pinned release all the same (`21.0.13+9-LTS`), which becomes the case's JDK 21 tool. The handoff of 05:53Z, which named JDK 8, is refused at the notes step in the words the queue logged at `domain-start` that morning ("observation: needs 21.0.13+9-LTS (exact), prepared 1.8.0_512 from Eclipse Adoptium"), and the setup is sent back instead of the entry being set aside. **One thing the brief's wording does not match:** this setup's agent had already put the pinned JDK into its request by hand; the fault on the day was the handoff's selection of a JDK, which the library's own commit 9e9a880851 had fixed. The change here makes both the tools' work. Over the 13 cases on the line with pins and a record, the record's new check and the gate never disagree, and a test now holds the two to one reading on every committed handoff whose plan pins a runtime (33 today). Shown by `expand` and the notes step on copies, not by a setup rerun. |
| 3 | `kafka-owner--protocol-1` finds the review of Kafka #24425 | Before: no review found, because the commit the membership names (722522c5…) left the line in a history rewrite. Now: `observed`, found by the pull request, both revisions and the assessment key at `verification/projects/apache/kafka/24425/9c86d95c…-23d53d24…/assessments/protocol-1/review.json`, with `foundBy` saying how. Asked for an assessment that is not there, it says what it looked for and lists the reviews of that pull request that are on the line. |
| 4 | The 07:15 landing leaves Reactor's round 2 entry blocked and unstarted, and round 3's pinned handoff unchanged | On the live queue's entries put back as they stood then. Before: the recheck wrote the handoff again for `pr-reactor-core-3707-140bd9117d4d-brief`, returned the entry and it started. Now: no handoff is written, the entry stays in the dead-letter list, nothing is returned; `release` says round 2 is sealed with this member set aside and that it is reassessed only through a new round. Round 3's handoff is named as pinned by "the view reactor-reassessment of round 3" while that view is out. |
| 5 | The 02:37 sequence starts nothing while the hold is set, and a parked family resumes when its condition is met | **What the hold was:** `holdAfter=yes` on the library since 16:44:10Z, which the old code read only once the brief was done. At 02:36:20 the stuck-round rule moved the turn to transfer-10 on a last-progress mark of 16:27:08Z, though the log has eleven lines for the round's own members after it, the last two 82 and 38 seconds before. **Now, on a copy of the live queue with the library active and `holdAfter=yes`:** the library keeps the turn and no other family is chosen. **Stand-ins:** a brief that holds the queue after it keeps the turn whatever becomes of its round; a round whose last member was just set aside is sealed, not judged stuck; a person's hold starts nothing in any family and still lands what finishes; a family parked `--until landed:NAME` takes no turn, its entries can be moved meanwhile, and it resumes by itself when NAME is done (and at `unpark` for `--until word`). |
| 6 | The 05:56 seal gives the turn back to the library | On a copy of the live queue with the pass limit back at 3. Before: at the seal the turn went to another family ("it was ready and passed over 7 times"). Now: the turn stays with the library, the old counts are dropped and nothing new is counted, since waiting behind a round of the active family is not being passed over. |
| 7 | A phase that ends is landed, or flagged, within minutes | **Cause, from the records:** the watcher's wait asked the dispatcher only for the head of the whole queue, which a waiting parent brief always stands before, so no look polled it: Jackson's generation ended 15:08:52Z and its next line in the log is at 15:45:25Z; Kafka's setup ended 16:48:21Z and its next line is at 02:19:32Z. **Now:** on the live queue's own entries with a case of the round behind its brief, the wait's look names the case (before: nothing). On stand-ins a phase that ends while its round is out is landed by the watcher's wait at its next look and reported by `brief_queue.py watch`, and `rounds` says "ended AT, not landed for N min" until it is. |
| 8 | No commit message, queue record, round result or setup record carries an absolute home path | The 53 lines of `queue.jsonl` that name the home name none when passed through the queue's own rule; round 1's receipt and summary name it twice each as written and not at all as now composed; 28 of the 35 stored setup records name it (72 times) and none does when composed again ("Resolved from" reads `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`); the set-aside commit's body for the Jackson blocker, as the queue now hands it over, names it 0 times, and `sync.py commit` refuses the original words before a commit exists. `check` on this line: 0 errors. What is already published was not rewritten: see *Standing lines*. |
| 9 | Jackson's round 3 setup writes its record from its own narrowed view | In a copy of the line without the 76 paths that view hid, with its worker marker: the line's own `setup.py check` exits 2 ("missing or invalid immutable comparison"). Now `check` exits 0 with three tasks and `record --into` writes the assessment's page alone, read for the third assessment's own comparison: three ready, none withheld, the plan complete; the request and its own record are byte for byte as filed. `judge` was not replayed (it writes a judgment record). A real narrowed jj workspace was stood in by the copy. |
| 10 | A filter-stopped member is reported as held by policy in its round's seal | Round 1's `kafka-owner--callback-ownership-1`, with the watcher's hold given as `hold NAME --policy provider-filter-stop`: as sealed on 2026-12-06 it read `blocked (person)`; now `held-by-policy`, "held by policy after a provider filter stop: …", in a *Held by policy* section apart from the blockers, with the brief told that the case is neither retried nor rerouted. The sealed receipt on the line was not rewritten. |
| 11 | Generated case prompts and a parent's hint guidance follow item 10's precautions | A test renders the project prompt (both texts) and the brief author's two texts for Kafka #24425's and Reactor #3707's briefs as written and finds the precautions in each; the check that reads for raw listings, names for the looking and search wording names nothing in what the two stopped sessions were given (their briefs and hints), nor in Jackson #1825's, whose sessions ran unstopped. So the stopped cases were not presented differently by anything the check can see. Nothing was sent to a model. |
| 12 | A stand-in parent with member settings for Fable releases a member whose generate and domain phases resolve to them with no hand step | `families set KEY members.generate.model=claude-fable-5-2` and the like, then a release: the member's entry holds client, model and effort for both phases, `rounds` and `list` show them and where each came from, a position's own settings lie over the family's, and a member whose entry was changed by hand afterwards is refused its start ("would start its phase on other settings than its membership resolved"). |
| 13 | Two members of a stand-in family whose domain phases name one proving session are delivered to it in turn | Both domain phases run as turns of one session in one workspace: the second starts only when the first's turn has ended (it waits "in the inbox of the proving session"), it continues the first's session and starts no fresh one, each case has its own run, review and row of the receipt, and each is labelled `assisted`. A policy hold on one of them closes the session, and the next case starts a new one. |

## What was built

**1. A setup that ended owing is continued, and the tools write what was left out** (`proof_line.py`, `brief_queue.setup_owes`, `write_setup_record`, `jobs/setup.py`). Before it lands a setup that ended by itself the dispatcher asks what it owes (a page without its record; a record of its own that says its plan incomplete) and continues the same run in its session: once for each kind, twice in all, after which it lands as it is and the entry is set aside as before. Where a setup landed without its record, the notes step has `jobs/setup.py record` write it. A request that a later assessment reuses is read for the comparison of the assessment whose worker runs the command, so the commands work from a narrowed view; the request on file is never rewritten.

**2. The plan's runtime pins are setup's inputs** (`jobs/setup.py`, `project_evidence.refusal`). `expand` reads the pins into the request (`planPins`) and gives the task template each exact release as one of the case's tools, anew at every run; `record` withholds an unmet pin in the gate's words and exits 1; the notes step, where the setup lands, refuses a handoff on which the proof stage would admit no claim and sends the setup back while its jobs are fresh.

**3. An observed review is found by what identifies it** (`round_handoff.Facts`, `brief_queue.landed_reviews`): the pull request, both revisions and the assessment key, among the reviews on the landed line. A miss says what was looked for and what is there; two matches are refused.

**4. A sealed round's member stays with its record** (`dead_letter.closed_with_round`, `brief_queue.pinned_by_views`). No landing's recheck, no `release` and no sweep returns or starts it; a reassessment is a member of a new round. A handoff a view names with its digest is not written again while that view is staged or out: by a recheck, by a release, or by a setup that lands a second time.

**5. Holds and parks** (`families.py`). A person's hold starts nothing in any family and still lands what finishes. `holdAfter=yes` on a brief that has begun keeps the turn with its family. `brief_queue.py families park KEY --until landed:NAME|word [--reason TEXT]` and `families unpark KEY`: a parked family takes no turn and its entries can be moved; a park for an entry lifts itself. The stuck-round rule judges on a look at the members as they stand, a round's last progress is the last time a member moved, and when the rule moves the turn the report names what it started.

**6. The turn at a seal** (`families.turn_over`, `select`). A seal gives the turn back to the brief. `families next KEY`, asked beforehand, is honoured at the seal. A family is passed over only when the turn goes to a family behind it in the queue's order; the old counts are dropped.

**7. A phase that ends wakes the watcher** (`queue_keeping.tend`, `brief_queue.py watch`). The wait asks the dispatcher by the active family's scope. `watch [--timeout S] [--interval S]` blocks until something a watcher acts on has happened and says it once. `rounds` says "ended AT, not landed for N min", and a phase landing counts as the round's progress.

**8. Records that name no home** (`run_common.portable`, `brief_queue.recordable`, `sync.py`). The tools write paths relative to the repository or with `~`, at the source and wherever the queue writes a record. `sync.py commit` refuses a message that names the home directory before a commit exists; `check` raises a new such line under `llm-dlc/loops/` or in a setup's record as an error and counts published ones in a note.

**9. Held by policy** (`brief_queue.py hold NAME --policy provider-filter-stop --reason TEXT`). A blocker of kind `policy`, which nothing lifts; the round's seal, its summary and the brief's restart say "held by policy after a provider filter stop", apart from the blockers. The hold records what the session was given, by digest and by what the wording check counts in it, with none of the text.

**10. What a case's session is given** ([`case_material.py`](../tools/case_material.py)): `keep --to FILE -- COMMAND` for raw output, `named FILE` for one line about a kept file, `check FILE` for a prompt, a brief or a hint, all asked for in the project prompt, the brief author's texts and the delegation guide. The two readings of the stops (how a case is presented; what its code is about) stay open: the check names nothing in what the stopped cases were given, nor in the one that was not stopped, and nothing may be tried. Nothing keyed on a case's subject was built. The pull-requests kind's defaults and the routing you chose for transfer-10 and Reactor #4440 are untouched.

**11. Who works a member** (`rounds.py`, `round_handoff.member_settings`). `brief_queue.py families set KEY members.PHASE.FIELD=VALUE` (generate and domain: client, model, effort; setup: model, effort); a declaration's `settings`, for the round or a position, lie over them; a released member holds what it resolved to and where each came from; the dispatcher starts no phase on other settings.

**12. Proving sessions** ([`proving.py`](../tools/proving.py)). A domain phase's `session: family` (or a kept session's key, `FAMILY/CLIENT`) makes the family's case proofs turns of one session for each client, in one workspace, one turn at a time, each case with its own run, review and receipt row, labelled `assisted`; a `blind` member may not share one. A policy hold on such a case closes the session with its workspace, and the next case starts a new session in a fresh workspace from the case records; the stopped case is still neither retried nor rerouted.

The rules are in [`llm-dlc/specification.md`](../specification.md#families-and-rounds) (*Holds and parks*, *Who works a member*, *Proving sessions*), ownership in [`ARCHITECTURE.md`](../../ARCHITECTURE.md), practice in [`llm-dlc/operating-notes.md`](../operating-notes.md), and the watcher's commands in the run skill's queue page.

## The review round

After the twelve items were committed, three independent reviewers read the combined change against the brief and the specification, each on one part (the queue's turn, hold, park and watch rules; members' settings and proving sessions; setup, records and case wording). They were given the code and the requirements, not this run's conclusions. Together they reproduced **34 defects** on stand-in queues and throwaway repositories and named **13 more** from reading. Each reviewer then fixed its own findings (the first reviewer's were fixed by this run's agent). All of the first kind are fixed but one, which is fixed in part (the first item below), each with a test that was seen to fail with the fix taken out (90 single removals over the three parts; the one that no test caught is the last item below), and so are all but three of the second.

What they found, in kind:

- **Rules that held in the tested path and not beside it.** A park on the family that had the turn stopped nothing; `holdAfter=yes` was got round by setting the brief aside, by abandoning its round, or by setting it while another family had the turn; a session's policy hold replaced a person's; a run's own session could end a person's hold.
- **The watch did not seal.** Once a round's last member had landed, no look ran `next`, so the round was sealed and its brief returned to only by hand: the failure of item 7, one step later.
- **Proving sessions would not have survived their first live use.** The real start refuses a workspace whose marker names another case, so the second case of a session could not have started; a case set aside in the middle of its turn was not seen as the session's turn; a member refused for its session still ran, as an ordinary case on the kind's defaults. The stand-in tests passed because they stood in for the very step that refuses.
- **A frozen input was edited.** `inspect_bytecode.py` is registered by digest in two questions of Guava #8921; the usage text added for item 10 changed its bytes, and both questions would have refused to run again. It is back to its published bytes.
- **Edges of the new checks.** Runtime pins read against the wrong JDK for two roles; a later assessment's pins written into the shared request; the home-path check missing quoted file names; a line of the queue's log that the old code wrote and a commit made with the rule carried, which would have been an error in a log that is never edited.

Left as they are, on purpose:

- **The home is matched as the redactor matches it**, inside another name too: `/home/annette` reads as the home of `ann`. A narrower match in the commit refusal would let through what the check after a commit then raises, since that check reads with the redactor's two literals, which have no boundary. Narrowing it is a change to `redaction_rules.py` with a stamp run, which was not this brief's. The refusal now says how many of its count are such names.
- **With a merge in progress** the home-path check reads one parent only (transient), and **a symlinked home** leaves resolved paths in (not this machine).
- **A park's record outlives its family's entries**: a park stands until its condition or `unpark`.
- **A reassessment of a slot that was sealed as held by policy is refused, with no word that overrides it**: the policy allows no retry of the same material.
- **One second guard has no test of its own**: a parked brief's own phase is not started while something else of its family is at work (the first guard, which ends the turn, is tested).

Two things the fixes changed that a reader of the items above should know:

- **A case set aside with its proving turn not landed keeps the session.** Its work is in the session's workspace, so nothing is started over it: the cases behind it wait, `rounds` says so on each with the three commands that end the wait (`release`, `remove`, `hold NAME --policy provider-filter-stop`), and their family gives its turn up. One case's blocker can therefore hold a family's other proofs until the watcher says which it is. A turn that will never land costs the key its session and its workspace, and the next case starts a new session in the key's next workspace.
- **The plan's exact releases are no longer written into the case.** `expand` gives them to the task template each time it runs (the case keeps `planPins`), so a revised plan replaces them and a pin that is dropped is taken back.

## Standing lines, for you to decide

Nothing published was rewritten. Each line is your home followed by `code/in-the-loop/…`, `code/scripts/analysis/…` or `.cache/in-the-loop/readiness-gates/s-full-mirror/…`; none is a credential.

On `develop` (c7f85a2b): **109 lines in 43 files under `llm-dlc/loops/`** and **72 lines in 56 stored setup-record files**. On `main` (0d384185): **88 lines in 37 files** and **67 lines in 52 setup-record files**.

| File (under `llm-dlc/loops/`) | develop | main |
|---|---|---|
| `queue.jsonl` | 53 | 40 |
| round 1's results of `in-the-loop-concurrency-proof-library` (`.json` and `.md`) | 2 + 2 | 0 |
| `java-pr-project-depth-brief-setup.md`, `java-pr-project-depth-brief.md` | 4 + 4 | 4 + 4 |
| `guided-java-pr-calibration-10-brief-setup.md`, `…-brief.md` | 3 + 3 | 3 + 3 |
| `organic-java-merged-pr-links-l01-l20-brief-setup.md` | 3 | 3 |
| four setup pages of this week's rounds (Reactor #3707, Kafka #24425, Jackson #1825 twice) | 1 each | 0 |
| 11 further `pr-*-brief-setup.md` | 1 each | 1 each |
| 16 brief and setup pages with the "Resolved from" line | 1 each | 1 each |
| four other pages (`in-the-loop-classpath-and-entry-discovery-brief-setup.md`, two results pages, `cleanup-examples.md`) | 1 each | 1 each |

The brief counts 48 lines of `queue.jsonl`; it is 53 on the tip this work started from, the five more being later lines of the Jackson entry. `check` counts these in one note and raises none of them. Also standing, and outside this item: 31 setup request files (the mirror's real `file://` address, which a resolution reads) and the pipeline's own records, about 28,000 committed files that name the home by design (*Not built*).

To decide: leave them, or have them rewritten on `develop` (a history rewrite for `main`'s share is a different order of thing).

## Not built

- **Proving sessions:** a member cannot name its parent's own session; a case is not messaged to a session whose turn is under way; a session takes one case a turn in the queue's order and cannot choose among those that wait or decline one. [`ARCHITECTURE.md`](../../ARCHITECTURE.md), *What is not built yet*.
- **Anything that chooses a model, a client or a session by a case's subject**, a record of what a stopped session itself had printed, and new names for the helpers called after the inspection (`inspect_bytecode.py` and its records: committed jobs name them).
- **The pipeline's records** are not held to naming no home.
- **`case_material.py check` is advice.** Nothing counts its findings at a generated brief's landing.
- **A job that finished before its phase's leg ended and was collected after** is still not seen as returned for the generate and domain phases; setup is covered because it has something owed to ask for.
- **`pipeline.py status` in a sandboxed session** still fails with "read-only database" (it opens the private archive's journal for writing): the storage tooling's, left to its owner as the brief says.

## Not verified

- **Nothing ran live.** No continued setup leg, no member released on declared settings, no proving session, no park, no `watch` beside a real run, no policy hold on a real entry.
- **A real narrowed jj workspace** was stood in by a copy with the same paths removed; `judge` was not replayed.
- **Whether the wording precautions change what a provider's filter does** is not known and cannot be tested here.
- **`sync.py commit`'s refusal** was exercised in stand-in repositories; this run's own commits named no home, so it never fired for real.
- **A proving session's real turn** beyond the start's check of whose workspace it is: the line taken in before a turn, and the first start in a later workspace of a key, are read and not run.

## What waits

For the watcher, at the landing:

- **Land this line when no call of the queue is in the middle of a step.** A queue call that runs the code from before the landing across it may ask for a commit whose message names the home, which the `sync.py` this line brings refuses: that one step would fail.
- Nothing to do for lines with the home path that the queue's code before this landing wrote into `queue.jsonl` since `develop`'s last checkpoint, or that a workspace made before it lands later, or that a commit made with the new rule carries within an hour of its arrival: `check` counts them in a note and raises none (a landing reports a failing check as its own failure, so this was made safe; on 2026-12-06 the live log had no such line yet). Don't edit the log.
- `familyPassLimit` was raised to 100 by hand on 2026-12-06; with the new counting it can go back to 3.
- transfer-10 and proof-follow-ups are held in the dead-letter list by a person's hold. A park (`families park KEY --until word`) now says the same without a dead letter; moving them from one to the other is yours or the user's, and releasing them is the user's.
- The first live proving session is transfer-10's, when the user starts it: `families set in-the-loop-concurrency-transfer-10 members.domain.session=family` beside the model settings.

For you:

- **The standing lines above.**
- **`CLAUDE.md` wording**, proposed and not applied: (a) under the commit bullets, "Write paths in a commit message, a brief, a results page or a setup page relative to the repository, or with `~`: `sync.py commit` refuses a message that names the home directory before any commit exists, and `check` raises a new such line under `llm-dlc/loops/` or in a setup's record as an error, which a commit that changes the line settles. Lines already published stand until the user decides."; (b) under *Verification jobs*, "In proof work keep raw listings (a disassembly, class bytes, a whole diff, a hex dump) in files and name them by path and SHA-256: `python3 llm-dlc/tools/case_material.py keep --to FILE -- COMMAND`. `case_material.py check FILE` reads a brief or a hint for the same, as advice."
- **Two side workspaces of this run**, `rwf-setup` and `rwf-records` (folders `ws-setup` and `ws-records` under `~/.cache/in-the-loop/round-workflow-fixes/`): their work is in this line and they hold nothing else. They are forgotten at your word.
- **Three source warnings** `check` repeats at every commit, as before this run (`ajax.googleapis.com/ajax/`, `github.com/eclipse-vertx/`, `services.gradle.org/distributions-snapshots/`): allow each or say why not.
