# A queue of briefs

An ordinary multi-PR brief can select `proofMode=whole-brief`. The normal watcher seals generation and setup across its full roster. Its phase status names the one owner, waiting jobs and any withheld positions. Use `brief_queue.py batch prepare` for selected later preparations. The active family owns the domain turn. [Whole-brief commands and recovery](../../../llm-dlc/whole-brief.md)

A page of the [`orchestrate-run`](SKILL.md) skill: read it in full before you add to the queue or hand over between
two briefs, and again after a compaction. What [`SKILL.md`](SKILL.md) says of every run holds here too.

Domain work follows the queue’s turns. A user can authorize a queued brief’s setup phase to run earlier.
The queue is data, not your memory: [`llm-dlc/tools/brief_queue.py`](../../../llm-dlc/tools/brief_queue.py)
keeps it in `llm-dlc/loop-summaries/queue.json`, logs every change to the committed `llm-dlc/loops/queue-journal/`
(a file a line since 2026-12-07; the lines before are in `llm-dlc/loops/queue.jsonl`, frozen),
and does the handover between two briefs. Any session may add, move or remove a brief; a session that takes the
watcher's place reads `brief_queue.py status` and carries on.

- **Verification while away.** Check `python3 llm-dlc/tools/sync.py writer upcoming --attention` and `python3 llm-dlc/tools/sync.py writer verification status`. Reopen the exact batch, owner generation and leg with the watcher and pipeline before continuing a setup. The worker can settle receipts without advancing a phase. Preserve uncertain starts, failed hooks and withheld results for inspection. A mixed owner, unexplained shadow difference, stale grant or missed decision calls for the operator to return to watcher mode. Never change the grant, reopen blocked work, or infer dispatch authority from a heartbeat. [Grant and rollback](../../../llm-dlc/specification.md#maintenance-verification-grant)
- **Intake is interactive by default.** Follow [the intake skill](../intake-brief/SKILL.md) and [preferences](../../../briefs/preferences.md). At the start of a watch and after recovery, check `brief_queue.py intake list`. During `brief_queue.py watch` look for `flags.intake`, and during `single_run.py wait` look for `kind=intake`. Surface manual submissions to the user. Never infer approval from a file's contents. Assess only explicit auto drops autonomously. Keep incomplete or ambiguous ones separate for user action. Resume a pending approved transaction with `brief_queue.py intake resume NAME`. Handle other landings first when due. Continue the watch during idle periods if commissioned to watch for new work. A new admission respects the queue hold and existing capacity rules.
- **Earlier inputs.** Explicit `brief_queue.py inbox` imports the legacy external inbox. Only an explicitly configured `BRIEF_QUEUE_INBOX` enables its import on handover. Use `add` for legacy and portable files outside the new inbox. New reviewed admissions go to `briefs/accepted/` and pin the plan. Inspect `python3 llm-dlc/tools/brief_queue.py defaults` for future settings.
  Check the admitted plan and actual launch for a particular run. Reuse a domain session only for the
  same kind and client. The product [fixer review](review.md) keeps a separate session.

  `add` prints the kind it took the brief for, the texts that gives, and what each phase will run with and where
  each setting comes from (`runsWith`); `kind=product` or `kind=pull-requests` says so where it took it wrong.
- **The settings of a kind** are in one committed file beside the texts,
  [`llm-dlc/loops/brief-kinds.json`](../../../llm-dlc/loops/brief-kinds.json): the client, model and effort
  (`effort` is the client's reasoning effort; there is no second setting for reasoning), the session policy, the
  handover and its compaction point, the setup model and effort, the pre-landing review settings (`reviewClient`,
  `review`, `reviewEffort`, `reviewSession`, `reviewCycles`, `reviewHandover`, `reviewCompactAt`), the template, and the
  brief author's settings for a list. It covers `pull-requests`, `product`, and the Proof Workflow's three phases
  (`proof-generate`, `proof-setup`, `proof-domain`), which were constants in `single_run.py` until then.
  - An entry's settings resolve in this order: its own (`KEY=VALUE` with `add` or `set`, or `queue.KEY: VALUE`
    lines in a `---` block at the brief's top), then its kind's, then the queue's defaults (`defaults KEY=VALUE`).
  - `brief_queue.py defaults` shows every kind, with what an entry of it resolves to and where each value comes
    from. `brief_queue.py defaults --kind KIND KEY=VALUE ...` changes a kind: it checks that the client, model
    and effort go together and that the template is there, logs the change and commits the file. `KEY=` takes a
    setting off the kind; `--new` defines another kind of brief, which `kind=NAME` then names. It is yours or
    the user's to run: it is refused from inside a run, whose agent says in its report what should change.
  - For legacy entries, a kind's settings are read when a phase starts, so a change reaches every entry of the kind that has not
    started that phase. **An entry queued before the file existed (2026-12-04) has no kind's settings** and
    resolves as it always did, its generated brief included; `previous` for it is the client's last session.
  - A Proof Workflow phase always starts in a session of its own. That is the dispatcher's rule, not a setting,
    and `defaults --kind proof-domain session=...` is refused.
  - Each run's record names what it was started with: the queue's `start` line, the entry (`ranWith`) and the
    run's own record (`queue` in its `watch.json`) hold the entry, the phase, the kind and each setting with
    where it came from (`entry`, `kind NAME`, `queue`, `built-in`, or `dispatcher`).
  - A campaign over pull requests that should have the product texts and stay on Codex names both
    (`kind=pull-requests prompt=aspirational-product`), or a kind of its own: `kind=product` alone now means
    Claude Fable as well.
- **Verbatim product domain.** On an individual reviewed product brief use
  `intake update NAME --set prompt=verbatim` with both inline texts naming
  `{brief}`. This omits the extra paragraphs and keeps native subagent tools
  available under the client's own settings. Preserve trailing newlines when
  supplying the texts. For a held, explicitly interrupted domain with no
  commits, add `--restart-domain` to the preview and confirmation. Follow
  [the restart procedure](../../../llm-dlc/durable-briefs.md#verbatim-product-texts).
  After authorized resume, plain `next` starts a fresh run. Do not continue
  or finish the old one.
- **A queued brief's texts** are changed in one step, with the entry: `brief_queue.py set NAME first="..."
  continue="..."` gives the domain run's two texts inline (`{brief}` stands for the brief's path), and
  `setupFirst="..." setupContinue="..."` the setup run's (`{brief}` and `{record}`), and
  `reviewFirst="..." reviewContinue="..."` the pre-landing review run's (`{brief}`, `{base}`, `{head}`, `{commits}`,
  `{domain_run}`, `{section}`). Each is checked when it is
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
  - *It states a stopping point or declares itself open-ended.* For bounded work, `## Stopping point`
    says what someone else can check and what is excluded. For `queue.ending: open`, use
    [Direction and progress](../../../briefs/README.md#open-ended-briefs-north-stars). Review any
    intake warnings with the user. Judge the run by the [verdict rules](SKILL.md).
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
- **A product brief may delegate a round of proofs and wait for it.** Its run stages the round
  (`brief_queue.py delegate FILE`) and ends its turn; when its assessment shows a staged round (`stagedRound`),
  the word is `await-round` (`single_run.py answer NAME await-round`), then `next --finished` as at any handover.
  The queue releases the round, works one family at a time, and starts the brief again by itself when the round
  is back: don't requeue it, and don't land or continue a run of a parked family. While the round is out the
  brief holds no run for you to wait on: wait on the queue itself, `brief_queue.py watch` as a background task,
  which polls the dispatcher every 30 seconds and returns when something was landed, started, sealed or set
  aside, and once for each phase that has ended and is not landed. Turn order is changed with `move` and
  `families park`, never with the dead-letter list; a run a provider's filter stopped is held with
  `hold NAME --policy provider-filter-stop --reason TEXT`. `brief_queue.py rounds` and
  `brief_queue.py families` say where things stand
  ([operating notes](../../../llm-dlc/operating-notes.md#a-briefs-rounds-and-the-one-family-queue-what-the-watcher-says-and-does)).
- **An interrupted brief can wait for its turn.** If a plain domain was explicitly stopped with `stop --now`
  and its family parked, use plain `brief_queue.py next` to yield once the selected stop receipt is complete
  and the run has no commits. A clean workspace can have advanced through admitted commits from other work.
  A configured review can still be pending if it has never started. Leave the stopped run pending.
  When the park lifts and the family is active again, continue that same run with `single_run.py start RUN`.
  Use `--finished` only for work that actually finished.
  An earlier start refusal for unlanded workspace commits is rechecked automatically after they land.
- **The handover is `brief_queue.py next`.** Run it when a brief's run has finished, with `--finished RUN`, and when
  the queue has nothing running. It does every step that is due and records each:
  - land the run;
  - checkpoint develop;
  - clear the work folders of failed jobs whose originals are in the archive;
  - move the workspace onto the line;
  - consume a verified early handoff when available. Otherwise, start the next brief’s setup if required,
    land it and deliver its notes. The domain run takes the brief’s own session policy.
  - When a brief's domain run finishes and `review` is enabled (default for `product`, skipped on intermediate
    `await-round` pauses or when `review=none` / `--no-review`): start the pre-landing fixer run (`review-start`,
    [`review.md`](review.md)) in the same workspace on top of the unlanded commits. A `reviewPending` report
    needs a retry or a recorded watcher waiver. When fixes go beyond review notes or generated traces,
    `final-start` returns them to the original domain session for one cycle. Watch the returned run and
    give its name to `next --finished`. A failed final pass warns and the queue lands clean committed work.
    The watcher lands the workspace once (`domain-land`), mirrors `## Review & Fixer Notes`
    back to the external brief if one exists, checkpoints develop, and moves on to the next brief.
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
  the user's decision: the command does not check who runs it, so don't run it without their word. Since 2026-12-04 the cap and `maxStarts` are held against the current wave
  (`limitScope=wave`, the default: from its first admission to the moment nothing of it is open: the dispatcher has no Proof Workflow entry left, or no phase of an entry in the queue is open, no case is in flight and every entry it still has was added after the wave's last admission), a submitted batch, a stated period or the ledger's lifetime, and either may be
  `unlimited`; the ledger's lifetime totals are kept and shown whatever the scope.
- **A Proof Workflow wave runs without you, except for what takes judgment** (since 2026-12-04; `autoLand=1`).
  Each look of `single_run.py wait` polls the dispatcher, which reads where every stopped phase stands from its
  own records and the runner's:
  - a run that ended by itself, with none of its own jobs outstanding, is landed, and the next phase is admitted.
    No `next --finish` is needed for it;
  - a setup that ended by itself without its `## Setup record`, or with a record that says its plan incomplete,
    is continued in its session instead (`owed` in the report, `setup-continued` in the log), and so is one whose
    handoff, written when it landed, the proof stage would refuse: once for each of the three, twice in all. Don't
    continue such a setup yourself, and don't write its record: where it landed without one, the notes step has
    `jobs/setup.py record` write it;
  - a run that stopped with jobs of its own still out is *waiting*: it holds no running slot and no session, its
    case stays open (the cap `inFlight`), and when its jobs are back it is continued in its session as soon as its
    stage has a running slot (`single_run.py jobs` and `start`, done for you). Such a continuation is a leg of
    the phase that was admitted: it is no start against `maxStarts`, reserves nothing more, and is made also
    when either limit is reached;
  - a run that did not end by itself is yours: an error, a stop you or anyone asked (`single_run.py stop` and `cycles RUN 0` record
    it in the run's state, since the loop deletes the command once it has taken it; a stop typed at the loop's own terminal is not recorded), a sign-in, a run whose record
    or whose jobs could not be read, and a run that ended with a job of its own that never ran and will not start
    as things are (blocked, held, unschedulable, invalid). `wait` returns `attention` with the run and the reason,
    once, and again when the reason changes. Continue it (`single_run.py start RUN`) or land it as it is (`next
    --finish RUN GENERATION`, which works as before for any stopped phase). A sign-in is neither: it waits for
    the person;
  - a landing that is refused frees its slot at once, its phase is closed at what its turns cost and marked as
    awaiting a decision, and its entry goes to the dead-letter list. You are told at the next look that has
    nothing else to hand you, also when that entry was the last one the dispatcher had. It stays there until the decision is made and `brief_queue.py release NAME` asks
    again. One kind returns by itself: a refusal the queue can ask again without landing (uncommitted files in
    the run's workspace, a decision no person is recorded as having taken, a conflict with the line, a file the
    phase may not land) is asked after each landing, and returns when it is gone;
  - To retire a sealed member or a provider stop from the attention list, record its outcome and evidence
    with `brief_queue.py archive --entry NAME OUTCOME "reason"`. Outcomes are `recovered`, `superseded`,
    `policy-held` and `successor-planned`. Repeat `--entry` for a batch. Preview with `--dry-run`.
    Read the original blockers and decisions with `brief_queue.py list --archived --json`. Holds still apply.
  - an entry with a named blocker (a frozen routing that leaves the case open, a setup handoff the domain gate
    refuses, a brief or notes step that fails, a start that fails three times the same way) leaves the queue for the
    **dead-letter list**, with its state, its records and its place, and the queue goes on to what is behind it,
    briefs included. An entry whose routing or handoff refuses is set aside wherever it stands in the queue, also
    behind a brief. After each landing the queue makes, every entry of the list is asked again against the landed
    line, and one the line has unblocked returns to its place: the log's `unblocked` line names the commit. A
    commit that is no landing of the queue's (its own log lines, a session's commit on the line) asks nothing
    again; `release NAME` does, for one entry. A step or a start that failed is tried again after a landing, twice
    at most. `brief_queue.py list` shows the list, `blocked` what the next `next` would set aside (it reads only),
    `hold NAME` keeps an entry there (or puts a started entry with no phase running there, and gives back the
    reservation of a phase that stopped and has not landed), `release NAME` ends that and asks again. A hold a
    person set is a person's to end.
  A whole submitted batch can be held in the list (`hold --batch ID --reason TEXT`, kept in the committed
  `llm-dlc/loops/dead-letter-holds.json`); ending a batch's hold and reopening a withdrawn generation
  (`reopen NAME --generation G`, `--dry-run` for anyone) are a person's. An entry whose routing is frozen is not
  unblocked by a better classifier: `list` offers `reassess NAME KEY`, which records today's decision beside the
  frozen one under a new key; using it is the user's choice.
- **No queue command waits behind a whole landing.** `next` holds the handover's lock while it works, not the
  queue's: `add`, `set`, `move`, `remove` and `hold` change the queue at once while a landing is under way, and
  what they change is brought together with what the handover did when it saves. Each then commits its line of
  the log, and that commit can wait for the one `sync.py` step the landing is in: the command says so (`the
  commit of ... is waiting for ... to finish with this repository`). A second `next` during one says who is at
  work, since when and for what (`busy`) and does nothing. A command that has to wait for either lock says the
  same and gives up after a stated time (60 s for the queue's own, 120 s for the handover's). Two exceptions:
  the handover's own save waits until it has the lock, since what it did is in no file yet; and `prove` holds
  the queue's lock across the commit of its inputs, so a command behind a `prove` may be told to try again.
- **`move` takes a started Proof Workflow entry** whose phases are not running, and commits its line of the log.
  It says why when it cannot move an entry (a run under way, the dead-letter list, a started brief of the Brief
  Workflow).
- **A hold pauses the queue between briefs.** When the user asks to pause after the run under way (to work on the
  code by hand, say), run `brief_queue.py hold --reason "..."`. The handover goes on as usual: `next --finished`
  still lands the run, checkpoints develop and clears what is safe to clear, but it starts no run (no generation,
  setup or domain run) and says so. `status` shows the hold. Only the user ends it: when they say to resume, run
  `brief_queue.py resume` and then `next`, which starts what is due from develop as it is then. To pause after a
  later brief instead, set it `brief_queue.py set NAME holdAfter=yes`: the briefs before it run on, and the queue
  holds itself once that brief is done.
- **"Finished" is your judgment, as `stop` is, for a brief of the Brief Workflow** (the Proof Workflow's phases are
  read from their records, above). A setup run that stopped to wait on its jobs is not finished:
  `single_run.py jobs`, then `start`, as [`setup.md`](setup.md) says. The setup run is watched by that page's rules,
  and the domain run by [`SKILL.md`](SKILL.md).
- **Open domains** (`cycle.ending` is `open`) continue while they advance the brief's direction.
  Stop after two consecutive cycles without new capability or evidence, on repeated failure, when
  the user is needed or on a person's hold. Waiting briefs alone do not end the run. Respect `holdAfter`.
- **For bounded runs a waiting brief makes a plateau a reason to stop.** The user wants runs to go on while they advance. But when
  a brief is waiting and the run has had two cycles in a row with no claim decided, answer `stop`, give that as
  the reason, and hand over with `next --finished`. The question itself names what waits (`cycle.waitingBehind`)
  and the run's stopping point (`cycle.stoppingPoint`): a run past its stopping point, with briefs behind it,
  stops.
- **When a provider's filter stops a run** (Codex's cybersecurity filter, say), hold the entry with
  `hold NAME --policy provider-filter-stop --reason TEXT`, record the case, the step and the stop's words in
  VF-061 (`verification/findings.md#vf-061`), and let the queue go on. Never retry the same material or give
  it to another model or client. That would be a way round the filter (the user, 2026-11-27).
- **When a session is lost, or the user asks for a fresh one after a filter stop,** start the brief's domain run
  again by hand:
  - use a new name and a new session, with the queue's prompt files (`~/.cache/in-the-loop/prompts/NAME-*.txt`);
  - point the queue at it with `brief_queue.py set NAME run=NEWNAME`;
  - for later briefs to continue the new session, nothing is needed: `previous` follows the queue's last start of
    the same kind and client, so a Codex brief never continues a Claude session or the reverse, and a product
    brief never a campaign's. For a run started by hand, record it with `brief_queue.py defaults --last-session ID
    --last-session-client CLIENT --kind KIND` (without `--kind` it is told for every kind of that client).
- **Report from the queue:** `brief_queue.py report` gives each brief's runs, legs and landing.
- **Which session worked which brief:** `brief_queue.py report NAME` lists every session that worked the brief, in
  order, one line a leg of each of its runs (a restart after an error or an expired login is a second leg of the
  same run), with the leg's time span, its cycles and how it ended. `report --session ID` (the beginning of the id
  is enough) lists every brief and phase that session worked, what it was forked from, and whether `previous`
  continues it; `report --sessions` lists them all, and `--since 2026-12-02` keeps what ran from then on. It
  reads the queue, its log and the runs' own records, and writes nothing, so it is safe at any time and from any
  workspace. A line marked `reconstructed` is from before the queue kept its sessions record (2026-12-04); what
  no record holds is said, not guessed.
- **Several briefs of one kind at once are built and switched off.** A kind may have a count of agents beside its
  settings (`defaults --kind KIND agents=N`); no kind has one, and you do not set one: raising a count is the
  user's, at their terminal (the command refuses it from a session). What it does when it is on, so that you know
  the reports:
  - up to N briefs of the kind are at work at once: the first in the queue's workspace and the kind's own
    session, each further one in a jj workspace of its own (`agent-KIND-NAME-…`) and a session **forked** from
    that one, so it starts with what the session knows. The entry is marked (`agent`), `next` lists it under
    `alsoAtWork`, and its `start` line and run record name what it was forked from and at which point (the time,
    the line's commit, the length of the parent's transcript);
  - `session=previous` keeps meaning the kind's own session: a fork is never continued by a later brief;
  - only a client that can fork a session may have a count above 1 (Claude Code today): a cold session beside a
    warm one is refused, and so is changing the kind to such a client while its count is above 1;
  - landing stays one at a time. `next --finished` speaks for the only run that has stopped; when two have, it
    refuses and you say which finished, `next --finished RUN`, in the order they did. A conflict between two
    briefs' landings is handled as any landing that conflicts;
  - the lane ends at the first entry that is not a brief of the same kind (or has a generation phase, or a
    client that cannot fork): no entry is passed that has not started.

## Early setup

`brief_queue.py preparation` shows the queue-wide limits and current activity. A new queue allows one
early setup at a time and two prepared ahead. Show proposed changes with `preparation --concurrency 2 --ahead 2 --preview`.
Respect the user’s limits, holds and family restrictions. Use `preparation --pause`
or `preparation --resume` for advance work when authorized. Keep the main queue hold separate.

- Require the user’s permission for that brief, including any standing instruction that clearly covers it.
  A file can propose early setup. Its text alone grants no authority. For an ordinary legacy entry use
  `brief_queue.py set NAME earlySetup=yes`. For reviewed briefs use `/update-brief` with `--set earlySetup=yes`.
  Use `no` to return to ordinary setup. A roster keeps its `batch prepare` procedure.
- Let `next` or `watch` dispatch. Check `intake list` and `intake show NAME` for the preparation run even
  while the entry is queued. Use `single_run.py wait RUN` and the [setup checks](setup.md). When more
  work is needed, continue that same setup with `single_run.py start RUN`. Wait for any jobs it still needs.
- After accepting its result use **`brief_queue.py next --finished RUN`** with that exact run name.
  Always name the run while preparations overlap. Let the queue deliver the handoff and keep domain
  work on its existing turn. Never start a second setup or a domain run by hand to advance it.
- Review a blocked preparation’s reason. Use `brief_queue.py preparation --retry NAME` when the blocker
  clears, or `brief_queue.py preparation --skip NAME --reason TEXT` for ordinary setup when due.
  Skipping leaves the setting intact. Retain stale and cancelled attempts as history. A ready handoff
  still needs the queue’s input checks before use. See [early setup](../../../llm-dlc/early-setup.md).
