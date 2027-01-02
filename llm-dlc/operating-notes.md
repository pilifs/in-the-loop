# Operating notes

Start with [shared instructions](../CLAUDE.md) and [standing decisions](#decisions-of-the-user-that-are-written-nowhere-else).
Read the section for the operation ahead. If a problem spans several, follow each relevant route.

| Before you… | Check |
|---|---|
| Work in a new checkout | [Fresh workspace](#a-fresh-jj-workspace) and [scratch location](#temporary-files-stay-off-tmp) |
| Recover shared edits | [Stale workspace](#a-workspace-that-goes-stale) and [commit only your files](#a-commit-from-a-working-copy-that-several-sessions-share) |
| Merge or land work | [Merging committed lines](#merging-lines-that-both-committed) and [landing conflicts](#a-landing-that-conflicts) |
| Run the default tests | [When they are due](#the-default-test-run-belongs-to-a-promotion-not-to-a-landing) and [machine budget](#the-machines-budget) |
| Build separately | [Avoid stale build output](#a-library-built-apart-from-the-checkout) |
| Repair a damaged `itl` journal, or get one back on a new machine | [The daily backup](#the-daily-backup-of-itls-journals) |
| Fetch externally | [Request limits](#requests-to-the-web-are-plain-few-and-one-at-a-time), [web reading](#reading-the-web-the-headless-browser-is-for-reading) and [build inputs](#fetches-of-a-builds-inputs-go-through-one-queue) |

A rule that another agent would need is written here or in `CLAUDE.md`, not only in a client's own memory.
"The user" is the person who runs this repository. A date is when the rule was learned or decided.

## One run skill since 2026-11-27: what a session from before then has to drop

On 2026-11-27 the user had the repository converge on one run skill, `/orchestrate-run`. A watcher started before
that day, a session that was compacted, or a client's own memory may still hold the older names.
[`retired.md`](retired.md) is the register of what went. In short:

- **The skill** is `orchestrate-run`; it was `single-agent-run` ([`retired.md`](retired.md#single-agent-run)). Its
  commands did not change: `single_run.py`, `brief_queue.py`, a run's folder
  `llm-dlc/loop-summaries/single-NAME/` and its decision record `single-NAME`. A watcher reloads the skill by its
  new name. The one page was split: beside `SKILL.md` are `setup.md`, `generation.md`, `queue.md` and
  `redaction.md`, and a watcher reads the page of the kind of run it is watching, in full.
- **Gone, with nothing to call in their place** (each has an entry in `retired.md`): `brief_run.py` and
  `run-streams.sh` (a brief's streams, their inboxes, the integration line, the helpers), `watch.py` and
  `prove-loop.sh` (the proof loop over examples), `verification-loop.sh`, `feature-loop.sh` under any name but
  `single-agent`, and the plugin with `mode.py`, `promotion.py` and runtime mode. `python3 llm-dlc/tools/retired.py
  list` prints every name.
- **Moved:** what `watch.py preflight NNN` said is `python3 examples/tools/preflight.py NNN`, and its
  `startup-facts` and `public-observation` are `python3 examples/tools/observe.py` (the proof-loop entry of
  `retired.md`). `single_run.py land NAME` asks the canonical writer to land a run.
  For a preview use `python3 factory change preview REV`.
- **The queue is the watcher's.** No verification loop keeps it, and a watcher no longer defers to another kind
  of run: `single_run.py wait` collects and commits results and starts the runner whenever its run keeps the
  queue (`--no-verification` leaves it alone).
- **A landing that conflicts** is resolved as the section of that name below says.
- **Before the queue resumes after the change**, its watcher checkpoints `develop` and updates its own memory and
  procedures from the register (the user, 2026-11-27).
- **A procedure of your own that names one of these** (a memory, a note, a text that points at an old command)
  is out of date. Check it against the register before acting on it, and correct or drop it.

**Why:** three watchers implemented one protocol three times, agents kept reaching for the wrong run skill
(VF-045, VF-072), and a session's memory of a command outlives the command.

## Temporary files stay off /tmp

On the machine these loops run on, `/tmp` is memory (a tmpfs) with a quota per user, and test runs leave a great
deal there. On 2026-11-18 it filled (about 1.45 million files, VF-036): every shell command still ran, but its
output was lost ("Disk quota used up", EDQUOT), and shell here-documents failed. On 2026-11-17 it ran out of
inodes instead and no command could start (ENOSPC: check `df -i /tmp`).

- Keep the `TMPDIR` you were given for tests, probes and scratch files. Each run gets one of its own, and its loop
  [copies that folder and no other](../build/orchestration/runs/scratch_copy.py). If none is set, choose one under
  `~/.cache/in-the-loop/`. Redirect a command's output to a file there when the shell loses it.
- `test_costs.py run` gives its tests a temporary folder of their own inside your `TMPDIR` and removes it at the end
  (since 2026-12-23). A test started directly still leaves its files in `TMPDIR`.
- Never put `TMPDIR` inside the checkout for a test run: `llm-dlc/tools/test_claude_setup.py` and
  `test_performance.py` then fail, because the repository's `CLAUDE.md` turns up above their fixtures.
- Deleting what is already in `/tmp` is the user's decision: a run under way has live folders there.

**Why:** a session that cannot see its commands' output cannot work, and one that clears `/tmp` breaks another
session's tests.

## Agents may write anywhere under /srv/in-the-loop

Since 2026-12-10 the heavy folders move to the storage drive mounted at `/srv/in-the-loop`:
`~/.cache/in-the-loop/git-mirrors` and `~/.cache/in-the-loop/readiness` are bind mounts of
`/srv/in-the-loop/cache/*` (in `/etc/fstab`), and Cargo's build folders go to `/srv/in-the-loop/cargo-targets`.
Every agent's sandbox lets it write anywhere under that drive, so that `cargo test` and a build there are not
refused:

- Claude Code: `permissions.additionalDirectories` names `/srv/in-the-loop` in the user's
  `~/.claude/settings.json` as well as in the project's `.claude/settings.json`. The project's entry alone is not
  enough: Claude Code ignores a project's `additionalDirectories` in a folder whose trust dialog nobody accepted
  ("this workspace has not been trusted"), and the queue's workspaces are new folders nobody opened. Probed on
  2026-12-10 (CLI 2.1.341): with the user's entry, a headless `--permission-mode auto` worker in an untrusted
  folder listed the drive among its working directories and wrote, edited and ran Bash there without a denial.
  A new machine needs the user's entry set again.
- Codex and Antigravity: their writable roots, in `build/orchestration/clients/agent_client.py` and
  `build/orchestration/clients/agy_client.py`.

The bind mounts carry `nofail`: if the drive is not mounted at boot, the two cache folders are there but empty,
and a job that finds no receipt or mirror fetches again onto `/`. When the readiness store or the mirrors look
empty, check `findmnt /home/filip/.cache/in-the-loop/readiness` before anything else.

**Why:** `/` (1.4 TB) filled to under 10 GiB on 2026-12-10 while the 3.6 TB drive stood nearly empty, and a
Cargo build folder moved there is refused to any worker whose sandbox does not name it.

## The default test run belongs to a promotion, not to a landing

The user's decision, 2026-11-18: the default test run (`python3 lib/tools/test_costs.py run`) was one of the
biggest bottlenecks of a run with frequent merges, so after a merge it ran only when due
(`python3 lib/tools/default_run.py after-merge`). Since the process-plumbing brief of 2026-11-21 it is owed only
at a promotion to `main`, which runs it itself when no passed run covers the commit: not
when an example is done, not when a stream or a run lands, not after a merge. A checkpoint to `develop`
(`sync.py checkpoint`) runs none and confers no test status. Since 2026-12-24 an agent runs it for a development
question only when the user asks, with `after-merge` (in a memory cap of its own) rather than the bare run. And: tests are
never run because `lib/tests/costs.json` changed. The inventory is an indicative file, left to evolve; no rule
selects tests from it.

**Why:** the run takes minutes and gigabytes, and it ran after every merge; a `--changed` run that took in all
of `cargo test` because `costs.json` had changed filled a stream's memory and got it killed (VF-037).

## A commit runs the quick tests and the replays

**Choose the narrowest authorized scope.** The assignment and its frozen terms control.
Preview each request with `--dry-run` first. Keep the [full numbered selection](../lib/README.md#how-changed-tests-are-selected).
Check the targets, gaps, timing exceptions and possible redraws. A preview proves neither permission nor execution.
For a current change or hand-resolved merge omit `--from BASE` to compare every parent.

| Situation | What to do |
| --- | --- |
| Ordinary precommit check | Preview and run `python3 lib/tools/test_costs.py run --changed`. Add `--from BASE` for a series. Run the reached quick targets and selected replays. Ordinary sampling and edited methods can include slower tests. |
| Quick-only Python file | Preview `python3 lib/tools/test_costs.py run FILE --quick-only --dry-run`, then use `python3 factory test run FILE --quick-only` within permission. A file has no draw or replays. It leaves the series due. Never start the file or unittest directly. |
| Quick-only change or series | Preview `python3 lib/tools/test_costs.py run --changed --from BASE --quick-only --dry-run`, then use `python3 factory change check --from BASE --quick-only` for that same scope. Only automatic inclusion of `factory/test_borders.py`, `llm-dlc/tools/test_architecture.py` or `verification/test_workflow_replay.py` permits their slower methods. Naming a file, editing a method or drawing it for remeasurement earns no exception. |
| All slower methods excluded | Add `--no-slow-exceptions` alongside `--quick-only` in **both** commands. Even the three automatic suites must pass this check. Other limits on files, methods, time or resources still apply. |
| One slower method by name | Only outside quick-only or stricter limits, one may run by name, once, if it checks the exact change. Record its selector, reason and result. Respect the tier, resource and queue rules. |
| Full slower run | Only the user decides when to run `python3 lib/tools/test_costs.py run --changed --from BASE --slow` on the integrated line with full recorded history. BASE is the last covered commit. The old spelling `--indirect` has the same restriction. No agent initiates either, including through delegation, at review, merge or landing. |

These quick-only examples cover default-tier requests. Use the applicable procedure for another tier or Rust alone.
The guard checks Python. Keep any [Python worker limit or language restriction](../lib/README.md#how-changed-tests-are-selected)
the same at preview and launch. Inspect any accompanying Rust targets separately. A slower method has three valid
retained times **all above 0.2 seconds**. Exactly 0.2 is within the limit. A shorter history can allow selection
without establishing speed. Tier skips still apply. Preserve discovery of genuine new tests.

For broad quick-only work choose a fresh isolated cache **before preview**. Seed only
`in-the-loop/python-case-seconds.json` under that cache root from the permitted baseline. Verify the copy
and keep the same environment and inputs through launch. Never clear history, remove an existing optional list
or switch inputs after refusal to get a pass. Preserve ordinary sampling. Launch checks its own draw.
Stop the affected request for a conflict or unresolved eligibility. Keep the original refusal and log,
recover incomplete output from that invocation and report the omitted work and owner. No redraw, direct
invocation or alternate wrapper. Resolve missing or corrupt inputs and parent comparisons before proceeding.
Continue independently permitted checks.

At handoff report base, candidate, scope, run IDs, actual draw, attempts, skips, retries, excluded or pending
tests, guard gaps and replay differences. Say the slower suite hasn't run. Keep long lists by private reference.
Use [the saved invocation](../verification/experiments/tokens-review-test-claims/README.md#check-one-claim)
to settle a named result. A zero exit, a preview or a passing neighbor cannot establish a pass.

A replay that differs fails nothing. The change may intend it. Whoever makes the change says why with
`python3 lib/tools/replay.py accept`, and the reviewer reads the reasons.

**Why:** on 69 recorded changes with a real failure, the tests that use a change directly showed 44 of the failures in
four and a half minutes. The quick tests of everything it reaches show 54 in seconds. The price is that a break which
only a slow test notices shows after the landing, when the user has them run. On 2026-12-24 slow runs of 17 to 55
minutes, four of them at once, overloaded the machine and held up the landings, and each new merge asked for another.

## Checkpoints and the private archive

- `sync.py checkpoint --rev REV` is how code reaches the remote between promotions, and it is the watcher's to
  run ([`specification.md`](specification.md#checkpoints)). It never forces: when `develop` moved on the remote,
  fetch and bring the line onto it. A refusal names the path or commit and the kind, never the value; a
  credential that reached a commit is taken out of the history before the line is checkpointed, not waived.
- A checkpoint applies the redaction decisions of the commit it pushes. After the user accepts a value
  (`sync.py review accept ID --checkpoint REV`), the decision is a commit on the line (the command makes it), and
  the checkpoint to ask for is of that commit or a later one, not of `REV` again. An acceptance in a checkout's
  files that no commit holds clears nothing, from any workspace.
- What a checkpoint opens to read: gzip, zip, xz, zstd, bzip2 (nested to four levels, 512 MiB opened) and UTF-16
  text. What it cannot open it refuses, and no acceptance clears that: an encrypted zip, a 7z, a rar. Commit the
  files themselves, or keep the archive out of the tree (the private archive is where whole outputs go). A
  replace ref or a graft in the repository stops a checkpoint before it reads anything: `git replace -l` lists
  the first, and removing them is the user's.
- Once a commit is on `develop` it is immutable for jj (the repository's `immutable_heads()` names
  `develop@origin`): `sync.py commit` no longer stamps it, and `jj describe` on it is refused. Don't work round
  that with `--ignore-immutable`: others have fetched the commit.
- `sync.py release --rev REV` (since 2026-12-02) moves `main` forward to the commit of `develop` itself and tags
  it; it makes no commit and merges nothing back ([`specification.md`](specification.md#promotions)). It is the
  user's to request. Tags retain `promotion-alpha/<commit>` for compatibility. What an
  agent may run without asking is what changes nothing: `sync.py release --rev REV --dry-run` (the review view
  and what would block), `release rehearse --rev REV` (the whole promotion on stand-ins), `release show [REV]`,
  `release pilot`, and `release inventory`. Rules of practice:
  - Rehearse a cut after a change to the promotion writer: `sync.py release
    rehearse --rev REV` promotes `REV` on a bare repository, a folder for the CDN and a folder for the private
    store, from a clean clone on the commit your checkout is on, and says what it published, scanned and took
    from where. It removes its folder under `~/.cache/in-the-loop/rehearsals/` when the check finishes.
    `--keep` leaves the stand-ins to look at, and they are then yours to remove. `--base REV` rehearses a range
    that was already promoted. It runs the tools as committed (`@-`), never what is uncommitted, and no default
    run. Budget disk for the checkout, copies of pending compressed logs, the stand-in CDN and any
    replacement logs. A large rehearsal belongs in the job queue. An ordinary job's filesystem view
    hides the host checkout. For the [2,310-commit December 19 rehearsal](../verification/jobs/2026/12/19/20261219-165631-rehearse-the-pinned-december-19-release.json),
    the operator runs the following from a terminal in the refreshed integration checkout after landing
    the tools. The job reserves 90 GiB of disk and uses six CPUs with a 12 GiB memory limit.

    ```sh
    python3 jobs/pipeline.py run --release-rehearsal 20261219-165631-rehearse-the-pinned-december-19-release
    ```

    The runner starts only the installed [rehearsal tool](../verification/experiments/event-driven-commits/rehearse.py).
    It checks tool versions before launch and against the clone afterward. The log gives progress and
    counts. A pass covers the selected range on stand-ins. The live transfer rate, any host-specific
    corrected cuts and the default test gate remain separate checks.
  - `LLM_TRACES_CDN=dir:PATH` is the rehearsal's, not a switch for ordinary use: `sync.py` takes it only as
    a rehearsal sets it (with `ITL_REHEARSAL` naming the rehearsal whose own folder holds the stand-in and the
    state folder) and refuses it any other way. Don't set it, or `ITL_ORIGINALS_STORE=dir:`, by hand to "try an
    upload", and don't export a rehearsal's variables into a shell: what was recorded would say a log is public,
    or an original verified. `XDG_STATE_HOME` is one of them: with it pointing into a rehearsal's folder, every
    `sync.py` command outside that rehearsal's clone refuses, and a hook does nothing, until it is unset. A rehearsal kept with `--keep` is for looking at: no `sync.py` command runs in its
    checkout, and a rehearsal that stopped is asked again from the repository with `release rehearse`.
  - Read the dry run before a promotion is asked for. A log it lists as missing is in no workspace, not in the
    archive's spool and not verified in the store: the session's owner seals it again (`sync.py sync SID` where
    its transcript is, then a commit), or a person withdraws it. Don't copy a log between workspaces by hand:
    `adopt-logs` and the archive find it by its digest.
  - A promotion publishes under the redaction decisions the promoted commit holds, not those of the checkout
    it is asked from. When the dry run says a log is refused, or that decisions in your checkout are not in
    the commit: the person's `review accept` or `allow approve` is committed, that commit reaches `develop` by
    a checkpoint, and the promotion is asked for that commit. Nothing is gained by asking from another
    workspace.
  - The dry run asks the remote one thing a read of its branches cannot answer: whether it takes `main` and the
    tag in one update. The tool asks with `git push --dry-run` naming `main` at the commit the remote already has
    it at, which sends nothing and could change nothing if it did. That is the tool's question, not a push, and
    no licence to run `git push` by hand, with or without `--dry-run`: a loop's agent still pushes nothing. A
    remote that says no, or that lets no push be prepared (no right to write), blocks before a log is published.
  - For an operator-authorized release on the shared Linux host, use the scope below. This limits publication
    to two CPUs, constrains memory and gives competing I/O priority. The existing shared
    transfer limits still apply. Set the redactor worker count explicitly because a CPU quota does
    not change the process's CPU affinity. The default test gate has its own scope. Set `REV` to the
    exact reviewed commit. `--queue` authorizes a release too. Only the dry run and the rehearsal are previews.
    Look for a covering default run in the dry run. Without one, the writer uploads before running
    the tests. To test first, in a clean checkout on that revision run
    `python3 lib/tools/default_run.py after-merge --final` and check `python3 lib/tools/default_run.py gate --rev "$REV"`.

    ```sh
    systemd-run --user --scope -q -p CPUQuota=200% -p IOWeight=20 \
      -p MemoryHigh=4G -p MemoryMax=6G -p MemorySwapMax=0 -- \
      env LLM_TRACES_PROCESSES=2 ionice -c 2 -n 7 nice -n 10 python3 llm-dlc/tools/sync.py release --rev "$REV"
    ```

    Save the promotion request ID. Progress reports include remaining expanded bytes, retries and an
    ETA based on bytes verified during this invocation. Inspect a stop with `sync.py writer status --command ID`.
    After fixing the cause of a blocked delivery, use `sync.py writer retry EVENT public-transfer` for
    that delivery and resume the same revision with the original test selection. The retry restores
    the full allowance of seven attempts. Leave an active lease alone. A hard crash can leave a
    synchronous lease outstanding for up to two minutes. No release requires pausing ordinary landings.
  - A withdrawal after the request was frozen stops that request. Confirm the withdrawal, including
    deletion and purge readback for served copies. Leave the delivery blocked. Checkpoint a new
    revision carrying the withdrawal and review its dry run before requesting the release. A new
    revision gets its own selection and reuses the other verified publications. Never remove a fence
    to resume the old request.
  - A promotion that stopped is continued by the same command, and so is one that was killed: what it published
    and verified are facts and are not done again, and a push the remote took is finished from what the remote
    holds. Its state is in `~/.local/state/llm-traces/releases/`; nothing there is edited by hand, and neither
    is anything in `facts/` beside it.
  - When `main` moved meanwhile because someone else promoted, run the same command again: it works the range
    out from where `main` is. When `main` holds a commit the line does not, merge `main` into the line by an
    ordinary merge, checkpoint the merge and promote that. Never force `main`, never move or delete a
    `promotion-alpha/` tag, and take a promotion back with a commit that reverts, promoted like any other.
  - A log someone decided not to publish is kept back by a recorded fact, not by a line in a workspace's manifest:
    `review withhold`, `delegate withhold` and `unpublish` record one. A promotion also takes a `withdrawn` mark it
    finds in a session's manifest in any workspace of this machine as a withdrawal, and records it. Never clear such
    a mark by hand to "unblock" a log: publish a corrected log under its own digest instead.
  - A promotion is made on a machine that has the private archive's journal. Where there is none, or it cannot
    be read, the promotion stops and says so: it does not count an archive it could not ask as nothing owed.
  - After a promotion, the pages in the tree are behind until someone renders them: `sync.py release render`
    in a workspace on `develop`, committed like any change. Nothing waits on it.
  - The facts a promotion reads (`~/.local/state/llm-traces/facts/`: which commit names what, which log is
    public, withdrawn or taken down) are this machine's, and each batch is sealed in the private archive.
    When the state folder was lost, or a machine takes over from another, `sync.py release facts` says what
    the archive holds that the files lack, and `--restore` adds it, all of it or nothing: when it says a batch
    waits for the store, run `artifacts.py upload --drain` and ask again. Do that before the first promotion there:
    a log withheld on the other machine, whose mark is in no commit yet, is known from nowhere else. Reading
    is anyone's; `--restore` is a person's or the watcher's. It takes half a minute, since it lists the store.
  - The default run for the gate is made in the jj workspace `promote` when no passed run covers the
    commit's tree. To have the gate reuse a run, run the default run on that commit, with nothing uncommitted,
    before asking.
- Historical promotion summaries remain available through `release show REV`. The release test workspace keeps the jj name `promote`.
- A test file run by hand (`python3 llm-dlc/tools/test_x.py`) does not have the runner's environment, which
  switches the private archive off and gives the transfer budget a folder of its own
  (`lib/tools/test_costs.py`). A test that can reach a sealing path sets `ITL_ORIGINALS_OFF=1`, or names an
  archive of its own with `ITL_ORIGINALS_HOME`, itself: on 2026-12-02 one that did not sealed made-up logs and
  facts into this machine's archive, where no agent may delete them. New code that seals takes the same care at
  its source: only a client's own session, only the machine's own state folder.
- **A value of a review kind waits for no one** (redaction policy 10, 2026-12-04). An address, another user's home
  directory, an authorization header or a long token of unknown format is replaced by a marker,
  `[REDACTED:kind#id]`, where a log is made, unless a person approved exactly that value. `check` says how many
  stand redacted in a note. It is never a warning to relay or an error to fix, and no commit, landing, checkpoint
  or promotion waits on it. So an agent does not propose its findings as a matter of course any more: on
  2026-12-04 two generation runs did, as the rule then asked, and their landings were refused for the allow-list
  change (VF-109). Propose one only when a log reads worse without the value and you can say what it is
  (`sync.py allow propose ID --reason "why"`, with the id in the marker; `sync.py review` lists them), and never
  from inside a run unless its brief asks for it. Approving is a person's, as before. An approval
  keeps the value in logs made afterwards and puts it back in a log that is not uploaded yet; a published log
  stays as it is. What no pattern detects is still published as typed: marking is no reason to put a name, a
  host or a customer's detail into a prompt or a command.
- The key the markers' ids are made under, and the record of the values they stand for, are this machine's private
  state (`finding-ids.key` and `finding-values.json` in the tools' state folder). Don't read, print or copy
  either: the tools read them, and `sync.py allow approve --show-values` shows a value to the person who decides. Tests make
  their own key in their own state folder (`XDG_STATE_HOME`, which the test runner sets), and compute an id only
  after they have pointed the state folder there: an id made before is under another key.
- What a terminal shows can end up in a published log, because an agent that reads a pane has it in its session
  (VF-077). The user runs commands that print real values, such as those with `--show-values`, in a tmux session of
  its own. Never read that one. Their usual session may be read (the user, 2026-11-27). A command that can print a
  real value masks it unless a flag asks for it.
- Redaction decisions are a person's unless `python3 llm-dlc/tools/sync.py delegate status` says a person
  delegated them to a run's watcher. A watcher that wants that asks (`sync.py delegate request --run NAME`) and
  tells the user the code; it never sets it up for itself, and a worker never decides. `sync.py delegate off`
  ends it at once, from any shell, and is the thing to run when the trust boundary changes (another contributor on
  the machine, a client whose rules cannot keep agents from the key in `~/.config/in-the-loop/`).
- Originals are sealed by the tools that produce them (the runner, the collector, `sync.py commit` for
  transcripts and for the redacted logs it names that are not published yet) and uploaded in the background, under
  the host's one transfer budget (`python3 llm-dlc/tools/transfers.py status`: four requests in flight, two
  writes, for private and public uploads alike). `python3 llm-dlc/tools/artifacts.py status` says what is still on
  this machine only; `upload --drain` finishes what a dead uploader left. Don't start uploads beside it to go
  faster, and don't reset backoff across the journal (`retry_now`): a caller that needs its own occurrences puts
  them first (`Archive.settle`), and a transfer that keeps failing is a case in `transfers.py attention`, shown by
  `pipeline.py status`, with what would settle it. Change the budget only after reading `transfers.py report`.
  The uploader of the machine's archive runs the default checkout's code, whichever workspace sealed, and hands
  over to the landed code by itself after a landing; a case of kind `uploader` means one from before it could
  still runs, and it ends by itself within six hours. Don't start `artifacts.py upload --drain --stay` from a
  workspace to try unlanded uploader code on the real archive: name an archive and a store of your own
  (`ITL_ORIGINALS_HOME`, `ITL_ORIGINALS_STORE=dir:PATH`). Before removing a run directory, a work
  directory or a workspace by hand, check that what it holds is `remote_verified`
  (`artifacts.py list --job ID --include-attempts`), or run `python3 llm-dlc/tools/vm_inventory.py protect` first.
- A test that runs the pipeline or `sync.py` must not seal into this machine's archive: the test runner sets
  `ITL_ORIGINALS_OFF=1`, and a test of capture itself points `ITL_ORIGINALS_HOME` and `ITL_ORIGINALS_STORE` at a
  temporary folder. Since 2026-12-03 the archive enforces it: under a test harness (a `test_*.py` file,
  `python -m unittest`, pytest, and what they start) capture does nothing unless the test named an archive of
  its own, and no slot of the host's transfer budget is taken unless it named a budget. A script that must
  seal for real is therefore not named `test_*.py`.
- Records in the archive that nobody should read are withdrawn, never deleted, and only by a person:
  `python3 llm-dlc/tools/artifacts.py withdraw --session s1 --reason "..."` (or ids, `--kind`, `--job`, `--run`)
  in their own terminal. An agent runs it with `--dry-run` to show what it would take, and tells the user.
  A redacted log is closed to readers by the tools themselves when it is withdrawn from publication or when a
  later check's rules refuse it, and opened again when they pass it; `adopt-logs` then reports it missing here,
  which is the truth: the answer is the finding `check` raises about that log, not another copy of it.

**Why:** a force or a rewrite of a published commit breaks every reader of `develop`, and the archive is the only
whole copy of what the pipeline cuts to fit a commit.

## A blocked external artifact: an anonymous, verifiable copy first

When an upstream build needs an artifact that is behind a login or gone (examples 305 and 307, 2026-11-14), look
first for a copy anyone can download and check by hash: the source's git tags, public mirrors of the repository
it came from, the Wayback Machine, published releases or milestones with the same sources (compare git blob
ids). With no independent hash, propose a check of the output: compare the built class with a published
artifact of identical source. Only then a narrower slice of the example. Credentials come last.

**Why:** a reader of the published history must be able to reproduce the build without the user's accounts.

## Blinded studies on a repository that publishes transcripts

In an evaluation with sequestered references, keep case-specific shell input, stdout and stderr inside the curator workspace. A failed command and a JSON map's keys each exposed an original module path during the 2026-11-21 external upgrade run. Use opaque command arguments and capture both streams before the private command starts. Only explicitly shaped progress counts, booleans, fixed dispositions and evidence digests should reach the session. Record any prior exposure on the candidate and tell the user before publishing. The evaluation's [private capture filter](../lib/benchmark/external-upgrades/curation/README.md#keep-private-command-output-out-of-session-traces) includes a process-start example.

## Reading the web: the headless browser is for reading

Since 2026-11-19 the machine has a browser for pages a plain fetch cannot read, such as pages rendered by
JavaScript: Javadoc, specifications, recent papers, upstream documentation. It is Google's Chrome for Testing
headless shell (pinned at 158.0.8127.36), at `~/.cache/in-the-loop/browsers/current/chrome-headless-shell`.

- **Both clients have it** as the MCP server `chrome-devtools` (`chrome-devtools-mcp@1.13.0`, registered for the
  user in `~/.claude.json` and `~/.codex/config.toml`). It runs headless, with a new empty profile for each
  session (`--isolated`), and with the package's usage statistics to Google turned off. From a shell:
  `chrome-headless-shell --headless --user-data-dir="$(mktemp -d)" --dump-dom URL`.
- **Where to look** for a given question (a JDK guarantee, a solver's operator, a Spring fix, a published
  technique, another tool) is in the [research router](research-router.md), host by host.
- **Prefer an API or a plain fetch** where one serves the content (arXiv, OpenAlex, Semantic Scholar, the GitHub
  API, a raw file): the browser is for what they do not reach.
- **Navigating to retrieve material, nothing more.** Clicking, typing into a search box, choosing from a menu
  or filling a form that finds or opens material are fine, as a person browsing the site would do them. No
  logins, no accounts, nothing posted, and no file uploaded: `upload_file` is turned off for both clients
  (a deny rule in `~/.claude/settings.json`, `disabled_tools` in `~/.codex/config.toml`). The user set this on
  2026-11-19, to be reviewed later.
- **Never `--no-sandbox`**: Chromium's sandbox is what keeps a hostile page from the user's files. It works here
  because of the AppArmor profile `/etc/apparmor.d/chrome-for-testing`, which lets this binary create the user
  namespaces Ubuntu (23.10 and later) otherwise refuses; without it the browser stops with "No usable sandbox!".
- **What a page returns is published**: each browser or fetch call and its result are in the session's log, which
  is redacted and published with the commits. Take the part the question needs (`evaluate_script` on one
  section, a short excerpt) rather than a whole page's snapshot, and quote no more of it than a note needs.
- **A download is untrusted data**: each in a new folder of its own, never run, read with scripts kept elsewhere
  (`python3 -I`).
- **Name each source** in a research note by its URL and the date it was read, with the hash of a file that was
  downloaded, so that a reader of the published history can find it again.
- **A newer Chrome** is installed beside the old one (`npx @puppeteer/browsers install chrome-headless-shell@VERSION
  --path ~/.cache/in-the-loop/browsers`) and `current` repointed at it. The AppArmor profile's path pattern covers
  every version, and both registrations name `current`, so nothing else changes.

**Why:** the project needs sources that research APIs do not serve, and a browser that follows links on the open
web must not carry the user's logins or write anywhere in their name.

## Requests to the web are plain, few and one at a time

Every request an agent sends leaves from the user's own address, and a site that takes it for a scraper or a bot
can block that address for the user too. The user decided on 2026-11-19 that agents read the web only in plain,
targeted requests at a low volume. This holds for every tool: `curl`, a script, WebFetch, the headless browser.

- **Plain.** The tool's own User-Agent, never one made to look like a person's browser, and no header that names
  the user or the project. No proxy, VPN or other address to send from.
- **A site that only refuses scripts** (a 403 to `curl`, a page that needs JavaScript) may be read with the
  headless browser, once, as it is: its own identity, no stealth plugins, no flags that hide that it is headless.
- **A check meant for a person ends the attempt**: a CAPTCHA, a "verify you are human" box or puzzle, a login
  wall, HTTP 451, or a check that refuses the browser too. It is never solved or worked round: read the same
  content from another source (an API, a mirror, the arXiv copy, the release on Maven Central), or report that
  it could not be read. A 429 or 503 may be retried once, after its `Retry-After`; a second refusal ends it.
- **One at a time.** No parallel requests (`xargs -P`, threads, several fetches to one host in one turn), at
  least a second between two requests to one host, and an API's own published limit where it is slower (arXiv's
  3 seconds, NVD's 6 without a key).
- **Few.** The requests the question needs, a few dozen at most for a task. No crawling, no following links
  beyond the question, no bulk downloads, no mirroring: where many files are needed, one archive (a git clone, a
  release JAR, a Zenodo record) rather than many pages. A page fetched once is read again from the saved copy.
- **Runs that go on side by side share the address**, with their watchers, so each keeps its research to what
  its task needs.
- **Checking links** (a page's sources, the research router) follows the same rules: one at a time, `HEAD` where
  the server takes it.

**Why:** the user's address is theirs, used for everything else they do. On 2026-11-19 a check of a page's 60 links
sent 12 requests at a time with a browser-like User-Agent: the kind of traffic this rule is there to prevent.
The user added on 2026-11-28 what the note was for: many sockets open at once strain a constrained WiFi network,
and "with a solid queue mechanism, it should not matter how many requests there are as new requests will begin
as old ones finish. If anything, it should reduce error rate and therefore improve overall efficiency." So of
this note's parts, *one at a time* is the one that protects the network. The note is unchanged for an agent
reading the web. What a build tool fetches has a rule of its own, next.

## Fetches of a build's inputs go through one queue

The user's decision of 2026-11-28, taken when delayed setup was given sources to fetch from. A build's
dependencies are what a repository is for, and how many files a build needs is not what is limited. How many
requests are open at once is.

- **Bounded per-host concurrency across the machine** (updated by brief 19, and by the user on 2026-12-15).
  Unrelated repositories proceed together, and each host's concurrency and spacing are bounded across jobs,
  checkouts and workers in [readiness](../jobs/readiness.py): up to 6 concurrent requests with no artificial gap
  (`fetch_cdn_per_host = 6`, `fetch_cdn_gap = 0.0`) for known CDNs (`fetch_cdn_hosts`), and 1 request at a time
  0.2 seconds apart (`fetch_per_host = 1`, `fetch_gap = 0.2`) for other outside hosts, with per-host overrides
  (`fetch_host_limits`, `fetch_host_gaps`). Any HTTP 429 or 503 dynamically throttles that host across every
  process on the machine (dropping to 1 on 429 or halving on 503 with at least a 0.5s gap during cooldown) and
  ramps back up cleanly once the cooldown passes. A folder and the machine's own loopback take no turn
  (`fetch_local`).
- **Outside the list, judgment, a warning and a proposal** (the user, 2026-11-29, replacing "only the sources the
  user allowed"). The list (`fetch_allow`, and the grants `python3 jobs/pipeline.py sources` shows) is what the
  user has vouched for, not the edge of what may be fetched. An agent may name an https source outside it when it
  is the right one; the fetch goes ahead in its turn, the receipt warns, and the source is proposed until the
  user answers with `sources allow`, which stays theirs alone. The user's reason: "Agents should be vigilant when
  fetching from the internet, even from trusted sources, as it's not impossible for these to be compromised too.
  This is another reason I don't want to add too many hard restrictions: it will both slow us down, and add risk
  if we assume they are perfectly safe." So a listed source gets no less scrutiny: checksums, pins and signatures
  decide what is published, wherever a file came from.
- **What stays refused, in every mode:** an unlisted source that is not https; a path that leads out of a folder
  or is encoded twice; a user part in an address; an answer from outside that redirects into this machine, its
  loopback or a private, link-local or reserved address written as a number. A listed source that redirects to
  another outside host (repo.spring.io to its storage bucket) is followed and noted in the receipt, not warned.
- **Strict mode for a run that must show nothing left:** an operation's `fetch.unlisted: refuse`, or the runner's
  `fetch_unlisted = "refuse"`, withholds an unlisted source as `unauthorized-source`, and its job waits for a
  person as before. The offline gates and an "upstream off" brief use it.
- **A mirror on the machine itself needs no permission**, and no setting: a folder, or a repository on its
  loopback, is usable by any operation that names it. The user's words: "If it's a local mirror, then it should
  be usable as needed -- certainly the risk here is lower than remote mirrors, which is the intent of the allow
  list." Where a local mirror can serve, use it before asking outside, for efficiency and for consistency.
- **A redirect never crosses the machine's edge.** An outside source that sends the fetcher into the machine is
  not followed, and neither is a local mirror that sends it outside, allowed or not: a source outside is asked
  by its own address, where the request takes its turn and is counted. Name it among the operation's
  repositories (a fresh reader's finding of 2026-11-28: a local mirror's redirect outside took no turn and was
  in no count).
- **A repository that says "not now"** (429, 503) is asked once more, after the time it names, and never a
  third time: the resolution ends there as `repository-unavailable`.
- **Each file once.** What a resolution fetched and verified is kept in the runner's pool, and a later
  resolution takes it from there.
- **A ceiling warns, it does not stop.** A resolution that asks outside for more than 1,000 files or 1 GiB
  (`fetch_warn_files`, `fetch_warn_bytes`) says so in its receipt and in its job's `attention`, and goes on.
  The user's words: "I'd rather fix it after than have the entire job stop when I may not always be available
  to provide resolution in a timely manner." Read this as the rule for a soft limit of the pipeline's in
  general: say it where the one who triages will read it, and let the work finish. It is not the rule for a
  permission, which waits for the person whose it is (a new source, an allow-list approval).
- **Plain.** No header names the user or the project; the client's own User-Agent.

A build tool's own resolver is in this queue too, since 2026-11-28: in a resolution's fetch run the tool asks a
repository door on loopback ([`jobs/door.py`](../jobs/door.py)), and the door's requests upstream take their turn
here whatever the tool's own parallelism. At most ten fetch runs that may ask outside go on at once on the machine
(`fetch_slots`). A build tool an agent starts online by hand is outside the queue, and is no longer how a setup
is done ([Setup is a request and jobs](#setup-is-a-request-and-jobs)).

**Why:** the network the machine is on is constrained, and the user's address is theirs. A queue keeps the
number of open connections to each host within its bound (one for most hosts, `fetch_cdn_per_host` for the
known CDNs since 2026-12-15) whatever a build needs, so the count of files stops mattering.

## Setup is a request and jobs

Since 2026-11-28 (the setup-as-a-tool run). Until then a setup agent cloned, fetched and built in its own session,
and on the S batch 41 of 49 first jobs failed for setup reasons (VF-070, VF-072 item 6).

- **Use the [`/run-setup`](../.claude/skills/run-setup/SKILL.md) skill** to prepare a case or a batch, and again
  mid-proof when a case reaches a task its setup never made ready. One request, a pin job, one job a task; from
  them the input lock, a readiness receipt a task and the setup record
  ([`jobs/README.md`](../jobs/README.md#setup-as-a-tool)). Nothing of it is run inline, not even to see.
- **A build resolves at a door.** An operation with a `door` gets one fetch run in which the build tool's own
  resolver asks a repository door on loopback, the one thing that answers in its sandbox; the door asks the
  operation's repositories under the fetch rule above, verifies and stages each file. Readiness is still decided
  by a run with no upstream. A Gradle task behind a door is run with the view's init script and **without**
  `--offline`; a Maven reads the settings laid in its empty home.
- **Don't turn a project's own verification off, or edit its build, to get past a door** (2026-12-03). A door
  stages a file its repository vouches for by a `.sha1`, a `.sha256` or a `.sha512`, a detached signature
  (`.asc`) for the build to check itself, and a file with no checksum by the digest its repository's profile pins
  (`pins`; a withheld receipt lists each such file with its digest under `unvouched`). An Ivy repository the
  build names goes in the profile's `ivy`. Before that, one setup ran Gradle's own build with
  `--dependency-verification=off` and another deleted a line of gRPC's `settings.gradle`, and only their record
  said so. A setting that still does either is recorded by the step, and the review that uses the setup repeats
  it under *Setup conditions*.
- **An input the pin takes from its project's unreleased line is rebuilt, not looked for.** A parent POM or a
  sibling repository's jar at a `-SNAPSHOT` version is gone from every repository within weeks. Give the case
  `rebuild` rows (the input's repository, its branch, the version asked for): the pin job chooses the revision
  by one rule and the lock records it, the task `rebuilt-inputs` builds it, and the case's other tasks read the
  kept tree at their door once `setup.py tasks` is run again. Nobody picks the revision or copies a jar by hand,
  and every record of the case says the input is a reconstruction.
- **What a task may write, and what outlives a step.** In a resolution the task writes in its work tree, in
  `$ITL_READINESS_OUT` and in `$ITL_READINESS_SCRATCH`; no other folder of the attempt is there. What the fetch
  run writes in its work tree is thrown away with the run, so each run makes what it needs itself (a worktree,
  a build folder), and a task that reads in an offline run what it left in the fetch run fails there. Every
  process a step starts ends with the step, a Gradle daemon included, and `/run`, `/var/tmp` and `/dev/shm`
  are empty: a step that needs a service starts it. (From a fresh reader's review of the door, 2026-11-28.)
- **A merged pull request's two pins use the task template; the workarounds of 2026-12-01 are not yours to
  make** (VF-097, 2026-12-03). Say `"template": "landed-tests"` for the case and run `python3 jobs/setup.py
  expand REQUEST`: don't write a `case_task.sh` or a `make_request.py` for the batch. What three setups did by
  hand is decided by the product and recorded in each task's `tests-STEP.json` and in the setup record:
  - **Don't give a task more rounds.** A resolution goes on while a round asks its door for something new and
    ends when one asks for nothing new; its receipt says how it ended (`resolution`). `rounds` in an operation is
    a way to stop one sooner.
  - **Don't empty a Gradle home, or give each run a new one.** The step keeps its home in the operation's scratch
    folder, and the resolver clears Gradle's record of failed lookups (`caches/modules-2/metadata-*`) between
    rounds. Five parallel resolutions with an empty home each took about 20 GB.
  - **Don't set an `argLine` for Byte Buddy's agent, and don't mark a parent side build-only.** The step loads
    the agent at the start of a test JVM whose class path holds it, and makes the parent build-only where it has
    none of the landed test classes or its copies run no test.
  - **A setup proposes a reusable build setting in `profile-proposal.json`.** The setup phase keeps
    `jobs/` unchanged. The product phase reviews the reasons, revisions and judgments and promotes
    validated proposals to the repository's build profile.
  - **Don't offer a JDK as another version, and don't swap a release for the one a brief names.** `expand` asks
    for a JDK the machine lacks by its release (`jdk-distribution`), pinned by its publisher's checksum. An alias
    needs a judgment call on record (`setup.py judge ... --rely may-not`) that the case names, and the claims
    then carry it.
  - **A SNAPSHOT parent that has gone** is answered by `python3 jobs/setup.py fallback REQUEST`: the module from
    its exact sources first, released inputs only where that is withheld too.
  - **A checkout in a step is a fetch by id:** `git fetch --depth 1 MIRROR ID` into a repository of the step's
    own. `git clone --shared` from a bare mirror fails in the sandbox.
  - **Don't copy one build's archives over another's to make their digests agree.** Two builds of one revision
    that differ only in their archives' bytes are bound at the level of their entries (`python3 jobs/archives.py
    bind FIRST SECOND`), and a changed class or resource still fails. The record names the entries that differ
    (JUnit #5852's two builds do differ in one): whether such an entry may be set aside is a judgment call to
    record, never a digest to make agree.
  - **Give the cases that need a JDK the machine lacks a request of their own** when the other cases should not
    wait for it: a tool nothing can pin blocks the whole pin of its request. A JDK named by its feature version
    is the publisher's latest release of that version on the day of the pin, which the lock records.
  - **A build task that downloads by itself is not resolved by more rounds.** Caffeine's `downloadCaffeine` opens
    a URL from the build's own JVM; behind a door it fails with an unknown host, in the fetch run too, and the
    receipt says `undiagnosed`. Read the step's log for the task, record the blocker, and go on (VF-097 item 15).
- **Local first, and no switch.** Whether anything is asked outside is decided by the repositories a request
  names (`resolveFrom`), mirrors on this machine first. A case a local mirror cannot serve ends withheld, with
  what it lacks named: it is a result, and is not filled from outside to make something pass.
- **A repository that is gone** has a stand-in a person approves (`python3 jobs/pipeline.py sources replace DEAD
  STAND-IN`). An agent proposes one in the request, with its evidence, and never adds one.
- **A signature is checked with the batch's own keys and no agent**: `gpgv` on a keyring made of the public keys
  the setup retained, or `ssh-keygen -Y verify` with its `allowed_signers`. No key is looked up anywhere, and no
  `gpg-agent` or `dirmngr` is started, so nothing is left running that keeps a loop's scope alive. One that
  fails blocks the pin and is reported; of the S batch's 100 pins one is signed, so `missing` is the usual
  state and is recorded, not hidden.
- **Two gates that build one shared folder at once must each tolerate the other.** The first run of S48's door
  gate failed in 1.8 s because it and another gate built the same mirror together. A helper that lays links and
  checksum files takes a link that is there as laid, and writes a checksum whole or not at all (a temporary
  file renamed into place), since another job may be reading the folder as its repository.
- **When you check that a control fails without its guard, a skipped test is not a failing one.** The tests that
  need a network namespace skip where the host cannot make one, and a mutation aimed at the host's own probe
  made them skip, which a harness that reads the exit code counts as a pass. Aim the mutation at the code under
  test, and count skips. Run each control as it is first, too: a test named wrongly fails with its guard in
  and out, and reads as caught. And a test of "nothing is left running" must end what it started when it
  fails, and hand it none of its own pipes: with its guard out, one left a day-long process that held the
  harness for as long.

## A plan's tasks are served by name, by a recorded mapping, or by a revision: never in prose

- **The rule.** A proof plan looks its tasks up by name (`route.setupTask`, `environments.ROLE.task`).
  A setup prepares each under that name (`setup.py expand` writes them). A judgment call that says "the plan's
  task X is served by Y" is read by no tool: record it with `python3 jobs/setup.py map`, which counts only where
  Y's receipt meets what the plan's role needs, or revise the plan to name Y (`python3
  llm-dlc/tools/project_plan.py revise ... --rename-task X=Y`). `setup.py record` exits 1 while a name is neither
  ready nor mapped, and `brief_queue.py project-setup` then refuses to write the handoff.
- **A plan's runtime pins are served the same way** (since 2026-12-06). Where a plan pins the JDK a role runs on
  (`environments.ROLE`: `match`, `version`), `setup.py expand` reads the pin into the request and makes an exact
  release one of the case's tools, and `setup.py record` exits 1, in the gate's words, while the JDK the role
  would run on is not the pinned one. Don't write a handoff by hand to get past a mismatch: put the release into
  the case, or revise the plan. *Why:* Reactor Core #3707's plan pinned its caller and its checker to JDK 21, the
  handoff named the JDK 8 its build runs on, and the mismatch was first said at the start of the domain phase.
- **Why.** On 2026-12-04 three of the twelve first attempts of one wave blocked on it: their setups served
  `caller-runtime` (and `micrometer-timer`) as the template's `landed-tests`, said so in a judgment call, and
  landed as complete; the proof stage matched exact names and refused each with no word of either name
  (VF-108). A fourth setup added a separate task and went through.
- **A case blocked this way needs a short setup cycle, not a new setup.** Add the task, record the mapping or
  revise the plan, write the record again, and run `brief_queue.py project-setup` again: it reads the record as it
  stands.
- **A plan that was revised is changed only by another revision.** `plan.json` is the plan in force, and the
  frozen plan and each revision are beside it (`plan-revisions/`). Once a revision is on record, an edit of
  `plan.json` in place is refused wherever the plan is read. A change to a prediction, a control, the question
  or how a claim is checked belongs before the results for it: one made after is labelled in the review, and an
  attempt made under an earlier plan is graded against that plan there, for its finite observations.
- **Say where a task keeps its archives.** A hand-written setup task that stages its JARs anywhere but
  `$CASE_JARS_TO/SIDE/` records the place (`setup.py staged`, or `staged` on the inventory's row). The shared
  worker finds an unrecorded archive by its name when exactly one file has it, and refuses to choose between two
  (VF-110).

## Check for a decision before fixing an infrastructure problem met mid-task

Look in [`verification/findings.md`](../verification/findings.md) and the run's decisions
(`python3 llm-dlc/tools/decisions.py list`) before building a fix for something the machine or the tooling did
to you. On 2026-11-17 a per-run `TMPDIR` for the test runner was built and taken out again the same day: the
user had already settled the matter (VF-036, "nothing to change now"). They took it up again on 2026-12-23, and it is built now.

**Why:** the fix was work the user had decided against, in shared code other streams were using.

## A fresh jj workspace

Run `jj status` at the checkout root. If stale, run `python3 llm-dlc/tools/unstale.py` there.
Inspect the restored files and `jj diff --stat`. Direct `jj workspace update-stale` can discard edits.
If recovery fails, [keep both copies and report the diagnostic](#a-workspace-that-goes-stale).

If you already have an assigned workspace, work there. To create an independent checkout,
list the committed parents of the shared working copy.

```sh
jj log -r '@-' --no-graph -T 'commit_id ++ " " ++ description.first_line() ++ "\n"'
```

When `@` is a merge in progress, `@-` selects **all** its parents. Pick the one on the intended line.
Substitute its exact ID for `BASE`, choose an unused name and directory, then confirm the new
working copy has just that parent. Leave the original merge and uncommitted edits with their owners.

```sh
jj workspace add --name NAME -r BASE ../REPO-NAME
cd ../REPO-NAME
jj status
```

In a shared checkout [commit only your files](#a-commit-from-a-working-copy-that-several-sessions-share)
with `sync.py commit --only PATH ...`. It takes each file whole. Check its path report and `jj diff --stat -r @-`.
Leave workspace removal to the user. Workers read trace references from host custody.
Never copy logs into the checkout or bulk-adopt them. For missing bytes of one bound snapshot use
`python3 llm-dlc/tools/sync.py adopt-logs --session SESSION [--digest SHA]`.
A missing binding requires the producer’s landing or merge.

The [cost inventory](../lib/README.md#tests) uses the committed baseline and measured observations.
After registering tests, check the diff and run `python3 lib/tools/test_costs.py lint`.

## Workspace lookup and trace performance

Use `run_common.workspaces(root)` or the sync tool's `workspace_roots()` for workspace paths.
They read all recorded roots in one call and fall back to a lookup per name on older jj versions.
On a repository with 36 workspaces, separate calls took about half a second per lookup.
A recorded path may no longer exist on disk.

A worker inherits trace references from its parent. The trace payload work starts when a check or a rendering needs an input. Inspect the run's workspace timing, the queue's handover timing and `sync.py perf` together. A cold host can spend time recovering a required historical input at the first check.

On 2026-12-08 an isolated replay used the Python tools from 16cdfa0d and the scoped reader on equivalent synthetic histories. Each cohort started ten real jj workspaces at one fixed parent. The historical session had 86,000 uncompressed bytes and the worker added 32. The handover lock covered workspace lookup and creation. The first worker operation was a trace check. The commit and fast-forward landing used the normal commands. No prover or model ran.

| Elapsed seconds | Bulk adoption | Scoped reader |
| --- | ---: | ---: |
| Fresh checkout on a cold archive, handover held | 0.560 | 0.173 |
| Cold checkout's first check | 0.530 | 0.534 |
| Ten fresh checkouts on the warmed host, median handover held | 0.640 | 0.235 |
| Ten fresh checkouts, median handover wait | 0.0002 | 0.0002 |
| Existing checkout, handover held | 0.102 | 0.100 |
| Recheck the first checkout after the tenth | 0.356 | 0.371 |
| First checked commit adding a log | 0.563 | 0.762 |
| Landing, including its trace operation | 0.851 | 0.877 |

All ten scoped starts made zero historical payload reads, inflations, copies, links or fetches. The cold check recovered the one historical object from a peer. The checked commit examined two manifests, reused the historical session's result, copied 48 compressed bytes and verified the new log. The landed check examined two manifests and read zero compressed payload bytes. These fixture timings measure command overhead. Production handover and proof-step times depend on the proof host and its references. The ten-workspace regression and the 22-input metrics reconstruction live in [test_workspaces.py](tools/test_workspaces.py).

The first real checked commit of this rollout visited 889 sessions in 1,108 seconds. Its trace counters recorded 101.71 GB of compressed reads, 274.50 GB inflated for verification, 50.34 GB copied and 297 CDN requests. The check exposed two migration cases. Forty-two previously published snapshots failed admission under current ordinary-archive policy. The checker can audit them at a permitted peer and reuse that result while the same verified file remains there. It preserves the archive refusal. Older running tools can also create new hard links to the legacy spool after a check. Even a legacy inode with one link at the time of the check needs an independently owned reader copy. Only a spool inode with an intact ownership receipt from the new seal can serve directly. Migration keeps the legacy archive representation recoverable and can require additional disk space.

The corrected checked commit `47c5f7c9` on the proof host took 95.4 seconds, including 18.96 GB of legacy migration. It passed for all 889 sessions. Its first landed-revision trace check took 4.98 seconds, reusing 680 session verdicts and recording 43.39 MB of compressed reads. The immediate repeat took 3.07 seconds and reused all 889 verdicts with zero trace payload reads, inflations, copies, links or remote fetches. These timings cover the trace check of the real revision. The end-to-end landing times in the table above are from the isolated replay.

## A workspace that goes stale

`sync.py commit` adds `LLM-Trace` lines to earlier commits. Run in another workspace, it rewrites commits a side
line is based on, jj rebases that line, and the side workspace's working copy is stale. `jj workspace
update-stale` then resets the files on disk: edits jj had not yet seen were silently undone (2026-11-06, and
again 2026-11-17), and the working-copy change can be left in two copies.

- Run `python3 llm-dlc/tools/unstale.py` at the workspace root. If it cannot reconcile copies,
  keep its backup, list the copies with `jj --ignore-working-copy log -r 'change_id(ID)'`, where `ID` is the
  change ID of `@`, and report the diagnostic to a person.
  Do not abandon either set of edits or try `update-stale` directly.
- A loop does this itself. `feature-loop.sh` reads `@-` before and after each turn, while its agent isn't working.
  On a stale working copy it runs `unstale.py` there, and says so in its log and summary. It stops for a person
  only when `unstale.py` can't recover. Before 2026-11-24 the loop ended on it with status 1. On 2026-11-23
  21:15 that ended trusted-kernel's second cycle before its verdict, after a turn that had gone well.
- In a side workspace, run a jj command (`jj st`) after each batch of edits, so jj has seen them.
- Restore generated files (`llm-dlc/README.md`'s session table, `llm-dlc/index.json`) from `@-`, not from a
  backup: a backup also takes back what the base had gained.

## A library built apart from the checkout

`git archive REV lib | tar -x` gives every file the commit's time. Exported over an earlier export and built
into a `CARGO_TARGET_DIR` that already holds newer artifacts, cargo takes the old library for fresh: on
2026-11-17 a test "showed" a stream's fix failing, on an rlib built from the commit before it. After exporting,
`find lib/src lib/tests lib/models -type f -exec touch {} +`, or use a fresh target folder, and cross-check a
verdict against the CLI of the same build.

Run one cargo command at a time per target folder. The build folder is on another drive, so every cargo run copies the
finished program into place again, also with nothing to build. Tests that start it at that moment fail with
`Text file busy`. To run test programs side by side, build once with `cargo test --no-run` and start them directly.

**Why:** a report that another line's fix fails, made from a stale build, is false and costs that line a cycle.

## A commit from a working copy that several sessions share

The default checkout is written by the watcher's landings, the queue's commands, the result collector and any
session a person starts there, at once. A command that commits there commits what it made and nothing else, and it
is not held up or refused because another session has work in progress (the user, 2026-12-04). The cases where
that does not yet hold are named in the bullets below, each as an exception.

- **Name your files.** `sync.py commit --only PATH ... -m ...` makes its commit *beside* the working copy: a new
  change on the line (the working copy's first parent), holding what the working copy changes in the named paths
  and the session's trace files. The working copy is moved on top of it and keeps every other change uncommitted,
  under the change id it had. No file on disk is written, and no other session's file goes into the commit (two
  narrow exceptions: a hand edit of `llm-dlc/README.md` made while the command's own sync runs, and the plain-path
  case just below). Paths are read from the repository's root; an absolute path, `./PATH` (the file in the folder the
  command runs in) and a plain path that is there only from that folder are taken for the file they mean. A plain
  path that names one file from the root and another from the folder is not guessed at: no commit is made, and
  the command says both (exit 2). From a subfolder, a plain path whose file there was deleted still means the
  root's file of that name: write `./PATH` for a deletion.
- **A merge in progress stays the working copy's own.** When `@` is a merge the watcher has made and not yet
  committed, the commit goes on the line under the merge, and the merge has it as its first parent from then on.
  The session that made the merge commits it as it would have. A landing that takes its merge back leaves the
  commit on the line.
- **Read what the command says of each path.** `in the commit: PATH`, or `NOT in the commit: PATH: WHY`. A path
  with no change in the working copy is said, with the commit just before that changed it when there is one, and
  with no changed path at all no commit is made and the command exits 1 (until 2026-12-04 it made a commit of the
  trace manifests alone, under the message given). A path that had a change the commit does not hold also exits 1.
  That happens for one reason: the change is made on top of a merge in progress whose other side changed the same
  part of the file, so it cannot stand on the line alone. It stays uncommitted, and is committed after the merge.
  The same goes for a conflict that you settled in the merge, and for both ends of a file that you moved, when the
  other side added or changed it. Then neither end is in the commit, and both are committed with the merge. Name both
  ends of a move: with only one, both stay out too. A move with nothing from the other side in it doesn't wait. It is
  committed right away if you name both ends, as the user decided on 25 December 2026. The user also decided that day
  that any commit takes file names with letters such as é. A copy is a new file like any other: it is committed, with the
  other side's text in it. If you delete its original later, that is a change of its own, which waits for the merge
  too. `jj status` doesn't show such a deletion, the command does. If the other side changed another part of the file,
  the commit has your change without theirs. A named file with an unresolved conflict is refused, and no commit is
  made.
- **To commit a merge of your own, leave out `--only`.** With it, the commit goes on the merge's first parent and the
  other side stays out. The command says so. Until 24 December 2026 it didn't in a private workspace, and one commit
  that was meant as a merge had a single parent.
- **A file is taken whole.** Two sessions that both changed one file cannot be told apart by a path: the commit
  takes the file as it is on disk. Keep to files of your own, and for a shared page (`verification/findings.md`)
  commit your note as soon as it is written.
- **Of `llm-dlc/README.md` only the session table travels with the trace files.** A commit takes the trace files a
  sync wrote, and that page with them while nothing but its generated table differs from the line's. With a hand
  edit outside the table it stays uncommitted. The writer prepares merges in isolation, so the edit stays
  in your checkout until you commit it.
- **A commit of results names what the job tools write, never the folder.** `pipeline.py commit-paths` names
  `verification/results`, `jobs`, `priorities.json`, `batches`, `readiness` and `test-costs`, the
  examples table, and each output a collect applied, wherever it is. It does not name `verification/` whole: a
  README, a case's or a setup's files, a run's scripts and the findings page are written by sessions, and stay
  theirs. The findings page is named with `--findings`, which the session that wrote the note passes; the queue
  keeper's own commit of results never does.
- **Admission and the checkout can finish at different times.** The writer prepares a merge in an isolated
  folder and admits the committed revision. It then tries to move the default working copy onto that line,
  preserving uncommitted edits. If a path has changed both on the line and in the checkout, identical edits
  can move together. For different edits the checkout stays where it is. The admission stands.
  Check `workspaceView` in the receipt. For `pending`, read the reason and preserve the edits before
  reconciling the checkout. Use `python3 factory change show REV` to check whether the revision is already on
  the line. A [conflict in the proposed merge](#a-landing-that-conflicts) stops admission itself.

**Why this matters.** On 2026-12-04 an advisor's note in `verification/findings.md` went into a results commit
that named the whole folder. Another commit of a queue addition took a merge that was in progress.
[Shared working copy tests](tools/test_shared_working_copy.py) exercise both cases.

## Merging lines that both committed

- Every `sync.py commit` rewrites four generated files (`llm-dlc/index.json`, `llm-dlc/traces/README.md`,
  `llm-dlc/traces/metrics.json`, the session table in `llm-dlc/README.md`), so two lines that both committed
  conflict in all four. After the merge run `python3 llm-dlc/tools/sync.py regenerate`, which rewrites them from
  the session files and lists any other conflict; resolve only what it lists, never the four by hand. (Since
  2026-11-21 a commit writes its session's manifest alone and these files are rendered at a promotion, so two
  lines conflict in them only when one of them rendered: by `sync.py sync`, a push, or tools from before.)
- A session's `manifest.json` that both lines wrote is merged by `regenerate` as a union (the later snapshot, both
  lines' commits, every log still referred to). It leaves a manifest in conflict only when the sides really
  disagree about one log, and says which file: then `python3 llm-dlc/tools/sync.py sync SESSION` where the
  session's transcript is, never an edit by hand.
- A session's `summary.md` and `metrics.json` conflict when both lines made the session's first commit, since
  each then wrote the two. `regenerate` renders them again from the merged manifest and its current log, and takes
  the log itself when it is not stored here. It leaves them in conflict only when that log has no verified copy on
  the machine, and names the log: find the bytes (`sync.py adopt-logs` says where it looked), never take a side.
- A session that commits from a workspace other than the one it was started in needs nothing special: `sync.py
  commit` includes the session that runs it wherever its transcript is. Don't name it with `sync.py sync SESSION`
  to get its trace line: a named sync renders every other session too.
- A session's own `metrics.json` or `summary.md` left conflicted by a merge is settled the same way, by rendering:
  `python3 llm-dlc/tools/sync.py sync SESSION`, never by hand. The files are functions of the session's log and
  manifest.
- `check` reads only the commits of `::@`, so a "session … has no manifest" error is not to be expected from
  another workspace's commits.
- One case is known: a stream that merged another stream's commit into its line stamps that commit with its own
  session's `LLM-Trace` line at its next `sync.py commit` (it takes every commit of its line made during the
  session for its own), and `check` on the other line then says the session has no manifest. See which
  workspace made the change (`jj op show`), report it, and don't edit the trace lines: it clears when the lines
  meet (2026-11-17).
- Only when the sides of an `llm-dlc/allowlist.json` conflict differ solely by added `proposed` entries
  and all `approved` entries agree, take one side whole with `jj restore --from <side> llm-dlc/allowlist.json`.
  Re-propose the other additions with `python3 llm-dlc/tools/sync.py allow propose ID --reason "original reason"`
  using each original reason. Check that no approved entry changed. Never edit the file by hand.
  Any other difference needs the user. This exception was authorized on 2026-11-14.
- Where two lines hold copies of the same change, jj can keep both copies of a block with no conflict at all
  (a block of `feature-loop.sh`, 2026-11-16). Compare the merged file with the side that should win, not only
  the conflict hunks.

**Why:** the four conflicts silenced every integration check after the streams' first commits in four runs, and
in one that hid a real bug until the merge.

## A case's scripts load helpers by path, and a repair measures nothing again

- A case's own script (an adapter that a review job runs as a step) loads a helper by its path:
  `case_helpers.load(ROOT / "verification/experiments/NAME/measure.py")`, after `import case_helpers` from
  `llm-dlc/tools`. Don't put a helper's folder on `sys.path` and import it by name: `project-job` and the worker
  refuse a case whose script imports a name that several files of the checkout carry, or a file of the case's own
  folder. A module one shared file alone carries (`project_evidence`, `classpath`, `targets`) is imported as
  before.
- A repair that changes only the case's qualification adapter needs no new measurements: the next review job
  takes the earlier attempt's observations by itself when the plan, the handoff, the JDK, the class paths, the
  caller, the inputs and the runtime are the same, and its `execution.json` says so (`measurement.reused`). The
  earlier job's result has to be collected and on the line the new job is submitted from. Set
  `ITL_FRESH_OBSERVATIONS=1` in the job's step only when you want the histories run again.

**Why:** jsoup #2615's second review job (2026-12-04) imported
`measure` by name, got another file of that name and failed after its measurements; its third ran all 24 JVM
readbacks again for a change to the adapter alone.

## A landing that conflicts

`brief_queue.py next` refuses to record anything while the watcher's line has an unresolved conflict (since
2026-12-03): it prints `refused` with the files, and exits 1. On 2026-12-02, when run 44's landing failed with a
conflict, `next` still recorded its handover commit into the conflicted merge. Settle the conflict as below, then
run `next` again.

### Ad hoc work on a writer line

The watcher owns routine integration work once asked to land a change.
Preserve both sides when their intent is clear, including independent documentation edits, adjacent code changes and adaptations to a moved interface.
Read the changes and run the relevant tests before deciding.
Ask the producer or user about incompatible requirements or an unclear choice of behavior.
Stop on contradictory trace records, uncertain ownership, or a decision reserved for a person.
Leave the producer checkout and the integration working copy alone.

1. From integration, run `python3 llm-dlc/tools/sync.py writer land-candidate WORKSPACE_OR_REV --prepare-on-conflict`.
   Use the handed-off commit ID if the producer has moved on.
   This lands clean work immediately. Use `--dry-run` alone to learn first whether it would land. It submits nothing.
2. On `needs-resolution` (exit 1), open the reported `folder`.
   The writer has pinned the integration commit first and the incoming commit second.
   Read `conflicts` for the paths and both sides' changes, and `settledByRule` for the work already done.
   Resolve the source conflicts there.
   If `pendingGenerated` lists paths, rerun `python3 llm-dlc/tools/merge_resolution.py resolve` there after the source parses.
   Stop if a generated file still cannot be reconciled. Never edit a manifest, cost inventory or generated page to get past a refusal.
3. Check `jj status` and `jj diff --stat` in that folder, then run `python3 lib/tools/test_costs.py run --changed`.
   Commit the entire merge with `python3 llm-dlc/tools/sync.py commit -m "Merge …" -m "…"`, recording both intents and the verification.
   Omit `--only` to keep the two parents.
4. From integration, use `python3 llm-dlc/tools/sync.py writer land-candidate WATCHER_WORKSPACE --prepare-on-conflict` with the returned workspace name.
   The writer retries unrelated line advances using the committed resolution.
   A fresh overlap gets its own workspace based on that resolution.
   Confirm the accepted or satisfied receipt and check `workspaceView` before reporting success.
   `resolutionWorkspace: retired` means jj released the clean checkout's tracked files.
   Its registration and ignored files remain for receipt replay and normal checked workspace pruning.
   On `retained`, check the folder for later edits. The admission still stands.

After interruption, repeat step 1 with the exact `incoming` SHA to find the workspace and any edits left there.
If it reports `needs-admission` (exit 1), inspect the prepared commit and continue at step 4.
A lost acknowledgment is recovered by retrying the same submission.
`writer resume` checks an immutable attempt against its original base, so use `land-candidate` for a moving line.

### Managed runs

Keep the run's own landing through `single_run.py land NAME` or the queue's handover.
Proof work, reviewed domains and advance setup must retain their original scope, generation and completion receipts.
Do not submit a side merge of scoped work through the ad hoc command.

A conflict stops this landing alone. The error says `needs-resolution` and names the files and a prepared folder.
What the watcher may decide is the same as for ad hoc work. Leave the run's own workspace and commits alone.

1. Settle the files in the prepared folder and commit the entire merge there, as in steps 2 and 3 above.
2. Repeat the landing: `python3 llm-dlc/tools/brief_queue.py next --finished RUN`, or `single_run.py land NAME` for a run
   without a brief. The run's own head lands unchanged, together with this merge and under the run's receipt.
   If the line has moved on and conflicts again, the error names a second folder, which starts from the first merge.

If the canonical writer is missing, `single_run.py land NAME` refuses. Check the integration checkout with
`python3 llm-dlc/tools/sync.py writer status`. The [direct checkout path](retired.md#landing-without-a-writer) is retired.

**After any merge or rebase you make by hand, run `merge_resolution.py resolve` before touching a conflict**, in
whatever workspace it is (`--workspace PATH`). Editing a generated file, a session's manifest, `costs.json` or a
journal's conflict by hand is a mistake: on 2026-12-07 the watcher's manifest was resolved by taking the line's side
after a merge was rebased in `merge-fixes`, which dropped a sealed log from it, and another commit (`vzrysuls`) had
to list it again. The queue's own log no longer conflicts at all: each line is a file of its own since 2026-12-07
(`llm-dlc/loops/queue-journal/`), and only a merge of lines still appended to the frozen `queue.jsonl` meets there.

A session's manifest that both lines wrote is not such a conflict any more, nor are its summary and metrics when
both lines rendered them: `sync.py regenerate` merges the first as a union and renders the other two from it, and
the landing reads all three as settled. A landing that ends with "unrecognized jj conflict listing" on a line
from before 2026-12-03 is the same case met by older code, which read `jj resolve --list` wrongly for paths over
35 characters (every trace file's): land from a checkout that has the fix, or settle it by hand as above.

**Why:** until 2026-11-27 this procedure was written only on the page of the proof run's watcher, which is retired
([`retired.md`](retired.md)), and two skills pointed there for it.

## A receipt too large to commit is slimmed before a line that holds it lands

When `python3 jobs/pipeline.py status` says a readiness receipt in the checkout is over 16 MiB (one that lists
every entry of a long archive), run `python3 jobs/readiness.py slim` there (it says what it would do), then `slim --apply`,
before landing a line that holds the same receipt. When the checkout's own code is of a line before the command
(the line that brings it has not landed yet), run it from the workspace that has it and name the checkout:
`python3 jobs/readiness.py slim --root CHECKOUT --apply`. It keeps each long list in the readiness store (`entries/`) and
the original whole (`originals/`, by its digest), reads both back, and only then replaces the file with the form
that names the lists by digest. That form is made from the original's bytes alone, so it is byte for byte the file
the run's line committed, and the landing then changes nothing at that path. Never delete such a file by hand, and
never raise jj's limit to commit it.

**Why:** XTable #906's receipt was 196 MB (two bundled jars of 582,962 entries each, every entry listed), so jj
left it untracked in the default checkout and warned at every command (VF-103, 2026-12-03). Landed over, jj skips
the update of that path ("1 of those updates were skipped") and its next snapshot records the large file as a
change to the tracked receipt, because its size limit is for new files only: the old form would then be committed
after all. Done in that order by mistake, `slim --apply` still settles it: the file becomes what the line holds,
and the change is gone. A reader that finds a long list missing (`readiness.py entries RECEIPT` exits 1 and names
it) takes it back with `entries RECEIPT --from FILE`, from the original receipt or a task's inventory out of the
private archive.

## What a review found reaches the register's candidates by itself

Judge each result in the session that ran its proof. [One page](finding-confirmation.md) says how. This section is about
the list the results reach.

Publication writes the findings into the review record. The writer's `candidate-page` projection reads
the admitted reviews and judgments and renders [the candidate page](../verification/review-candidates.md).
The page lists a candidate until someone decides what it is.

- **Don't edit the page.** It is generated. What you decide about a result goes into the case's `judgments.json`.
- **A result is not a confirmed defect.** The session that ran the proof [judges it](finding-confirmation.md) in the
  case. `python3 factory upstream` says what follows. The user files a report or decides not to, and nothing about a
  result goes outside the repository before that.
- **A judgment is for the observations it was made for.** When a later publication observes something else for the
  same claim, the result has to be judged again. The earlier judgment stays on record.
- **A held batch's reviews are not rewritten.** `review_candidates.py rerender` gives a review published before
  2026-12-04 its first lines and changes nothing else of its page. It leaves the pages of every comparison of a
  batch that is held (`llm-dlc/loops/dead-letter-holds.json`), whoever runs it and whatever they forget to name;
  `--except FILE` leaves further comparisons, and refuses a folder that names none; `--scratch DIR`, outside the
  checkout, renders the held pages for a reader. When the hold's record cannot be read (a conflict in the file, a
  queue log that is gone, a held batch the log names no comparison of), the command refuses and rewrites nothing:
  mend the record, don't work around it.
- **The page follows admission.** The writer uses a committed revision. Another session's uncommitted
  review or decision stays out of that render. Check `python3 factory change show REV` for outstanding work
  if the page is behind. A failed render leaves the admission in place.

**Why:** between 2026-11-26 and 2026-12-04 the register gained no entry while 49 published reviews held 71 claims
registered as remaining defects, 29 of them differing between the two revisions (VF-113). Jackson Core #1818's page
said nothing in its first lines of the two behaviours its merge changed, and Commons Codec #455's said "refuted" of
a fix that held.

## A landing renders the script inventory itself

The writer schedules the `script-inventory` projection after admission. It reads tracked scripts and their
callers from a committed revision. It waits for any test-cost projection on that revision. If rendering
fails, the admission stands. Check `python3 factory change show REV` for follow-up work and leave retries
to the integration service. For scripts added outside a run, follow the [jobs guide](../jobs/README.md).

The inventory keeps a newly landed script from going without a row in `verification/scripts.json`.
That used to fail `jobs/test_script_inventory.py` until someone rendered it by hand (VF-097 item 8).

## The daily backup of itl's journals

Every night `itl-backup.timer` makes one private file of everything in `~/.local/state/itl`, the old writer's ledger and its
Git refs ([`backup.py`](../build/observability/backup.py)). It lies on both disks, in `~/.local/state/itl-backups` and in
`/srv/in-the-loop/itl-backups`. Before a copy counts, `itl` reads each journal, and each still has to go on from the entry
that ended it in the last good copy. When the primary disk has no good copy left, the latest good copy
on the other disk supplies that comparison. A failed check leaves a `.problem` archive and all older copies in place.
The backup prints one warning if the largest journal exceeds 300 MB of confirmed event bytes before compression.
This includes packed events and excludes payloads and space reserved for later writes. The warning leaves the backup eligible for retention and transfer.
`python3 factory now` reports a problem with the latest copy or a delay of two days. Each disk keeps the last good copy of
the latest 14 days with backups and the first good copy of every month.

For each shared work journal, Factory runs `itl work verify` on the extracted files.
A temporary label beside the copied journals names the original repository ID and confirmed end.
Core checks the stream identity, compressed parts and replay. Factory compares the returned head,
entry count and pack count with the copy. The independent comparison with the previous backup still applies.

The recorded Git directory can move, disappear, become inaccessible or belong to a different checkout.
Factory compares device, inode and creation time for this diagnostic. When creation
time is unavailable, the directory's identity remains uncertain. A warning about the
location alone leaves the copy eligible once every check passes. Factory never starts
a command in that directory. Missing or invalid `home` metadata, an older journal without
a confirmed offline label, an unavailable verifier or a failed check keeps the copy on the problem
path. Do not recreate the old checkout to clear a location warning.

Both disks belong to one virtual machine. While any result waits for a person or stays private, the
complete backups stay on these two disks. A writer that retains replaced history keeps this restriction
after a restore, too. The writer's private refs and its ledger can still identify
what was removed from the line. An unreadable hold also stops transfer. The warning about the age
of the last verified copy in the archive stays visible. When the privacy restriction is confirmed,
the warning explains why copies stay local without naming the private material. Otherwise the newest good copy also goes to the
[private archive](specification.md#original-outputs), as the restricted kind `itl-backup`. One marked `.problem` never does.
The backup only seals the copy on this machine. The archive's uploader sends it from a unit of its own, outside the
backup's limits, and repeats what fails. Whatever goes wrong there, the backup stays good and the next run comes back to it.
`python3 factory now` warns if the archive has not given back a copy of the last two days unchanged. The archive deletes
nothing, and the sealed copy stays on this machine as well.

Commits that `develop` lacks have a copy off this machine only in a backup that the archive holds. While the backups stay on
the two disks, newer commits have none until the next push. The
[trim of finished job folders](../jobs/storage.md#repository-copies-in-finished-job-folders) then waits for that push.

systemd counts the file cache in the memory peak of a run. So that number can reach the service's limit of 1 GB, and the
kernel then drops cache instead of stopping anything. On 2026-12-25 the programs themselves needed 0.3 GB, and the backup
also succeeded with a limit of 300 MB. What grows is `itl history check`. For the largest journal, with 43 MB of events, it
took 76 MB, and 187 MB for a packed copy of the same journal.

If the backup says a journal needs recovery, its last confirmed write may extend beyond both saved end markers. A power cut
or a killed writer can leave that. The `.problem` archive keeps the growing files in full, so nothing is missing in it.
The next command that may write to the journal finishes the recovery. The message names only the journal, and its checkout
can be gone. So run `itl history --all` in any checkout, or `itl work status` in the repository of a shared journal.
Then `systemctl --user start itl-backup` makes a good copy at once.

- **Get a copy back on a new machine.** Only a person can, in their own terminal. You need a clone of this repository and the
  archive's two tokens for reading, [under their names](specification.md#transfer-and-storage). If they went with the old
  machine, make one in Cloudflare that may only read the two private buckets, and save it under both names. An ID begins with
  its time in UTC and the backup runs at midnight, so ask for the first hour of a day:

  ```sh
  python3 llm-dlc/tools/artifacts.py list --kind itl-backup --captured 20261226T00
  python3 llm-dlc/tools/artifacts.py fetch ID --to ~/.cache/in-the-loop/fetched
  ```

  `fetch` compares every byte with what was sealed, and names the file. [Install `itl`](../engine/install.md) and look into it
  as below. A checkout on another machine has another ID and begins a new journal. The old ones stay readable with `--offline`.

- **Look into a copy** from the checkout whose journal you want:

  ```sh
  mkdir -m 700 ~/.cache/in-the-loop/restored && tar -xf FILE -C ~/.cache/in-the-loop/restored
  itl sessions --offline ~/.cache/in-the-loop/restored/itl/ID
  ```

- **Bring a journal back** only at the user's word. In the checkout, `itl path` names the live folder. Substitute its last
  component for `ID` above and below. Pause writers and hooks for this checkout before the swap and until replay succeeds.
  Otherwise a writer can keep writing into the old folder. The damaged journal stays as `ID.back`, and only it has what came
  after the copy. Later backups keep that folder without trying to replay it. If `ID.back` exists, preserve it separately first.

  ```sh
  itl replay ~/.cache/in-the-loop/restored/itl/ID > /dev/null &&
    mkdir -m 700 ~/.local/state/itl/ID.back &&
    cp -aT ~/.cache/in-the-loop/restored/itl/ID ~/.local/state/itl/ID.back &&
    mv --exchange -T ~/.local/state/itl/ID.back ~/.local/state/itl/ID &&
    itl replay > /dev/null && echo whole
  ```

- **If a journal is gone or was replaced on purpose,** a person takes `.problem` out of the newest copy's name. The next copy is compared with that one.
- **The old writer's store** is in the copy's `writer` folder. The refs need `develop` from GitHub first. The user decides how it comes back.
- **Switch the timer on** from the default checkout. `systemctl --user start itl-backup` makes a copy at once.

  ```sh
  cp build/observability/itl-backup.* ~/.config/systemd/user/ && systemctl --user daemon-reload
  systemctl --user enable --now itl-backup.timer
  ```

**Why:** on 2026-12-23 an audit found no backup of any journal. Both disks are virtual and would be lost with the machine, so a
copy also leaves it.

## Maintenance during watcher absences

The operator can use the [staged pilot](loops/maintenance-operations-results.md#pilot-and-rollback) after admission. Inspect `python3 llm-dlc/tools/sync.py writer verification status` and `python3 llm-dlc/tools/sync.py writer upcoming --attention`. A disabled grant leaves watcher tending available. With delegation, check the job's current attempt and canonical receipt before any manual intervention. If a runner start is uncertain, inspect existing claims and the runner before considering a replacement. A new service invocation cannot clear it. If code drift stops the service, inspect the integration checkout for edits, preserve them and refresh to the admitted implementation. Restart maintenance there only after ownership is clear.

## Where a landing spent its time

On a line with a local commit writer, an accepted submission has already advanced the canonical ref. If the
workspace view, generated inventory or publication is late, look up its individual receipt with
`sync.py writer status --commit SHA`. After a restart, run `sync.py writer reconcile` and resume the affected
consumer. After a lost launcher acknowledgement, use `sync.py writer status --run NAME` to find the existing
reservation and its leg ID. A pending renderer can use its retained proof inputs. [Writer recovery](specification.md#review-and-run-receipts)

After a landing that changes maintenance code, check `sync.py writer verification status`.
Its `verdict` tells three cases apart. `slow` goes on by itself and names what takes the time. `stuck` has been at one
step for over 15 minutes, begins no new pass, or gives no sign of life. `new-code` says why the landed code doesn't run yet.
An active heartbeat can accompany a paused operation. Check the loaded and admitted code,
restart reason, last successful pass, forecast age and any configured ITL sampler.
If a restart is required, the existing owner resumes maintenance from the refreshed
integration checkout and reconciles it. Keep the current grant and one maintenance owner.
Confirm the affected projections, including script inventory, have reached the line.
A new watcher or runner cannot repair a paused projection worker.

Check blocked deliveries separately from the count of outstanding work. A busy maintenance worker can
finish later reviews while one earlier event stays blocked. This lists only the consumer, full event ID
and attempt count, including both review intake and publication.

```sh
python3 llm-dlc/tools/sync.py writer status |
  jq -r '.deliveries[] | select(.state == "blocked") | [.consumer, .event, .tries] | @tsv'
```

Inspect the event with `sync.py writer status --event EVENT`. After correcting a publisher error, stop
the old worker, refresh the integration checkout to the landed fix and reopen just the affected delivery
with `sync.py writer retry EVENT CONSUMER`. Check that the retry succeeded and restart maintenance from
that checkout. A restart alone leaves blocked events in place. For a review, check the completed command
and its publication receipt. A satisfied receipt can mean the existing files already matched. If the
command was superseded, follow the successor to its own receipt.

For a host switch, use the same frozen revision for the shadow and the first local baseline. Let processes
using the former tools finish before activating the new version. Record the baseline, cursor, polling mode
and backup digest. Run the consumers using the integration checkout. An expired lease can be retried against
its own destination. For rollback, retain the latest admitted SHA and use the compatible version identified by
the control ref. [Migration and rollback](specification.md#migration-and-rollback)

The queue opens one timing record around its land step. A manual landing starts one after it finds the writer.
The run keeps each attempt in `llm-dlc/loop-summaries/single-RUN/landings.jsonl`. Read the records with
`python3 llm-dlc/tools/landing_timing.py [RUN ...] [--since TIME] [--json]`, which prints each attempt and then the
slowest stage over all of them. `single_run.py land` gives the same figures as `timing` in what it prints. Read
this before you conclude that a landing is slow, hung, or held up by another one:

- `waitingForWriterSeconds` is the time before the attempt held the landing writer: another landing's time. It is
  not part of `underWriterSeconds`, which runs from holding the writer to giving it back.
- The current `landing` stage covers canonical admission and checkout. The queue can include its own
  commits, phase checks and publication. Use `python3 factory change show REV` for the writer’s follow-up
  work. Older records may list each projection, merge and check separately. A wait for sync.py’s lock
  has its own `waits` stage, counted once.
- A kind says `measured`, `skipped` with the reason (a move forward has no merge to commit), `not reached` (the
  attempt stopped first) or `not measured` (the attempt ended and nothing timed that kind: a gap in the
  measurement, never zero seconds). `overhead` is what no stage accounts for. A refused attempt names the stage it
  stopped in (`stopped`), with the time it had spent there.
- A stage added to a landing gets its own `timing.stage(KIND, NAME)` (`landing_timing.py`), or its time shows up
  as overhead.

**Why:** on 2026-12-04 the landing of jsoup #2615's domain phase was seen still rendering the script inventory 942
seconds in, and no record could say where those seconds had gone. The line's commits bound it only from outside:
the inventory's commit came 175 s after the merge's, so at least 767 s of the 942 had passed before the merge was
committed, in the wait for the writer, the checks, the merge, the trace files or the merge's commit, which nothing
told apart. Of 29 landings by merge on 2026-12-03 and 12-04 whose commit times can be read, the eight that
rendered the inventory took 123 to 175 s from the merge's commit to the inventory's (one took 2 s), and 16 that
rendered nothing took 31 to 86 s from the merge's commit to the phase's record. Those are lower bounds read from commits, not
measurements; the records above replace them from the first landing after 2026-12-04.

## A finding is written under a provisional id, and the line numbers it

Don't take the next `VF-NNN` yourself when you add an entry to [`verification/findings.md`](../verification/findings.md),
in a run's workspace or on the line. Write the entry under a provisional id, `VF-NEW-SLUG`, with a slug in
lower-case letters, digits and dashes that is particular to your work (the run's or the brief's name and the
subject), and cite it by that id wherever you cite it: the results page, a comment in code, the commit message.
`python3 llm-dlc/tools/finding_numbers.py new SLUG` prints the id and says when the slug is taken. An entry that
exists already keeps its number, and you cite it by that.

The writer's `finding-numbers` projection assigns each new provisional entry the next free number in page
order. It reads the committed tree, updates citations and records the mapping in `verification/finding-ids.json`.
For a link to `verification/findings.md`, put the provisional id in lowercase after `#`.
Numbering replaces that fragment with the full heading of the numbered entry, including its title.
A case's and a setup's records, a queued brief and replay data (`replays/*/*.json`) keep their original ids. The map resolves
what they cite. Numbering still updates citations in replay code. An id two entries share
is left with both and said (`clashes`), and holds up no other. The watcher, who writes on the line, writes provisional ids as well, and runs
`python3 llm-dlc/tools/finding_numbers.py number` there when no landing is about to (it is refused in any other
workspace, where `--dry-run` shows what the line would do). A commit message, a published log and a collected
record keep the provisional id: `finding_numbers.py resolve ID` says which number it became, and the reverse.
`finding_numbers.py check` exits 1 on a number or a provisional id that two entries have, and says which
citations of an id numbered since are stale; the next numbering rewrites those.

**Why:** on 2026-12-04 a run's agent and the watcher each took the next number where they stood. The watcher
renumbered by hand at the landing, the run's VF-113 and VF-114 became VF-115 and VF-114, and the run's commit
message still cites the old numbers, with nothing to say what they became.

## Look up a repository's earlier work before writing a brief or a setup for it

Before you write a brief's case, a setup request or a fixture for a GitHub repository, run
`python3 llm-dlc/tools/earlier_work.py LIST` (a file of pull request links, or one link; `--pins` for the
revisions, `--json` for the document). It takes seconds and fetches nothing. It lists the catalog examples of the
repository, its records under `verification/projects/`, the setups with what came ready or was withheld and the
judgment calls made, the build profile, the results pages, and the registered evidence that names no repository
(`verification/projects/earlier-evidence.json`: add an entry there in the commit that adds such evidence). It also
proposes which cases of the list could share a fixture. Say in what you write which of it you used, from which
path and at which revision.

**Why:** the brief generated for the project-depth list wrote Commons IO #874 and #905 and Spring #37394 and #37401
with separate fixtures, and pointed at none of example 403's Lucene index, the Proof Workflow's Commons IO control
or the Log4j 2 class-path discovery results, all of them committed (VF-097 item 6). Nothing runs
the lookup for you: the texts that called it went with brief generation on 2026-12-22.

## A run's results page says where the work stops

Keep `llm-dlc/loops/NAME-results.md` current. Use the brief’s filename without `.md`.
For a retained input, [compare the request and report](../briefs/README.md#explore-the-result)
to recover the name. Give the watcher the report path, exact revision, evidence and limits.

- **Bounded work.** Keep a `## Stopping point` in the report. Say what a reader can verify,
  what is excluded and whether the goal was reached. The report is the later word.
  A digest lookup can still return the original brief’s section. Record follow-ups on the page
  or in a finding for a later brief.
- **Open directions.** When the user keeps work open, preserve that decision. Follow the
  direction in the admitted brief and describe progress, checks and the next useful investigation.
  Leave completion claims out of the report. A title alone cannot change how the run was commissioned.

The [watcher](../.claude/skills/orchestrate-run/SKILL.md) judges the cycle under the run’s instructions.

**Why:** both runs of 2026-12-02 were continued for four cycles because their agents reported "the cycle is done"
and a list of what was not built, which is never empty, while each round of reviews found more (11, 8, 40, then 17
defects) and two briefs waited behind them.

## A simulated queue needs its own pipeline

A temporary queue root alone does not isolate a test. The pipeline and queue view in
`jobs/setup.py` can still read the checkout that supplied the tools. In a test with no jobs,
follow `test_queue_kinds.World` and supply an empty view and a guard against calling the
host pipeline. When the result depends on jobs, supply a populated fixture for that view.
This keeps the answer independent of the host queue and avoids scanning its history.

## A test of the trace tools writes nowhere in the checkout

A test that calls `sync.cmd_sync`, `cmd_push` or `cmd_regenerate` points `sync.TRACES` and `sync.REPO` at a
folder of its own. Since 2026-12-04 this is held, not asked: the test runner starts every test with
`ITL_UNDER_TEST=1`, and under it `sync.py` refuses a write into the traces of the checkout it runs from
(`sync.kept_from_tests`, a `TestWroteTraces` where the write would happen), and a `jj` it runs on that checkout
takes no snapshot of the working copy (`--ignore-working-copy`: a test that compares sync's answers with the
real repository's reads it as it is). A shell that runs test files by hand with the variable exported must not
then commit: `sync.py commit` from it is refused the same way, part of the way through (the change is described
and not yet closed; the same command from a clean shell finishes it, as happened on 2026-12-04). The runner also gives every test a
state folder and a Codex folder of the run's own (`XDG_STATE_HOME`, `CODEX_HOME`) and puts
`build/checks/test_guards/` first on `PATH`, where `claude`, `codex` and `agy` fail with the reason: a test that needs a
client names its stand-in (`AGENT_CLIENT_CODEX=build/orchestration/clients/codex_standin.py`, `AGENT_CLIENT_AGY=build/orchestration/clients/agy_standin.py`,
a script of its own for Claude Code). Such a name inherited from the machine is emptied. To see what a test run leaves where a commit looks, run
`python3 lib/tools/tests_leave_nothing.py` when nobody commits in the checkout (`--all` for every Python test
file): it exits 0 only when no trace file, transcript or sync cache of the checkout differs afterwards, and
names each one that does with the session the next commit would sync again.

**Why:** `test_performance`'s `Sync` test stood in for some of a sync's steps and let the others run on the
real tree. It went unseen while every commit kept the generated files current. Once rendering was deferred it
rewrote the checkout's stale summaries on each run, and on 2026-11-21 a new rendering step rewrote all 207
session files there in one test run (seen in `jj st` before the commit, and put back). The rule above was then
written into this page, and the test went on writing: on 2026-12-03 it marked `ended` two sessions whose
manifests said `open` (`end_idle_elsewhere`, for every session that was not among its three made-up ones), so
the next `sync.py commit` synced them again, a Codex session with a 190 MB log among them. The same run of
the tests started this machine's own Codex once (a command that is gone now asked the client to render its
prompt, and the test gave it no stand-in), which wrote into `~/.codex` and
fetched from the network.

## A test's made-up credential is built at run time

A test of the redactor, the checkpoint or a guard that needs a credential-shaped value (a token, a signed URL,
a key) assembles it from pieces when it runs and never holds it in the source as one literal:
`"X-Amz-" + "Signature=" + ...` in `test_checkpoint.py`, `'ya29' + '.Fake...'` in `test_agy.py`. The value
stays made up, as CLAUDE.md says; the split only keeps the whole of it out of the file.

**Why:** the develop checkpoint reads every new blob and refuses a value of a kind the redactor removes when it
is new to the remote, made up or not, and nothing before it reads a test file for one: the tests pass and
`sync.py commit`'s check reports nothing, so the refusal comes after the landing. On 2026-12-01 three signed-URL
fixtures in `jobs/test_setup.py` and `jobs/test_readiness.py` stopped a checkpoint, and on 2026-12-08 a fake
OAuth token in Antigravity's first `test_agy.py` did. Each time a landed commit and every commit after it were
rewritten (new ids, workspaces left stale), the other way out being the user's `review accept`.

## Taking a fix out to see its test fail: mind Python's bytecode cache

A script that takes one fix out of a source file, runs the test that should fail, and puts the file back
(a mutation check) restores the file in a `finally`, runs its tests with `PYTHONDONTWRITEBYTECODE=1`, and
touches the file after restoring it (`os.utime`), or changes the file's length with each removal.

**Why:** Python reuses a module's cached bytecode when the source has the size and the modification time, to the
second, that the cache recorded. A removal that leaves the file's length unchanged, written and put back within
one second (a test that fails at import does that), leaves a cache that matches the restored file and is the
mutant's. On 2026-12-06 `brief_queue.py` ran as a mutant after such a script had ended, with the source back to
its own text, and its tests failed for no reason the file showed. Deleting the `__pycache__` folder beside the
file settles it.

## A commit that syncs every session again says why

A `sync.py commit` that takes minutes where it took one is syncing and checking every session. Read its first
lines. `note  wrangler's OAuth token was refreshed since the last sync here` means that a wrangler command
somewhere on the machine replaced its token: nothing in the checkout changed, each workspace pays once, and
there is nothing to fix or to wait for. `note  this machine's protected literals changed` means a credential,
a name or `redact.txt` did. No note, with every session listed: `sync.py`, `metrics.py`, `codex_rollout.py`,
the summary template, the price list or the reviewed findings changed, which every commit that edits one of
them pays once in each workspace. Run a long commit as a background task with a log; do not stop it.

**Why:** on 2026-12-03 two commits minutes apart, in two workspaces, took 803 and 834 seconds, and the run
they belonged to took it for the tests' doing. The tests had touched two sessions (above). What emptied every
cache was a `wrangler pages deployment list` of another project at 15:46, which refreshed the token that the
redactor's literal set holds ([`specification.md`](specification.md#storage)).

## Home paths in repository records and session logs

Commit messages, briefs, results, setup records and decision reasons may use this machine's home path as written. Use a repository-relative path when that makes it easier for someone in another checkout to find the file.

Published session logs automatically show `~` for the home and `-home-user` in client project folder names. Sync uses those spellings when it copies commit text and withdrawal annotations into a trace manifest. The queue and setup tools also produce portable names in their generated records. A setup request or receipt can carry the local mirror’s full address for the resolver.

## What a case's session is given, and where its raw output goes

- **A session that starts with little can be stopped by the provider's filter.** Until December 2026 each case of a round had a session of its own, which started with a project prompt, a generated brief and any hint a parent wrote. Two such sessions were stopped by the provider's filter on 2026-12-06, two and six minutes in (Kafka #24425, Reactor Core #3707; [VF-061](../verification/findings.md)). Why is not known. The brief `in-the-loop-round-workflow-fixes` kept two readings open (how a case is presented; what its code is about), and neither can be tried, since the policy allows no retry of the stopped material.
- **Keep raw listings out of the conversation, in any proof work.** A disassembly, a class file's bytes, a whole diff or a hex dump goes into a file, and the conversation gets its path, its SHA-256 and a line on what it shows: `python3 llm-dlc/tools/case_material.py keep --to FILE [--summary javap|diff] -- COMMAND` runs a command that way and passes its exit status on.
  - FILE is written only when the command has ended by itself. A command that cannot start (a mistyped name) leaves a file kept earlier under that name as it was.
  - An exit status other than 0 is the command's own word and is in the printed line as `exit` (`diff` says 1 for files that differ): read it before you rely on the file.
  - What a command that was killed had printed is kept as `FILE.partial`, and the line says `"complete": false`.
  - The line carries the last three lines of the command's stderr, each cut at 300 characters. A command that writes its listing to stderr needs `2>&1` inside a shell to have it kept.
- **A file that is already there gets the same line** from `python3 llm-dlc/tools/case_material.py named FILE [--summary javap|diff|observation]`: its path, SHA-256, size, and a count of what it holds, with none of its content.
- **The registered class-question helper is used without reading its source.** `python3 verification/experiments/pr-intake-routing/inspect_bytecode.py ASSESSMENT-FOLDER` runs as a job's step (it needs `VERIFY_JOB_ID`).
  - It reads the question registered in `ASSESSMENT-FOLDER/bytecode-question.json`, checks the registration against the original setup's lock, receipt and artifacts, and refuses a question that belongs to another assessment.
  - It prints nothing. What it finds, instruction rows included, goes to `ASSESSMENT-FOLDER/inspections/JOB/result.json`.
  - For one line of what it wrote: `case_material.py named ASSESSMENT-FOLDER/inspections/JOB/result.json --summary observation` gives the status and how many methods, instruction rows or sides the result holds.
  - Don't edit the helper, not even its comments. Two questions of Guava #8921 register it by its SHA-256, and the steps that answer them refuse to run when it differs (`startup_target.py`, `cold_target.py`). A test holds every registered input to its digest (`test_case_material.py`). A usage note belongs here, and a new behaviour in a new helper that a new question registers.
- **Word a case, a hint and a claim by the property each revision should have**, and name files, steps and assessments for what they establish. `python3 llm-dlc/tools/case_material.py check FILE` reads a prompt, a brief or a hint for a pasted listing, a name for the looking it does, and the work put as a search for a fault. It is advice: it marks a project's own words now and then (a class called `InspectedContent`), and nothing is refused on it.
- **What it did not find.** The briefs and hints the two stopped sessions were given hold nothing the check names, and neither do those of Jackson Core #1825, whose two sessions the same day were not stopped. So the check does not tell a case that will be stopped from one that will not, and a clean answer is no forecast. What a session itself printed is not on the line.
- **Don't route by subject on this account.** Nothing here chooses a model, a client or a session by what a case's code is about: that reading is unproven, and routing is the user's. A stop is still recorded and the case left, with no retry and no other model (VF-061).

## Shell commands that set off the commit hook

A shell command whose text holds `jj commit`, `jj ci`, `jj new` or `git commit` sets off this repository's
commit hook in a Claude Code session, whatever the command was for. Commit with `sync.py commit`, and make a
merge with `jj rebase -r @ -d A -d B`. The same holds for a Codex turn that `agent_client.py` carried: it runs the
hook after the turn. For the same reason, never start a headless probe of a client (`claude
-p`, `codex exec`) with a development checkout as its directory, where it would be traced as a session of the
repository: probe from a scratch folder.

## Waiting for a command to finish: not by `pgrep -f` on its text

Don't wait for another command with `until ! pgrep -f 'python3 llm-dlc/tools/sync.py commit'; do sleep 10; done`
or anything like it. The waiting shell's own command line holds the pattern, so `pgrep -f` always finds it and the
loop never ends. Two setup agents sat in such loops on 2026-11-25, long after their commits had landed; the second
had four of them, the oldest 40 minutes old. Run the command in the foreground, or wait on its process id
(`wait PID`, or `while kill -0 PID 2>/dev/null; do sleep 10; done`). If you must match by name, use a pattern that
can't match itself, such as `pgrep -f '[s]ync.py commit'`.

A watcher that finds a run held by such a loop ends it with `python3 llm-dlc/tools/single_run.py unhang NAME` (since
2026-11-26; `--dry-run` first names what it would end). It ends only a wait loop at least ten minutes old whose
`pgrep -f` pattern nothing but the loop itself matches, by its pid, and records it in the run's `unhang.jsonl`. It
replaced the user's delegation of 2026-11-26 to end such loops by hand (VF-069).

Since 2026-12-03 `unhang` also recognizes a wait on a batch of held jobs: a `pipeline.py wait --batch NAME` among the
run's processes, at least ten minutes old, whose batch the pipeline of the run's folder says is held (every job left
in it waits for something outside the queue: a withheld readiness, a runner of a newer line, a drain). It names the
rows with what each waits for, and ends the wait by its pid. A wait started with the code of that day or later
returns by itself in that case (exit 5), so this is for a wait an older line started, and for the two of
2026-12-02 that the watcher ended by hand with SIGTERM (VF-097 items 17 and 19). Don't put a `wait --batch` in a
loop of your own that ignores its exit status: 5 means nothing in the batch will move until someone acts, and the
output says who.

## A loop that stops for a sign-in

A client whose login has run out can run no turn: not the next cycle, not the compaction, not the summary, and not
the watcher's own session if it shares the login. The loop therefore stops at the first turn that ends so, with
status 4, and asks the watcher nothing. `agent_client.py` reads it from the turn's stream in either client's form
(`sign-in STREAM`; Codex's turns get a result of subtype `error_authentication`), and only from what the client
says of itself at the turn's end (an error with a 401 that the client retried and got over, in a turn that then
completed, is not one): an agent that writes "run `claude auth login`" in its closing message has ended its turn well.

The run then says "a person must sign in" before anything else, wherever it is read: the end that `single_run.py
wait` returns (`needs`, with `tellTheUser`), the first line of its summary, the first row of `single_run.py list`,
and `single_run.people_needed` for a status page. A watcher that reads it tells the user at once and judges
nothing else of the run. Nothing an agent does mends it: don't restart the run, look for a token, or switch
client. Once a person has signed in at a terminal (`claude auth login`, `codex login`), `single_run.py start NAME`
continues the run in its session, and the state clears.

A person is also told directly, past every agent, when the loop stops: the command in `ITL_NOTIFY_COMMAND`, run
with the sentence as its last argument (theirs to set where runs are started: a mail, a phone notification), and
every terminal attached to their tmux server, in its status line until a key is pressed. Nothing of a terminal is
read. `ITL_NOTIFY=off` turns both off and `ITL_NOTIFY_TMUX=off` the second; the run's state says which reached
them (`needs.told`).

**Why:** on 2026-12-04 at 00:17Z Claude Code answered a finished cycle with "Failed to authenticate: this login
reached its time limit". The loop took it for an error after the turn's closing message, waited 900 s for a
verdict from a watcher that was logged out too, went on, and failed again in the compaction and the next cycle.

## A session carried across briefs

A session that a queue continues from brief to brief (`session=previous`) grows. Since 2026-12-04 `previous` is
the last session of the same kind and client (`llm-dlc/loops/brief-kinds.json` holds each kind's settings), so
the product briefs' session and a pull-request campaign's each grow on their own. On 2026-12-03 a session
continued across three briefs compacted at 585,691 tokens with nothing committed since the cycle began.
When the last session was recorded in another workspace, `previous` starts fresh in this one. An explicit
session ID still requires that session in the chosen workspace.
Commit each finished slice as you go. A mid-cycle compaction can leave only a summary of work in progress.

At launch the queue checks the last model call's token count. Domain uses `handoverCompactAt` and review
uses `reviewCompactAt` (both default to 450k). At or above the threshold the default `compact` policy
requests compaction before the first text. Use `new` to start a fresh session at that threshold, or
`off` to skip the check. The settings are `handover` and `reviewHandover` respectively. A session
already compacted since the measurement needs no action. These checks leave mid-turn limits to the client.

The queue's `compact-first` records the request. Check the [loop](tools/feature-loop.sh) log or ITL
`CompactionPolicy.outcome` for what happened. By default agy skips manual compaction (`skipped-auto`)
and compacts automatically during a turn. Lowering the threshold alone cannot force an agy compact.

## What a run cost: the turns' own costs, never a session's totals added up

The two clients end a turn with a cost that means different things. Claude Code gives the session's running total,
which it carries over a resume: session `2dca147d` read $225 at the end of `in-the-loop-promotion-design`, $409 after
`in-the-loop-vf097-lessons` and $514 after `in-the-loop-run-lessons-fast-follow`, whose own share was about $105. The
Codex binding gives the turn's own cost: `verification-intake-fast-follow-10`'s turns read $75.81, $0.61 and $17.66.
Until 2026-12-04 a `turn done` line of `loop.log` printed the figure as it came, a run's `spent` left out the first
cycle of a continued session and every turn that was not a cycle, and a Codex run's later cycles came out at nought.

- Since that day `llm-dlc/tools/session_costs.py` records every turn once, as its own cost (`turnUsd`) with the
  session's total beside it (`sessionUsd`), and the line reads `$85.21 this turn, session $494.04 cumulative`. What a run cost
  is the sum of its own turns: `single_run.py status` (`spent`, `turnCosts`), `brief_queue.py list`, or
  `python3 llm-dlc/tools/session_costs.py run llm-dlc/loop-summaries/single-NAME`.
- Never add up the figures of old `turn done` lines by hand. `python3 llm-dlc/tools/session_costs.py log FILE` says
  what each line's figure means for the run's client and gives the turns' own costs; with no client it adds nothing up.
- A cost that nobody reported stays unknown, and is counted as a turn of unknown cost: a client that gave none, a
  turn that was ended from outside, the first turn of a resumed session with no earlier total on record. The first
  turn of a session these records had not seen yet is counted from the last cost state its transcript held when the
  turn began, and the row says so (`basis: cost-state`).
- A turn's row also says where its time went (`split`): its seconds in tests, in waits on the job queue (a wait,
  a look at it, a sleep between two looks), and in the rest, which add up to the turn. The loop's display measures
  a Claude Code turn as its events arrive; the Codex binding reads a turn's calls off its thread's log when the
  turn ends. `session_costs.py run DIRECTORY` prints each turn's split and the run's, and says how many turns
  were not measured: a row with no `split` was recorded by someone who did not watch the turn, and its time is in
  none of the figures. For a turn of before 2026-12-04, `python3 llm-dlc/tools/tool_time.py split SESSION --from
  TIME --to TIME` reads it off the session's stored log. A command left in the background counts only while
  nothing runs in the foreground, and the model's own time in such a moment is counted with the wait.
- Read the split before calling a turn expensive for its evidence. jsoup #2615's domain turn of 2026-12-04 took
  105 minutes: 31.8 of them were four runs of `test_costs.py run --changed` (630, 360, 409 and 507 seconds) and
  40.4 were waits on the job queue, 16.8 of those in the 24 minutes its first review job waited for a runner
  that nobody had started.

## Verification jobs

- A job cannot be withdrawn by deleting its committed job file: the runner reads the files of `@-` and may have
  started it (VF-029, 2026-11-15, a three-hour run stopped by the user 33 minutes in). Lower it with
  `python3 verification/pipeline.py prioritize`, or tell the user.
- Before queuing a long proof-tier job for the tests a change touched, check cheaply whether it can say anything
  new: whether the generated harness bytes differ from the previous commit's, and whether
  `verification/findings.md` already has an open finding on the same tests. If it is not needed, don't queue
  it, and say why in the commit.
- A plain `pipeline.py run` collects nothing until every job of its batch has ended, so one long job delays the
  results of the short ones queued with it.
- `default_tests.py queue` queues a run at `@-`: commit the work first, then queue, then commit the job.
- A job declares every tool its steps call (`--requires jvmcontract`, `java`, `javac`, ...), and its pass must
  depend on something only a real run produces: a new record, a count, a named line of output. Without the
  requirement a step that calls the checker ends at once with "no built native checker"; a step written to accept
  an exit of 1 (which a run with refuted claims also ends with) then passes on nothing. Job
  `20261121-194629-345-native-selectors-again-the-run-packs` passed that way in 1.2 s (2026-11-21); a result that is
  much faster than its estimate is read before it is believed.

**Why:** a started job burns machine time and leaves a stray result that another agent has to triage.

## The machine's budget

The machine the loops run on has 30 CPUs and 105 GiB, with no swap (since 2026-11-14). 13 GiB and 2 CPUs are
never handed out: they are the user's own terminals, the background sessions and the operating system. Of the
rest, each feature loop takes 12G (`FEATURE_LOOP_MEMORY_MAX=12G`, the user's choice: a 4G cap had processes
killed eight times in one run) and about 2 CPUs, an integration check 6G, and the verification runner what is
left: its table by situation is in the machine's `pipeline.local.toml` (`~/.config/in-the-loop/`), and the
`run-verification` skill says to pick the row that matches. Loops run at half the CPU weight of the user's
terminals. If the machine is resized, the table is redone.

**Why:** memory more than doubled while the CPUs barely grew, so CPUs are what runs out, and a run keeps the
budget it started with.

### The machine's budget that sessions and jobs share

A launch of an agent reserves a share before it starts, and the runner counts its jobs against the same limits. A host
with no limits on file reserves nothing. `python3 llm-dlc/tools/brief_queue.py machine` shows them, and
`machine LIMIT=N ...` changes them. Raising one is the user's decision.

| Limit | Default | What it bounds |
|---|---|---|
| `sessions` | 3 | Agents at work at once. Only the start of an early setup is held to it, with one place kept for the brief whose turn it is |
| `cpus`, `memoryGiB`, `downloads`, `spoolGiB` | 8, 48, 5, 24 | What all sessions and jobs may use together |
| `memoryFloorGiB` | 8 | Physical memory that always stays free |
| `sessionCPUs`, `sessionGiB`, `sessionSpoolGiB` | 2, 8, 1 | What one session is charged, whatever it uses |
| `proofReserveCPUs`, `proofReserveGiB` | 1, 2 | What a setup's session leaves free for jobs |

The limits and the reservations are kept in `assembly-budget.json` in the runner's state folder. The file keeps its old
name so that a runner started before this change reads the same one.

### Disk: drain a batch of jobs, read the floor's report, dry-run a prune

- To stop a large batch of jobs, run `python3 jobs/pipeline.py drain --reason "..."`, not `single_run.py stop`: the
  drain stops the admission of new jobs for the whole repository and lets the running ones finish, and
  `python3 jobs/pipeline.py admit` resumes it. Stopping an agent stops the agent and leaves every job it
  committed in the queue. Any agent may drain or admit; the mark records who and why, and `status` shows it.
- The runner's free-disk floor (`disk_floor` 64G, `disk_recover` 96G) only reports: it starts a job all the same
  and logs the admission it would have deferred, on its output and in `.state/disk-admissions.jsonl`. It defers
  nothing until the user sets `disk_mode = "enforce"` in the machine's settings. Until then a batch that takes
  the disk is still stopped by hand, with `drain`. Read the log and each result's `disk` (reservation, peak,
  retained) before proposing other figures or a job's `--disk`.
- While your line changes a job's format, a job that uses the change does not start: the runner at work is the
  watcher's, on the line before yours. Since 2026-12-03 the queue says so: a word has the format level it came
  with (`jobs/schema/job-format.json`; give a new word its level there, or a test fails), `view` and `status` on
  your line show a job above the runner's level `held`, with both levels and whose code reads the lower one, and
  `wait --batch` returns at once with exit 5 and each reason when nothing else is left. A job you need run now is asked for again without the
  word (`python3 jobs/pipeline.py resubmit ID --drop resources.disk`); one that can wait starts by itself once
  your line lands, because the runner hands over to its checkout's landed code when nothing is running (it
  records the code it runs in `.state/runner.json`, and each handover, made or refused, in
  `.state/runner-handovers.jsonl`). It hands over only to committed code that starts: don't edit the pipeline's
  files in the checkout a runner works in and expect it to pick them up. The same holds for what your line changes
  in a readiness operation or in the runner's own reading, where no word of the job shows it: the runner makes the
  view and the door a job's steps run behind, and reads a step's promise of tests, with its own code. Give such a
  word of the operation its level in the table's `operation` (a job that needs that readiness is then stamped
  with it), or state `format` in the job. A resolution is not affected: it runs `readiness.py` of the commit that
  asks for it, so its receipt is your line's. On 2026-12-04 three task jobs whose receipts were ready failed on
  the watcher's runner for want of this, each with a failure that said nothing of its case. What
  the runner itself does (its floor, each result's `disk`) is measured only by a runner on a line that has it:
  a job that depends on that states the level too (`"format": N` in its file or its manifest row).
- `brief_queue.py next` hands over the same way (since 2026-12-04): after a landing it made, it asks whether the
  queue's code in its checkout is still what it loaded (`brief_queue.py code` prints that digest: the run tools,
  `jobs/*.py` and the two shared modules under `verification/`), and when it is not, the same process becomes the
  landed code and takes the remaining steps. Its one report has `handover`, and the queue's log a `handover` line.
  On 2026-12-03 the `next` that landed the rule for reported reviews at 17:03Z ran the old code to its end, and
  the fifteen entries were settled only by the next `next`, at 20:11Z. It hands over only to committed code that
  starts, never twice to the same code; one it cannot make is in the report (`handoverRefused`) and the log, and
  the call goes on as it is. The first `next` that lands this change is still the old code: run `next` once more
  after it, as before.
- A runner started from a line of before 2026-12-03 has no handover in it. The watcher restarts it once after
  that line lands (when nothing is running: `pipeline.py view` says `runner.reads.recorded: false` for it); from
  then on a landing needs no restart.
- Don't read `settled` for a batch as "its outputs are here" before 2026-12-03's code: a job that finished in the
  watcher's workspace and was not collected there yet counted as settled, and the next command found no output
  (VF-097 item 19). Now such a row is not settled, and the wait names it and the workspace that holds it.
- Before asking for a deletion by hand under `verification/.state`, run `python3 jobs/pipeline.py prune
  --dry-run --why`: it lists what a prune would release, with its size and the rule, and why each other work
  directory stays. A failed attempt whose outputs were never captured goes once its job's result is committed
  and a later job supersedes it.

**Why:** on 2026-12-01 two setup waves took about 25 GB each in under an hour (free space fell 122 → 86 GB, then
70 → 50 and 48 → 31), the runner admitted jobs whatever the free disk, and the only lever was to keep a runner
from starting, since stopping an agent left its committed jobs (VF-097 item 1). The same day seven failed
attempts, about 15 GB, were deleted by hand because `prune` could not release an attempt whose outputs original
was `missing_input` (VF-097 item 2). The floor reports before it enforces because its two figures are
calibration points for this VM that no wave has yet been measured against (VF-099).

## The kill order when memory runs out

The user's rule (2026-11-24): should the machine run short of memory, no open tmux window goes first, nor any
session, watcher or agent. Verification jobs go first, and the agents then decide how to regroup. The order:

| Goes | What | How |
|---|---|---|
| first | every process of a verification job | the runner keeps `memory_floor` (8G) free, and under it stops its newest job at once; each step starts at `oom_score_adj` 1000 (`job_oom_score_adj`) |
| second | an agent's test run (`test_costs.py run`, so `default_run.py` too) and a capped probe | `oom_score_adj` 500 (`join_kill_order`, `choom -n 500` in the probe command) |
| second | an agent's own Python script, where the user has switched its limit on | `oom_score_adj` 500, in a scope of its own with 16 GiB |
| last | the tmux windows: Claude and Codex sessions, the watcher, a loop's agent, the runner | `oom_score_adj` 0, as they start |

- An ordinary user can raise a process's `oom_score_adj` but never lower it, so the order is made by raising the jobs,
  not by protecting the sessions. A scope's `OOMScoreAdjust=` is refused for scopes on this systemd: the step wrapper
  writes `/proc/self/oom_score_adj` instead, and whatever it starts inherits it.
- A cap still kills inside its own scope first: a job over its `MemoryMax`, or a loop over its cap, loses its own
  biggest process. Start a heavy inline command (a build, a long script) with `choom -n 500 --`, so that inside a
  loop's cap it dies before the agent does.
- **An agent's own Python script** can have a limit without another command: 16 GiB for the script and all it starts, no
  swap. The user switches it on for one agent at a time. `python3 factory memory-limit` says for whom, and whether their
  scripts really got it. A script that needs more is stopped with all it started, and its exit code is 137. If you read
  `memory limit not confirmed`, the script runs without one, once and unchanged. Start anything that may not end with the
  `systemd-run` line for probes, which always counts. The limit misses `python3 -I`, `-s` and `-S`, virtual environments,
  other Python versions, sandboxes and programs that aren't Python. Jobs, probes and managed runs keep their own limits.
- **Regrouping.** A job the runner stopped for the machine's memory is `cancelled` and runs again when there is
  room. A second time, it is `out-of-memory` with `memoryStop`, as is a job the kernel killed under its own limit
  (`limitOoms` 0; `attention` says so). Neither is a verdict, nor a reason to give the job more memory: run fewer
  workers, raise its `--memory` estimate so fewer run beside it, or split it, and find what took the room.

**Why:** on 2026-11-22 a global OOM killed the watcher's window, with the runner in it, and at 04:16 on 2026-11-24 a
loop's 20G cap killed a process beside its Codex agent. Every process had `oom_score_adj` 0, so the kernel took the
biggest, whoever's it was.

## Decisions of the user that are written nowhere else

- **Refactoring** (2026-12-08). Refactor when the work needs it. The user removed fixed import-layer,
  cycle and deferred-import maps and shrinking size budgets. Keep the independent
  [ownership checks](tools/test_architecture.py) for queue state and storage credentials.
- **Verification pipeline** (2026-11-17): the user plans to rework verification into "a more semantic pipeline
  capability". Until then, add no complexity to `verification/pipeline.py`; what the watcher does with the queue
  is a stopgap.
- **Watching a run** (2026-11-18): three things were left out of the watcher on purpose, not to be patched
  quickly: helping the watcher decide when to stop a run (the user has ideas for later, and "quick fixes may
  present bigger problems than appear at the surface"), the stale cost in summaries (valid, low return), and
  cleaning up workspaces at a run's end ("any unexpected bug may cause us to lose data").
- **Sessions beside a run** (2026-11-18, said of the helpers a brief's streams had): the user names a session
  and its pane; a watcher never picks a pane or starts a session beside its run itself.
- **The foundation prompt** of a brief's streams was the user's, kept word for word. That workflow is retired
  ([`retired.md`](retired.md#multi-agent-brief)); the text is `FOUNDATION_PROMPT` in `brief_run.py` at the last
  commit that has it.
- **Folders** (2026-11-15): the user plans to reorganize the folder structure; until then, move no folders.
- **Questions for maintainers** (2026-12-23): every question or possible report for another project's maintainers goes into
  the [`judgments.json` of its case](finding-confirmation.md#what-you-noticed-beside-the-claims), also when it was only read
  and not run. The watcher checks with every proof brief that none is left out. The user goes through
  `python3 factory upstream` later. Agents never contact maintainers.
- **Workspaces at the end of work**: forgetting a workspace or removing its folder is done at the user's word.
- **Several briefs at once** (2026-12-22): each stream of briefs keeps one workspace, with one brief at work in it at a
  time ([how to run them](../.claude/skills/orchestrate-run/queue.md#several-briefs-at-once)). Before the next brief
  starts, the queue brings that workspace to the latest develop. Landings stay one at a time. Which session works a brief is for the user or the watcher to judge. Code may suggest that related
  briefs stay in one stream, but it never forces an order, as [families](retired.md#families-and-rounds) did.

Managed Codex and Antigravity workers with workspace write access may write under `/srv/in-the-loop`, including Cargo build directories. Interactive Codex sessions on the proof host also grant this root through the user configuration. Linux ownership and ACLs still govern individual directories.
