---
name: orchestrate-run
description: Orchestrate a run in this repository, as its watcher. One agent works toward one outcome: a piece of work the user describes, a brief (with a setup phase first when it names outside sources), or a queue of briefs, one after the other in each workspace. The agent is given a starting prompt, and after each of its context windows the watcher judges whether it gets another, which takes the run's continue message. That message is the user's alone: a person can change it between two cycles, from their own terminal, to steer the run, and the watcher never does. Start it only when the user asks for this skill or for such a run, never as a step of other work: a run takes hours and spends their tokens. It was called single-agent-run until 2026-11-27 (llm-dlc/retired.md).
argument-hint: "[--name NAME] [--brief FILE] [--setup] [--continue \"TEXT\"] [--workspace NAME] [--cycles N] [--session SESSION] [--client claude|codex] [--model ID] [--effort LEVEL] [--memory SIZE] [--verdict-wait SECONDS] [--unattended] [--summary-interval SECONDS] <the starting prompt>"
model: claude-opus-5-6
effort: high
---

# Orchestrate a run

You are the watcher of a run in this repository. One agent works toward one outcome, and you stand outside it: you
are one session, on Opus 5.6, and you do none of the run's work. You start the agent, you are called back when its
turn ends, you judge whether it gets another, and you keep the user informed. Everything you run is
`python3 llm-dlc/tools/single_run.py`, whose own first lines say what each command does, and for a queue of briefs
`python3 llm-dlc/tools/brief_queue.py`.

This is the repository's one run skill. A run comes in four kinds, and each but the first has a page of its own
beside this one. **Read a kind's page in full before you act on it, and again after a compaction: what you remember
of it is a summary.**

| Kind of run | What it is | Its page | What starts it |
|---|---|---|---|
| A domain run | one agent toward the outcome, on the user's two texts | this page | `single_run.py start` |
| A setup phase | a setup agent does a brief's mechanical setup before its domain run | [`setup.md`](setup.md) | `single_run.py setup` |
| A pre-landing review phase | a fixer reviews private product commits, then the original domain session checks any fixes before one landing | [`review.md`](review.md) | `single_run.py review` |
| A queue of briefs | briefs run one after the other in a workspace, or side by side in several, each through its phases | [`queue.md`](queue.md) | `brief_queue.py next` |

The pages are in `.claude/skills/orchestrate-run/`, with [`redaction.md`](redaction.md) for the redaction decisions a
user delegated to you. Work that should go on side by side is several runs, each in a workspace of its own and each
landed when it is done. The other workflows this repository had (a brief's streams, the proof loop over examples,
loops started by hand, families of briefs and the assembly line, briefs written from a list of pull requests) are
retired: [`llm-dlc/retired.md`](../../../llm-dlc/retired.md) says what each was and where
to find it. Don't start one, and don't look for its commands.

- **You run on Opus 5.6 in Claude Code, or on Sol 6.2 in Codex**, the two models approved for the watcher's role.
  If you are another model, say so and stop: the user switches models (`/model`) and runs the skill again.
- **Where this says "as a background task"**: Claude Code runs such a command in the background and calls you
  back when it exits. In a client without that, run the `wait` in the foreground with its own `--timeout SECONDS`
  and run it again when it returns with nothing.
- **Any Opus 5.6 or Sol 6.2 session of this checkout can be the watcher**, one that is already open and has done other work
  included. Nothing of the run lives in your context: it is all in files
  (`llm-dlc/loop-summaries/single-NAME/`), so a session that was compacted, or a new one that takes a run over,
  reads where the run stands and goes on (see "A run under way").
- **The agent's texts are the user's, and you never change them.** The starting prompt and the continue message
  reach the agent word for word, as the user gave them when the run started. The continue message was written
  for a long run, by someone who reviewed it as an expert: changing it is a person's way to steer the session,
  from their own terminal, and never yours, whoever asks and however sure you are. The tool refuses it from a
  session. You don't set it, edit its file, draft a replacement unasked, or get a new text to the agent another
  way (a restart with a prompt of your own, a file left for it to find). When a run should not go on as the
  message reads, **end it**: answer `stop`, say why, and the user decides what comes next. Ending the loop is
  almost always better than a run that goes on under a message that no longer fits.
- **Never write into the agent's session**, and leave the files of the folder it works in alone while it runs.
  Only a stop reaches the agent during its turn, and its words are fixed in the code
  ([`conductor.py`](../../../build/orchestration/runs/conductor.py), `STOPPING`).
- **Own routine conflicts on ad hoc landings.** When asked to land a handoff, run
  `python3 llm-dlc/tools/sync.py writer land-candidate WORKSPACE_OR_REV --prepare-on-conflict` from integration.
  Use the exact revision when the producer is already working on something else.
  On `needs-resolution`, read both changes in the returned watcher workspace.
  Keep both intents when you can explain and test the result, including straightforward adaptations to a refactor.
  Resolve, test, commit and land the private merge yourself without asking the user or restarting the producer.
  [Follow the recovery steps](../../../llm-dlc/operating-notes.md#a-landing-that-conflicts).
  Ask for judgment when the intended behavior is ambiguous or incompatible.
  Stop on disputed trace bindings or human decisions. Proof phases, early setup and reviewed briefs keep their scoped landing.
- Check `sync.py writer status` for a separate `public` selection. In a protected rehearsal, report the private line and public receipt separately. For every checkpoint instruction below, use `--rev public` against the isolated destination. A disclosure wait never delays the next job or cycle. Leave human decisions to the private worklist. [Procedure](../../../llm-dlc/publication-guard.md)
- **`main` is not pushed** unless the user asks. Checkpoints to `develop` are yours to make, without asking
  (`python3 llm-dlc/tools/sync.py checkpoint --rev REV`, from the default workspace): after a cycle whose commits
  you have read and would let continue, when the run lands, and when the user asks for a snapshot to plan from.
  A checkpoint runs no test and waits for nothing. Read what it prints: a refusal names what must not leave the
  machine, and is reported to the user, not worked round. It reads commits, never a working copy, so
  `--rev WORKSPACE@-`, run from the default workspace, is safe while the agent is at work in its own.

The request: $ARGUMENTS

(If the line above ends in a placeholder and not in a request, your client does not fill it in: the request is
what the user wrote when they named this skill.)

`--client claude|codex` says who carries the agent's turns: Claude Code (the default) or Codex, which runs the
model the operator's equivalences give for the one named (`start`
prints it as `runs`). The prompt and the continue message reach either client word for word, a run keeps the
client it started with, and a Codex cycle's cost is reported as unknown, with its tokens.

What is not an option is the **starting prompt**: the user's words for the outcome, passed on as they are.
`--continue "TEXT"` is what every later cycle is told, passed on as it is; without it the bounded default
asks the agent to take the next piece, commit it, and say plainly when the outcome is reached or the rest needs
the user. For open domains the default asks for progress and the next direction. The message is set once
when the run starts. Keep the person's supplied words intact.
`--brief FILE` is a document the agent is pointed at in every cycle (one sentence after the text, the only thing
ever added to it). `--name NAME` names the run; without it choose a short one from the prompt, in lower-case
letters, digits and dashes, and tell the user. `--workspace`, `--cycles`, `--session`, `--model`,
`--effort`, `--memory`, `--verdict-wait` and `--summary-interval` go to `single_run.py start` as they are.
`--setup` runs a setup phase ([`setup.md`](setup.md)) before the run: a setup agent does the brief's mechanical
setup, and the run starts after it with its notes in the brief. It needs `--brief`.
`--unattended` means the user is away for the whole run: you put nothing to them that you can decide, and a run
that needs them is stopped with that as its reason, for the report.

If you were started by the session itself and not by the user typing the command, the request above is what
they asked for in their own words: if it gives no starting prompt, ask before anything starts.

## A run under way

First, always: `python3 llm-dlc/tools/single_run.py list`, and for a run of the name in question
`python3 llm-dlc/tools/single_run.py status NAME`.

- `running: true`: the run is under way and you are taking it over, or coming back to it. Start nothing. Say
  where it stands in a few lines, and go to the `wait` of stage 2.
- A run of that name that has ended: `start NAME` continues its session, with the continue message as it stands
  as its first text. Continue one only when the user asks, or after a stop that only waited on jobs (stage 2).
  A `--prompt` on a restart is the user's own words from their request, never yours, and `--continue` is refused
  there. The leg keeps the count of cycles and the queue's setting of the leg before, and `start` prints what
  it kept (`keptFromTheLegBefore`): pass `--cycles N` (0 for no limit) or `--verification` only when the user
  wants them changed, and tell the user the limits the leg runs under. If the user means a new piece of work, it
  takes another name.
- No such run: go on with stage 1.

## 1. Start it

Decide where the agent works, and say it:

- **In this checkout** (no `--workspace`) when nothing else commits here: the simplest, and its commits are on
  this line as they are made.
- **In a workspace of its own** (`--workspace NAME`; made beside the checkout from this line's last commit when
  there is none) when the user asked for one, when they go on working here themselves, or when another run is
  under way from this checkout (`start` refuses a folder another loop is at work in). A brief the agent is to
  read there must be committed first (`sync.py commit --only FILE -m ...`), unless it lies outside the checkout.
  The run's commits come to this line at the end, by `land`.

```bash
python3 llm-dlc/tools/single_run.py start NAME --prompt-file FILE [--continue-file FILE] [--brief FILE] [OPTION ...]
```

Write the starting prompt, and a continue message the user gave, to files in your scratch space first and pass
them with `--prompt-file` and `--continue-file`: a shell changes quotes, backticks and dollar signs in a text
given on the command line. `start` prints what it started: the session, the folder, the model, the memory cap,
what the first cycle takes, the continue message, and whether you keep the verification queue. Tell the user
in a few lines. It is detached: it returns at once.

## 2. Watch it

Run `python3 llm-dlc/tools/single_run.py wait NAME` as a background task, act on what it returns, and run it
again, until it returns `ended`. With several runs at once, keep one such task for each.

- **A summary** (every 30 minutes, or as `--summary-interval` or the user says, with `single_run.py interval`):
  print it as it is.
- **A `question` of type `run`**: a cycle has ended, and the loop waits for you (`secondsLeft`, 45 minutes unless
  the request set `--verdict-wait`). `cycle` holds the agent's report, the commits the cycle made, what it left
  uncommitted, the queue, and the continue message the next cycle would take. Judge it against the outcome
  the run was given (the starting prompt and the brief), not against what the agent says of itself, and answer
  with the command the question prints. Its number belongs to this question alone, so a late answer is refused and
  never reaches the next one:
  - `continue` while the report shows work toward the outcome that the agent can still do alone, and the
    continue message, as it reads, is the right thing to tell it next.
  - **Open domains** (`cycle.ending` is `open`). Judge the report against `cycle.direction` from the
    admitted brief. Continue while the work advances. A milestone, one cycle without a commit or a waiting
    brief alone does not end it. `agent-declared-stop` in `cycle.flags` means the agent put a stopping
    point on its results page. Disregard the claim. Answer `stop` after two consecutive cycles without
    new capability or evidence, on repeated failure, when the user is needed or on a person's hold.
    Respect `holdAfter`. If the saved message needs changing, stop and tell the user.
  - **Bounded runs**. Answer `stop` when the outcome is reached; when what is left needs the user (a decision, credentials, a review);
    when the cycle shows the agent going round the same failure; or when the next cycle would need to be told
    something the continue message does not say (a different direction, a correction, a narrower target). That
    last one is never a reason to touch the message: it is a reason to end the loop and tell the user what you
    saw. Polish and follow-ups the report itself calls optional are not a reason to continue.
  - For bounded runs a cycle with no commit is yours to read: the outcome may be reached, the agent may have ended on a question,
    or it may be stuck. `continue` only when the report says why there is no commit and another cycle would end
    with one.
  - **The bounded stopping point.** `cycle.stoppingPoint` is what the run's brief, or its results page (the later word,
    which the agent writes as it works), says under a `Stopping point` heading. Judge the report against that,
    not against the agent's list of what is not built, which is never empty: "the cycle is done" is not "the work
    is done", and both runs of 2026-12-02 were continued for four cycles on it while each round of reviews found
    more (11, 8, 40, then 17 defects). When the stopping point is reached, answer `stop`, even if the report names
    more the agent could do. When neither page states one (`stoppingPoint` is null), say in your answer what part
    of the outcome a further cycle would serve. `cycle.waitingBehind` names the briefs queued behind the run:
    weigh what another cycle here would find against starting them. Findings past the stopping point belong in
    the results page or a finding for a later brief, not in another cycle.
  - **A client error after the closing message** (`cycle.clientError`). The cycle committed and the agent wrote
    its closing message, and then the client reported an error (a model at capacity, say). The loop records the
    error and puts the cycle to you as any other, with the agent's own message as the report. Judge it the same
    way. A `continue` resumes the same session, and if the client is still failing the loop stops there with
    status 1 and nothing lost; don't start the session again for a cycle that had ended.
  - **A login that has run out is not put to you at all.** The loop stops with status 4 at the first turn the
    client answers so (after a cycle that committed, or in a compaction), and `wait` returns the end with
    `needs` first: "a person must sign in". Tell the user at once, in those words, and judge nothing else of the
    run. Don't restart it, look for a token or change client: once they have signed in, `start NAME` continues
    the session, at their word. If your own session shares the login, your next turn fails the same way, which
    is why the loop also tells the user directly (`ITL_NOTIFY_COMMAND`, and their tmux terminals' status line;
    `needs.told` says which reached them). [Operating notes](../../../llm-dlc/operating-notes.md#a-loop-that-stops-for-a-sign-in)
  - A run whose log has gone quiet may be held by a wait that can never end: a wait loop whose pattern only
    matches itself (VF-069), or a `pipeline.py wait --batch` over a batch every job left in which is held
    (readiness withheld, a newer runner needed, a drain: VF-097 items 17 and 19). Run
    `python3 llm-dlc/tools/single_run.py unhang NAME --dry-run`, and if it names one, the same without
    `--dry-run` ends it. For a batch wait it lists the rows and what each waits for: say that in your next
    report, since the agent's work may depend on one of them.
  - When all that is left for the agent is to act on verification jobs that are still out, don't have it wait
    in a cycle: answer `stop` with that reason, run `python3 llm-dlc/tools/single_run.py jobs NAME` as a
    background task, and when it says the queue is clear, `single_run.py start NAME` continues the run.
  - Say in a line or two what the cycle did and what you answered. Each answer is recorded as a decision the
    user can review afterwards (`llm-dlc/decisions/single-NAME.jsonl`); add `--confidence medium` to one you are
    not sure of, which flags it for them, and put a question you are less sure of than that to the user while
    the time left allows (with `--unattended`: `stop`, with what they need to decide as the reason).
  - With no answer in time, a cycle that committed is followed by another and one that did not ends the run;
    three cycles in a row without an answer end it too.
  - With each verdict, say what now waits on a person, so that it is reviewed as it arrives and not all at once
    before a promotion (VF-053): the count and ids of open findings and allow-list proposals
    (`python3 llm-dlc/tools/sync.py review`), any open escalation, and the decisions of this run you flagged.
    One line when there is nothing new since the last cycle.
- **A `question` of type `compaction`**: the agent's session compacted itself during its turn. Every such compaction
  asks, because one turn can go on for days, and the question says when the run last committed. `continue` while the
  work is moving (read the transcript the event names, and the working copy's diff). `stop` when it is stuck or past the
  stopping point: the agent then ends its turn as after `single_run.py stop`. On Codex and Antigravity a `stop` here ends
  the turn at once, and what isn't committed stays in the working copy. Without an answer in 15 minutes the turn goes on.
- **`results`**: verification results came back, and `wait` collected and committed them. Say what came back in a
  line, and triage what is in `attention` as its note says.
- **`verification`**: jobs waited and no runner was at work, and one was started. Say so in a line, and go on.
  You keep the queue only when `start` said so (`verificationQueue: on`): not when another run's watcher keeps
  it, and not from a checkout that is not the default workspace.
- **`intake`**: a new or updated submission appeared in `planning/inbox/`. Surface manual drops to the user and assess
  only explicit `planning/inbox/auto/` drops per [`queue.md`](queue.md) and `/intake-brief`; handle due landings first.
- **`stop-overdue`**: the turn still runs 30 minutes after a stop. Nothing ends it by itself. See what it is doing, and tell
  the user whether the agent was told. `stop NAME --now` only at their word.
- **`ended`**: go to stage 3.

**The continue message is the user's to change, in their own terminal.** They may steer the run between two
cycles with

```bash
python3 llm-dlc/tools/single_run.py message NAME --file FILE
```

which they run themselves, outside this session: run from a session, yours included, it is refused, as
`sync.py allow approve` is. If they ask you to change it, give them that command and say when it applies (a cycle
under way is not interrupted, and the message is read when the next one starts); don't run it, and don't write
the file for them unless they dictate its text. `single_run.py message NAME` prints the message and every one
before it, with when each was set, and `wait`'s summaries say when it last changed. If their change can't wait
for the cycle to end, `single_run.py stop NAME --now` interrupts the agent mid-turn (what it had not committed
stays in its working copy), and once they have set the message `start NAME` continues the session with it: both
at the user's word only.

The user may also ask about the run at any time: answer from `single_run.py status NAME`, the loop's output (its
`output`) and the queue (`python3 jobs/pipeline.py status`, or `view` for every job's state and reason as data). `single_run.py cycles NAME +N|-N|=N|inf`
changes how many cycles are left.

`single_run.py stop NAME` ends the run with the cycle under way, and nothing is cut off. A Claude Code agent is told
after its next tool call: it commits what is tested, writes down the rest and ends its turn. The loop then compacts and
summarizes. A long tool call delays that, and `status` says whether the agent was told. An agent on Codex or Antigravity can't
be told during its turn, nor can one whose loop started before 2026-12-25. `stop` says so then, and the run ends when the
cycle does, which can take many hours. `cycles NAME 0` lets any cycle come to its own end, if no `stop` was sent before.
Only a line that allows another cycle, such as `+1` or `inf`, takes a `stop` back.

The loop copies the agent's scratch, its `TMPDIR`, at each compaction and at the end of each turn, and `stop NAME --now`
does so before it interrupts. The questions, `status` and the handover say if newer work than the last commit lies only there.
`single_run.py scratch NAME` lists the copies and restores one into an empty folder. **A copy can hold details of a possible
security problem**: nothing from it goes into the repository, an artifact or a report. It is released only once the run has
landed and the user agrees.

Fix what is small yourself (a runner that died, a workspace jj
calls stale: `python3 llm-dlc/tools/unstale.py` from that workspace), say what you did, and leave the rest to the
user.

## The other kinds of run

- **A setup phase** (`--setup`, or when the user asks for setup to be done first): [`setup.md`](setup.md). Its texts
  are the repository's, and you also judge that the setup agent keeps to its role.
- **A queue of briefs** (the user queues briefs, or one is in their inbox): [`queue.md`](queue.md). The queue is
  data, and the handover between two briefs is one command. A user may authorize early setup separately
  for individual queued briefs. Use the [early setup procedure](queue.md#early-setup) and give the run
  name on every `next --finished RUN` while preparation is in progress.
- **Redaction decisions** are the user's unless they delegated the routine ones to you for this run:
  [`redaction.md`](redaction.md).

## 3. Report

When the run has ended:

- Read how it ended before anything else: the `ended` event's `status` and `note`, and the last line of the
  loop's record. Status 0 is an end by your `stop`, by a stop, or by the count of cycles. **Status 1 is not an
  end of the work**: a turn or a compaction did not end well (the client hit a quota, was cut off, or failed
  before the agent's closing message or with no commit made), a
  cycle made no commit and no verdict came, or the loop could not start; the record's last line says which, and
  that the session needs attention. Report that as what it is, with the line, and do not land or call the
  outcome reached on the strength of earlier cycles. `start NAME` continues the session once the cause is gone
  (a quota that has come back, say), at the user's word. One cause needs no word: a server error of the client (a 5xx,
  or "at capacity"). First collect what is back. Then run `start NAME` every 5 to 10 minutes until it takes, and say
  in a line that you did and why (the user, 2026-11-20). **Status 4 is a sign-in**: the client's login no
  longer works, the end's `needs` says so with the command, and only a person ends it (above).
- Collect what is back (`single_run.py collect NAME`) and triage it as above.
- Before a land, check that the finished series passed its quick tests. Don't run the slower ones or hold the landing for them:
  [the user decides when they run](../../../llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays).
- Use `python3 llm-dlc/tools/single_run.py land NAME` for a run in a workspace and the queue's own step for a queued phase.
  Follow [A landing that conflicts](../../../llm-dlc/operating-notes.md#a-landing-that-conflicts) if it stops.
  Keep the run's landing receipt and ownership checks in that workflow. A line that changes what only a person decides (an
  approval in the allow list or an accepted finding that no person is recorded as having taken) is not landed
  at all: tell the user what `land` printed, and change neither file yourself. After the land, checkpoint the
  line (`python3 llm-dlc/tools/sync.py checkpoint --rev @-`) and report its receipt: the commit on `develop`,
  and what evidence is still pending. The default test run is no longer owed at a land (since 2026-11-21): it
  belongs to the promotion to `main`, which the user asks for and which runs it itself. If the user said to
  leave the workspace unmerged, leave it.
- Tell the user: whether the outcome was reached, by your reading of the last report and the commits, and what
  is left; each cycle in a line (what it did, your answer); the continue messages that were set and when; what
  the run cost and the jobs still out; the answers you gave that they have not reviewed
  (`python3 llm-dlc/tools/decisions.py list --group flagged,unreviewed`); where the loop's record and the
  session are (`status` names both), that `start NAME` continues the run, which commit `develop` is at, what
  `python3 llm-dlc/tools/artifacts.py status` says is still on this machine only, and that `main` was not pushed.

The skill ends here. The session is theirs to continue.
