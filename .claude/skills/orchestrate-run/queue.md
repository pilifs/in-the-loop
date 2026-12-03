# A queue of briefs

A page of the [`orchestrate-run`](SKILL.md) skill: read it in full before you add to the queue or hand over between
two briefs, and again after a compaction. What [`SKILL.md`](SKILL.md) says of every run holds here too.

When the user queues briefs, they run one after the other, each as a run of this skill with a setup phase first.
The queue is data, not your memory: [`llm-dlc/tools/brief_queue.py`](../../../llm-dlc/tools/brief_queue.py)
keeps it in `llm-dlc/loop-summaries/queue.json`, logs every change to the committed `llm-dlc/loops/queue.jsonl`,
and does the handover between two briefs. Any session may add, move or remove a brief; a session that takes the
watcher's place reads `brief_queue.py status` and carries on.

- **Adding.** A brief copied or linked into the user's inbox (`~/code/scripts/analysis/queue/`) is added by the
  next `inbox` or `next`, in the order the files were put there. A link to the user's original makes that original
  the brief's source, so its setup notes go there. `brief_queue.py add BRIEF [--first | --after NAME] [KEY=VALUE ...]`
  adds any other. Each brief's copy goes into `llm-dlc/loops/` unchanged and is committed. The defaults are what
  the user asked for with each brief until now:
  - an Opus 5.5 setup phase;
  - Codex Astra 6.2 at max effort, continuing the session of the domain run before it;
  - the workspace the domain runs share, and no limit on cycles;
  - the two texts of its kind (`prompt=by-kind`): a brief that proves pull requests (a list of their links, the
    brief generated from one, a campaign that names them) gets `llm-dlc/loops/domain-prompt-aspirational.md`,
    and a product brief gets `domain-prompt-aspirational-product.md`, the same without "The last few runs have
    gone quite well" (the user, 2026-12-02). `add` prints the kind it took the brief for and the texts that
    gives; `kind=product` or `kind=pull-requests` says so where it took it wrong.

  A brief overrides a default with `KEY=VALUE`, or with `queue.KEY: VALUE` lines in a `---` block at its top.
- **A queued brief's texts** are changed in one step, with the entry: `brief_queue.py set NAME first="..."
  continue="..."` gives the domain run's two texts inline (`{brief}` stands for the brief's path), and
  `setupFirst="..." setupContinue="..."` the setup run's (`{brief}` and `{record}`). Each is checked when it is
  set: it must name the brief, hold no placeholder that is not filled in, and a setup's first text must say where
  the record goes. One text may be given and the other left to the template; `first=` with nothing after it takes
  a text away again. `set NAME prompt=X` names a template instead, which must be there with its two sections. An
  entry that names its texts keeps them, whatever its kind. The texts are still the user's: you set them when
  the user gives them, and a run's continue message stays theirs to change mid-run.
- **What a brief says of itself.** Two things to check when you queue one, and to tell whoever writes one:
  - *It does not commission itself.* A brief is read by the agent that works it, and an agent never queues a
    brief or starts a run. A line that tells the reader to run `brief_queue.py add` on the brief, or to start a
    run of it, is for the person who queues it and belongs outside the brief. `add` warns of such a line and
    queues the brief all the same: take the line out of the user's original, with their word, before its run.
  - *It states its stopping point*, under a `## Stopping point` heading: what is true when the work is done, in
    terms someone else can check, and what is explicitly not part of it. The watcher's verdict is weighed
    against it ([`SKILL.md`](SKILL.md)). A brief without one is not refused, but its run has only the agent's
    own "done" to go by.
- **A list of pull requests** is added the same way, by the inbox or `add`. A file whose every line is a GitHub
  pull request's link is taken for one, and `--generate` says so for any other. Its entry is a generation
  (see [`generation.md`](generation.md)):
  - The list's copy goes into `llm-dlc/loops/`.
  - The author writes the brief into `llm-dlc/loops/NAME-brief.md`.
  - Once it is landed and checked, its copy goes beside the list as `NAME-brief.md` and is **queued right after the
    list** as the brief `NAME-brief` (`generatedBrief=next`, the default; `end` puts it at the end of the queue). That copy then counts as the user's original: the setup notes go there, and the
    domain run's texts name it. From the brief on, nothing differs from a brief the user wrote.

  Until the queue is further productized, you manage its order (the user, 2026-11-25): `move` a generated brief
  if another order serves the user better, and tell them.
- **The handover is `brief_queue.py next`.** Run it when a brief's run has finished, with `--finished`, and when
  the queue has nothing running. It does every step that is due and records each:
  - land the run;
  - checkpoint develop;
  - clear the work folders of failed jobs whose originals are in the archive;
  - move the workspace onto the line;
  - start the next brief's setup run. After the setup run: land it, put its notes into both copies of the brief,
    and start the domain run.
  - For a list of pull requests: start its generation run. After it: land it, check the brief (the `brief` step),
    put its copy beside the list, queue that right after the list (or at the end), and checkpoint develop.

  A step that fails is named, and the next call carries on from it. It never promotes `main` and never runs the
  default tests: tell the user when a brief is done, and they decide both.
- **`next` records nothing on a conflicted line.** When the watcher's line has an unresolved conflict (a landing
  that failed half-way), `next` prints `refused` with the files and what to do, and exits 1: no step, no queue
  change, no log line, no commit. Resolve the conflict or take the merge back
  ([operating notes](../../../llm-dlc/operating-notes.md#a-landing-that-conflicts)), then run it again. A step of
  `next` itself that leaves a conflict is not followed by the handover commit either (`logNotCommitted` says so).
  Until 2026-12-03 the handover commit went into the conflicted merge.
- **A review that is landed and reported is not generated again.** Before `next` dispatches anything, in either
  queue mode and held or not, it settles each Proof Workflow entry that has not started and whose `review.json` is
  on your landed line (`@-` of the default workspace) in state `reported` for the very same question: the same
  canonical pull request, parent, landed commit and assessment key (the original has none, and is never settled by
  a named assessment's report, nor the reverse). The entry becomes `done` with `disposition: reported` and where
  the report was read; its batch position, files and submission stay, nothing is charged to the dispatch budget,
  and no session starts. A review that is only in a run's workspace is still awaiting landing and settles nothing.
  "Reported" says the review is published, no more: it may still hold open proof obligations, and `next` says so
  in `forTheUser`. Relay those lines.
  `python3 llm-dlc/tools/brief_queue.py reconcile --dry-run` lists every Proof Workflow entry by name, pull
  request and assessment, with its landed report or its next step or blocker, and what would be settled; it takes
  no lock and writes nothing, so any session may run it. Without `--dry-run` it settles as `next` does. Use the
  dry run for the report the user asks for at a handoff or a hold. Removing an entry, and resuming a held queue,
  stay the user's.
- **An entry a run submitted waits for that run.** A `prove` called from inside a run records the run on the
  entries it makes (`generatorRun`): the run produces those reviews itself. The queue starts nothing for such an
  entry while the run is under way, or has stopped with commits that are not landed; `status` shows
  `waitingFor`. One after the other, the queue waits at such an entry (`next` reports `waitingAt` and how to go
  on); on the assembly line it is passed over and the entries behind it stay eligible. Once the run has landed,
  the entry is settled by its landed, reported review or is an ordinary entry again. When a stopped run will never
  be landed, `brief_queue.py set NAME generatorRun=none` gives the entry back; say so to the user first.
- **A session handed over near its compaction point is compacted first.** A domain start that continues a session
  (`session=previous`, or an id) measures its context from the usage counts of its log. At or over
  `handoverCompactAt` (450k) the queue's setting `handover` decides: `compact` (the default) starts the run with
  `single_run.py start --compact-first`, so the session is compacted before the run's first text; `new` starts a
  new session and says the one before was near its compaction point; `off` measures nothing. The start's report,
  the entry and the queue's log carry what was measured and done (`handover`). A compaction that does not end well
  is said in the run's record and the first cycle starts all the same. On 2026-12-03 a session carried across
  three briefs compacted itself mid-cycle at 585,691 tokens with nothing committed since the cycle began.
- **The Proof Workflow's spend cap counts what the phases really cost.** Each phase is charged what its run's turns
  reported, each turn at its own cost (`llm-dlc/tools/session_costs.py`), and a reservation while it runs or has
  reported nothing. `python3 llm-dlc/tools/brief_queue.py assembly` shows the cap as it stands (`spend`) and every
  phase (`usage.phases`). When `next` reports `configured model spend budget exhausted`, nothing more is admitted:
  what runs finishes and lands as usual. Tell the user the figures. Raising the cap (`assembly maxSpendCents=N`) is
  theirs, never the watcher's. The ledger is not reset between waves: the cap is over everything the queue has
  admitted since the ledger began.
- **A hold pauses the queue between briefs.** When the user asks to pause after the run under way (to work on the
  code by hand, say), run `brief_queue.py hold --reason "..."`. The handover goes on as usual: `next --finished`
  still lands the run, checkpoints develop and clears what is safe to clear, but it starts no run (no generation,
  setup or domain run) and says so. `status` shows the hold. Only the user ends it: when they say to resume, run
  `brief_queue.py resume` and then `next`, which starts what is due from develop as it is then. To pause after a
  later brief instead, set it `brief_queue.py set NAME holdAfter=yes`: the briefs before it run on, and the queue
  holds itself once that brief is done.
- **"Finished" is your judgment, as `stop` is.** A setup run that stopped to wait on its jobs is not finished:
  `single_run.py jobs`, then `start`, as [`setup.md`](setup.md) says. The setup run is watched by that page's rules,
  and the domain run by [`SKILL.md`](SKILL.md).
- **A waiting brief makes a plateau a reason to stop.** The user wants runs to go on while they advance. But when
  a brief is waiting and the run has had two cycles in a row with no claim decided, answer `stop`, give that as
  the reason, and hand over with `next --finished`. The question itself names what waits (`cycle.waitingBehind`)
  and the run's stopping point (`cycle.stoppingPoint`): a run past its stopping point, with briefs behind it,
  stops.
- **When a client refuses a session** (Codex's cybersecurity filter, say), start the brief's domain run again by
  hand:
  - use a new name and a new session, with the queue's prompt files (`~/.cache/in-the-loop/prompts/NAME-*.txt`);
  - point the queue at it with `brief_queue.py set NAME run=NEWNAME`;
  - for later briefs to continue the new session, nothing is needed: `previous` follows the queue's last start of
    the same client, kept per client, so a Codex brief never continues a Claude session or the reverse. For a run
    started by hand, record it with `brief_queue.py defaults --last-session ID --last-session-client CLIENT`.
- **Report from the queue:** `brief_queue.py report` gives each brief's runs, legs and landing.
