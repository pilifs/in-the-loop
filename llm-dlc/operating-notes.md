# Operating notes

Rules of practice learned in earlier runs, each with its reason. [`CLAUDE.md`](../CLAUDE.md) points here: read
this page before a merge, a default test run, a build made apart from the checkout, a fetch from outside, or work
in a fresh jj workspace. Any agent reads the same page, whichever client runs it (Claude Code or Codex); until
2026-11-18 these rules were in one client's private memory, where another client, and a fresh workspace, did not
find them.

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
  `retired.md`). Landing, trial merges and the keeping of the queue are in `landing.py`, `queue_keeping.py` and
  `run_common.py`, behind the same `single_run.py` commands.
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

- Set `TMPDIR` to a folder under `~/.cache/in-the-loop/` for tests, probes and scratch files, and redirect a
  command's output to a file there when the shell loses it. A Codex turn started by `agent_client.py` gets such
  a folder of its own.
- Never put `TMPDIR` inside the checkout for a test run: `llm-dlc/tools/test_claude_setup.py` and
  `test_performance.py` then fail, because the repository's `CLAUDE.md` turns up above their fixtures.
- Deleting what is already in `/tmp` is the user's decision: a run under way has live folders there.
- `lib/tools/test_costs.py run` puts its tests' folders wherever `TMPDIR` says, so set it there too. With it
  unset on 2026-12-20, `llm-dlc/tools/test_viewer_snapshot.py` failed with `use a separate private directory
  outside repositories and outboxes`: an empty `/tmp/.git` dated 2026-12-11 makes everything under `/tmp` look
  like a checkout to it. That failure is the missing `TMPDIR`, not the change under test.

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
- Codex and Antigravity: their writable roots, in `llm-dlc/tools/agent_client.py` and
  `llm-dlc/tools/agy_client.py`.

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
(`sync.py checkpoint`) runs none and confers no test status. Any agent may still run it when it answers a
development question, with `after-merge` (in a memory cap of its own) rather than the bare run. And: tests are
never run because `lib/tests/costs.json` changed. The inventory is an indicative file, left to evolve; no rule
selects tests from it.

**Why:** the run takes minutes and gigabytes, and it ran after every merge; a `--changed` run that took in all
of `cargo test` because `costs.json` had changed filled a stream's memory and got it killed (VF-037).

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
  user's to ask for, like every promotion, and it is on trial: its tags are `promotion-alpha/<commit>`. What an
  agent may run without asking is what changes nothing: `sync.py release --rev REV --dry-run` (the review view
  and what would block), `release rehearse --rev REV` (the whole promotion on stand-ins), `release show [REV]`,
  `release pilot`, and `release inventory`. Rules of practice:
  - Rehearse a cut before the first promotions with this writer, and after a change to it: `sync.py release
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
  from inside a Proof Workflow phase unless its brief asks for it. Approving is a person's, as before. An approval
  keeps the value in logs made afterwards and puts it back in a log that is not uploaded yet; a published log
  stays as it is. What no pattern detects is still published as typed: marking is no reason to put a name, a
  host or a customer's detail into a prompt or a command.
- The key the markers' ids are made under, and the record of the values they stand for, are this machine's private
  state (`finding-ids.key` and `finding-values.json` in the tools' state folder). Don't read, print or copy
  either: the tools read them, and `sync.py allow approve` shows a value to the person who decides. Tests make
  their own key in their own state folder (`XDG_STATE_HOME`, which the test runner sets), and compute an id only
  after they have pointed the state folder there: an id made before is under another key.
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

- **The rule.** A Proof Workflow plan looks its tasks up by name (`route.setupTask`, `environments.ROLE.task`).
  A setup prepares each under that name (`setup.py expand` writes them). A judgment call that says "the plan's
  task X is served by Y" is read by no tool: record it with `python3 jobs/setup.py map`, which counts only where
  Y's receipt meets what the plan's role needs, or revise the plan to name Y (`python3
  llm-dlc/tools/project_plan.py revise ... --rename-task X=Y`). `setup.py record` exits 1 while a name is neither
  ready nor mapped, and the setup's landing then writes a stop in place of the handoff.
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
- **An entry blocked this way needs a short setup cycle, not a new setup.** Add the task, record the mapping or
  revise the plan, write the record again, and the handoff is written again from the record as it stands
  (`project_evidence.write_handoff`, which the re-check of a waiting entry calls).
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
user had already settled the matter (VF-036, "nothing to change now").

**Why:** the fix was work the user had decided against, in shared code other streams were using.

## A fresh jj workspace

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

- `python3 lib/tools/test_costs.py estimate` there has none of the session logs the default checkout has, so
  it rewrites the provenance and the `estimated` counts of every row of `lib/tests/costs.json`. Keep the old
  file, run `estimate`, take only the new tests' rows (whole) into the old file, set the changed files' summary
  counts, and run `python3 lib/tools/test_costs.py lint`.
- When the default checkout's `@-` is in the middle of a merge it has two parents, and `jj workspace add -r
  @-` makes a conflicted merge: base the workspace on the line's single commit.
- `python3 llm-dlc/tools/sync.py adopt-logs` checks every log a workspace's manifests name and every unpublished
  trace line, verifying host archive custody (`~/.local/share/in-the-loop/originals/spool` / `retained`) without
  copying historical logs into worker checkouts (bulk copies used to duplicate tens of gigabytes per workspace).
  `TraceReader` and `check` read directly from host custody, so workers never need bulk `adopt-logs`. Missing
  *binding* and missing *bytes* have distinct remedies: `adopt-logs` cannot add a missing manifest binding (land
  or merge the producer workspace that lists the digest, then recheck), whereas missing local bytes for a bound
  snapshot are recovered explicitly with `python3 llm-dlc/tools/sync.py adopt-logs --session SESSION [--digest SHA]`
  (or `--materialize` for all manifests); any agent may run it without asking, and it needs no escalation in
  Codex's sandbox (it reads workspaces without a snapshot). Never copy another workspace's `logs` folders
  into `llm-dlc/traces/` itself: on 2026-11-16 that put 660 logs where they are not ignored, and the next commit
  took them in. Look at `jj diff --stat -r @-` after a commit from a side workspace.

**Why:** each of these cost a session an hour, or put files into a commit that did not belong to it.

## A workspace that goes stale

`sync.py commit` adds `LLM-Trace` lines to earlier commits. Run in another workspace, it rewrites commits a side
line is based on, jj rebases that line, and the side workspace's working copy is stale. `jj workspace
update-stale` then resets the files on disk: edits jj had not yet seen were silently undone (2026-11-06, and
again 2026-11-17), and the working-copy change can be left in two copies.

- Use `python3 llm-dlc/tools/unstale.py`, as `CLAUDE.md` says, never `update-stale` itself.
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
- **A file is taken whole.** Two sessions that both changed one file cannot be told apart by a path: the commit
  takes the file as it is on disk. Keep to files of your own, and for a shared page (`verification/findings.md`)
  commit your note as soon as it is written.
- **Of `llm-dlc/README.md` only the session table travels with the trace files.** A commit takes the trace files a
  sync wrote, and that page with them while nothing but its generated table differs from the line's. With a hand
  edit outside the table it is another session's file: left where it is, and listed as left uncommitted. A
  landing's merge is the exception: it regenerates the page, and a hand edit that was uncommitted there goes into
  the merge's commit. Commit a hand edit of that page before anything lands.
- **A commit of results names what the job tools write, never the folder.** `pipeline.py commit-paths` names
  `verification/results`, `jobs`, `priorities.json`, `assembly`, `batches`, `readiness` and `test-costs`, the
  examples table, and each output a collect applied, wherever it is. It does not name `verification/` whole: a
  README, a case's or a setup's files, a run's scripts and the findings page are written by sessions, and stay
  theirs. The findings page is named with `--findings`, which the session that wrote the note passes; the queue
  keeper's own commit of results never does.
- **A landing does not wait for the working copy to be clear, and nobody asks another session to commit first.**
  When the line has moved and another session has uncommitted files in the default checkout, the working-copy
  change becomes the merge (it is rebased onto both lines, so no file leaves the disk, a file written a moment
  after the landing's look included), and once the merge is committed they are uncommitted again, bytes as they
  were, and in no commit. Between the merge's commit and that step the merge's commit holds them, for as long as
  the commit's own check takes: nothing is pushed in between, and the step runs also when the check reported an
  error. A `commit --only` of such a file that runs in that gap is told `NOT in the commit: ... a commit just
  before changed that path` and exits 1; nothing is lost, and the same command a moment later commits it. A file
  both sides changed shows conflict markers on disk while the merge is in progress: don't save over one. A merge that
  is taken back (a conflict in real work, a regeneration that failed) is rebased back onto the line, never
  abandoned: what another session had there, and what it wrote while the merge was in progress, stays on disk. A
  working copy that is already a merge in progress (a landing whose commit was never made) is named and nothing
  lands on it.
  The one conflict this adds: another session's uncommitted file that the incoming line also changed. The merge is
  taken back, the file is as it was, and the landing says which file; its entry is set aside as a refused landing,
  and `brief_queue.py release NAME` lands it once that session has committed.
  Until 2026-12-04 a merge landing was refused outright while any such file was there, and a take-back removed
  from disk whatever had been written during the merge.

**Why:** three commits on 2026-12-04 took what another session had left. (1) An advisor's `commit --only` of a brief
finished 17 seconds before the last step of a landing, which returns "another session's files" from its merge to
the working copy; the step read them from `@-`, which was by then the advisor's commit, took the brief out of it and
left the commit with its trace manifests alone; the next landing waited for the file. The step now names the merge
by its change id. (2) An advisor's note in `verification/findings.md` went into the queue keeper's "Record
verification results" commit, whose paths named the whole folder. (3) An advisor's queue `add` ran while `@` was the
watcher's merge of a landed change: `--only` committed `@` itself, so the merge went onto the line under the add's
message (as a commit of results had done on 2026-11-16). The tests are in `llm-dlc/tools/test_shared_working_copy.py`.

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
  manifest. It is to be expected once, when a line whose tools still write the per-call tables into
  `metrics.json` meets one whose tools do not (2026-11-21).
- `check` reads only the commits of `::@`, so a "session … has no manifest" error is not to be expected from
  another workspace's commits.
- One case is known: a stream that merged another stream's commit into its line stamps that commit with its own
  session's `LLM-Trace` line at its next `sync.py commit` (it takes every commit of its line made during the
  session for its own), and `check` on the other line then says the session has no manifest. See which
  workspace made the change (`jj op show`), report it, and don't edit the trace lines: it clears when the lines
  meet (2026-11-17).
- A conflict in `llm-dlc/allowlist.json` whose sides differ only by added proposals is settled as `CLAUDE.md`
  says, with `jj restore --from <side>`, never by writing the file. If an approved entry differs, the merge
  needs the user.
- Where two lines hold copies of the same change, jj can keep both copies of a block with no conflict at all
  (a block of `feature-loop.sh`, 2026-11-16). Compare the merged file with the side that should win, not only
  the conflict hunks.

**Why:** the four conflicts silenced every integration check after the streams' first commits in four runs, and
in one that hid a real bug until the merge.

## Proving a pull request from inside a run

- `brief_queue.py prove` called from a run's workspace queues its entries on the watcher's queue and records your
  run on each (`generatorRun`). The queue then starts nothing for them while your run is under way or not yet
  landed: you produce those reviews. An entry whose review you publish (`review.json` in state `reported`, for the
  same pull request, both revisions and the same assessment key) is settled as reported when your line lands, and
  no generation run repeats it. One you leave unreported becomes an ordinary entry at your landing, and the queue
  generates it. Run 44's `prove` calls left three entries for reviews it had already published; until 2026-12-03
  each would have started a generation run.
- A review counts only once it is on the watcher's landed line. One that is only in your workspace is awaiting
  landing, whatever its state says.
- "Reported" is not "proved": a reported review may still hold open proof obligations. Say which in your results
  page; the queue's note says only that the review is published.
- `python3 llm-dlc/tools/brief_queue.py reconcile --dry-run` is the list to report from at a handoff: every Proof
  Workflow entry by name, pull request and assessment, with its landed report or its next step or blocker. It
  reads the watcher's queue from any workspace, takes no lock and writes nothing. Don't run `reconcile` without
  `--dry-run`, `next`, `set`, `remove`, `hold` or `resume` from a run: the queue is the watcher's, and removal and
  resumption are the user's.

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

**Why:** runs 44 and 47 finished work the queue still held as waiting (VF-097); the watcher would have started
fifteen generation runs for reviews already on its line. jsoup #2615's second review job (2026-12-04) imported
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
   This lands clean work immediately. Use `--dry-run` alone to preview the selection.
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
Use that workflow's recovery procedure for an unresolved conflict and report the outstanding decision.
Do not submit a side merge of scoped work through the ad hoc command.
A checkout without an installed writer uses the legacy landing in `landing.py`, which takes back a conflicted merge and reports the files.

A review that the line holds only as a submission's own record is not such a conflict any more either (since
2026-12-04). A run that calls `prove` from inside itself has the submission recorded on the watcher's line while it
publishes the review in its own workspace, at the same path, and all three campaign landings of 2026-12-03 were
taken back for it (03:10Z, 14:36Z, 21:16Z) and resolved by hand, each time by taking the run's side. Now:

- `prove` writes no `review.md` for an entry it queues. The submission's record is `comparison.json`,
  `routing.json` and the list, which no publication writes. `brief_queue.py report URL` says how the entry stands
  and where the review will be.
- Where the line still holds a placeholder from before that date, or a review `prove` itself rendered at
  submission (a source disposition, reused evidence, a first stop), the landing takes the run's side for that file
  and names it in the merge's message and in its result (`submissionReviews`). It decides by content alone: the
  placeholder rendered again from the `comparison.json` beside it, byte for byte, or the digest the queue's log
  recorded when `prove` wrote the file (a `wrote` line of the queue's log).
- Anything else at a review's path is somebody's work, and the merge is taken back as before: a text one byte off,
  a review the watcher published on the line (`project-publish`), a plan, a file the line deleted. Don't make a
  review "match" to get a landing through; settle it as above.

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

Use the [confirmation procedure](finding-confirmation.md) for a Refuted claim, including a matched prediction of a remaining defect. On initial and resumed domain turns inspect the visible case with `review_candidates.py worklist --case FOLDER --prepare --json`. A narrower follow-up may omit an earlier observation. Registration, a matched prediction and a completed investigation each answer a different question. A failed control needs diagnosis before attributing a defect. Preserve the proof, use a local preview, and include its path in the handoff. Late evidence appears on the worklist. Check every field in the frozen request for public Git before using `record`. Filing choices remain the user's.

Nobody carries a review's finding to the register by hand. Publication writes what a review found into its record, a
landing renders [`verification/review-candidates.md`](../verification/review-candidates.md) from every published
review and commits it alone when it changed ("Bring the review candidates up to the landed reviews"; the landing's
result says `reviewCandidates`, with the ids new to the page), and the page lists every candidate until someone has
decided what it is.

- **Don't edit the page.** It is generated. What you decide about a candidate goes through
  `python3 llm-dlc/tools/review_candidates.py classify ID --as KIND --why TEXT [--evidence LINK]`, which records who
  decided and commits the decisions and the page (`--no-commit` when the files go into your own commit).
- **A candidate is not a confirmed defect.** A `Remaining defect` claim whose revisions differ is a candidate
  regression: the plan predicted it as a defect, and whether the pull request intended the change is a
  classification. Classify from evidence a reader can open, and give the link. VF-113 is the triage.
- **The register stays VF-065, and the user's.** When a candidate is confirmed, write its entry there as before,
  with a minimal public-API reproduction, and cite the candidate's id in it (or run `classify ID --entry N`): the
  page then lists it with its entry. An agent prepares the report; the user files it or decides not to. Nothing
  about a candidate goes outside the repository.
- **A classification is for the observations it was made for.** When a later publication observes something else
  for the same claim, the page asks again and keeps the earlier decision beside the question.
- **A held batch's reviews are not rewritten.** `review_candidates.py rerender` gives a review published before
  2026-12-04 its first lines and changes nothing else of its page. It leaves the pages of every comparison of a
  batch that is held (`llm-dlc/loops/dead-letter-holds.json`), whoever runs it and whatever they forget to name;
  `--except FILE` leaves further comparisons, and refuses a folder that names none; `--scratch DIR`, outside the
  checkout, renders the held pages for a reader. When the hold's record cannot be read (a conflict in the file, a
  queue log that is gone, a held batch the log names no comparison of), the command refuses and rewrites nothing:
  mend the record, don't work around it.
- **The page never stops a landing.** A run that classified in its own workspace committed the page it rendered,
  and the line renders its own: the landing keeps the line's and renders it again from the merged records. An
  uncommitted copy of the page in the default working copy is dropped, as uncommitted trace output is, and one a
  workspace left uncommitted (`render` by hand, `classify --no-commit`) does not count as the run's unfinished work:
  the landing takes what is committed. The decisions file is different: it is somebody's work, an uncommitted copy
  stops a landing as any uncommitted file does, and two lines that classified at once meet in it as text.
- **The page is rendered from the files on disk.** A landing in a checkout where another session has an uncommitted
  review or decision renders that into the page it commits; the page is right again once that session commits.
- When the page could not be rendered or committed, the landing stands and its result says so under
  `reviewCandidates.problem`: `review_candidates.py render` says what is wrong, and the next landing renders again.

**Why:** between 2026-11-26 and 2026-12-04 the register gained no entry while 49 published reviews held 71 claims
registered as remaining defects, 29 of them differing between the two revisions (VF-113). Jackson Core #1818's page
said nothing in its first lines of the two behaviours its merge changed, and Commons Codec #455's said "refuted" of
a fix that held.

## A landing renders the script inventory itself

After a landing nobody runs `python3 jobs/script_inventory.py --write` by hand any more. After every landing, also
one that finds nothing to land, `landing.py` compares the scripts Git tracks under `verification/` with the scripts
`verification/scripts.json` lists. When the landed line has a script the inventory lacks, or lacks one it lists, it
renders the inventory and commits `verification/scripts.md` and `scripts.json` alone ("Bring the script inventory
up to the landed scripts"). When the two sets are equal it renders nothing. The landing's result says what it did
(`scriptInventory`: the scripts added and removed). When the render fails, the landing stands and the land step
says "the script inventory is still due": fix what it names and land again. A session that adds a script under
`verification/` outside a run still renders the inventory in its own commit. The rows of scripts already listed
(who calls one, which job last ran it) are not brought up to date by a landing: they wait for the next render.

**Why:** a run's own scripts reached the line with no row, and `jobs/test_script_inventory.py` failed there until
someone rendered it: five times by hand on 2026-12-01 (VF-097 item 8). It is a commit after the landing because the
inventory reads the tracked files from Git's index, which holds the landed tree only once the landing is committed.
The comparison takes about 0.1 s on this repository. The render reads every tracked file and every job, about 65 s
(both measured 2026-12-03), while the landing holds the line's locks, so it runs only when a script was added or
removed, which is what the test fails on.

## Maintenance during watcher absences

The operator can use the [staged pilot](loops/maintenance-operations-results.md#pilot-and-rollback) after admission. Inspect `python3 llm-dlc/tools/sync.py writer verification status` and `python3 llm-dlc/tools/sync.py writer upcoming --attention`. A disabled grant leaves watcher tending available. With delegation, check the job's current attempt and canonical receipt before any manual intervention. If a runner start is uncertain, inspect existing claims and the runner before considering a replacement. A new service invocation cannot clear it. If code drift stops the service, inspect the integration checkout for edits, preserve them and refresh to the admitted implementation. Restart maintenance there only after ownership is clear.

## Where a landing spent its time

On a line with a local commit writer, an accepted submission has already advanced the canonical ref. If the
workspace view, generated inventory or publication is late, look up its individual receipt with
`sync.py writer status --commit SHA`. After a restart, run `sync.py writer reconcile` and resume the affected
consumer. After a lost launcher acknowledgement, use `sync.py writer status --run NAME` to find the existing
reservation and its leg ID. A pending renderer can use its retained proof inputs. [Writer recovery](specification.md#review-and-run-receipts)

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

Every landing attempt leaves one line in its run's folder, `llm-dlc/loop-summaries/single-RUN/landings.jsonl`,
whether it landed, found nothing to land or was refused; a retry is the next line. Read them with
`python3 llm-dlc/tools/landing_timing.py [RUN ...] [--since TIME] [--json]`, which prints each attempt and then the
slowest stage over all of them. `single_run.py land` gives the same figures as `timing` in what it prints. Read
this before you conclude that a landing is slow, hung, or held up by another one:

- `waitingForWriterSeconds` is the time before the attempt held the landing writer: another landing's time. It is
  not part of `underWriterSeconds`, which runs from holding the writer to giving it back.
- Under the writer each stage is counted once, under one of five kinds: `merge` (the move forward or the merge,
  and what is given back to another session), `checks` (the incoming line's conflicts, a phase's declared outputs,
  the decisions only a person takes, the landed tree), `projections` by name (`trace-files`, `test-costs`,
  `script-inventory-listing` and the render itself, `script-inventory`), `checks` (`trace-inputs`), and `publication` (the queue adds
  a review's publication and the develop checkpoint), and `commits`. A wait for sync.py's lock, which another
  session's commit holds, is a kind of its own, `waits`, and is not in the stage that waited.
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

The line gives the numbers. Every landing does, by itself (`landing.py` calls `finding_numbers.at_landing`): each
provisional entry that is committed there gets the next free number in the page's order, its id is rewritten in
the tracked files that cite it, `verification/finding-ids.json` records which number each id got, and the three
are committed as "Number the findings the landing brought". It reads and rewrites only files with no uncommitted
change: while the page itself has one (another session's note in progress) nothing is numbered until a later
landing, and a citing file with one keeps the provisional id, which the next numbering rewrites. A case's and a
setup's records and a queued brief are never rewritten; the map resolves what they cite. An id two entries share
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
or the Log4j 2 class-path discovery results, all of them committed (VF-097 item 6). The generation texts now call
the lookup; a brief or a setup written by hand has no text to do it.

## A run's results page says where the work stops

The agent of a run keeps a `## Stopping point` section in its results page (`llm-dlc/loops/NAME-results.md`, NAME
the brief's file name without `.md`): what is true when the work is done, in terms someone else can check, what is
not part of it, and whether it is reached. The brief may state one too; the results page is the later word. The
watcher's question after each cycle carries that text and the briefs that wait behind the run, and its verdict is
weighed against both ([`.claude/skills/orchestrate-run/SKILL.md`](../.claude/skills/orchestrate-run/SKILL.md)).
What the agent finds past the stopping point goes into the page or a finding, for a later brief.

**Why:** both runs of 2026-12-02 were continued for four cycles because their agents reported "the cycle is done"
and a list of what was not built, which is never empty, while each round of reviews found more (11, 8, 40, then 17
defects) and two briefs waited behind them.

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
`lib/tools/test_guards/` first on `PATH`, where `claude` and `codex` fail with the reason: a test that needs a
client names its stand-in (`AGENT_CLIENT_CODEX=llm-dlc/tools/codex_standin.py`, a script of its own for Claude
Code). To see what a test run leaves where a commit looks, run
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
the tests started this machine's own Codex once (`single_run.py generate` asks the client to render its
prompt before it reads `--compact-at`, and the test gave it no stand-in), which wrote into `~/.codex` and
fetched from the network.

## Trying `itl questions` by hand writes in two private folders

`itl questions copy`, `--save` and `--draft` write outside the checkout, in two places keyed by the worktree:
saved answers and the journal under `XDG_STATE_HOME` (`~/.local/state/itl/`), private drafts under `XDG_DATA_HOME`
(`~/.local/share/itl/work/`). Before running a battery of commands, a comparison of two binaries or a timing
loop, set both to folders made for the purpose under `~/.cache/in-the-loop/`, mode 0700, one pair for each binary
compared. The engine's Python tests already do (`engine/python/test_catalog.py`).

**Why:** on 2026-12-20 a comparison that set only `XDG_STATE_HOME` left a draft in the user's real folder for that
worktree, and the second binary then failed with `File exists`, which read as a difference between the two.

## A test on a made-up checkout does not wait for the disk

A fixture that builds a checkout, a queue or an archive in a temporary folder and drives the real writers there
calls `unsynced(self)` first in its `setUp`, before it opens anything (`lib/tools/unsynced.py`, reached as
`cost_tier` is). A file whose classes share no fixture says it once, in `setUpModule`:
`unittest.addModuleCleanup(unsynced())`. For the length of the test, in its own process, `os.fsync` returns at
once and a SQLite connection the code opens runs with `synchronous=OFF`, whatever level the code then asks for.
Nothing reads that folder after a power cut, and what a connection reads and writes is the same. A test of
durability itself (that a writer syncs a file before it renames it) patches or counts `os.fsync` inside the
test, and still can: its patch stands in place of the fixture's for as long as it lasts. The stub reaches the
test's own process alone, so a child the test starts (jj, git, a tool run as a command) syncs as before. `World`
in `llm-dlc/tools/test_queue_kinds.py`, `Sandbox` in `test_checkpoint.py` and `Case` in `test_artifacts.py` call
it, and with them every test built on those three.

**Why:** the queue and the round handoff sync every record they write, and one sync takes 4 to 8 ms on this
machine's disk. On 2026-12-20 `test_round_handoff.py` made 27,843 of them in a run of 221 s, and
`test_forked_proving.py` 6,739, which were 54 of its 86.5 s. With `os.fsync` replaced in the one fixture both are
built on, they take 54 s and 5.7 s and pass the same tests. The archive's journal is SQLite at `synchronous=FULL`,
so each of its commits is a sync that no patch of `os.fsync` reaches: in `test_promotion.py` those were 35 s of
91 s, beside 11 s of `os.fsync`. With both replaced, the same day: `test_promotion.py` 96 s to 41 s,
`test_artifacts.py` 24 s to 9 s, `test_brief_queue.py` 45 s to 38 s, `test_wave_operations.py` 9 s to 4 s,
`test_brief_batch.py` 4 s to 0.6 s and `test_publication_guard.py` 14 s to 11 s, each passing the tests it
passed. What is left of such a file's wait is jj's own: a `jj commit` there takes 76 to 170 ms, a third of it
CPU, and git's `core.fsync` does not change it.

## A test's repository is made once a process and copied

A test that needs a jj repository with a remote starts from `Sandbox` in `llm-dlc/tools/test_checkpoint.py`, or
copies `prepared_sandbox()` as `Sandbox.setUp` does: `root`, a colocated repository whose one commit is pushed
as `main`, and `remote.git` beside it. The folder is made by the first test of a process that asks and removed
when the process ends. A fixture copies the two folders and sets `origin` to its copy of the remote, which is
the one thing in either that names where it is. A fixture of another shape that many tests share is built the
same way: once, then copied, when what it builds does not depend on the test.

A fixture whose every test begins with the same steps on top of `Sandbox` (a commit, a checkpoint) runs them in
its first test alone, keeps the two folders as they then are with `kept(root, remote)`, and returns the kept
folder from `prepared()`, which `Sandbox.setUp` copies: `Promotion` in `llm-dlc/tools/test_promotion_records.py`
is the example. That holds only for steps that write nothing outside the repository and its remote. A step
that writes the tools' state, an archive or a file beside the two folders stays in `setUp`.

Every test of one process then starts from the same base commit, where each used to make its own. A test must
not tell two repositories apart by that commit, and the code under test must not keep, between two tests,
anything it looked up by a commit ID alone.

**Why:** making the repository takes four jj commands, 0.25 s on a quiet machine and 0.4 s on a busy one, and
89 tests in eight files did it. On 2026-12-20 those were 22 s of the 88 s the eight files take; copied, the
fixture takes 3 s in all, `test_checkpoint.py` goes from 25 s to 17 s and `test_promotion.py` from 41 s to
33 s, each passing the tests it passed, in file order and in two shuffled orders. jj and git answer nineteen
questions about a copy as they do about a built one (log, operations, status, bookmarks, remotes, refs, `fsck`,
a fetch), apart from the names of jj's own objects. The promotion tests' own two steps were another 0.2 s in
each of 35 tests: kept from the first, `test_promotion.py` takes 28 s.

## A test on a made-up checkout stands in for the job pipeline

`jobs/setup.py` runs the job pipeline of the checkout its own file is in (`pipeline()`, and `queue_view()` on top
of it), whatever root its caller works on. A test that drives the queue, a landing or a handoff in a temporary
folder and reaches `project_evidence.job_setup.queue_view()` therefore reads the real repository's job queue. A
fixture replaces both: `World.setUp` in `llm-dlc/tools/test_queue_kinds.py` gives `queue_view` an empty view and
makes `pipeline` raise an `AssertionError` that names its arguments, so a test that reaches the real pipeline
fails where it used to pass slowly. A test that needs a view gives one
(`mock.patch.object(setup, "queue_view", return_value=view)`, as `jobs/test_setup.py` does).

**Why:** on 2026-12-20 `python3 jobs/pipeline.py view` took 7.8 s and 2.7 GB of memory on this repository, and
wrote a 934 MB cache file again whenever a head was new. Two tests of `test_round_handoff.py` reached it three
times, 32 of the file's 58 s, to hand the answer to a function that fails before it reads it; what they did
also depended on the real queue. With the stand-in the file takes 22 s and passes the same 116 tests.

## A test of a command that polls looks more often than a person would

A test that calls a command built to be waited on by a watcher (`single_run.py wait`, which looks every two
seconds) caps that command's sleep for the length of the call, as `SingleRunTest.wait` in
`llm-dlc/tools/test_single_run.py` does (`mock.patch.object(single_run.time, "sleep", ...)`, 0.05 s), and keeps the
command's own deadline. A test file that drives the same command uses that helper instead of a cap of its own. Looking
often also meets instants that a watcher's pace seldom does: at the end of a run `wait` can say that the loop is gone
between its controller's record of the end and the end's event, so the helper looks once more when an end comes
without its event.

**Why:** a stand-in's cycle is over in about a second, so each wait slept most of two for nothing. On 2026-12-20
that was 70 sleeps and 140 of the 164 s of `test_single_run.py`, which takes 99 s with the cap, and ten sleeps in
`test_brief_queue.py`. `test_review_phase.py` had found the same and capped it in a wrapper of its own, which the
shared helper now replaces.

## A test's stand-in server looks often, and a short command is waited for exactly

A test that starts an HTTP server of its own serves it with a short poll interval
(`threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)`):
`server.shutdown()` returns only when the serving loop next looks, and by default it looks every half second.
Code that must stop a long-lived server at once, without having it look often, shuts its listening socket down
first, as `door.stop` in `jobs/door.py` does. A command with a time limit that may be over in a tenth of a second
is waited for with `sandbox.run` or `sandbox.wait` (`jobs/sandbox.py`), not with `subprocess.run(..., timeout=...)`
or `Popen.wait(timeout)`, which see an end only 1, 3, 7, 15, 31, 63 or 113 ms after they began to wait and then
every 50.

**Why:** on 2026-12-20 the five test files of the readiness resolver stopped a stand-in repository at the end of
each of 156 tests, a quarter of a second each on average; the door's own loop cost a twentieth of a second after
every command behind an open door; and a step of 70 ms behind a door was over at 113. The stopping alone was 15
of the 45 s of `jobs/test_door.py`. With the three changed the five files take 96 s where they took 147.

## The folders of the workspaces come from one jj call

A tool that needs a workspace's folder calls `run_common.workspaces(root)` (or `sync.workspace_roots()` inside
the sync), which lists every workspace with its folder in one `jj workspace list -T 'name ++ "\0" ++ root ++
"\0"'`. Don't ask `jj workspace root --name NAME` for each name: this repository has three dozen workspaces,
and that loop was 37 processes and half a second at every lookup, in every command of the queue, a run and a
landing (2026-12-20). The template's `root` is empty for a workspace with no recorded folder, where `workspace
root --name` fails.

## A test that reads the checkout's history asks jj a fixed number of times

A test that checks something for every session, commit or manifest of the real checkout starts `jj` a fixed
number of times, not once an item: one query for all of them, sorted in the test, or one template that prints a
mark an item (`author.timestamp().after(...)` reads a date as the revset's `author_date(after:...)` does). One
argument holds 128 KiB, so a long template is cut into a few calls.

**Why:** such a test grows with the repository and nobody sees it grow. `test_the_span_covers_what_jj_counts_as_made`
in `llm-dlc/tools/test_performance.py` asked jj twice a session: 2,598 processes for 1,299 sessions on 2026-12-20,
250 of the file's 298 s, where its inventory row still said 23. With six calls it compares the same sets in 15 s.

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

- **A case's domain run starts with little: the project prompt, its generated brief, and any hint a parent wrote.** Two such sessions were stopped by the provider's filter on 2026-12-06, two and six minutes in (Kafka #24425, Reactor Core #3707; [VF-061](../verification/findings.md)). Why is not known. The brief `in-the-loop-round-workflow-fixes` kept two readings open (how a case is presented; what its code is about), and neither can be tried, since the policy allows no retry of the stopped material.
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
- **Word a case, a hint and a claim by the property each revision should have**, and name files, steps and assessments for what they establish. `python3 llm-dlc/tools/case_material.py check FILE` reads a prompt, a brief or a hint for a pasted listing, a name for the looking it does, and the work put as a search for a fault. It is advice: it marks a project's own words now and then (a class called `InspectedContent`), and nothing is refused on it. `brief_queue.py delegate` repeats what it says of a round's hints (`wording`).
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
the product briefs' session and a pull-request campaign's each grow on their own. Near its compaction point a session
compacts itself in the middle of a cycle, and what the cycle had not committed is then known to it only as a
summary: on 2026-12-03 session `2dca147d`, continued across three briefs, compacted at 585,691 tokens with nothing
committed since the cycle began. Since that day the queue measures the session at each domain start and, at or
over `handoverCompactAt` (450k), compacts it before the run's first text (`handover=compact`, the default) or
starts a new session (`handover=new`); `handover=off` leaves it as before. The measure is the usage of the
session's last model call, read from its log; no text of the log is read. An agent in such a run still commits
each finished slice as it goes: the handover compaction makes a mid-cycle one rarer, not impossible.

## What a run cost: the turns' own costs, never a session's totals added up

The two clients end a turn with a cost that means different things. Claude Code gives the session's running total,
which it carries over a resume: session `2dca147d` read $225 at the end of `in-the-loop-promotion-design`, $409 after
`in-the-loop-vf097-lessons` and $514 after `in-the-loop-run-lessons-fast-follow`, whose own share was about $105. The
Codex binding gives the turn's own cost: `verification-intake-fast-follow-10`'s turns read $75.81, $0.61 and $17.66.
Until 2026-12-04 a `turn done` line of `loop.log` printed the figure as it came, a run's `spent` left out the first
cycle of a continued session and every turn that was not a cycle, and a Codex run's later cycles came out at nought.

- Since that day `llm-dlc/tools/session_costs.py` records every turn once, as its own cost (`turnUsd`) with the
  session's total beside it (`sessionUsd`), and the line reads `$85.21 this turn, session $494.04`. What a run cost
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
- `session_costs.costly_phases` names a phase that has cost more than twice the median of its batch's other
  completed phases of the same stage, a running phase on what it has cost so far. With fewer than three such
  phases nothing is flagged: two phases are always one above and one below.
- The Proof Workflow's spend cap is held against those records ([jobs/README.md](../jobs/README.md#concurrent-proof-workflow-jobs)).
  At the costs of 2026-12-03 one case's three phases come to about $80, so the default cap of $500
  (`maxSpendCents=50000`) is reached after about six cases: before a wave larger than that, read
  `brief_queue.py assembly` and set the cap for the wave. Changing it is a person's decision.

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

### Disk: drain a wave, read the floor's report, dry-run a prune

- To stop a wave of jobs, run `python3 jobs/pipeline.py drain --reason "..."`, not `single_run.py stop`: the
  drain stops the admission of new jobs for the whole repository and lets the running ones finish, and
  `python3 jobs/pipeline.py admit` resumes it. Stopping an agent stops the agent and leaves every job it
  committed in the queue. Any agent may drain or admit; the mark records who and why, and `status` shows it.
- The runner's free-disk floor (`disk_floor` 64G, `disk_recover` 96G) only reports: it starts a job all the same
  and logs the admission it would have deferred, on its output and in `.state/disk-admissions.jsonl`. It defers
  nothing until the user sets `disk_mode = "enforce"` in the machine's settings. Until then a wave that takes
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
| last | the tmux windows: Claude and Codex sessions, the watcher, a loop's agent, the runner | `oom_score_adj` 0, as they start |

- An ordinary user can raise a process's `oom_score_adj` but never lower it, so the order is made by raising the jobs,
  not by protecting the sessions. A scope's `OOMScoreAdjust=` is refused for scopes on this systemd: the step wrapper
  writes `/proc/self/oom_score_adj` instead, and whatever it starts inherits it.
- A cap still kills inside its own scope first: a job over its `MemoryMax`, or a loop over its cap, loses its own
  biggest process. Start a heavy inline command (a build, a long script) with `choom -n 500 --`, so that inside a
  loop's cap it dies before the agent does.
- **Regrouping.** A job the runner stopped for the machine's memory is `cancelled` and runs again when there is
  room. A second time, it is `out-of-memory` with `memoryStop`, as is a job the kernel killed under its own limit
  (`limitOoms` 0; `attention` says so). Neither is a verdict, nor a reason to give the job more memory: run fewer
  workers, raise its `--memory` estimate so fewer run beside it, or split it, and find what took the room.

**Why:** on 2026-11-22 a global OOM killed the watcher's window, with the runner in it, and at 04:16 on 2026-11-24 a
loop's 20G cap killed a process beside its Codex agent. Every process had `oom_score_adj` 0, so the kernel took the
biggest, whoever's it was.

## A Proof Workflow wave: what the dispatcher does by itself, and what it leaves

The first live parallel wave (2026-12-04, twelve first attempts and JUnit #6307's original) reached its results, but a person or the watcher stepped in again and again. Since then the dispatcher does what takes no judgment, and says what does.

- **Don't acknowledge a phase that ended by itself.** The dispatcher lands it at the next poll (`single_run.py wait` polls). `next --finish RUN GENERATION` is for a phase the dispatcher handed to you (`attention`: an error, a stop, a run whose record or jobs could not be read, a run that ended with a job of its own that never ran), when you judge that it should land as it is. A phase that stopped for a sign-in is not yours to continue or to land: it waits for the person. *Why a stop is in the run's state:* the loop deletes its command file once it has taken a stop and then ends with status 0, as a run that ended by itself does, so `single_run.py stop` records the request (`stopAsked`) where the dispatcher reads it. *Why a job that never ran counts:* "none of its jobs outstanding" is also what a job looks like whose readiness was withheld before the first poll, and landing the phase would publish a stage whose own proof job did not run. A view of the job queue that says it is unavailable, or lacks the line the run's workspace is on, is not an empty queue either.
- **Don't continue, or write the record of, a setup that ended without it.** Before the dispatcher lands a setup it asks what the setup owes: a record page without its `## Setup record`, a record that says its plan incomplete. Such a setup is continued in its session instead of landed, and so is one whose handoff, written at its landing, the proof stage would refuse (`setup-continued` in the queue's log, `owed` on the entry; once for each kind, twice in all). A return is counted where it is made, so `next --finish RUN GENERATION` on a setup that stands as `attention` lands it as it is: the notes step sends no setup back whose landing you asked for, nor one under `autoLand=0`, and one it did send back is sent back once whoever lands it next. If you did continue such a setup by hand, that leg is the continuation, and the dispatcher makes no second one. Where a setup landed without its record all the same, the notes step has `jobs/setup.py record` write it from the receipts. A brief that delegated the case does none of this: it reads the round's result. *Why:* Jackson Core #1825's setup was landed a minute before its rebuild job's result was collected, was set aside at its notes step five times (the queue's log, 2026-12-05 16:19Z to 12-06 04:14Z), and its parent rebuilt the record by hand; Reactor Core #3707's parent rewrote a handoff.
- **A later assessment's setup uses the first one's request as it is.** `setup.py check`, `record` and `judge` read a reused request for the assessment whose worker runs them, so they work from its checkout also when a view narrowed it; `record --into PAGE` writes that page and leaves the request's own record alone. Don't run them from the default checkout for it.
- **A phase's agent that has only jobs left ends its turn.** It is then *waiting*: it holds no running slot and no session, and it is continued in its session when its jobs are back and its stage has a slot. An agent that waits inside its turn (`pipeline.py wait` in a long turn) holds its stage's slot and a session for the whole wait, as jsoup #2615's domain turn did for 40 minutes of its 105. *Why:* at 10:00Z two setups waiting on resolutions held generation paused while three domain slots sat idle.
- **Don't withdraw a blocked entry to let the queue past it.** An entry with a named blocker is set aside in the dead-letter list by the dispatcher, and returns when the line unblocks it. Spring #37234, jsoup #2595 and Resilience4j #2510 were withdrawn on 2026-12-04 because nothing else let the queue reach the briefs behind them. `brief_queue.py hold NAME` sets a started entry aside by hand when its phases are not running.
- **A fix that aims to unblock entries says which.** Its brief names them (`queue.aimsToUnblock: NAME, NAME` in its front matter), and its results page reports `brief_queue.py unblocked BRIEF`: for each, whether the line unblocked it and by which commit. That is how product or operational work shows that it did what it was for.
- **A held batch stays where it is.** The blocked entries of batch `ad6115c77bb86fd11ec80cfede8f40e28d18c2b85136911bbda5c0925ae451c4` (the twelve first attempts of `java-pr-proof-transfer-20`) are held in the list until that study has frozen its ledger (`llm-dlc/loops/dead-letter-holds.json`): no fix restarts one of its first attempts. Ending the hold, and reopening one of its withdrawn generations, are the user's; a reopened generation of a held batch returns to the list, held, whether or not anything blocks it that day, and reassessing one of its cases is the user's too.
- **A refused landing is a decision that waits, not a slot that is held.** Its phase is closed at its real cost and its entry is set aside. When the decision is made (the rule changed on the line, the agent's stray file was moved to `proposals/`), `brief_queue.py release NAME` asks again. A refusal the queue can ask again without landing (uncommitted files in the run's workspace, a decision no person is recorded as having taken, a conflict with the line, a file the phase may not land: `brief_queue.land_refusal`) is asked after each landing and returns by itself when it is gone; any other stands until the release. *Why:* a refused landing that came back by itself was attempted and refused again at every poll, with two commits each time.
- **"After each landing" means a landing the queue made.** The queue counts them (`landings` in its file), and the dead-letter list is asked again when the count has moved. The queue's own commits (a set-aside, a line of its log) and a session's commit on the line move `@-` and are no landing: until 2026-12-04's review they burned both retries of a failed step within three polls. After a fix that reached the line some other way, `brief_queue.py release NAME` asks for the entry it was for.
- **The limits are per wave, and may be unlimited.** `maxSpendCents` and `maxStarts` no longer add up across waves, so a new wave needs nobody to raise them. A wave ends when nothing of it is open; the cases of a serial wave that have not had their turn are still the wave's. The user manages spend on their subscription for now and asked for `unlimited` on this machine (2026-12-04): `brief_queue.py assembly maxSpendCents=unlimited maxStarts=unlimited`. The ledger counts every phase's real cost and every start whatever the limits say.
- **A queue command that seems to hang is saying why.** After a second it prints who holds the lock, since when and for what, and it gives up after 60 s (120 s for a second `next`). Nothing waits behind a whole landing any more: a command's own commit can wait for the one `sync.py` step a landing is in, and says so. If a command waits, read what it printed before you end it. The handover's own save is the one wait that does not give up: what it did is in no file until it is saved.

## A brief's rounds and the one-family queue: what the watcher says and does

Since 2026-12-05 a brief can delegate its proofs in rounds and the queue works for one family at a time ([families and rounds](specification.md#families-and-rounds)). Until then Kafka's brief asked the watcher to requeue it by hand after each of five rounds and to pin its sessions.

- **A run that ends with a round staged gets the word `await-round`, not `continue`.** The run's assessment says so (`stagedRound`), and `single_run.py answer NAME await-round` ends the cycle as `stop` does; `single_run.py handoff NAME await-round --reason TEXT` records the word for a run with no conductor. Then `brief_queue.py next --finished`, as at any handover: it lands the run, releases the round and starts its cases in the same call. Read the declaration first (`brief_queue.py rounds NAME`): its `decision` says what the brief expects to learn, and you judge the round as you judge a continue. *Why a word and not the staged file alone:* a run may stage a round and still have work of its own to finish; only the watcher knows that the turn is over.
- **Don't requeue, move or restart a brief that waits for its round.** It is one open entry in the state `awaiting`, holds no session and no slot, and is started again by `next`, once, when every member has a landed report or a recorded disposition. `brief_queue.py rounds` says what is still out and what each position waits for. A member that is blocked is returned to the brief with its blocker once its siblings have finished; you do not withdraw it to let the round through.
- **`stop` with a round staged is refused.** Withdraw the round first (`brief_queue.py delegate --withdraw PARENT ROUND --reason TEXT`) when the brief has reached its stopping point after all, or give the word `await-round`.
- **A round that should not come back** (the campaign was called off) is closed with `brief_queue.py rounds abandon PARENT --reason TEXT`: its members that have not begun leave the queue, those at work finish as ordinary cases, and the brief is done.
- **The queue chooses the family; you choose only by the queue's order.** `brief_queue.py families` says who is active and why each other family waits. `move`, `--after` and `--before` decide who gets the next turn, and `families next KEY` asks for it once. Since 2026-12-06 a brief keeps the turn through its rounds: the seal of a round returns the turn to the brief, and no `families next` before a sealing `next` is needed to keep the user's order. A family that only stands behind others is not passed over, so `familyPassLimit` needs no raising to keep the order either. Don't finish, continue or land a run of a parked family: `next` refuses the word as stale, and its results are kept until its family is active. A family that waits for a person shows that under `waitsFor`, and gives its turn up by itself. *To give a parked family the word it waits for* (a run's `--finish`, a release): `families next KEY`, then `next` until `families` shows KEY active with `holds`, then the word. A turn that was asked for is kept for that word, where one that is merely next in order is given up again at once; nothing but a change of the family's own entries ends that wait (a changed limit does not), so `families next OTHER` gives it on if the word will not come. A word for a run of the family that is active needs none of this: it is taken in the same call, also when that call would otherwise have given the family's turn up. A round that stays out with nothing of it in the queue (ten minutes with neither a release nor a seal) gives its family's turn up too, and `families` names the reason: read `roundProblems` in the report of `next` and the round's `held` in `rounds`.
- **To change who goes next, park a family; the dead-letter list is for blocked work.** `brief_queue.py families park KEY --until landed:NAME --reason TEXT` keeps KEY out of turn until the entry NAME is done, and `--until word` until `families unpark KEY`. Its entries stay in the queue and move with `move`. On 2026-12-06 two briefs that had started out of turn were held in the dead-letter list to keep them from the turn; an entry there cannot be moved, and reads as blocked. A brief that is in the list for that reason alone is parked first and released after (`families park` knows a family by its dead-lettered entry too).
- **A hold holds everything, and `holdAfter=yes` keeps the turn.** `brief_queue.py hold` starts nothing new in any family until `resume`; what is under way finishes and lands. A brief with `holdAfter=yes` keeps the turn from when it has begun until it is done, when the queue holds itself: `families` shows `keeps` and what would otherwise have moved the turn. *Why:* on 2026-12-06 the user set `holdAfter` on the concurrency library before a drive was installed, the library's round was judged stuck, and the next brief's setup was started in the `next` that sealed the round.
- **While a round is out, wait on the queue.** `python3 llm-dlc/tools/brief_queue.py watch` (a background task, as `single_run.py wait` is) looks every 30 seconds, polls the dispatcher, and returns when something was landed, started, sealed, set aside or returned, or when a phase has ended and is not landed (once for each: it waits on its own jobs, it stopped in a way that takes judgment, or it is a brief's own run, which you hand over). Exit 3 means nothing happened in its time: watch again. `single_run.py wait` of a case's run polls the same way since 2026-12-06; before, no look polled the dispatcher while a brief that waited for its round stood first in the queue, and two phases sat for over an hour. `brief_queue.py rounds` says `ended ..., not landed for N min` for such a phase.
- **A park stops its family at once, and the queue refuses the ones that cannot end.** Parking the family that has the turn starts nothing more of it: what is at work lands, and the turn moves. A park `--until landed:NAME` for a case ends when the case's brief has landed, not when its list is done; it is refused for an entry that is removed, done, held by policy or closed with a sealed round, and for two families that would wait for each other. If `next` says "no family has a turn", read the parks it lists.
- **A brief with `holdAfter=yes` is not got round.** Setting it aside, abandoning its round, or asking for another family does not start anything past it: release it, or take its `holdAfter` back (yours or a person's, never a run's own). A hold a person set is ended by a person or by you, not from inside a run, and your policy hold does not replace a person's hold on an entry.
- **`brief_queue.py watch` seals rounds too.** A look polls while a round is out, so you do not run `next` by hand to seal a round or to return to its brief. If a round stays `released` with every member done, that is a defect: say so, and then run `next`.
- **A run a provider's filter stopped is held by policy, in those words.** `brief_queue.py hold NAME --policy provider-filter-stop --reason "what it was doing, when, after how many steps"` (also for an entry that is set aside already). Its round is sealed with the member `held-by-policy`, and the brief is told that the case is neither retried nor rerouted and that it replaces the position or works without it. Don't release such an entry and don't declare the same material again. When the run was a turn of a proving session the command closes the session and says so; the cases that wait for it start a new one by themselves. The hold also records what the session was given, by digest and by what the wording checks count in it (`given`, in the round's seal): compare stopped and unstopped cases there, never by trying the material.
- **A member of a sealed round stays where its round left it.** No landing returns it, `release` refuses it, and `list` shows it held with the round. A case is reassessed through a new round of its brief (a member with `attempt: reassessment` that names the slot), which has a folder and a handoff of its own. *Why:* on 2026-12-06 a re-check after a landing rewrote the handoff of a member of a sealed round, returned it and started its domain run, and the rewritten file was the one the next round's view had pinned.
- **Who works a round's members is the family's or the round's to say, not a hand step.** `brief_queue.py families set KEY members.domain.client=claude members.domain.model=MODEL members.domain.effort=xhigh` (and `members.generate.…`, `members.setup.model`, `members.setup.effort`) before the round is released; a declaration's `settings` and a position's override it. `rounds` shows what each member resolved to. Don't change the pull-requests kind's defaults for one family's sake. Give a phase's client, model and effort together: `families set` refuses three that do not go together, and a member whose phase resolves to such three (a client you named, with its kind's model) is refused when its round is released, before anything is submitted for it. `members.domain.session=family` gives the family's cases one proving session a client, one turn at a time ([proving sessions](specification.md#families-and-rounds)); a member under a view that narrows its checkout works in a session of its own all the same, and `set NAME client=...` on a member of a proving session is refused when the session is another client's.
- **A case set aside with its proving turn not landed keeps the session.** When a case of a proving session leaves for the dead-letter list with its domain phase started and not landed (a refused landing, your own `hold`), the cases behind it wait: `rounds` says `waits in the inbox ... the turn of NAME has not landed, and NAME is set aside`, and the family gives its turn up. Its work is in the session's workspace, so nothing is started over it. Three words end the wait: `release NAME` when its blocker is gone (it lands, and the session goes on); `remove NAME --generation G --run RUN` when it is given up; `hold NAME --policy provider-filter-stop --reason TEXT` when a filter stopped it. After the last two, and for a case that was sealed with its round while set aside, the next case starts a new session in a fresh workspace by itself. Don't clean a proving session's workspace by hand to free it. *Why:* a review on 2026-12-06 found that only the queue's own entries were asked who had the turn, so the next case was started over a set-aside case's unlanded work, and after a plain hold it continued a session that was then closed as flagged.
- **After a policy hold, the proving session's next case starts apart, and the slot is not declared again.** `hold NAME --policy provider-filter-stop` on a case that had its turn in a proving session closes the session with its workspace: the next case starts a new session in a fresh workspace (`proof-line-proving-HASH-g1`), and what the stopped turn left stays in the old one. A filter that stopped a member's generation or setup closes no proving session: those are sessions of the case's own. `delegate` refuses a reassessment of a slot that was sealed `held-by-policy`, on whatever client; the receipt lists such a member under `heldByPolicy`, apart from its `blockers`.
- **A family's cases start as forks of their brief's session when you say so.** `brief_queue.py families set KEY members.domain.session=parent-fork` (and `members.domain.forkLife=round|brief`; `round` is the default). Read `brief_queue.py families forks KEY` first: it says which session the first case would fork, on which client, and what the cases' model and effort would be, and it starts nothing. The cases follow the brief's client; don't name another for the members (`families set` refuses it), and don't change a brief's client while a round of it is out. A brief that has had no domain leg yet has nothing to fork: its first round's first case would start fresh, and the record says so. *Why:* most proof successes came from long sessions, and both filter stops of 2026-12-06 were sessions a few minutes old that held nothing but one case (VF-122).
- **The brief's session is never a case's.** A fork is a copy: the brief's transcript or thread is not written, and the fork is closed at the end of its life (`proving-session-ended` in the queue's log: its round sealed, or its brief ended). Don't continue a fork by hand for another brief, and don't fork a session a filter stopped: the queue starts the case fresh and says why (VF-046).
- **Read the first live fork closely.** No forked session has run live. For Codex the fork is the app server's `thread/fork` and the compaction follows in the same connection; its shape was read from the client's schema (CLI 0.174), not called. For Claude Code the fork is one turn without tools and the compaction is the loop's. The run's `loop.log` says `starting session S as a fork of P`, then the compaction, then `cycle 1: ... the run's first text`, in that order. If the compaction did not end well the first cycle starts on the uncompacted copy and the record says so; if the fork itself failed, the leg ends with status 1 before any text and the next start of the run makes the fork again. Check the first cycle's cost line: a copy's history must not be priced as the fork's own turn.
- **The record of a family's forks is the queue's to write and the brief's to curate.** `llm-dlc/loops/forks/FAMILY.md` gets each fork's facts when a turn lands and when a round seals, and each case's story from `CASE/fork-story.md`. When a round is back the brief is told to curate it. Don't edit the facts by hand: `python3 llm-dlc/tools/fork_record.py check FAMILY` says what differs from the records or waits for curation. A fork that asks a past session a question (`fork_record.py ask`) spends a turn of its own case; a flagged session is refused there. An answer can take minutes (up to 540 seconds), so ask as a background task, one question at a time in a checkout.
- **A fork case ignores a view's `narrow`, and a blind member ignores the fork.** Under `parent-fork` a member whose view asks to narrow works in the fork's whole checkout, and its receipt says the view was not applied (`viewNotApplied`). A `blind` member keeps a session of its own, narrowed if its view asks. So a round that pairs a blind arm with an assisted one still has its blind arm in a fresh session; whether such arms should become forks is the user's to say, not a setting to try.
- **A round that is `not released yet` waits for GitHub, not for you.** When a member's pull request could not be looked up at release (no connection, a rate limit, a server's error), no member is refused and no case of the round starts: `next` asks again at each call, the report's `roundProblems` and one `round-problem` line in the queue's log say which member, and after ten minutes the family gives its turn up and comes back when the release goes through. Don't withdraw the member or declare the round again. An unauthenticated address gets 60 lookups an hour from GitHub, and a round of twelve can use most of them.
- **A parked family's jobs wait at the runner** ([the family gate](../jobs/README.md#the-family-gate)); a job you or a person submits carries no family and is never held. If every labelled job waits with `the family gate cannot be read`, run `brief_queue.py next` once: it rewrites the gate.
- **A view narrows a worker's checkout only when it asks to (`"narrow": true`), since 2026-12-06.** A view still says what its case is given: any view, the line as it stands included, may name hint files and a previous report as `assets`, and the case's comparison names them. A named asset is held to its digest on the landed line under every view, so a member whose asset changed since the round was declared is refused at release, with the reason, and returns to its brief. A member under a view that does not narrow works in the whole checkout, may share a proving session, and has `checkout: whole` and no exposures in its round's receipt: it was shown the line by its own view. *Why:* until then every declared view narrowed. Only the concurrency library had used views (six `assisted-assets` cases, no `blind` arm), and the narrowing failed in four ways: a reused setup's record could not be written from the narrowed checkout; files that landed after the sparse checkout was made were missing from disk, and `pipeline.py status` misreported their jobs; a case was refused by its view's pinned digest; and asset lists grew to 69 files, most of them setup records. No result depended on what was hidden. The narrowing code stays, for a view that asks and for an assembly line later, and the three bullets below are about such a view. Whether a campaign's arms are kept apart is its brief's design and the user's: on 2026-12-09 the user resolved Kafka's rounds 4 and 5 to 30 assisted-only first attempts (no paired blind arms), and confirmed on 2026-12-12 that Rounds 4 and 5 run in the whole checkout without `narrow: true`. The view mode `fork` is refused in a new declaration (it was never built): a forked proving session is the member setting `members.domain.session=parent-fork`.
- **An exposure is the receipt's finding, not a question for you.** A round's receipt lists what each worker under a view that narrows was shown beyond it, and marks the pair. Don't open a worker's log to overrule it, and don't rerun the member to get a clean pair: a repeat is a reassessment the brief declares. A row of the kind `single line` or `quoted lines` is the evaluator's to judge and is not held against the pair.
- **Other sessions' trace folders stay in a worker's narrowed checkout, on purpose.** `sync.py commit` checks every commit of the line against its session's manifest and stored log; without them each of the worker's own commits fails its check, and an agent told to fix check errors goes looking for the hidden files. They are on the leg's `watch` list instead, and a read of one is an exposure in the receipt. Don't remove them from a worker's workspace to make its view stricter. The `.rgignore` at the root of such a workspace is `worker_view`'s too: it keeps an ordinary search (ripgrep) out of those folders, so that a search for an upstream class does not print a sibling's session summary and cost the pair. It is in no commit; leave it.
- **In a workspace that holds only a view, read the commit's last lines.** `sync.py commit` there takes what the session wrote outside the view into the commit by itself. `NOT in the commit: PATH is not part of this run's view` means the session wrote over a file it was not shown: nothing of it lands, and the file is taken off its disk at the run's next start. A seal's report that names `sealedNotesNotPublished` means the notes' text is on another machine: `worker_view.py list PARENT` on the machine that sealed them, and the brief decides. A member refused because its view could not be given (an asset that is not on the line as named, under any view that names one) returns to the brief with that reason.
- **History is read, not migrated.** `brief_queue.py rounds project --batch ID` or `rounds project PARENT` shows an older batch or brief as a family would hold it and writes nothing. The held batch of `java-pr-proof-transfer-20` stays held: the projection is the way to read it.
- **A budget stop is not yours to work around.** A round declared `{"budget": "seal"}` returns with what it has; any other waits. Raising `maxSpendCents` or `maxStarts` is the operator's, as before. Once the limit allows, the brief whose return the budget kept back is ready at the next turn that is given: nothing needs to be said for it.

## Decisions of the user that are written nowhere else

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
- **Workspaces at the end of work**: forgetting a workspace or removing its folder is done at the user's word.

Managed Codex and Antigravity workers with workspace write access may write under `/srv/in-the-loop`, including Cargo build directories. Interactive Codex sessions on the proof host also grant this root through the user configuration. Linux ownership and ACLs still govern individual directories.
