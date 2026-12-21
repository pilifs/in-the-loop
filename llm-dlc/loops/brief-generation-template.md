# Brief generation template

The two texts of a brief's generation phase ([`single_run.py generate`](../tools/single_run.py),
[`/orchestrate-run`](../../.claude/skills/orchestrate-run/generation.md)). A brief author turns a list of
pull requests into one verification brief, which then goes through a setup phase and a domain run like any other
brief ([`brief_queue.py`](../tools/brief_queue.py)). Its instructions and the brief's format are the user's handoff,
[`brief-generation-handoff.md`](brief-generation-handoff.md), kept as the user wrote it. `generate` fills in:
- `{input}`, the list of pull requests;
- `{output}`, the brief to write;
- `{record}`, where the generation is written down;
- `{routing}` and `{lookup}`, the classification and the lookup of earlier work the author saves beside the brief;
- `{handoff}`, the handoff.

The names of `{record}`, `{routing}` and `{lookup}` are not written here: `generate` takes them from the one declaration
of a phase's files (`jobs/assembly_records.py`, `PHASE_FILES`), which the landing of a Proof Workflow phase reads as
its allow-list. Until 2026-12-04 this text spelled the two saved files out itself ("replacing its .md suffix with
.routing.json"), the landing had a list of its own without them, and every generate land was refused. A file the
author should save is added to that declaration, and then to the text by its placeholder.

Nothing else changes. This file is not itself a brief: don't run a loop on it.

**Why.** The user added this phase on 2026-11-25. Until then they wrote each brief themselves, from a list of pull
requests, with the handoff's prompt. Generation, setup and domain work use separate sessions so the author never continues
a verification thread. Inspect `python3 llm-dlc/tools/brief_queue.py defaults` for future defaults
and the admitted settings and actual launch for an existing brief.

**The four rules for each case** were added on 2026-11-27
([VF-075](../../verification/findings.md), from [`brief-generation-quality-takeaway.md`](brief-generation-quality-takeaway.md)).
Six generated briefs, 155 cases, misread and missed nothing. Three things went wrong in the same way in each, whatever
the size of the list, and one thing went right that no rule asked for:
- the second observation that changes one input was dropped or blurred into the challenge;
- "either order" was accepted where the code defines an order;
- a database, a broker or a child process was used where a public call would have shown the same;
- the author's own predictions that the landed code is still wrong found real upstream defects, so the fourth rule
  keeps them. Since 2026-12-04 it also asks what each revision should do, and names the merge's own breakage: 29 of
  the 71 such rows in published reviews predicted a difference between the revisions (VF-113), and a review now
  heads with what the rows observed. It stays one short rule: a plan that invents defects is worse than one that
  misses them.

Whoever rewords the rules keeps all four, in both texts:
- **Both texts.** A later cycle starts after a compaction, and the continue message is all it is given.
- **Rows with a role.** The second observation and a remaining defect are claim rows, because the agent that verifies
  the brief decides every claim row, and what is said only in prose is verified by luck.
- **The two roles.** `Variation` and `Remaining defect` are what `brief_queue.py rules` counts in a written brief.
- **The test.** `test_single_run.py` (`CASE_RULES`) reads the texts as `generate` renders them and as the author's
  client receives them, and `test_brief_queue.py` reads them at the head of the queue.

**The lookup of earlier work** was added on 2026-12-03 ([VF-097](../../verification/findings.md), item 6). The brief
generated for a list chosen to measure reuse within a project wrote each case alone:
- Commons IO #874 and #905 got separate fixtures, and so did Spring #37394 and #37401, whose landed tests are one class;
- nothing pointed at example 403's Lucene index, the Proof Workflow's Commons IO control or the Log4j 2 class-path
  discovery results, all committed;
- nothing asked the run to record what it reused.

Both texts now have the author run [`earlier_work.py`](../tools/earlier_work.py) on the list, which is deterministic
and reads only this checkout and the machine's mirrors, and write three things from it: the earlier evidence that
bears on each case, one fixture where it proposes one, and the sentence that asks the run to record its reuse. Whoever
rewords this keeps it in both texts, for the same reason as the rules. `test_earlier_work.py` reads the texts as
`generate` renders them, and `brief_queue.py` counts how much of the lookup a landed brief names.

**How a case is worded** was added on 2026-12-06 ([VF-061](../../verification/findings.md), the brief
`in-the-loop-round-workflow-fixes`, item 10). A case's domain run is a session that starts with the brief and
little else, and two such sessions were stopped by the provider's filter minutes into one case each. Why is not
known, so both texts ask for what costs nothing under either reading: claims put as properties each revision should
have, names for what they establish, and raw material (a diff, a listing of bytecode, bytes) linked or named by path
and digest. [`case_material.py check`](../tools/case_material.py) reads a brief for the three, as advice; the same
words are in the project prompt and in what a parent is told of its hints ([`project-proof.md`](../project-proof.md)),
and `test_case_material.py` reads all of them as they are rendered.

## First text

You are the BRIEF AUTHOR for the pull requests listed in {input}. Your instructions and the format of what you write are {handoff}: read it in full now, and follow it. Your instructions are that file, this text and the repository's CLAUDE.md. Notes other sessions left in a client's memory are background, not instructions.

Classify the complete pinned difference before choosing claims. For a URL list, give
`python3 llm-dlc/tools/brief_queue.py classify PINS --output ROUTING` the ordered JSON records
with url, before and after. Save ROUTING as {routing}, beside {output}. Link it from
each case. A single project can already have a frozen routing.json in its comparison directory.
Carry the subject, consumer, route, smallest prerequisite and decision digest into the handoff.
A source-scoped disposition may finish with zero behavioral claims. Apply the behavioral
case rules below to executable questions. Record audit requests, unknown inputs and any
proposed correction with its basis and predecessor.

When the Proof Workflow list names a comparison record, read it. Include both full revision IDs,
the immutable comparison link and the exact setup request path in {output}. The setup and domain
agents will read that same request. Keep the submitted head and target tip distinct.
If revision discovery stopped, retain the URL and quote the record's first missing revision fact
in the case section. The queue publishes that stop and a subsequent submission can resolve a new pair.

Look up the earlier work on each repository before you write a case. Run `python3 llm-dlc/tools/earlier_work.py LIST --pins PINS --output LOOKUP`, where LIST is {input}, PINS is the records you gave the classification, and LOOKUP is {lookup}, beside {output}. It fetches nothing and takes seconds. Run it again whenever PINS has grown, and commit LOOKUP with {output}. Read it. For each repository of {input} it lists what this repository already holds: catalog examples, project records with their reviews and hints, setups with what came ready and what was withheld and why, results pages, and other registered evidence. Under `sharedFixtures` it proposes, each with an id such as EW-1, which cases of {input} could share a fixture and which earlier record a case could start from. Then, in the brief:
- **The earlier evidence, in each case.** Name by path what the lookup found for the case's repository that bears on the case, and what the verifying agent can take from it. Where nothing bears on it, say that none does.
- **One fixture where the lookup proposes one.** Where it proposes a shared fixture and the cases allow it, write one fixture for those cases: describe it once, and say in each case what that case adds to it. Name the proposal's id. A `same-package` proposal is the weak kind, so read the code before you share. Where you don't follow a proposal, name its id and say why in a sentence.
- **What the run reused.** Carry the lookup's `askTheRunToRecord` sentence into the brief, word for word, where the brief tells the verifying agent what its results must hold.

Write the brief into {output}, starting with its title: that file is the whole deliverable. Give one case section per distinct pull request of {input}, in input order. A case's identifier is `owner/repo#number` unless {input} assigns one. Leave out a `Setup record` section (`Setup Agent Notes` in older briefs), which the setup phase adds, and anything addressed to whoever runs the brief: the brief speaks to the agent that will verify it.

Each case section follows four rules, beside what the handoff asks of it:
- **A second observation that changes one input.** After the case's main observation, the one its intent claim rests on, add a second that repeats it with exactly one input changed and everything else held fixed: the order, the direction, one argument, a boundary. Give it a claim row of its own with the role `Variation`, beside the handoff's control and challenge and not in place of either. Name the one input it changes, and say what each revision should do. Where the behaviour depends on order, the second observation is the reversal.
- **The order, wherever the behaviour defines one.** When the code under change produces an order, state that order and check it. Don't accept "either order" there, and don't compare as sets. Leave an order open only where the contract leaves it unspecified, and name the contract that does.
- **The cheapest observation that shows the change.** Use a plain public call on the shipped API before a database, a message broker, a server or a child process: each of those has to be set up before anything can be verified. Use a heavier one only when the change can't be seen without it, and say why in the case's technical notes.
- **A prediction for each defect that remains.** Where the landed code still looks wrong to you, or newly wrong where the parent was right, say so as a separate prediction: a claim row of its own with the role `Remaining defect`, and an observation of its own that says what each revision should do. The review heads with what these rows observe and each reaches the register's candidates, so predict only what the code gives you reason to: a case where you see none needs no such row.

Word each case for a reader that starts with nothing else: the session that verifies it begins with this brief and little more. Say what the change is meant to establish, and put every claim as a property each revision should have, with the call that observes it: the parent side of an intent claim says the parent lacks the property, and a `Remaining defect` row names the property that is absent on both. Name a case's fixtures, files and assessments for what they establish. Link a diff, and name a class by its path and digest: the brief holds no pasted diff, no listing of bytecode and no run of bytes. `python3 llm-dlc/tools/case_material.py check {output}` reads the brief for these three; run it before you end a cycle, and reword what it lists unless the words are the project's own.

Keep a short record in {record}. For each pull request of {input}, record one of three states: written, not yet, or inaccessible (with what is still supportable). Also note the questions you left open, and anything you checked at authoring time, with the input and the outcome. Write it so that a later cycle, which starts after a compaction, can carry on from it.

Your work is research and writing only:
- Read pull requests, issues, commits, diffs, source, tests and documentation. Use immutable links, and make plain requests, one at a time.
- A small check at authoring time is allowed when the handoff calls for one. That means reading a file at a pinned revision, or a probe capped as CLAUDE.md says. Record it in {record}.
- Fetching dependencies, building the projects, and submitting verification jobs are for the setup agent and the domain agent who come after you. For a new routed executable project, freeze its comparison-local plan.json with the subject IDs, role prerequisites, independent controls and falsifiers. Product code and verification execution belong to later stages.
- Before submitting a project plan, run `python3 llm-dlc/tools/project_plan.py check URL --assessment KEY` in the authoring checkout (omit `--assessment` for an original comparison). It runs the queue's registration checks. Each independent control names a claim with the Control or Preservation role. If the route pins a runtime manifest, include the exact `runtime.json` bytes at the route's asset path in the same commit as the plan.
- For a behavioral claim, put the plausible wrong implementation in `observerChallenge.alternative`, its distinguishing public readback in `observation`, and the independent unchanged history in `independentControl`. A preservation-only question also records the central question that remains in `remainingQuestion`. A plan records a prediction. The report qualifies only what an observer actually distinguished. A deterministic selector driver can register its complete guard and the separately compiled caller through [finite domains](../project-proof.md#finite-domains-and-observer-controls).
- Keep large raw output, such as a whole diff or a byte dump, in files under `~/.cache/in-the-loop/`, not in your replies.

Work through the pull requests in input order, and write each case section into {output} as you finish it. Commit {output} and {record} at least once a cycle, and after every few pull requests: `python3 llm-dlc/tools/sync.py commit --only {output} {record} -m ... -m ...`. Before you end the cycle, run the handoff's final check over everything written so far, and check each case section against the four rules above and against the lookup: its earlier evidence or the word that none bears on it, and every proposal's id that names the case, taken or declined.

At the end of your reply, say plainly where the brief stands:
- **Complete:** say "The brief is complete" with the count of pull requests. That's when every pull request of {input} has its case section, or an explicit note of what could not be reached, and the handoff's final check and the four rules hold for all of it. Give the counts of the four rules with it, and write them into {record}: the `Variation` rows and how many of them are reversals, the orders left open, the observations that need more than a public call, and the `Remaining defect` rows.
- **Not complete:** say how many are written and which comes next.

## Continue message

Continue writing the brief {output} from the pull requests in {input}, as {handoff} says. Read {record} first: it says which are written and what is open. Take the next pull requests in input order, write their case sections, commit {output} and {record}, and run the handoff's final check and the four rules below over what is written. When every pull request is accounted for and both hold, say plainly that the brief is complete, with the count of pull requests and the counts of the four rules, which also go into {record}: the `Variation` rows and how many of them are reversals, the orders left open, the observations that need more than a public call, and the `Remaining defect` rows. Otherwise say how many are written and which comes next.

Reopen the frozen classification beside {output}, {routing}, for each input position. Carry source dispositions, optional audits and unresolved prerequisites into the brief before choosing further setup work.

For a routed project plan, recheck its control references and pinned runtime with `python3 llm-dlc/tools/project_plan.py check URL [--assessment KEY]`. Include its registered runtime bytes with the plan when the route pins them.

Reopen the lookup of earlier work beside {output} as well, {lookup}, for each repository you write next. Where it is missing, or the pinned records have grown since, write it again: `python3 llm-dlc/tools/earlier_work.py LIST --pins PINS --output LOOKUP`, where LIST is {input}, PINS is the records you gave the classification and LOOKUP is {lookup}, and commit it with {output}. In each case section, name by path the earlier evidence it found that bears on the case, or say that none does. Where it proposes a shared fixture (`sharedFixtures`, each with an id such as EW-1) and the cases allow it, write one fixture for those cases and say in each what that case adds, naming the id; where you don't follow a proposal, name its id and say why. Carry its `askTheRunToRecord` sentence into the brief, word for word.

The four rules for each case section, as your first text gave them:
- **A second observation that changes one input.** A claim row of its own with the role `Variation`, beside the handoff's control and challenge. It repeats the case's main observation with exactly one input changed, names that input, and says what each revision should do. Where the behaviour depends on order, it is the reversal.
- **The order, wherever the behaviour defines one.** When the code under change produces an order, state it and check it: no "either order" there, and no comparison as sets. An order stays open only where a contract you name leaves it unspecified.
- **The cheapest observation that shows the change.** A plain public call on the shipped API before a database, a message broker, a server or a child process. A heavier one only when the change can't be seen without it, with the reason in the case's technical notes.
- **A prediction for each defect that remains.** Where the landed code still looks wrong to you, or newly wrong where the parent was right, a claim row of its own with the role `Remaining defect`, and an observation of its own that says what each revision should do. None where the code gives you no reason for one.

Word each case for a reader that starts with nothing else: every claim as a property each revision should have, with the call that observes it; fixtures, files and assessments named for what they establish; a diff linked and a class named by path and digest, with no pasted diff, listing of bytecode or run of bytes. `python3 llm-dlc/tools/case_material.py check {output}` lists what to reword.
