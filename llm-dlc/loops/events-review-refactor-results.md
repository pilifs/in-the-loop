# Review of the events run, and what `itl` costs to use

This page belongs to the run `events-review-refactor`. It reviews the commits of the
[events north star](../../briefs/accepted/getintheloop-events-north-star.md) run as they finish, and records the
refactors and optimisations made beside it in code that had already landed. The events run's workspace was never
used: its commits were read by revision, and exported to a scratch folder to be built and run there.

## Where the work stands

- **Reviewed:** events-run cycles 1 to 44, the 113 commits `e27e3e78c2a1` to `1a7db3b4a3be`. Sixty-three
  findings follow, forty-four of them reproduced on a build or an export of that tree. Cycles 8 and 9 took two of
  them: a handler that returns nothing now has an outcome (E4), and a large writer scan is imported in several
  appends under a cut that cites pages (half of E5). Their new live batch is E31. Cycle 10 adds a read that
  resumes at a journal revision, which E1 asked for and which spares that reader E2; it verifies the whole
  journal for each page of 32 groups, so a report at a revision grows with the square of the journal (E34).
  Cycle 11 puts an observer in the merge discovery command, opt-in: it sends an enrollment's whole journal on
  every command, so the event journal grows with the square of the polls, and three weeks of polls at the default
  cadence end the recording for good, the advised recovery included (E37). Cycle 12 adds a read of chosen events
  by ID, which spares one more reader E2, and an import of a Codex turn's tool calls, two events a call, which
  every later command then verifies (E39). Cycle 13 has the loop start each Codex turn through `itl run --events`
  when a controller asks for the observation, and that command starts nothing when it cannot record: a journal
  held for two seconds ends the turn, and the loop stops the run there (E40). Cycle 14 lets the session, commit
  and event views stop at a recorded journal revision, in one read that costs one verification, and joins a turn
  to the jobs it asked for and their receipts; the three factory views that share the join now stop together
  at one row that either stream does not expect (E42). Its second commit and this run's last refactor were made
  in the same minute and both edit three engine files: the two lines merge without a conflict in any source
  file, and the merged engine builds and passes its 260 tests
  ([below](#read-and-found-correct-in-cycle-14-and-the-merge-with-this-runs-line)). Cycle 15 follows a job's
  pinned results and prepared bundles to the receipts that produced them. For that the queue's runner now writes
  a field into the receipt of every job with result inputs, with no switch: the first change to what the live
  queue does that is not opt-in, harmless by reading and a person's to accept (E43). The job view of one job
  now also stops at an unexpected row of any other (E42). Cycle 16 gives a turn of Antigravity CLI (agy) what a
  Codex turn has: the loop wraps it in the same command when a controller asks, the adapter records selection,
  delivery, binding, tool steps and result under a source of its own, and `itl events import-agy` declares a
  saved stream. All of it sits behind the switches of earlier cycles. When the observer meets a conversation ID
  that disagrees it stops, and the tool rows it still held go with it: a turn of 60 commands then leaves no tool
  in the journal, one of 70 leaves 64, and nothing says the observation stopped (E44). The import refuses a whole
  stream at the first of seven shapes that the adapter's own reader passes over (E45). Cycle 17 lists the
  requests that handlers were given, from a session or from an event, and lets a handler's completion start a
  follow-up. A follow-up's request is appended alone once its parent has completed, so each costs two journal
  appends for each parent: a batch of 64 events with one follow-up takes 194 appends where it took 66, and 24
  seconds behind 20,000 events where it took 8 (E46). The session view shows three of a session's reactions and
  points to every reaction of the worktree, three lines each with no limit (E47). Cycle 18 declares a saved
  Claude Code stream, as cycles 12 and 16 did for Codex and agy, and lets `itl show` open one invocation. A
  stream that an earlier build declared reads the same from this one, byte for byte, and nothing private in a
  Claude stream reaches the journal. A Claude result has a verdict only where the stream carries one key, which
  this client writes for commands alone, and an agent started without the background flag, the client's
  default, is shown as an ordinary call (E48). One declared stream for each invocation holds among builds
  that know all three formats: cycle 17's build adds a Codex stream beside a Claude one (E49). Cycle 19 has
  `itl run --tools` relay a client's stdout and record the turn it reads there, in the journal group of the
  process's own outcome, so with no append of its own. The relay passes every byte at every size tried and
  its memory peaked at 39 MiB. Once the client has exited it forwards only what the pipe already holds: a descendant
  that still has stdout loses what it writes next, and a turn that is whole in the stream is then recorded as
  unavailable (E50). Merged with this run's line, cycle 19's engine passes its 268 tests and its own commands
  take 30 to 49% less on the journal of 64,064 events, with the same bytes out. Cycle 20 records whole merge
  rounds: the declaration, each membership as an admission, a link, an observation request or a refusal, the
  seal, and the runs behind a result checked against the phase records. The seven retained rounds import as its
  commits say (27 memberships, 52 launches, two without a finish), a second import adds nothing, and the
  journal's inventory of them equals the queue's own. The brief queue's release and settlement now host the
  recorder, opt-in: at settlement it runs before the queue marks the round sealed, and nothing limits its time
  (E51). A round that links an existing source review imports only while that review is still the working
  copy's edition, though its membership pins the commit (E52). Cycle 21 links each registered Java plan of a
  merge case to its membership, before setup and before review, and shows the link from the claims, rounds and
  jobs views: on the retained rounds 18 delegations link 42 plan revisions, 314 claims and 30 executions, as its
  commit says, and its documented walkthrough adds the 14, 8, 65 and zero observations it promises. Those
  three views and the two that share the job join now read every link first, so one link that does not check
  stops five views for every case (E53). Cycle 22 has the job view follow a collected result to the worker rows
  read from it, the judgments that cite them, the accepted review that selected its receipt and a measurement
  another job reused, each matched at the journal revision asked for. Only readers change. On every retained
  review that imports (259 folders, 12,771 events) each of 3,189 finite sides and 608 pairs names its job
  result, a journal that cycle 19's tools filled reads the same, and the documented walkthroughs print what
  they promise. `turns` and `legs` no longer read the plan links, which takes them out of E53. The job view of
  one job now checks every Java worker row, reuse and judgment of every case first, and `claims`, `jobs` and
  `submissions` every writer view of a review: one worker row that does not check stops `jobs` for every job,
  and one such writer view stops the three together (E54). Cycle 23 has the loop start each Claude Code cycle
  and summary through `itl run --once ID --events --tools claude` when a controller asked for the observation,
  and confirm the session afterwards from the stream the loop already keeps. Around a stand-in client the
  wrapper passes every byte and the client's status, adds 0.16 s to a turn, and leaves a turn it cannot confirm
  with its selection alone. It also brings E40 to the client most runs use: with the journal's lock held for
  five seconds the client is not started and the loop stops the run for a person, and so it does when the
  binary cannot answer `itl id` (E55). Cycle 24 has `turns` and `legs` follow a client's selection to the plan
  registration it checked or revised, with that plan's claims, executions and judgments, and adds `itl why
  --json`, `Events.contributions` and `turns --commit`, which read a commit's assertions and what lies behind
  them at one journal head. The JSON form answers on an empty journal, from inside a linked invocation that is
  still running, after a withdrawal, from a snapshot and at a head, and the documented walk from a commit to a
  plan check prints what it promises. The plan reader that `turns` and `legs` now call reads every writer view
  of a review, so the one row of E54 stops five views where it stopped three (E56). Cycle 25 takes up half of E1:
  an append decodes and replays the journal once where it did so twice, and checks every frame's digest again
  under the file's lock before it writes. On a journal of 34,900 events an append takes 167 ms where cycle 24's
  build takes 212, the two builds refuse the same damaged files with the same words, and each reads what the
  other wrote. It also has a discovery cut of 64 receipts or more name linked pages of 64 and its last few
  receipts, so a poll sends what follows the last page the journal holds, and gives the Python client
  `append_batches`, which the discovery and the writer imports now share. No finding: both were tried on the
  real binary and hold. An earlier version of the tools refuses a journal that holds a paged cut, with a reason
  that is not the real one. Cycle 26 fixes E40 and E55: the loop starts a turn through `itl run
  --events-if-available`, which replaces itself with the client when it cannot record, so a journal held for five
  seconds, a binary that is not there and a binary from before the flag each leave the turn run once, its stream
  whole and its status passed on. It also records a plan check that stops at the plan's blocker as
  `PlanCheckBlocked`, beside a `PlanBlockerRecorded` row that an import adds to an older registration. No
  finding.
  Cycle 27 fixes E52 and, for the rows a client or a submission writes, E13 and E42. A round that links a source
  review now reads that review's whole edition from the commit its membership pins when the working copy's no
  longer checks: with a later edition on disk, one file gone or the whole case gone, the import adds the 14
  events it adds from the intact copy, and without the commit it refuses by name and appends nothing. `turns`,
  `legs` and `jobs` pass over a client, capture, submission or resolution row they cannot read and name it on
  standard error: each row that stopped the three under cycle 26 leaves them printing what they printed before
  it. The capture import still reads the turns strictly, so one such row, which the journal keeps for good,
  ends the linking of captures on that journal (E57). Cycle 28 lets the writer's status, the brief intake and
  the test-cost history be read at a saved journal revision, as the factory reports already were, and gives
  `itl events reactions` a `--session` that lists what `itl show` previews: the session's own reactions, those
  of its steps and those of the picks its steps won. No finding: an earlier binary and this one print the same
  bytes for 43 of 46 commands on a journal made for it, and the other three differ in the one link the commit
  rewrites.
  Cycle 29 fixes E53, E54 and E56. The reports that read merge links, worker rows, judgments and published
  reviews now pass over one that does not check and name it on standard error, as `turns`, `legs` and `jobs`
  did for a client's rows: each row that stopped three to five views under cycle 28 leaves them printing what
  they printed before it. With every other row of a demonstration's journal damaged one field at a time, 933
  runs that cycle 28 refused and 456 in which it printed less without a word now print with the row named.
  What still ends a report is what the cycle's document lists, a collector, controller, setup or plan
  registration that does not check. Two reports end it in a Python traceback where the others refuse in one
  line, before this cycle as after it: `legs` at a controller row without its payload and `briefs` at an
  admission without its commit (E58). The cycle's second commit has a cost estimate look its timings up before
  it sends them, so a repeated estimate sends none; it takes about as long as the replay it spares.
  Cycle 30 has an append made from inside `itl run --events` name the journal revision that recorded its start,
  so that the same invocation ID in another worktree's journal no longer passes for it: such an append is
  refused with an exit code of its own and nothing is written, and the factory's observers then record what
  they saw without the attribution, beside a row that says so. Both hold as documented. Its third commit lets
  readers share the journal's directory lock. Sixteen readers started at once no longer refuse two of their
  number, and an append behind the factory's own reports is quicker than it was. A writer now needs an instant
  with no reader at all, and nothing makes a new reader wait for it: with two programs reading a journal of
  30,000 events back to back, half the appends are refused after their two seconds, with three, eleven of
  twelve, where the earlier build made every one (E59).
  Cycle 31 adds no finding and closes one. A client turn that has its result is no longer changed by what
  arrives for the same attempt afterwards: a second binding, a second result or a tool row out of place is
  named as a gap, and `import-capture` reads past it, so a capture is linked again where one such row had
  refused every link (E57, fixed). Under cycle 30 a second result took the turn over and a capture could be
  linked to it; cycle 31 keeps the first and refuses the second. Its other commit is `itl why REV --changed`,
  which compares every file a commit changed with the outputs recorded for steps started on the commit's
  parent and suggests one link a step. It writes nothing, refuses a change beyond its budget in a line, and
  takes 0.3 to 0.6 s for 4,000 files of 32 MB.
  Cycle 32 fixes E58 and E59 and brings two findings of its own. `legs` and `briefs` name a controller or
  intake row they cannot read and go on: of 30,762 runs on damaged rows none ends in a traceback, where 66
  did. A waiting writer now holds new readers at a second lock, `writer.lock`, and an append behind eight
  programs reading back to back is made every time, in a tenth of a second. Nothing holds the writers in
  turn: two programs appending back to back refuse every reader after its two seconds, where the two earlier
  builds made every read (E61). The cycle's first commit gives each call an observer makes of the recorder
  five seconds and then kills it. That keeps a stalled recorder from holding a client or a job, as it says;
  it also makes a kill in the middle of an append an ordinary event, and one such kill in ten leaves the
  journal refusing every reader until some later append completes the batch (E60).
  Cycle 33 adds no finding. The Python client encodes each row as its producer yields it, so a producer that
  reuses one object no longer records its last state alone: of three rows from one reused dictionary the
  earlier client recorded one, and its handler saw one. A saved journal is read after its worktree is gone.
  And a Codex or agy turn whose provider identity stops checking keeps the tools seen so far, under a row
  that says where the observation stopped.
  Cycle 34 adds no finding and takes most of E45. The engine's agy reader now follows a turn whose conversation
  is named only by its result, and after a named init passes over another conversation's tool steps and counts
  them; that conversation's answer text still refuses the whole turn, which the factory's observer reads past.
  `itl show --tools --json` and the client's `tools()` give a program the tool calls of a session, and agree
  with the factory's turn reader on 3,100 hand-made attempts.
  Cycle 35 adds no finding, fixes E3 and takes half of E2. A snapshot now copies beside the writers: during
  one of 2,000 payload files a second program made 208 appends and none was refused, where cycle 34's build
  refused four of seven and skipped a launch. The session views print a journal that lacks an attachment and
  hide what the missing file could have withdrawn; a changed file still stops them, as do the JSON views. And
  independent handlers can be recorded in groups: a build of 64 pages on a journal of 30,000 events takes 2.2 s
  in groups of 16 where it takes 26 s one outcome at a time.
  Cycle 36 adds no finding and fixes E34: a paged read is one process that verifies the journal once and
  writes a page a line, so 4,000 groups are read in 0.05 s where they took 2.3 s and 125 processes, with the
  same pages, and the client still reads page by page through any earlier binary.
  Cycle 37 adds no finding and takes part of E60. A reader that meets an unfinished append now names the command
  that completes it, an empty append, and that command no longer needs the branch to have a commit: after writers
  ended at both points of a real write, the two builds leave the same journal, and only the earlier one then
  reports a failure on a branch with no commit. A paged read can be asked for chosen sources: the command checks
  every payload as before and writes the chosen rows alone, so a reader of 68 rows among 30,000 receives 24 kB
  where it received 11 MB, in 144 ms where the whole stream took 175.
  Cycle 38 adds no finding, fixes E35 and takes the third part of E36. The writer's progress reader checks a
  delivery page once in a read, however many scans cite it: a report over 32 scans of 12,000 deliveries takes
  82 ms where it took 412. It reads every journal kept from cycles 16 to 37 as before, and refuses more of a
  history changed by hand than it did, never less. The rules it shares with the viewer moved to a module of
  their own, as E36 asked, so a saved report no longer loads the exporter; that is this run's first edit to
  two files of the viewer, and it changes no behaviour of theirs.
  Cycle 39 fixes E61 and adds E62. A reader that waits behind a writer now keeps its place, so readers enter
  together between two writers: beside two importers on 30,000 events every read is made, where one of three
  was. The writers' two seconds did not grow with that: from four importers and four readers on, an append is
  now and then refused where none was (17 of 192 at six and six, where 5 were), and a refused append is a row
  lost (E62). `itl why` shows a step once when a session and the step are both linked, with the same JSON as
  before, and `itl events reactions --commit REV` selects what a commit's assertions cover, which equals the
  union of the session and ID selections on four random histories.
  Cycle 40 adds no finding. `itl events` takes the pages' source filters and a kind filter, and a focused
  trace with one is the matching rows of the unfiltered trace, 1,560 of 1,560 in JSON and in text. Seven
  factory readers now ask for the sources and kinds they read, where each took the whole journal: on 192
  histories of the events run's tests and demonstrations and 13,369 changed ones, the report from the
  selected rows is the report from all of them, or both are refused. Three reports on the journal of 30,000
  events take about 220 ms where they took 320. One check moved with it: a linked plan whose claim reference
  names another event now stops the round report whatever that event carries, where it was a gap unless the
  event carried the claim's revisions (a remark, below).
  Cycle 41 adds no finding and takes a part of E62's remedy. A report now gives the journal's directory back
  once it has verified the journal, before it reads the payloads and renders: on 30,000 events a listing or
  a session's report keeps it 75 ms where it kept it 165, a report paused while it renders lets an append
  and a recorded command through in 13 of 13 where it refused 10 of 11, and beside four report readers four
  importers lose no append where they lost 4 of 128. A page's reader keeps the directory as long as it did,
  so E62 stands for those. `itl events --session` and `--commit` follow a session's or a commit's work, and
  equal the unions of the earlier build's `--from` answers on four random histories.
  Cycle 42 gives a refused group its own exit status, 5, with the disputed ID, and the Python client an
  exception that carries it; six binaries back to cycle 9 and both clients agree on eight conflicting groups,
  and the journal's files are the same bytes after each. The job and Java imports now recover an older
  layout from lookups by ID: over 200 retained cases written as older editions wrote them, cycle 41's tools
  and cycle 42's leave the same journals in 195 of 195, both refuse a changed review, and a collector's
  request citation, which stopped a Java import, is now kept (195 of 195). The lookups cost what the whole
  read cost, since each verifies the journal: E63, low.
  Cycle 43 adds no finding: `itl sessions --json` and `itl events inputs ID` agree with the reports that were
  there on seven journals (41 sessions, 15 commits against `itl why`, 597 events), and the listing's lines
  only gained what the index holds. The index is refused on a copy that lacks one session detail, where the
  list in text reads on.
  Cycle 44 adds no finding either: `itl link` takes several `--invocation` and commits their assertions in
  one append under one shared payload (nineteen scenarios in a new repository, the journal's files the same
  bytes after every refusal, and cycle 43's binary reads the result as cycle 44's does), and
  `itl why --tools --json` is the plain report with each step's turns as `itl show STEP --tools --json`
  gives them (16 commits, 127 steps).
  Cycle 7 is the first to change
  what the operational writer does: its request path now hosts an observer, opt-in, isolated from failure and not
  from delay (E27). Before it, one file of the writer was edited in cycle 5 in a way that changes nothing it does
  (E22), and the queue, the client and the plan command host observers of the same kind (E10, E17, E26).
- **Measured:** what every `itl` command pays as the journal grows, and where the time goes.
- **Optimised, in landed code the events run does not touch:** `itl questions`, `itl ask` and `itl init` took 130
  to 159 ms for a listing or a help page and now take 32 to 43 for most commands (`questions list` 32 ms,
  `ask java/review` 34, `ask pelican/winner` 36, best of 40); reading and checking an inventory in the catalog's
  Python takes about 40% less; reading a journal of 200,000 records takes 17% less and appending to it 14% less;
  `itl inference` takes 21 to 26% less on a workflow journal of 2,000 to 32,000 steps and `itl impact` 10 to 17%
  less; `itl inference --json`, which the catalog reads for every question about the local journal, then takes a
  further 19 to 25% less and half the memory; a command that projects the journal then holds up to a quarter
  less memory at its peak, and takes 5 to 12% less on a journal whose steps declare no inputs; a verification
  then takes 31 to 35% less and every command that reads a journal 18 to 34% less, because the standard rule
  reads its own records and the journal's check of them is the one it was; `itl impact --export`, which the
  Python client reads for every local workflow, then takes a further 16 to 29% less time and 16 to 34% less
  memory at 8,000 steps and more, and the client's own build of that workflow 31 to 50% less, so a local read
  from Python takes 24 to 34% less in all; a command that compares the journal at two heads (`impact --since`
  and the request forms that report progress) replays it once where it replayed it twice, and takes 16 to 17%
  less time and 26 to 29% less memory when the earlier head is recent, a trial attached to a branch in the
  Python client builds one history where it built two, 23 to 34% less, and a saved inventory is restored with
  one encoding where it took two, 14 to 23% less; a support question decodes each evidence row once where it
  decoded it twice, 6 to 11% less of the question; the engine's SHA-256, now with all 64 rounds written out,
  hashes 600 MB/s where it hashed 440 to 460, which takes a further 18 to 19% off a verification and 4 to 10%
  off the commands that read a journal; neither they nor `itl pick` and `itl demo`
  end in a panic any more when their reader leaves, as with `| head`.
- **Tests made faster:** the five test files built on the queue tests' made-up checkout no longer sync it to the
  disk: `test_round_handoff.py` takes 54 s where it took 221 and `test_forked_proving.py` 6 s where it took 86,
  with the same tests passing; the tests of `single_run.py wait` look for the loop's next event twenty times a
  second where the command looks every two, and `test_single_run.py` takes 99 s where it took 164; the one
  test that compares the sync's commit index with jj's own answer for every session asks jj six times where it
  asked 2,600, and `test_performance.py` takes 48 s where it took 298; the five test files of the readiness
  resolver no longer wait for a serving loop's next look when they stop a server, nor for Python's next look
  when a short step ends, and take 96 s together where they took 147; and the tests of the promotion, the
  archive and the brief queue no longer wait for SQLite's syncs of an archive nobody will read, which no
  patch of `os.fsync` reaches: `test_promotion.py` takes 41 s where it took 96, and six files 103 s where
  they took 192; and the 89 tests that start from the checkpoint tests' repository copy one made once a
  process, where each built its own with four jj commands: the eight files take 69 s where they took 88,
  and the promotion tests, which each began with the same commit and bootstrap checkpoint, copy the
  repository the first of them left, so that `test_promotion.py` takes 28 s where it took 33
  ([below](#what-the-tests-cost)).
- **A step behind a door:** `jobs/door.py enter`, which is started before every command that runs behind a
  repository door, reaches the command in 33 ms where it took 49; the resolver sees such a command end when it
  ends, not at Python's next look up to 50 ms later; and it stops an open door's serving at once, where each
  command behind one waited 50 ms on average for the loop
  ([below](#the-readiness-tests-waited-for-loops-to-look)).
- **The session sync's commit index:** `sync.py` builds it in one `jj` call, which took 8.1 s for 8,720 changes,
  7.9 of them to say whether each change is empty. It now asks that only of a change with no description, the
  one case in which the answer is read, and takes 0.5 s; every sync, push and promotion makes the call at
  least once ([below](#the-commit-index-asks-whether-a-change-is-empty-only-where-that-is-read)). Seven tenths
  of a warm `sync.py check` are two things this run did not change, measured and written up for whoever may:
  restoring every captured log (3.5 s) and decoding every readiness receipt (2.1 s, 701 MB)
  ([below](#where-a-warm-check-spends-its-time)).
- **A workspace's folder:** the queue, a run's tools, the landing and the writer's run commands find a
  workspace's folder through one function, which asked jj once for the list and once more for each workspace:
  37 processes and 544 ms in this repository, at each of 25 call sites. One call now lists the names with their
  folders, in 31 ms, and the sync's search for a log in another workspace does the same, 37 ms where it took 550
  ([below](#what-a-workspace-lookup-costs)).
- **The runner's look (a proposal, not applied):** the job runner sleeps a second at the end of each turn of
  its loop, so a job that ends is noticed up to a second later and a `run` of one short job takes a second
  whatever the job takes. With the sleep made a wait that a worker ends as it finishes, the 35 test files of
  `jobs/` and the pipeline take 330 s where they took 442, one file at a time, with the same outcomes. The
  runner's file is one the events run changes, so the change waits, written out
  [below](#the-runner-looks-once-a-second-and-a-finished-job-waits-for-the-look).
- **The job queue's view (a test fixed, and a proposal not applied):** `python3 jobs/pipeline.py view`, which
  the queue asks at a domain start, a review and a landing, and every agent asks as `status`, takes 7.8 s and
  2.7 GB of memory on this repository. A third of the time and nearly all the memory are one cache file,
  934 MB, that holds every job id once for each of 4,096 heads, though the heads record only 157 different
  sets of jobs; every view parses it, and writes it again whole when a head is new. Keyed by the tree of the
  results folder, in a trial that gives the same answer on the repository's 211 heads, the file is 15 MB and
  the read takes 0.15 s and 72 to 120 MB. The reader is in a file the events run changes, so that waits,
  written out [below](#what-the-job-queues-view-costs). Two tests reached that view of the real checkout from
  a made-up one; they now have a stand-in, and `test_round_handoff.py` takes 22 s where it took 58.
- **Scaling:** every catalog command and every journal-reading command was run at three sizes and is linear in
  its input. Nothing super-linear was found in landed code; the costs seen that grow faster than their input are
  the events run's (E29, E31, E34, E37).
- **The `itl questions` command line:** its seventeen commands and the six overlapping withdrawal forms are mapped
  [below](#the-itl-questions-command-line). The calculation behind them was already one; the catalog now declares
  one command for each invocation, reads one declaration for `ask` and one shared inventory for `compare`, with the
  same bytes out. From a subfolder, text now names files by paths that open there. What would shrink the output
  changes it, and waits as three proposals.
- **Left as findings:** every change that needs a file the events run has edited.

## Stopping point

The work has no natural end while the events run goes on: each of its finished cycles is owed a review. It is at a
resting point when every finished events cycle has findings here, each refactor taken is committed with the tests of
what it changed passing, and the list under [Next](#next) says what the following cycle takes. That is true now for
cycles 1 to 44. Not part of this run: editing any file the events run's commits change, the operational writer,
the live queue, promotions.

## Findings on the events run

Line numbers are those of `059fd2a43e24`, the end of cycle 2, for E1 to E14, and of `2a82ddb98aa2`, the end of
cycle 4, for E15 to E19, of `d10c53a2b6c8`, the end of cycle 5, for E20 to E22, of
`1dff24b7800a`, the end of cycle 6, for E23 to E26, of `044a1520f029`, the end of cycle 7, for E27 to E30, of
`fd4091db165f`, the end of cycle 9, for E31 to E33, of `22294cc4030d`, the end of cycle 10, for E34 to E36, of
`3fe8c6733784`, the end of cycle 11, for E37 and E38, of `2b4859732ddf`, the end of cycle 12, for E39, and of
`863654a6af25`, the end of cycle 13, for E40 and E41, of `7140d130bfa6`, the end of cycle 14, for E42, of `20ccd315586c`, the end of cycle 15, for E43, of `4dc1a24a776c`, the end of cycle 16, for E44 and E45, of `fbc436ec6067`, the end of cycle 17, for E46 and E47, of `7c955c108dfd`, the end of cycle 18, for E48 and E49, of `f7124870873f`, the end of cycle 19, for E50, of `ea596607df0e`, the end of cycle 20, for E51 and E52, of `cc74e8b91850`, the end of cycle 21, for E53, of `f9add472bb52`, the end of cycle 22, for E54, of `0a0f7a871095`, the end of cycle 23, for E55, of `f38257a327ad`, the end of cycle 24, for E56, of `1c56cf67aca8`, the end of cycle 27, for E57, of `8f6c9ed9a7a5`, the end of cycle 29, for E58, of `1d6979e6e0dd`, the end of cycle 30, for E59, and of `3b081fc0a62c`, the end of cycle 32, for E60 and E61, and of `d418db39a686`, the end of cycle 39, for E62.
*Reproduced* means the scenario was run against a
release build of the exported tree, in a disposable repository with its own state folder. Severity is for the
brief's own goals: **high** blocks a stated aim, **medium** fails in ordinary use at factory scale, **low** is a
weakness to fix when the file is next open.

| # | Severity | Finding | Commit | Where |
|---|---|---|---|---|
| E1 | high | Every append replays the whole journal twice, every read once | `b322e8c42055` (and the store before it) | `engine/cli/src/events.rs:97`, `engine/local/src/lib.rs` `indexed`, `append_with_head` |
| E2 | medium | One missing or undecodable payload fails every reader | `e27e3e78c2a1`, `7de376eb17bb` | `engine/local/src/payload.rs:14`, `engine/cli/src/sessions.rs:35`, `engine/cli/src/events.rs:13,60` |
| E3 | medium | A snapshot syncs every payload while it holds the live lock | `e27e3e78c2a1` | `engine/local/src/snapshot.rs:55-76` |
| E4 | medium | A reaction handler that returns nothing leaves a request with no outcome | `b322e8c42055` | `engine/python/itl_events.py:86-97` |
| E5 | medium | The writer and Java imports are one batch, and a cut cites every event | `ffce69a68dbe` | `llm-dlc/tools/factory_events.py:40-45`, `llm-dlc/tools/writer_events.py:122` |
| E6 | medium | An open claim side cites the review's last blocked attempt, whichever claim it served | `ffce69a68dbe` | `llm-dlc/tools/factory_events.py:232-233` |
| E7 | low | `itl replay` lists every application event; `log`, `why` and `compare` list every other extension | `b322e8c42055` | `engine/cli/src/report.rs:9-15,50` |
| E8 | low | `itl show` and `itl why` verify the journal again and decode every payload | `e27e3e78c2a1`, `7db874792ecc` | `engine/cli/src/sessions.rs:35,104,128` |
| E9 | low | A compatibility path for this run's own first demo, chosen by the text of an error | `059fd2a43e24` | `jobs/job_events.py:128-163` |
| E10 | low | The live queue's submit and collect code now hosts the observer | `ef4ec47eb902` | `jobs/pipeline.py:5439-5458,6323-6331,6610-6624`, `jobs/batch.py:307-314,408-415`, `llm-dlc/tools/loop_review/capacity_versions.py:188` |
| E11 | low | The private progress view is created readable, then restricted | `ffce69a68dbe` | `llm-dlc/tools/writer_events.py:229-234` |
| E12 | low | `itl` is found through `PATH` unless a caller says otherwise | `b322e8c42055`, `ef4ec47eb902` | `engine/python/itl_events.py:35`, `llm-dlc/tools/factory_events.py:282`, `llm-dlc/tools/sync_commands/writer.py:266` |
| E13 | low | The job view stops at the first row it does not expect | `ef4ec47eb902` | `jobs/job_events.py:187-199` |
| E14 | low | `JobCollected` carries the time the job finished | `ffce69a68dbe` | `jobs/job_events.py:104-107` |
| E15 | medium | Launched from another worktree, a turn, a submission or an admission is not recorded at all | `748d4803ad48`, `4159166d79bf` (and `ef4ec47eb902`) | `llm-dlc/tools/client_events.py:23,33-35`, `llm-dlc/tools/intake_events.py:134-136`, `jobs/job_events.py:33,37`, `engine/cli/src/events.rs:119-123`, `engine/cli/src/capture.rs:247` |
| E16 | medium | The Codex recorder appends to the journal on the turn's own path, four times a turn and more | `748d4803ad48` | `llm-dlc/tools/client_events.py:35,52,60,84-85,90`, `llm-dlc/tools/agent_client.py:774,804,836,843,881`, `engine/python/itl_events.py:51` |
| E17 | low | The live client adapter and the queue's admission path now host observers | `748d4803ad48`, `4159166d79bf` | `llm-dlc/tools/agent_client.py:758-786`, `llm-dlc/tools/intake_delivery.py:87-103,159,170-174`, `llm-dlc/tools/brief_intake.py:27-30,452-460` |
| E18 | low | Two observers in one dispatch, and readers that keep the shapes of this run's own earlier demonstrations | `748d4803ad48`, `4159166d79bf` | `llm-dlc/tools/agent_client.py:742-750,815-820,879-881`, `llm-dlc/tools/client_events.py:112-127`, `llm-dlc/tools/intake_events.py:166-168`, `llm-dlc/tools/factory_events.py:69-75` |
| E19 | low | `import-brief --receipt` records an admission on the word of a file | `4159166d79bf` | `llm-dlc/tools/intake_events.py:43-50,140-146`, `llm-dlc/tools/factory_events.py:328-329` |
| E20 | medium | Every reader takes the journal's exclusive lock for a whole verification | the store before the run; `b88ee30360dd` shortens the hold by the printing | `engine/local/src/lib.rs:108-109,153-167`, `engine/cli/src/report.rs:9-24` |
| E21 | low | A report is built whole in memory, and a snapshot's view repeats its path on every line | `b88ee30360dd` | `engine/cli/src/report.rs:9-24`, `engine/cli/src/events.rs:200-263`, `engine/cli/src/sessions.rs` (eleven hints) |
| E22 | low | The writer's capture store gained a parameter, and two importers have a demonstration as their only caller | `d336c911571d`, `d10c53a2b6c8` | `llm-dlc/tools/capture_store.py:432-450`, `llm-dlc/tools/factory_events.py:78-105`, `llm-dlc/tools/writer_events.py:167-225` |
| E23 | medium | A plan check that stopped at the plan's blocker is recorded as `PlanChecked`, like one that passed | `231b49ae6310` | `llm-dlc/tools/project_plan.py:433-436`, `llm-dlc/tools/claim_events.py:56-60` (with `llm-dlc/tools/proof_line.py:396-397`, landed before) |
| E24 | low | Observed from another worktree, a plan action records nothing, its registration included | `231b49ae6310` | `llm-dlc/tools/claim_events.py:46-61`, `llm-dlc/tools/project_plan.py:338-345` |
| E25 | low | Three Java events changed their inputs under version 1, and an import reconciles them by the text of an error | `231b49ae6310` | `llm-dlc/tools/claim_events.py:9-43`, `llm-dlc/tools/factory_events.py:161-163,219-238,288` |
| E26 | low | The proof workflow's plan command now hosts an observer, which appends on the command's own path and reorders its host's module search | `231b49ae6310` | `llm-dlc/tools/project_plan.py:338-345,366,394,433-436`, `llm-dlc/tools/factory_events.py:11,489` |
| E27 | medium | The operational writer's request path now hosts an observer: half as long again for each request, two seconds behind a held journal, no limit behind a stalled one | `1b7afff446bd` (and `ec342dc6382d`) | `llm-dlc/tools/commit_writer.py:313-322`, `llm-dlc/tools/writer_ledger.py:104-117`, `llm-dlc/tools/writer_events.py:39-46`, `llm-dlc/tools/writer_projections.py:306` |
| E28 | low | `itl why --file PATH` reads PATH from the root whatever the folder, and offers the link command for the file it found | `9a485d845b33` | `engine/adapters/src/git.rs:90-94`, `engine/cli/src/main.rs:297-304`, `engine/cli/src/sessions.rs:255-266` |
| E29 | medium | The cost tool's estimate sends every timing to the journal again on every run, 512 to a process | `ec342dc6382d`, `044a1520f029` | `lib/tools/cost_events.py:32-47,69-71`, `lib/tools/test_costs.py:594-620`, `lib/tools/cost_observations.py:173-178` |
| E30 | low | Two more hosts with the mechanics of E15, E16 and E26, and an inherited variable that is blanked in one place and removed in two | `1b7afff446bd`, `ec342dc6382d` | `lib/tools/cost_events.py:9,24-29`, `llm-dlc/tools/factory_events.py:11,36`, `lib/tools/test_costs.py:669,741`, `engine/python/itl_events.py:51` |
| E31 | medium | A live batch pays one journal append for each reaction and commits its requests up to 256 ahead: 54 s for 1,024 events with one subscription, and a held journal leaves requests whose handlers never started | `b3eb4b1dbd86`, `c90ccd56b1cc` | `engine/python/itl_events.py:96-155` |
| E32 | low | The Java importers hold a retained review to what today's code derives from its evidence, and one records a derived field under the review's digest | `c07bf6b924d4`, `61f442c76cea` | `llm-dlc/tools/claim_events.py:178-203`, `llm-dlc/tools/reassessment_events.py:55-60,271-284` |
| E33 | low | A file of the proof workflow refactored for an importer, a size estimate whose comment no longer holds, and refusals the client cannot tell from a journal failure | `fd4091db165f`, `7a1717e63c31`, `c90ccd56b1cc` | `llm-dlc/tools/project_assessment.py:76-98`, `llm-dlc/tools/writer_events.py:202-220`, `engine/cli/src/events.rs:191-193` |
| E34 | medium | A resumed projection verifies the whole journal for every page of 32 groups: a report at a revision takes 21 times the same report at the head at 4,000 groups, and four times as long for twice the journal | `73cb79804225` | `engine/cli/src/events.rs:375-423`, `engine/python/itl_events.py:79-103`, `llm-dlc/tools/factory_events.py:455-465`, `llm-dlc/tools/event_demo.py:448-453` |
| E35 | low | Writer progress decodes and re-hashes every scan the journal holds on every read: 16 ms for each recorded scan of 12,000 deliveries | `526ef5841cc9` | `llm-dlc/tools/writer_events.py:250-266,339-370,520-525` |
| E36 | low | The Java import's list of tolerated older shapes went from three to six in one cycle; the writer's command file gained a flag; the history reader loads the exporter package | `be4b7998a7c6`, `22294cc4030d`, `526ef5841cc9` | `llm-dlc/tools/claim_events.py:27-50`, `llm-dlc/tools/sync_commands/writer.py:205,259-270`, `llm-dlc/tools/writer_events.py:402` |
| E37 | medium | The discovery observer sends an enrollment's whole journal on every command, as one group under a cut that cites all of it: 24.5 MB of event journal after 800 quiet polls, four times that for twice the polls, and past 4,094 discovery events nothing is recorded again, the advised recovery included | `192aaf3bf580` | `llm-dlc/tools/discovery_events.py:10-84,99-110,113-125`, `llm-dlc/tools/merge_discovery.py:597-613`, `llm-dlc/tools/factory_events.py:522-528` |
| E38 | low | After one step recorded with `--file-names`, every earlier binary fails on that store in `sessions`, `show`, `why`, `log` and `replay`; the reader has no way to pass over a detail it does not know | `3fe8c6733784` | `engine/cli/src/sessions.rs:17-24,46-60`, `engine/cli/src/capture.rs:155-160,198`, `engine/cli/README.md:62-63` |
| E39 | low | An imported Codex turn is all or nothing and final: 2,048 tool calls or 32 MiB record nothing, and a stream cut short can never be replaced by the whole one; each imported call is two events and 1.2 KB that every later command verifies | `4cb486310ae5` | `engine/cli/src/events/codex.rs:36-38,48-50,67-69,111-120`, `engine/cli/src/events.rs:198-226,317-322`, `engine/cli/README.md:136-141` |
| E40 | medium | With `ITL_EVENT_LEGS` set, the loop starts each Codex turn through `itl run --events`, which starts nothing when it cannot record: a journal held for two seconds ends the turn with no stream, and the loop stops the run for a person | `ba945700bd15` | `llm-dlc/tools/feature-loop.sh:467,510-514,948-949,965-997`, `llm-dlc/tools/single_run.py:978-997,1023-1029`, `engine/cli/src/capture.rs:272-275`, `llm-dlc/factory-events.md:136-139` |
| E41 | low | The text of `itl events` and `itl replay` keeps the decoded history for the whole listing, for a link that only an event citing a pick needs: 45 MB where it held 36 at 64,064 events | `863654a6af25` | `engine/cli/src/events.rs:309-334,386,454,611-615`, `engine/cli/src/main.rs:234-235,255-256` |
| E42 | low | The `turns`, `legs` and `jobs` views now share one join, so one row that either projection does not expect stops all three, with a message that names neither the row nor the stream | `a93bee969987` | `llm-dlc/tools/factory_events.py:396-423,528-532`, `jobs/job_events.py:194-212`, `llm-dlc/tools/client_events.py:162` |
| E43 | low | The queue's runner writes a new field into the receipt of every job with result inputs, with no switch: the first change to what the live queue does that is not opt-in | `20ccd315586c` | `jobs/pipeline.py:2587-2592`, `llm-dlc/tools/test_writer_staging.py:40-44`, `llm-dlc/tools/loop_review/capacity_versions.py:191-192` |
| E44 | low | When the agy observer stops at a conversation ID that disagrees, the tool rows it had not yet written go with it and no row records the stop: a turn of 60 commands leaves no tool in the journal, one of 70 leaves 64 | `5ffd5976025d` | `llm-dlc/tools/client_events.py:90-97,118-123,153-154`, `llm-dlc/tools/agent_client.py:781-788`, `llm-dlc/tools/agy_client.py:357,372` |
| E45 | low | `itl events import-agy` refuses a whole stream at the first of seven shapes the adapter's own reader passes over, a step of another conversation among them; the shared importer's refusals now name the event source where they named the provider | `4dc1a24a776c` | `engine/cli/src/events/agy.rs:48-57,60-67,79-80`, `engine/cli/src/events/stream.rs:60-70`, `engine/cli/README.md:196-197` |
| E46 | medium | A follow-up handler costs two journal appends for each parent, its request alone and then its outcome: a batch of 64 events is 66 appends with one handler, 194 with one follow-up and 322 with a chain of two, and 8, 24 and 41 seconds behind 20,000 events | `fbc436ec6067` | `engine/python/itl_events.py:235-245,252-255,262-279`, `engine/python/events.md:135-139` |
| E47 | low | The session view shows three of a session's reactions and points to every reaction of the worktree, three lines each with no limit (3,578 KiB at 16,000 requests); the listing focused on the session gives none, and on its invocation gives the session's own | `f3c6aea50a4c` | `engine/cli/src/events/reactions.rs:89-98,102-127`, `engine/cli/src/sessions.rs:283` |
| E48 | low | A Claude tool result has a verdict only where the row carries `is_error`, which this client writes for commands alone: every file read, file change and agent call shows a finish with no verdict; and an agent call without the background flag, the client's default, is shown as an ordinary call | `ce9257f01658` | `engine/cli/src/events/claude.rs:19-21,82-88`, `engine/cli/README.md:199-202,216-218` |
| E49 | low | One declared stream for each invocation is a list in each build: cycle 17's build adds a Codex stream to an invocation that holds a Claude one, after which cycle 18's refuses the same Claude bytes it accepted before | `ce9257f01658` | `engine/cli/src/events.rs:212-217`, `engine/cli/src/events/stream.rs:46` |
| E50 | low | Once the client has exited, `itl run --tools` forwards only what its pipe already holds: a descendant that still has stdout loses what it writes next and dies of the closed pipe, and a turn that is whole in the stream, its closing row included, is recorded as unavailable | `e01fc5d70458` | `engine/adapters/src/harness.rs:190-201`, `engine/cli/src/events/stream.rs:71-91`, `engine/cli/README.md:174-178` |
| E51 | low | The brief queue's round release and settlement now host the round recorder, opt-in: at settlement it runs between the receipt's commit and the queue's own mark that the round is sealed, in an unfinished release before the queue's note, and nothing limits its time | `53e12466da90` | `llm-dlc/tools/round_handoff.py:334-345,432,443,1059`, `engine/python/itl_events.py:106-108` |
| E52 | low | A round that links an existing source review is imported only while that review is the working copy's edition: with a later edition on disk the declaration, the other memberships and the seal are refused with it, and the recovery the hook names fails the same way; the membership pins the commit that holds the linked edition | `53e12466da90` | `llm-dlc/tools/round_events.py:20-39,142-151,169`, `llm-dlc/tools/factory_events.py:302-304`, `llm-dlc/factory-events.md:531-532,555-556` |
| E53 | low | The `claims` and `rounds` views join the three that stop together (E42): each now checks every link between a plan and a membership before it prints anything, so one link that does not check stops `claims`, `rounds`, `jobs`, `turns` and `legs` for every case and job | `2cd4c596bdac` | `llm-dlc/tools/round_plans.py:25,43,51,57,60,81`, `llm-dlc/tools/claim_events.py:311`, `llm-dlc/tools/round_events.py:301`, `llm-dlc/tools/factory_events.py:416-425,599,640,651` |
| E54 | low | The job view of one job now checks every Java worker row, measurement reuse and judgment in the journal before it prints, and `claims`, `jobs` and `submissions` every writer view of a review: one worker row that does not check stops `jobs` for every job, and one such writer view stops the three for every claim, job and submission | `5d197dbeb536` | `llm-dlc/tools/job_evidence.py:20,26,29,89,100,103,135,148-176`, `llm-dlc/tools/writer_events.py:64-81,323`, `llm-dlc/tools/claim_events.py:314`, `llm-dlc/tools/factory_events.py:419-420,588-590,622,645` |
| E55 | medium | With the observation on, the loop starts each Claude Code cycle and summary through `itl id` and `itl run --once ID --events --tools claude`: when the binary cannot answer, or the start cannot be recorded within two seconds, the client is not started, the stream is empty, and the loop stops the run for a person (E40, now for Claude Code turns) | `0a0f7a871095` | `llm-dlc/tools/feature-loop.sh:468-477,528-533,1016-1017`, `engine/cli/src/capture.rs:276-285` |
| E56 | low | Once one client turn has checked or revised a plan, `turns` and `legs` read every writer view of a review through the plan reader: the one `ViewPublished` row of E54 that does not check then stops `claims`, `jobs`, `turns`, `legs` and `submissions`, five views where cycle 23 stopped three | `cf54444f0ce0` | `llm-dlc/tools/claim_events.py:345-351,446-458`, `llm-dlc/tools/factory_events.py:443-445,605-610,638-641` |
| E57 | low | `import-capture` still reads every client turn strictly: after one client row that does not read, which an append-only journal keeps for good, no capture can be linked to any turn of that journal, and the message blames the binding, the receipt and the capture | `1c56cf67aca8` | `llm-dlc/tools/factory_events.py:91-103,754-759`, `llm-dlc/tools/client_events.py:219-224,304-306` |
| E58 | low | `legs` and `briefs` end in a Python traceback, exit 1, at one controller or intake row that lacks a field they read: `legs` catches one kind of error from the controller reader and `briefs` catches none, where the other reports refuse in one line or, since cycle 29, name the row and go on | `ba945700bd15`, `4159166d79bf` (found in the review of cycle 29) | `llm-dlc/tools/factory_events.py:649-651,663-668`, `llm-dlc/tools/run_events.py:112-113`, `llm-dlc/tools/intake_events.py:162` |
| E59 | medium | Readers now share the journal's directory lock and a writer has no way past them: an append waits for an instant with no reader, looking every 5 ms for two seconds, and is then refused. Two programs reading a journal of 30,000 events back to back refuse half the appends, three refuse eleven of twelve, where cycle 28 made every one | `1d6979e6e0dd` | `engine/local/src/lib.rs:177-191` |
| E60 | low | The observers' five-second limit ends a slow call of the recorder with a kill, and an append killed between its intent and its end leaves the journal with an unfinished append: every reader is refused until some later append completes it, the row whose outcome the caller was told is unknown appears then, and the killed writer's temporary files stay. Of 70 appends killed at random points on 30,000 events, 7 left that state | `e25857a16fdb` | `engine/python/itl_events.py:123-129`, `engine/python/factory_launch.py:8-17`, `engine/local/src/lib.rs:232-233,284-290,321-325`, `engine/local/src/payload.rs:30-34` |
| E61 | low | A waiting writer now holds new readers at a second lock, and nothing lets a reader past writers that keep arriving: with two programs appending back to back every read is refused after its two seconds (0 of 30 on 3,000 events, 0 of 12 on 30,000), where cycles 28 and 30 made every one. Three writers that each rest 0.2 s between appends do the same | `9f76b8d7e165` | `engine/local/src/lib.rs:117-143` |
| E62 | low | Readers now take their turn between writers, out of the same two seconds: from four importers and four readers on 30,000 events an append is refused where none was (2 of 128; 5 of 160 at five and three; 17 of 192 at six and six, where 5 were), and a refused append is a row lost | `d418db39a686` | `engine/local/src/lib.rs:120-142` |
| E63 | low | The recovery of an older layout asks the journal three or four lookups between its two appends, and each verifies the whole journal as an append does: a case imported again takes 368 ms on 30,000 events, where the whole read it replaces took 370, and 1.5 s on 120,000, where 1.5 (2.2 s with a fourth lookup). Its memory no longer grows with the journal (47 MB where 251) | `4b31a9f56866` | `jobs/job_events.py:187,193`, `llm-dlc/tools/claim_events.py:40,45` |

### E1. Every append replays the whole journal twice, every read once (high)

`itl events append` opens the store with `Store::writer`, which verifies and decodes every frame and builds the
standard view, and `Store::append_with_head` then calls `Journal::resume`, which verifies every frame again before it
writes one. A read verifies once. Nothing is kept between two commands. The events run's results page says as much
("Every process still verifies the journal"); what it adds is a client that multiplies it: `Events.emit`
(`engine/python/itl_events.py:74-98`) is one process and one append for the event, and two more for each handler.

*Reproduced.* Release build of the events tree, events of about 240 bytes, one disposable repository:

| Records in the journal | One-event `events append` | `itl run -- true` | `itl events --json` | `itl log` |
|---:|---:|---:|---:|---:|
| 0 | 68 ms | — | — | — |
| 4,001 | 65 ms | 121 ms | 24 ms | 17 ms |
| 12,003 | 129 ms | 256 ms | 73 ms | 49 ms |
| 20,005 | 150 ms | 272 ms | 101 ms | 56 ms |

The fixed part is seven `fsync` calls for each append (the payload file, the journal when the writer reopens it,
the intent, its folder, the frame, the cleared intent, its folder). The growing part is the replay. In a benchmark of the
same code in memory, 200,000 records (59 MB) take 430 ms to verify, 90 ms to project, so 0.52 s for each read and
0.95 s for each append; hashing is 36% of a verification, decoding 33%, canonical re-encoding 17%.

*Failing scenario.* A producer that emits one event for each job step, with one reaction installed, on a journal of
200,000 records: three appends, so about 3 s for each event, and the cost of importing N events one at a time grows
with N². `writer_events.refresh` (`llm-dlc/tools/writer_events.py:222-236`) adds a full `history.read()` to every
emitted cut. The first north star's targets were a local start under one second and a million transitions a second.

*Suggested fix.* In order of value:
1. Verify once for each append. `Store::writer_with_history` has just verified these bytes under the lock it still
   holds; give the engine a way to open the writer on that verified history (or, at the least, to check only the
   hash chain to the pinned head, which is 36% of the cost) instead of a second full scan.
2. Keep a private checkpoint beside `tip`: the view at a head, rebuilt whenever it does not verify, so that a
   command reads the frames since the checkpoint and not the whole file. The engine's snapshot module already
   has the codec for a state at a boundary.
3. Let `Events.emit` record the request and the outcome of a reaction in one append when the handler is quick, and
   give `itl events` a way to read from an offset so that a projection reads what is new.

*Where it stands after cycle 10.* The second half of item 3 exists: `itl events changes` reads the groups after a
cursor (`73cb79804225`). Each call still verifies the whole journal, and a traversal makes one call for each 32
groups, which is E34. The first half of item 3 is E31. Items 1 and 2 are open: `engine/local/src/lib.rs` still
opens a writer with two scans, and nothing is kept between two commands.

### E2. One missing or undecodable payload fails every reader (medium)

Labels, step links and application events live in side files named by their digest. `load`
(`engine/local/src/payload.rs:12-21`) fails when a file is absent, and `Details::read`
(`engine/cli/src/sessions.rs:30-53`) and `unpack` (`engine/cli/src/events.rs:60-77`) pass that failure to the whole
command.

*Reproduced.* One `itl run --label "first step" -- true`, then the one `data-…` file moved aside: `itl log`,
`itl sessions`, `itl show`, `itl replay` and `itl why HEAD` each print `itl: missing extension payload` and exit 2.
`itl withdraw` and `itl link --invocation` read the same details first, so a whole-session assertion can no
longer be withdrawn either. Moving the file back restores all of them.

*Reproduced, the compatibility case.* `itl snapshot` from the binary before this run copies `events` and `tip` and
knows nothing of payloads. Taken of a store that has one label, its copy cannot be opened by the new binary at all:
`itl replay DIRECTORY` and `itl sessions --offline DIRECTORY` exit 2 with the same message.

*By reading.* `Event` is `deny_unknown_fields` (`events.rs:13`) and a pack has no format marker of its own. The day
a later version adds one field to the envelope, every earlier binary fails to decode the pack, and with it every
command above, for the whole journal. The standard's own rule for an extension is the opposite: keep the reference
visible when the reader that understands it is absent.

*Suggested fix.* A reader reports a detail it cannot load as a gap on that record and goes on (the journal frame is
still verified); a pack names its format so that an unknown one is skipped as a whole and said; the envelope
tolerates fields it does not know.

### E3. A snapshot syncs every payload while it holds the live lock (medium)

Before this run a snapshot held the live folder's lock for one file copy and released it "before syncing and
verifying the private files", as its comment still says. It now builds the whole view under the lock
(`snapshot.rs:55`) and, still under it, writes each payload with `payload::save`, which syncs each file
(`snapshot.rs:69-76`, `payload.rs:33`). A recording waits two seconds for the lock and then gives up.

*Reproduced.* 1,800 runs with `--label`, then `itl snapshot` with two recordings started beside it: the snapshot took
8.4 s; `itl run --events -- true` exited 2 with `skipped launch for --events (lock acquisition failed because the
operation would block)`, and a plain `itl run -- true` ran its program but lost the recording (`capture gap`). With
700 labels the snapshot took 1.6 s and both recordings waited and succeeded: the threshold on this machine is near
900 payload files, lower on a slower disk.

*Suggested fix.* Under the lock, copy bytes only (or link them: the files are immutable and named by digest); sync
and verify after the lock is released, as the journal copy does. Packing details as application events are packed
would also take the count of files down by orders of magnitude (E8).

### E4. A reaction handler that returns nothing leaves a request with no outcome (medium)

`emit` records `Requested`, calls the handler, and records `Completed` with whatever the handler returned as the
event's `data` (`itl_events.py:97`). The journal accepts only a JSON object there.

*Reproduced.* `history.subscribe("docs", "Edition", "notify", lambda row, token: sent.append(token))`, then one
`emit`: the handler runs, the append of `Completed` fails with `invalid type: null, expected a map`, and `emit` raises
`ValueError` after the side effect. The journal holds `Edition` and `Requested` and no outcome. A second `emit` of the
same event returns normally and runs nothing, by design, so the request stays open for good.

*Suggested fix.* Take `None` as an empty result and refuse any other non-object before the handler is called or
record it as `Failed` with the reason; if recording `Failed` itself fails, raise the handler's error, not the
recorder's (`itl_events.py:94-96` hides it today).

### E5. The writer and Java imports are one batch, and a cut cites every event (medium)

`Group.flush` sends every row it holds in one `events append` (`factory_events.py:40-45`); the collector's import
is the only one that sends 512 at a time (`job_events.py:151`). `writer_events.snapshot` ends with one
`DeliveriesObserved` whose inputs are every event of the scan (`writer_events.py:122`).

*Reproduced.* A synthetic writer scan through `writer_events.snapshot` and `Group.flush`: 3,000 events import; 9,000
fail with `at most 4095 application events per group`; 30,000 with `event batch exceeds 8 MiB`. Splitting the batch
would not be enough: a cut with about 29,000 inputs is larger than the 1 MiB an event may be, and each later cut
names every earlier event again, so storage grows with the square of the history. This repository has 9,561 refs
under `refs/itl/` today; the status command that "reads a saved ITL cut without a writer database" has been shown on
demonstration cuts (eight observations in the companion example, 56 in the whole demonstration).

*Suggested fix.* Send a group in pieces (its rows are already in dependency order), and let a cut cite the previous
cut and the events since, with `progress` folding the cuts, or cite the scan by its `through` and a digest.

### E6. An open claim side cites the review's last blocked attempt (medium)

In `Java.collect`, a reviewed side with no matching worker output takes `blockers[-1]` as its input
(`factory_events.py:232-233`): the last attempt of the whole review that was pending or had no execution, whatever
claim that attempt was to serve.

*Failing scenario.* A review with two attempts, job A pending for claim 1 and job B collected without an
execution for claim 2, and both claims open. The history says claim 1 is open because of B. Followed from claim 1
with `itl events --from`, a reader arrives at the wrong job, and a rule that asks "which claims does this blocker
hold up" counts one it does not.

*Suggested fix.* Cite a blocker only when the plan's rows tie that attempt to the claim and side; otherwise record the
side with no input and say in its data that the reason is not recorded.

### E7 to E14, briefly

- **E7.** `report::replay` ends by printing every application event (`report.rs:50`). *Reproduced:* 20,017 lines and
  1.48 MB on the journal of 20,005 events, where the useful answer is one count and the problems. The same shape
  was there before for every other extension: `issues` prints one `extension at N ID` line a record. The events
  run silenced its own two topics (`report.rs:9-15`); `itl log`, `itl compare` and `itl replay` still print a line
  for each declared dependency, which every `itl run --uses` writes. And a binary from before this run, which
  knows neither new topic, prints 1.77 MB from each of `itl log`, `itl why`, `itl compare` and `itl replay` on that
  journal: it stays correct and stops being readable. *Fix:* one line with counts by topic, or by source and kind;
  the listing stays with `itl events` and `itl impact`.
- **E8.** `itl show` and `itl why` call `store.history()` for the workflow (`sessions.rs:104`), a second full
  verification, and `events::uses` (`sessions.rs:128`), which loads and decodes every application pack to count
  references to one session. `Details::read` opens one file for each label and link (`sessions.rs:35`). *Fix:* build
  the workflow from the history the store verified at open; pack details; count uses from the journal's own records.
- **E9.** `_keep_request_inputs` exists for journals written by this run's cycle 1 demo, which no release ever
  wrote. It is entered when the CLI's error contains the words `conflicting occurrence` and reads the whole history
  again. *Fix:* drop it, or make it a migration someone runs once; a conflict should come back as data, not prose.
- **E10.** No breach of the brief's boundary was found: with `ITL_EVENT_CLI` unset the edited paths read as
  behaviour-preserving (the early return of `cmd_submit` moved outside the lock; `collect_locked` takes a list), and
  the observer writes only private ITL state. Three things for whoever lands it. The variable is inherited, so
  `itl run --events -- AGENT` switches the observer on for every `pipeline.py submit` and `collect` in that
  process tree, each then paying E1's cost after its locks are released. The three hooks catch `ImportError`,
  `OSError` and `ValueError` only, so a record of an unexpected shape (`KeyError`, `TypeError`) fails a submission
  whose map is already written (`batch.py:408-415`): catch everything at a telemetry boundary. And the runner's
  fingerprint changed, with a new entry in `capacity_versions.py:188` that says "no admission or clock changes": true
  by reading, and worth a replay before the next capacity review trusts it.
- **E11.** `refresh` opens the view's temporary file with the default mode and restricts it afterwards. *Fix:* create
  it with mode `0o600`.
- **E12.** `Events()` runs `itl` from `PATH` by default; `Events.launched` and `job_events.destination` require an
  absolute path, and `catalog.rs` says never to search `PATH` for a second `itl`. *Fix:* one rule.
- **E13.** `progress` raises on the first unexpected row (`parent, = row["inputs"]`, `data["returned"]`), so one
  foreign event under `jobs/direct` breaks `factory_events.py jobs` for every job, where its docstring promises
  gaps. *Fix:* collect them as gaps.
- **E14.** The event named `JobCollected` has `occurred` set to the job's finish time, and `ReceiptStored` carries the
  collection time. *Fix:* name the first for what its time means.

### E15. Launched from another worktree, nothing is recorded (medium)

`itl run --events` gives its child two variables, the binary and the ID of the invocation it has just recorded
(`capture.rs:247`), and that record is in the journal of the worktree `itl run` was started in. Each adapter then
writes to the journal of the folder it works in: the Codex recorder to the client's `--cwd`
(`client_events.py:23`), intake to the queue's root (`intake_events.py:134`), a submission to the pipeline's root
(`job_events.py:33`). Each cites the invocation as an input, and `events append` refuses a whole batch for one input
its journal does not hold (`events.rs:119-123`).

*Reproduced.* Two repositories with one state folder. `itl run --events -- DRIVER` in the first, where the driver
makes the adapter's `Recording` for the second: `ValueError: itl: unknown earlier input 2a49eb5b…`, and the second
journal holds no event. In the same repository the same driver records the selection, the binding, ten tool calls
and the result.

*Failing scenario.* The factory's own layout: a watcher in the default checkout starts
`agent_client.py run --cwd WORKSPACE`. Prefixed with `itl run --events --`, the turn runs, the adapter prints
`ITL selection unavailable, continuing client`, and the turn, its tool calls and its result are in no journal.
By reading, the rest follows: the selection was never written, so the child gets no `ITL_EVENT_INPUT`, and each of
its `pipeline.py submit` calls in the workspace cites the invocation alone and is refused the same way; an admission
confirmed in the queue's checkout by a process that was started under `itl run --events` in another prints
`ITL admission gap (ValueError)`. The page says to keep references within one worktree, so this is the documented limit; what is missing is that the
journal which was asked to record shows nothing, not even that something was lost.

*Suggested fix.* Give the child the launcher's root as well (`ITL_EVENT_ROOT`), and let an adapter that works
elsewhere write to that journal, or record the event in its own journal without the input and keep the foreign
invocation as data under a name that says so. Either way a refused observation should leave one gap record that
needs no input.

### E16. The Codex recorder appends to the journal on the turn's own path (medium)

`Recording` appends the selection before the client is started (`client_events.py:35`, from
`agent_client.py:774`), then appends again for the supplied prompt (`:52`), the thread binding (`:60`), every 128
tool rows (`:84-85`) and the result (`:90`), each a child process that verifies the whole journal twice (E1), three
of them inside the loop that reads the client's output. `Events._call` has no time limit (`itl_events.py:51`).

*Reproduced.* The adapter's `Recording` driven directly, under `itl run --events`:

| Events in the worktree's journal | Before the client starts | During a turn with no tool call | During a turn with 200 tool calls |
|---:|---:|---:|---:|
| about 30 | 72 ms | 182 ms (10 tool calls) | 437 ms |
| 20,428 | 155 ms | 500 ms | 940 ms |

*Failing scenario.* A worktree whose journal has taken a few weeks of turns, tool calls, jobs and writer imports
holds 200,000 records; an append there is about 0.8 s (the table under [What `itl` costs](#what-itl-costs-measured)),
so each turn waits 0.8 s before its client starts and at least 2.4 s more while it runs, and the wait grows with
everything the worktree has ever recorded. A snapshot taken meanwhile holds the lock for seconds (E3): the next
append fails after two seconds, `observe` drops the recorder (`agent_client.py:784`), and the rest of that turn is
unrecorded; the view then says `no recorded result`, which is true.

*Suggested fix.* Only the selection has to be durable before the client starts, because the child cites it. Keep
the supplied prompt, the binding and the tool rows in memory and send them with the result, or at 128 rows: two
appends a turn. Give `_call` a time limit. The rest is E1.

### E17 to E19, briefly

- **E17.** No breach of the brief's boundary was found in cycles 3 and 4. With `ITL_EVENT_CLI` unset the edited
  paths read as behaviour-preserving: `_dispatch_codex` gains a parameter from its one caller and `observe` does
  nothing; `apply` and `finish` take a pair from `_finish`, whose two returns were both changed and in which
  `_apply` still ends, and hand back the same receipt; `show --history` is a new option beside `--content`. Both new hooks catch every
  exception and say so on stderr, which is the rule E10 asks of the job hooks. For whoever lands it: the opt-in is
  again an inherited variable, so one `itl run --events` around a watcher switches on the recorder for every Codex
  turn below it, and each recorded turn puts `ITL_EVENT_INPUT` into its client's environment
  (`client_events.py:38`). And one edit is not behind the opt-in: `verify` reads `api.Landed` where it read
  `state.Landed` (`intake_delivery.py:159`). They are one class today (`brief_queue.py:239` imports it), and the
  change exists so that the demonstration can replace it (`event_demo.py:97`): a seam in the admission path whose
  only user is a demo, to be named as such or kept out.
- **E18.** `_dispatch_codex` now feeds two observers from one stream, the signed turn receipts and the ITL
  recorder, each with its own guard and its own calls at the start, at each item and at the end. *Fix:* one observer
  interface (`see`, `close`) with both behind it, so the dispatch has one hook. Three readers also keep a branch for
  a shape that only an earlier demonstration of this run wrote, as E9 does: `turns` for the sources `agent` and
  `agent-client` (`client_events.py:112-127`), `briefs` for an admission with no decision
  (`intake_events.py:166-168`), and `factory_events.admission` (`:69-75`), which still writes that shape and has its
  test as its only caller. No release wrote any of them. *Fix:* drop them, or keep one dated migration.
- **E19.** *By reading.* A decision is committed before its admission completes, so a commit can hold a decision
  that was never confirmed; the importer therefore records `BriefAdmitted` only with a receipt. With
  `import-brief --receipt FILE` that receipt is whatever JSON the file holds: `admitted: true`, a name, a copy, a
  definition digest and any commit that holds the brief and its decision pass every check (`intake_events.py:43-47`,
  `:76-83`), and the event is identical to one observed at the confirmation. *Fix:* say in the event which of the
  two it is, or check the receipt against the queue's own record of the commit it accepted.

### E20. Every reader takes the journal's exclusive lock for a whole verification (medium)

`Store::read` and `Store::writer` go through one `lock` (`engine/local/src/lib.rs:153-167`), which asks for the
folder's exclusive lock every 5 ms for two seconds and then fails. A reader holds it while it verifies and decodes
the whole journal and builds its report; cycle 5 made it let go before it prints (`report.rs:9-24`), which removes a
blocked pipe from the hold and leaves the verification in it. So readers exclude one another as well as the
recorder, each for a time that grows with the journal (E1), and nothing queues: whoever asks at the right moment
gets the lock.

*Reproduced.* The cycle 5 binary on a journal of 20,444 events, where one `itl events --json` alone takes 230 ms on
a busy machine. Forty of them started together, with six `itl run --events -- true` beside them: 28 of the 40
readers exit with `lock acquisition failed because the operation would block`, and one of the six recordings
refuses to start.

*Failing scenario.* A factory worktree at 200,000 records, where a read holds the lock for half a second and an
append for most of one. Four views opened by agents at the same moment (`factory_events.py jobs`, `turns`,
`briefs`, `itl show`), or the same views during one writer import, are enough for a Codex turn's recorder to lose
its lock and drop the rest of the turn (E16), or for `itl run --events` to refuse to launch.

*Suggested fix.* A reader needs no exclusion from other readers and little from the writer: the journal is
append-only and `tip` names a verified end. Read `tip` and that many bytes without the lock, or under a shared
one held for the copy alone, and verify outside it. The two-second limit then covers writers only, which are short
once E1 is fixed.

### E21 and E22, briefly

- **E21.** To release the lock before printing, each report is now rendered into one buffer first. For most that
  is a few kilobytes; `itl replay` holds its whole listing (E7: 1.6 MB at 20,000 events, 80 bytes an event) beside
  the journal and the view. And every hint in a view of a snapshot now ends with ` --offline 'PATH'`
  (`sessions.rs`, eleven places; `events.rs:235`), so a list of 500 sessions repeats the path 500 times. *Fix:*
  say the snapshot once at the top; E7 and E20 remove the need for the buffer.
- **E22.** `CaptureStore.restore` belongs to the operational writer, which the brief leaves untouched. It gained
  `return_plain=True`, passed to the same parameter of `verify` (`capture_store.py:432-450`). By reading, no caller
  of the writer changes behaviour, and the new `import-capture` is documented for a private copy of the store;
  pointed at the live one it would hold the store's shared lock while it verifies a whole cut. To be accepted or
  moved out by whoever lands the line. Beside it, `import_capture` and `writer_events.disclosure` read a capture
  store and a publication guard's ledger and have `event_demo.py` as the only caller that passes one (E18):
  `disclosure` has no command at all, and opens a read transaction on the ledger it is given for the length of its
  scan.

### E23. A plan check that stopped at a blocker is recorded as `PlanChecked` (medium)

`project_plan.py check` now records `PlanChecked` whenever the check returns at least one question
(`project_plan.py:433-436`), with the invocation and the plan's digest and nothing else
(`claim_events.py:56-60`). The check it observes, `registered_questions`, returns early for a plan that carries a
`blocker` (`proof_line.py:396-397`): with the questions, exit 0, and before it has examined the pinned runtime, the
readback pins, or whether the plan registers an intent and an unchanged control at all.

*Reproduced*, on an export of `1dff24b7800a` with the fixture of its own `test_project_plan.py` and a stand-in for
the journal:

| Plan | `check` | Recorded |
|---|---|---|
| a blocker, one intent claim, no control | exit 0, prints `firstBlocker` and `questions` | `ClaimRegistered`, `PlanRecorded`, `PlanChecked {invocation, planSha256}` |
| the same plan without the blocker | exit 2, `generation owes a registered intent and unchanged control…` | nothing |
| a complete plan | exit 0, prints `questions` | two `ClaimRegistered`, `PlanRecorded`, `PlanChecked {invocation, planSha256}` |

*Failing scenario.* A reader of `factory_events.py claims` asks whether a case's plan was checked before setup
began. The blocked plan and the complete one show the same line, and the blocked one was let through the only
check that would have refused it. The commit's message calls these "successful plan checks".

*Suggested fix.* Record what the check returned: an `outcome` of `registered` or `blocked`, with the blocker's
digest in the second case, or record `PlanChecked` only when the result has no `firstBlocker` and give the other
its own kind. Severity medium: it is evidence an adapter overstates, in the event the claims view is built on.

### E24 to E26, briefly

- **E24.** E15 once more. `claim_events.record` appends to the journal of the checkout that holds the plan and
  cites the invocation `itl run --events` recorded in the launcher's (`claim_events.py:54-61`). *Reproduced* with
  the cycle 5 binary (cycle 6 changed no Rust): launched in worktree a with the plan in b, the check prints `ITL
  plan history gap (ValueError). Recover with import-java CASE --plan-only.`, exits 0, and b's journal has no
  event; launched in b it has four. The registration needs no invocation and is lost with the action, because both
  are one batch (E5), and the recovery the message names restores the registration and can never restore the
  action. *Fix:* as E15; and flush the registration apart from the action that cites the invocation.
- **E25.** `ClaimRegistered` no longer cites the setup, `WorkerOutput` and `CheckerExecuted` now also cite the
  execution record, and `ClaimReviewed` the caller's qualification (`factory_events.py:161-163,238,288`), each under
  the key and the `version: 1` it had. A journal written by cycle 5 therefore refuses the same case as a
  `conflicting occurrence`, and `JavaGroup.flush` answers by matching those words in the error, reading the whole
  history, putting the earlier inputs back for exactly these three shapes and appending again
  (`claim_events.py:12-43`): E9's pattern, now in the main Java import. *By reading:* it restores inputs only. A
  `target` row of a job that was not fulfilled was recorded as `CheckerExecuted` and is `WorkerOutput` now, under
  the same key (`factory_events.py:219-232`), and a registration's `revisions` are now those of the plan in force
  (`:163`), so a case with either would refuse its re-import for good; and a case first recorded by cycle 5 never
  gains the new links, silently. The journals so far are this run's own, which is why this is low; it is the
  journal's compatibility rule being set. *Fix:* the envelope has a `version` and every reader already filters on
  it: give a changed layout the next version, or a new key, and drop the match on an error's text.
- **E26.** The hook in `project_plan.py` is opt-in (`ITL_EVENT_CLI`) and catches what it raises; by reading,
  nothing changes when the variable is unset, and the file is the proof workflow's, not one of the four the brief
  names. When it is set, each check and revision runs one `itl events append` on its own path with no time
  limit (`itl_events.py:51`; 0.49 s to 0.64 s on an empty journal, and E1 from there), and importing
  `claim_events` puts `engine/python` at the front of the host's module search path (`factory_events.py:11`). *Reproduced:* `import itl` found nothing before the first
  observed action and `engine/python/itl.py` after it. No module name is shared between that folder and the
  tools' today (checked), so nothing breaks yet. A record the import cannot read is reported as a gap whose advice,
  `import-java CASE --plan-only`, ends in `unsupported project record. Use --plan-only…` (`factory_events.py:489`, by reading).
  *Fix:* run the observer as a child process with a time limit, or import it without editing `sys.path`.

Cycle 6 changed no Rust, nothing under `engine/` or `jobs/`, and none of the operational writer's files; its
demonstration drives the writer's review preparation on a disposable writer inside its own fixture, with the
submission replaced by a function that refuses a path outside it (`event_demo.py`, by reading). E5 and E6 stand
(`factory_events.py:291-292` for E6).

### E27. The operational writer's request path hosts an observer (medium)

The brief: "Keep the existing operational writer, live queue, external services and publication settings
untouched." Cycle 7 edits the writer's authority itself. `Authority.request`, the call behind every
`sync.py commit` and every publication of a generated output (`writer_commit.py:403,478`, `writer_outputs.py:79`,
`sync_commands/writer.py:101`), now imports `writer_events` and runs `record_submission` after its ledger
transaction when `ITL_EVENT_CLI` is set (`commit_writer.py:315-322`), and the ledger's `insert_event` returns the
row it inserted where it returned nothing (`writer_ledger.py:117`). The hook is opt-in by a variable that every
child of `itl run --events` inherits, it runs after the writer's lock and the ledger's transaction are released,
and whatever it raises becomes one line, `ITL submission gap`; the attempt is returned either way. With the
variable unset the request does what it did, by reading.

*Reproduced*, on an export of `044a1520f029` with its release binary, a disposable repository and a writer
initialised in it:

| Request | Time |
|---|---:|
| no hook, three requests | 91 to 107 ms |
| with the hook, three requests, a journal of a few records | 133 to 160 ms, of which the hook 49 to 60 ms |
| with the hook, the journal's lock held by another process | 2,098 ms, then the gap line |
| with the hook, the events command replaced by a program that sleeps 5 s | 5,091 ms |

The hook is one `itl events append` on the request's own path, so it is E1's cost for each commit (two scans of
the whole journal, seven `fsync` calls) and E16's shape: `subprocess.run` with no time limit
(`itl_events.py:51`). After the first observed request the committing process's module search starts with
`engine/python`, ahead of the tools' own folder (`factory_events.py:11`, `job_events.py:19`): 104 module names now
come first, none of which collides with the standard library or the tools today (checked on that tree).

*Failing scenario.* An agent's session runs under `itl run --events`. Each `sync.py commit` it makes now waits for
the worktree's journal: 50 ms while the journal is small, more with every record, two seconds whenever a snapshot
or another recorder holds the lock (E3, E20), and as long as the disk takes when a sync stalls. The writer's own
service would pay the same in `writer_outputs.publish`, inside its preparation scope, if its environment ever
carried the variable.

*Suggested fix.* Leave `commit_writer.py` and `writer_ledger.py` as they were. The event's identity is the source
and the ledger's event ID, so the journal already keeps the first caller and refuses a second: the ledger does not
need to say which insert was first. Record the request from the caller that already hosts an observer
(`sync_commands/writer.py`, E12), with the attempt `request` returns, in a child process with a time limit, or
take it from the ledger afterwards as `import-writer` does and accept that the caller is then unknown.
`writer_projections.py:306` was edited in `ec342dc6382d` to remove the variables from the writer's own renderer:
needed only because the cost tool it starts gained a hook (E29).

### E28 to E30, briefly

- **E28.** `git::file` asks `ls-tree --full-tree` for the literal path (`git.rs:94`), so `--file` names a file
  from the root of the repository wherever the command runs; the README says so ("relative to the repository
  root, even from a subdirectory"). *Reproduced:* a repository with `note.txt` holding `A` and `sub/note.txt`
  holding `B`, each written by a step recorded with `itl run --output note.txt` in its own folder (which takes the
  name from the current folder). In `sub/`, `itl why HEAD --file note.txt` prints `Possible contributions for
  "note.txt"`, the digest of `A`, the root's step and `To confirm → itl link --invocation` for it; `--file
  ./note.txt` is refused. Nothing in the output says which file was read. *Fix:* resolve the name against the
  current folder as `itl run --output` does (`git rev-parse --show-prefix`), or print the path from the root and
  refuse a bare name when the current folder is not the root.
- **E29.** With `ITL_EVENT_CLI` set, `test_costs.py estimate` records a request, then every timing the estimate
  considered, 512 to an `itl events append`, then the result (`cost_events.py:32-47,69-78`). The journal answers
  "unchanged" for a timing it holds, and the tool sends all of them again at the next estimate. *Reproduced* on
  fixtures of N recorded timings, with the cycle 7 binary:

  | Timings | Estimate, no hook | With the hook, first | With the hook, nothing new | Processes |
  |---:|---:|---:|---:|---:|
  | 1,000 | 0.05 s | 0.22 s | 0.15 s | 4 |
  | 4,000 | 0.24 s | 0.79 s | 0.49 to 0.58 s | 10 |
  | 16,000 | 1.25 to 1.56 s | 6.77 s | 3.11 to 3.18 s | 35 |

  Each process verifies the whole journal twice and holds its exclusive lock while it does (E1, E20), so the time
  in them grows with the square: 0.09, 0.23 and 1.9 s. The repository has 5,595 tests and 29 recorded timings
  today; one measurement of everything adds a timing for each test. *Fix:* send what is new (one read of the
  recorded timing IDs, or the list the last `CostsEstimated` names), in groups of the 4,095 the journal accepts,
  and cite the considered timings from the result as one digest of their ordered IDs when none is new.
- **E30.** `cost_events.py:9` puts `engine/python` first on the cost tool's module search, as `factory_events.py:11`
  does in the writer's client (E27) and the plan command (E26). None of the three new observers has a time limit.
  Each records to the journal of the folder the tool runs in and cites the invocation of the launcher's, so a
  session launched in another worktree records nothing: for the estimate, the request itself fails, and with it
  the whole history of that estimate (`test_costs.py:597-603`; E15, by reading). `tests_own` now blanks the
  variables for the tests (`test_costs.py:741`) where `measure` and the writer's renderer remove them (`:669`,
  `writer_projections.py:306`); a blank reads as unset everywhere but in `Group.add` and `record_submission`,
  which keep an empty invocation as an input (`factory_events.py:36`, `writer_events.py:45`), so a test that sets
  the command again under a blanked session records a gap. *Fix:* one helper that reads the three variables,
  treats blank as unset and is the only place that builds the client.

`aeeb79d59b27` (integers outside the signed 64-bit range refused on a direct import) was read and found correct:
the scan runs only on bytes `serde_json` has accepted, skips strings and their escapes, and refuses an integer
token of nineteen or more characters that does not parse as `i64`, which is the Python client's rule. The
demonstration still drives a disposable writer inside its own fixture. Cycle 7 changed no file of the live queue,
the external services or the publication settings.

### E31. A live batch pays one journal append for each reaction, and commits its requests ahead (medium)

`b3eb4b1dbd86`, as `c90ccd56b1cc` left it: `engine/python/itl_events.py:96-155`. `emit_many` commits its batch in
one append, then the `Requested` events of up to 256 reactions in one more (`:123-127,135`), then runs the handlers
one after another and records each outcome with an append of its own (`:151,155`). An append is a process that
verifies the whole journal twice and syncs seven times (E1).

Reproduced on a build of `fd4091db165f`, with one subscription whose handler returns at once:

| Batch | Journal before | No subscription | One subscription | `itl` processes |
|---|---|---:|---:|---:|
| 64 events | empty | 0.05 s | 1.96 s | 66 |
| 256 | empty | 0.04 s | 8.06 s | 258 |
| 1,024 | empty | 0.05 s | 54.3 s | 1,029 |
| 256 | 20,000 events | 0.15 s | 40.9 s | 258 |

That is 30 ms for each reaction on an empty journal and 160 ms behind 20,000 events, and four times the batch
takes nearly seven times as long.

The other half is what a failure leaves. A batch of ten, and another process holding the journal's lock while the
third outcome is recorded, as any reader does for a whole verification (E20): `emit_many` raised `ValueError: itl:
lock acquisition failed because the operation would block` after 2.3 s. The journal held ten `Requested` and two
`Completed`. Of the eight requests with no outcome, one handler had run and seven never started, and nothing
recorded tells them apart; the same batch again added nothing and ran nothing, as the contract says it must. A
`KeyboardInterrupt` in the third handler leaves the same eight. Before this commit a failure left one request in
doubt and the later reactions not requested, which the journal did not show either.

**Fix.** Record outcomes as requests are recorded, in groups of one size: request a group, run its handlers, append
their outcomes together. With groups of sixteen, 1,024 reactions are 129 appends where they are 1,029, and a
failure leaves at most sixteen requests open. That widens what an interruption can leave from one handler that ran
with no outcome to sixteen, which the contract already covers by asking a destination to deduplicate on the request
ID. On a journal error, try the outcome append once more, and raise an error that carries the outcomes not recorded
and the requests not started, so that a caller's reconciliation starts from a list. E1's checkpoint makes each of
these appends cheap and does not change their number.

### E32 and E33, briefly

- **E32, a retained review is held to today's derivation (low, by reading).** `paired_review`
  (`claim_events.py:178-203`) recomputes the pair with `project_review.paired_claims`, landed code, and refuses the
  import unless the review's block equals the result, with one field excused by name: an older review has no
  `stoppedAt` (`:187-188`). The event then takes `stoppedAt` from the recomputation (`:199`) and stores it beside
  `reviewSha256`, so a reader of the event sees a category the pinned review does not state. `reassess` holds each
  claim to `project_assessment.question_result` the same way (`reassessment_events.py:271-284`), and `original`
  holds the plan to `reviewed_plan` (`:55-60`). Being strict keeps an adapter from overstating. The cost is in the
  other direction: the next change to the wording of any of the three functions makes every retained case fail to
  import with `paired review differs from its qualified change plan`, and a case already imported conflict under its
  key, which is the review's digest and the claim (E25's mechanism). Fix: record what the review states under
  the review's key, and the recomputation as its own event that names the code that made it, so that new code adds
  a check and refuses nothing old.
- **E33, three small things (low).**
  - `fd4091db165f` moves a block of `project_assessment.py` into `reviewed_plan` (`:76-98`) for the importer to
    call. Read line by line, `register` does what it did. It is the second landed file of the proof workflow
    edited for an adapter, after the plan command (E26), and the first where the edit is to the rule itself.
  - `flush_scan` sizes a batch with `len(json.dumps(row)) + 2`, "to match the Python client's default JSON array
    encoding" (`writer_events.py:208-210`). One cycle later `c90ccd56b1cc` made the client encode compactly and as
    UTF-8 (`itl_events.py:42-44`), so the estimate is now an upper bound: safe, and the comment is wrong.
  - Exit code 3 marks a refusal that committed nothing, and the client isolates only those (`itl_events.py:67-68,
    153`). `at most 4095 application events per group` (`events.rs:191-193`), an unknown input and a conflicting
    occurrence commit nothing either and exit 2, so a client cannot tell them from a storage failure. No handler
    result reaches the first two today.

Read and found correct in these two cycles: the pick handoffs of `0cc4525b0f4a` (`sessions.rs:127-136,150-155`
index and unwrap only what the projection guarantees: a step without a session is a pick, and a pick's candidates
are invocations, `engine/standard/src/workflow/pick.rs`); the recorded history shown for a pruned commit by
`ca9879052aa0` (`main.rs:302-315`, only for a full ID the journal observed, with a line on standard error); the
literal decoding of `c90ccd56b1cc` (`events.rs:29-71`), which changes nothing a journal already holds, since a
stored payload is the engine's own encoding of a decoded map and cannot repeat a key; and the paged cut of
`7a1717e63c31`, whose second version of `DeliveriesObserved` is read beside the first (`writer_events.py:250-268`).
E4 is taken: a handler that returns anything but an object is recorded as `Failed` with `TypeError`
(`itl_events.py:144-145`). E5 is half taken: the writer import is split across appends and its cut cites pages of
256 (`writer_events.py:202-248`); the Java import is one batch as before. `engine/local` did not change, so E1,
E2, E3 and E20 stand, and `_call` still has no time limit (`itl_events.py:63`, E16). No file of the operational
writer, the live queue, an external service or the publication settings changed in either cycle.

### E34. A resumed projection verifies the whole journal for every page of 32 groups (medium)

`73cb79804225`: `engine/cli/src/events.rs:375-423`, `engine/python/itl_events.py:79-103`. `itl events changes`
returns the application events of the groups after a cursor and up to a head, at most `--groups N` of them, 32
unless told otherwise. It is the read from a boundary that E1's third suggestion asked for, and it opens only the
payloads of its interval, so a projection that resumes no longer fails on an old payload that is gone (E2, for this
reader). What it does not change is the price of asking. Each call is a process that takes the journal's exclusive
lock (E20), verifies and decodes every frame and builds the whole view (`Store::read_with_history`,
`engine/local/src/lib.rs:113-115`) before it selects its interval. `Events.pages` (`itl_events.py:96-103`) makes
that call once for each 32 groups. The seven factory reports read through it whenever `--at HEAD` is given
(`llm-dlc/tools/factory_events.py:455-465`), and the demonstration's `advance` does on every catch-up
(`llm-dlc/tools/event_demo.py:448-453`).

*Reproduced* on a build of `4a7dd17608c0`, whose engine and client are those of `22294cc4030d`. One event of about
240 bytes to a group, as a recorder or an observer writes them; the same rows were read three ways, and one
report was run with and without a revision:

| Groups | One `read()` | `pages(at=HEAD)` | `itl` processes | One `changes` for the whole interval | `factory_events.py turns` | `turns --at HEAD` |
|---:|---:|---:|---:|---:|---:|---:|
| 500 | 0.014 s | 0.08 s | 16 | 0.009 s | 0.06 s | 0.12 s |
| 1,000 | 0.023 s | 0.22 s | 32 | 0.018 s | 0.06 s | 0.26 s |
| 2,000 | 0.036 s | 0.71 s | 63 | 0.026 s | 0.08 s | 0.72 s |
| 4,000 | 0.067 s | 2.39 s | 125 | 0.056 s | 0.12 s | 2.54 s |

Twice the groups take 3.4 times as long by pages. At 4,000 groups the paged read takes 36 times one read, and the
report at a revision 21 times the same report at the head, for the same rows.

*Failing scenario.* A worktree at E1's 200,000 records, written a few events at a time: 50,000 groups are 1,563
pages, each a verification that E1's benchmark puts at half a second, so about 13 minutes for `claims --at HEAD`
where the report at the head takes one read. That is an estimate from the two measurements, not a run. For those
minutes the reader takes the exclusive lock 1,563 times, each for a whole verification, and any one of those
requests can lose the two-second wait to another reader or to the recorder and end the traversal with `lock
acquisition failed` (E20). A page is bounded by groups and by nothing else, so the same default is also 32 batches
of up to 8 MiB as one JSON document, in memory in Rust and again in Python.

*Suggested fix.* One verification for a traversal, not one for a page.
1. A reader that wants the whole interval makes one call. The same rows came back from
   `changes(at=head, groups=10**9)` in 0.056 s at 4,000 groups. Every group up to `--at` as the default, with
   `--groups` as the bound a caller asks for, gives that without a large number in `factory_events.py`.
2. A reader that wants bounded pages gets them from one process: a form of `changes` that verifies once, lets go
   of the lock after the copy and writes one JSON line for each page, which `Events.pages` reads as they come. Bound a
   page by bytes or rows as well as by groups.
3. E1's checkpoint then makes a resumed read cost what is new, which is what a cursor is for.

### E35 and E36, briefly

- **E35, writer progress checks every recorded scan on every read (low, reproduced).** `526ef5841cc9`,
  `llm-dlc/tools/writer_events.py:339-370`. So that an older scan imported later cannot hide newer work, `_scan`
  no longer takes the last `DeliveriesObserved`: it decodes every one the journal holds (`:352-353`), and for each
  one `_contents` derives the key of each page again from the page's content (`:250-266`) and builds the sets of
  its deliveries. Pages are shared between scans (a scan one event later adds three rows to the journal), and each
  is hashed again for every scan that cites it. With 4,000 events and 12,000 deliveries, each scan one event later
  than the one before:

  | Scans in the journal | `progress(rows)` | The last scan alone (`cut=`) |
  |---:|---:|---:|
  | 1 | 21 ms | 20 ms |
  | 8 | 138 ms | 19 ms |
  | 32 | 497 ms | 21 ms |
  | 64 | 1,031 ms | 18 ms |

  That is 16 ms for each recorded scan, on every `sync.py writer status --history` and, where the live consumer
  is installed, on every new cut after a full read of the journal (`refresh`, `:520-525`), so a progress file
  kept current through N scans costs N²/2 of them. The rule itself was read against the ledger and holds:
  `writer_ledger.py` inserts deliveries, deletes none, and returns to `pending` only from `retry`, `blocked`,
  `waiting` and `leased` (`:314-331`), so the scans of one writer only grow, and a history `_scan` refuses is
  one that mixes two writers, or a filtered export, under one name. Fix: check a page once for each call, by its
  ID, and keep its three sets; a scan's rank and its coverage then come from its page IDs. For the 64 scans above
  that is 79 distinct pages where 1,024 are hashed now.
- **E36, three small things (low).**
  - *Six shapes where there were three.* E25's reconciliation in `JavaGroup.flush` tolerated three differences
    between the inputs an event was recorded with and the inputs today's importer gives it. `be4b7998a7c6` and
    `22294cc4030d` add three (`claim_events.py:27-50`): a `WorkerOutput` that now cites its reused measurement, a
    `ClaimReviewed` withheld at admission that now cites one decision, and a `ClaimReviewed` that now cites its
    selectors. Each is still reached through the words `conflicting occurrence` and a read of the whole history,
    and each keeps the old inputs. The readers find all three new events by key, not by input
    (`claim_events.py` `reviewed` and `claims`, `attempt_events.py` `population_view`), because in a journal
    written before they are not inputs. So the input added to the existing event is the redundant half: it is what
    makes the occurrence conflict, and no reader needs it. Fix: leave an existing event's inputs alone and let
    the key join the new event to it, which removes these three shapes; where an event's inputs must change,
    give it a new version, which the journal has a field for.
  - *The writer's command file, again.* `--cut` is a new flag of `sync.py writer status`
    (`llm-dlc/tools/sync_commands/writer.py:205`). It is read inside the `--history` branch, which returns before
    the writer is opened (`:259-270`); ordinary `status` does what it did, with one new refusal, `--cut requires
    --history`.
  - *The history reader loads the exporter.* `progress` ends by importing one function from
    `viewer_export.ledger_reader` (`writer_events.py:402`), and the package's `__init__` imports the rest: twelve
    modules, `sqlite3` among them, 34 ms, and a read of `llm-dlc/site/policy.json` when it is imported.
    ARCHITECTURE.md says this reader "skips authority discovery and SQLite". It opens no database; it does load
    the module, and it fails in a tree that has the tools and not the site folder, which is how this was found.
    The line is older than this cycle (`:372` at `fd4091db165f`). Fix: keep `coalesce_ledger_events` in a module
    that imports nothing of the exporter.

Read and found correct in cycle 10: the session references of `968720a627a1` (`events.rs:284-306`,
`sessions.rs:197-199`: a reference to a session is counted and shown at the session, no invocation is credited
with it, and `--from SESSION` follows results forward only, since a session is not an event); the cursor of
`73cb79804225` (`events.rs:399-408`: both boundaries are looked up among the verified groups of this journal, so
an event ID, a head of another worktree and a reversed pair are refused; a page ends on a group boundary and
always advances by one group at least, so `pages` ends and never splits an append; the lock is let go before the
page is written, `:420-421`; `attachments_in` cuts the view's list of extensions by offset, which the projection
keeps in order, `engine/local/src/payload.rs:59-70`); the word count of `4a7dd17608c0`, which now hashes the bytes
it read and finds its own outcome by identity; and, by reading only, the four new Java events of `be4b7998a7c6`
and `22294cc4030d` (`AttemptRetained`, `MeasurementReused`, `AdmissionWithheld`, `SelectorsChecked` in
`llm-dlc/tools/attempt_events.py`), each added beside what was recorded and each refused unless the retained
bytes agree with the collector's. `engine/local` gained two constructors that keep the verified history and one
bounded iterator, and nothing else: E1 and E3 stand, E2 stands for every reader but `events changes`, E20 has one
more caller, and E31's `emit_many` is the same code 26 lines further down (`itl_events.py:122-181`). No file of
the live queue, an external service or the publication settings changed in cycle 10; the one file of the
operational writer that did is the command file above, in its history branch.

### E37. The discovery observer sends the whole journal on every command (medium)

`192aaf3bf580`: `llm-dlc/tools/discovery_events.py`, `llm-dlc/tools/merge_discovery.py:597-613`. With
`ITL_EVENT_CLI` set, every writing command of `merge_discovery.py` (`enroll`, `poll`, `poll-due`, `reconcile`,
`restore`, the operator's four) copies the journal of each repository it touched while it holds discovery's lock
(`:606`), lets the lock go, and hands each copy to `discovery_events.record` before it prints its answer
(`:607-614`). `record` calls `snapshot` (`discovery_events.py:10-84`), which checks and adds **every** event the
enrollment has had since it began, then one `DiscoveryObserved` whose inputs are all of them in order (`:82-84`),
and flushes the lot as one group (`:110`). The engine drops the events it already has, so what each command adds
is its new events and a cut as long as the journal. Three things follow, and they are E29's resend, E5's one batch
and E5's cut that cites everything, in a third importer, one cycle after the writer's importer was given pages.

*Reproduced* on a build of `3fe8c6733784`: one enrolled repository, a replayed provider answer with no closed pull
request, one `poll` every 15 minutes of source time (the default cadence), each a process with `ITL_EVENT_CLI` set:

| Recorded polls | Event journal | Events in it | Inputs cited by its cuts | One recorded poll | One `itl events --json` |
|---:|---:|---:|---:|---:|---:|
| 50 | 0.22 MB | 152 | 2,601 | 0.12 s | 0.01 s |
| 100 | 0.62 MB | 302 | 10,201 | 0.13 s | 0.01 s |
| 200 | 1.94 MB | 602 | 40,401 | 0.18 s | 0.03 s |
| 400 | 6.67 MB | 1,202 | 160,801 | 0.18 s | 0.05 s |
| 800 | 24.54 MB | 2,402 | 641,601 | 0.30 s | 0.19 s |

A poll writes two discovery events, and the same poll without the observer takes 0.12 s. The cuts cite
(polls + 1)² inputs, 38 bytes each, and they are the journal: 2,402 events take 24.5 MB, and a poll at that
length adds about 60 KB for its 1,601 inputs. At 800 polls `status --history` answers in 0.37 to 0.40 s where
the command's own `status` takes 0.10 s, and its largest process holds 131 MB, since it decodes every cut (`Events.read`, then a comparison of each cut with the
longest as a prefix, `discovery_events.py:116-123`). It gives the same `rosterDigest` as the command, so what the
adapter records is right; the finding is what it costs and where it stops.

Where it stops was run too. A discovery journal grown without the observer, then one recorded `poll`:

| Discovery events | The recorded command | Event journal afterwards |
|---:|---|---|
| 4,095 | exit 0 in 0.22 s, `discovery saved but ITL recording failed (ValueError). Recover with export and factory_events.py import-discovery.` | no events |
| 4,099 | the same | no events |
| 4,103 | the same | no events |

And the recovery the warning names, on exports of that journal cut at four lengths:

| Exported events | `factory_events.py import-discovery` |
|---:|---|
| 4,103 | exit 1, a traceback ending `ValueError: itl: at most 4095 application events per group` |
| 4,095 | the same |
| 4,094 | the same |
| 4,093 | exit 0, `4095 new observations` |

`engine/cli/src/events.rs:191-193` refuses a group of 4,095 events or more. A live command's group is the journal
and its cut, so 4,094 discovery events are the last that record (4,093 under `itl run --events`, which adds
`DiscoveryChecked`); the import adds `DiscoveryExportChecked` and stops one earlier, and its `flush` is outside
the `try` that turns a bad export into a message (`factory_events.py:524-528`).

*Failing scenario.* A repository enrolled at the default cadence of 900 s makes 96 polls a day, two events each.
On day 22 its journal passes 4,094 events. From then on every discovery command of that repository prints the
warning and records nothing, `import-discovery` ends in a traceback, and no later command can catch up, because
each one sends the whole journal again. `status --history` goes on answering from the last cut that fitted, with
nothing in its answer to say that the cut is days old. A repository with merges gets there sooner (each
observation and each reconcile adds events), and one whose observer is switched on after three weeks of use
never records at all, which is the first table. Before that day the one journal the worktree's other recorders
and readers share has grown to about 160 MB for this repository alone, by the proportion above (4.19 million
cited inputs; not run), and E1 and E20 charge every one of them for it. The documentation says "each scan must
fit one append" (`llm-dlc/factory-events.md`); it does not say that a scan is the enrollment's whole life, so
that time alone exhausts it, or that the recovery has the same limit. No discovery state exists at the default
path on this machine today, so nothing here is near it yet.

Two lesser things in the same lines. The recording runs between the saved work and the printed answer with no
time limit (`itl_events.py:62-64`), as in E16 and E27: a journal held by a snapshot (E3) or a long verification
(E20) delays the answer of `poll-due`, whose caller is a timer. And `status --history` takes `itl` from `PATH`
unless told (`merge_discovery.py:532`), where recording insists on an absolute path (`discovery_events.py:101-103`);
E12 is the same default.

*Suggested fix.* Send what is new, in groups that fit, under a cut that names its predecessor.
1. A cut's key is the digest of its order, so the adapter can find the longest recorded cut that is a prefix of
   the journal it holds, check the prefix by that digest alone, and add only the events after it.
2. A new cut cites the cut before it and the new events, not the whole order. `status` then walks the chain,
   which is linear, and the prefix test of `:122` becomes the chain itself. The journal grows by the events and
   one short cut a command.
3. Flush in groups under the limit, as `writer_events` has done since cycle 8, so a first import of a long
   journal, and `import-discovery`, work at any length; and catch the client's refusal in `import-discovery`.
4. Give `record` a time limit, or leave the recording to a consumer that reads the discovery journal after the
   command has answered.

### E38 and E39, briefly

- **E38, one named step and every earlier binary stops reading the store (low, reproduced).** `3fe8c6733784`
  adds `InputNames` and `OutputName` to `Detail` (`engine/cli/src/sessions.rs:17-24`), written as attachments by
  `itl run --file-names` (`capture.rs:155-160,198`). `Details::read` decodes every detail of the store into that
  enum before any session is shown (`sessions.rs:46-60`), and an enum decoded by name has no variant for a name it
  does not know. With the binary of cycle 10 on a store written by the binary of cycle 11: before the named step,
  `sessions` and `show` exit 0; after one `itl run --file-names --output out.txt -- true`, the older binary's
  `sessions`, `show`, `why`, `log` and `replay` all exit 2 with ``itl: unknown variant `OutputName`, expected one
  of `Label`, `Link`, `Withdraw` at line 1 column 13``, and its `events` still exits 0. The new binary reads
  everything. A detail cannot be taken back, so the store stays closed to the older binary. The README says so in
  part ("Older session readers can reject the new detail types", `engine/cli/README.md:62-63`): `log` and `replay`
  are not session readers and fail too, and the sentence does not say that one opted-in step decides it for the
  whole store, or that a private snapshot carries it to whoever restores it. The older binaries cannot be mended;
  today's can be, for the next optional detail. Fix: decode a detail as the known enum or else as any JSON value
  (an untagged pair of the two), and pass over the second, so that a reader shows what it understands; then say
  in the README which commands of an earlier installation stop, and that there is no way back for a store.

- **E39, a Codex turn is imported whole, once, and paid for by every later command (low, reproduced).**
  `4cb486310ae5`: `itl events import-codex INVOCATION` reads one `codex exec --json` stream and records a
  `TurnImported` event and a `ToolStarted` or `ToolFinished` for each tool item, as one group
  (`engine/cli/src/events/codex.rs`). It keeps categories, statuses, exit codes, line numbers and a digest of the
  bytes, and nothing of the text, and its limits are in the README (`:136-141`). On a build of `2b4859732ddf`:

  | Stream | `import-codex` | Events afterwards |
  |---|---|---:|
  | 2,047 tool calls, 0.68 MB | exit 0, `4095 new events` | 4,095 |
  | 2,048 tool calls | exit 2, `at most 4094 Codex tool observations per turn` | 4,095 |
  | 1,000 tool calls with 40 KB of output each, 40 MB | exit 2, `Codex stream exceeds 32 MiB` | refused before the journal is opened |
  | The first 31 lines of an 83-line turn | exit 0, `30 new events` | 30 |
  | Then all 83 lines | exit 2, `conflicting occurrence ID` | 30 |

  Three consequences. A long turn is not recorded at all: the limit is the group's (`codex.rs:67-69`, E5), a start
  and a finish are two observations, and a client's stream carries every command's output, so a long
  `codex exec` can reach either limit, and then the turn has no event, not even its digest and outcome. An import is
  final (`:36-38`): a stream read while it was being written, or cut by a closed pipe, stays in `itl show` as
  `outcome unknown` with the calls it had, and the whole stream is refused with a message that names an ID and
  not the cause. And the volume is new: 500 calls are 1,001 events and 0.6 MB of journal, which every command
  verifies from then on (E1), and `itl show` decodes every one of them whichever session it shows (E8, with a
  turn reader now in the same pass, `events.rs:317-322`):

  | Imported turns of 500 calls | Journal | `itl show` | `itl sessions` | `itl run -- true` | `events lookup` of nothing |
  |---:|---:|---:|---:|---:|---:|
  | 0 | under 0.01 MB | 2 ms | 2 ms | 84 ms | 2 ms |
  | 1 | 0.60 MB | 11 ms | 5 ms | 89 ms | 5 ms |
  | 4 | 2.40 MB | 33 ms | 12 ms | 128 ms | 13 ms |
  | 16 | 9.58 MB | 123 ms | 45 ms | 241 ms | 43 ms |
  | 64 | 38.25 MB | 514 ms | 175 ms | 721 ms | 179 ms |

  After 64 such turns every recorded step costs 0.7 s where it cost 0.08, and each turn more adds 10 ms to it.
  Nothing here is wrong in what it records. Fix: let a turn span groups, as the writer's import does since cycle
  8, under the one `TurnImported` that carries the digest; record that event with its outcome even when the tool
  list is refused; give a second import of other bytes a version or a successor instead of a conflict, and a
  message that says the invocation already has a turn; and count this import among the reasons for E1's
  checkpoint, since its events grow with tool calls and not with steps.

Read and found correct in cycle 11: `events inspect ID` of `724969c713ad` (`engine/cli/src/events.rs`, with
`Events.inspect` in the client) opens the payload of the one event asked for, so it answers where an old payload
of another event is gone (E2), and escapes control characters in the data it prints; `itl show` now names the
first three events that cite the session and each of its invocations, from the same pass over every event of the
journal that it made before (`uses`, E8). The discovery adapter refuses a journal whose identities, supersession chain or read pairs
do not hold together (`discovery_events.py:19-79`), keeps titles, operator reasons and provider error text out of
the journal as its page says, and reproduced the command's roster digest at 800 polls. In `3fe8c6733784` a name is
a base name, saved only for a file whose fingerprint was taken, one slot for each matched input in the order
declared, and `--file-names` given twice is refused. E1, E3 and E20 stand: nothing in `engine/local` changed in
cycle 11. On the boundary: `merge_discovery.py` is the reader of an external service and the source of the
admission gate, and it now hosts an observer, as the writer (E27), the queue (E10), the client (E17) and the plan
command (E26) do. It is opt-in by `ITL_EVENT_CLI`, runs after discovery's lock is let go, and a failure in it
costs the command a line on standard error, not its exit code or its saved work; a delay is not bounded (above).
`status --history` returns before the state folder is opened (`:548-555`), and the other commands do what they
did when the variable is unset.

Read and found correct in cycle 12: the importer drains its input before it takes the writer's lock and drains
the rest of an oversized one, so a producer piped from `itl run` is never left blocked (`codex.rs:110-120`); no
error it prints carries a value or a parser message from the stream (`:51-53`); an item ID that is opened twice
while pending is paired with nothing for the rest of the turn (`:76-87`); it refuses an invocation the worktree
did not record or whose process did not launch (`events.rs:203-210`); and `itl show` labels the turn `declared
import`, apart from the factory adapter's own, and takes `--tools` after the six forms of `sessions` and `show`
it took before; the rest are refused as before, now with the forms named. `itl events lookup` (`events.rs:459-498`)
answers for up to 4,096 IDs from one verified head, opens only the packs of the events it returns, leaves an ID
that is not there out of the answer and refuses one that names an observation; `Events.reaction`
(`itl_events.py:97-117`) derives the request and outcome IDs as `subscribe` does and checks source, key, kind,
version, inputs and handler before it believes either, and `word_count.py` and the demonstration now use it. One
adapter moved onto it: `intake_events.py:145` asks for the one admission it needs where it read the whole
history, which takes one more reader out of E2. E1 and E20 stand for `lookup` as for every read: the last column
above is a lookup of no ID at all. No file of the operational writer, the live queue, an external service or the
publication settings changed in cycle 12.

### E40. The loop starts a Codex turn through a command that starts nothing when it cannot record (medium)

`ba945700bd15`. With `ITL_EVENT_LEGS` set to an `itl` binary, `single_run.py` records the controller's launch in
the agent worktree's journal before the loop starts (`:978-988`) and hands the loop the binary and the binding
(`:1028-1029`). `feature-loop.sh` then puts `itl run --events --label "Codex cycle" --` in front of every Codex
text turn, the summary included (`:510-514`). Under `--events`, `itl run` records the start before it launches, and
when that fails it launches nothing and exits 2 with `skipped launch for --events (…)` (`capture.rs:272-274`);
without the flag the same failure is `capture gap (…), continuing without recording` (`:275`). The page says as
much: "This requires a durable invocation start before dispatch" (`llm-dlc/factory-events.md:138-139`). What it
does not say is what the loop makes of it. The turn's stream is empty, `turn_failure` answers "the client left no
result (it was cut off, or it died)" (`feature-loop.sh:556-586`), and the loop notes that the turn of the cycle did
not end well and exits 1, for a person (`:965-997`).

*Reproduced* on a build of `863654a6af25`, with the loop's own command around a stand-in for the client
(`sh -c 'echo turn ran; exit 7'`):

| The journal of the worktree | The turn's command |
|---|---|
| in order | exit 7 after 0.13 s, `turn ran` |
| its folder's lock held 1 s by another process | exit 7 after 1.10 s, `turn ran` |
| the lock held 5 s | exit 2 after 2.01 s, nothing run: `itl: skipped launch for --events (lock acquisition failed because the operation would block)` |
| its head file cut short | exit 2, nothing run: `itl: skipped launch for --events (EOF while parsing a list at line 1 column 107)` |
| one payload file gone | exit 7, `turn ran`: the recorder opens no payload, so E2 does not reach it |

*Failing scenario.* A run of many hours with the observation on. The agent worktree's journal is the one that
the agent's job submissions, its client's recorder, the controller and every view the agent opens all use, and
each of them holds the folder's exclusive lock for a whole verification (E20), a snapshot for longer (E3). A cycle
ends, the watcher continues the run, and the next turn's command asks for the lock while a snapshot of the store
is being taken or behind the readers of E20's table: two seconds later it exits 2 without having started the
client. The loop writes `Stopped …: the turn of cycle N did not end well: the client left no result (it was cut
off, or it died); session S needs attention.` and ends. Nothing was wrong with the session, the client or the
writer; a record that was to watch the run has stopped it. The same holds for any other reason a start cannot be
written, a full disk or a damaged head file among them.

The observer in the controller is isolated: a failure there prints `ITL controller observation unavailable,
continuing run` and the loop runs unwrapped (`single_run.py:986-988`), and the exit's is isolated too (`:994-997`).
It is the one in the loop that is not, and it is new in kind: the observers of E10, E17, E26, E27 and E37 cost
their host a line on standard error. A lesser cost in the same lines: each turn now waits for two more appends
than E16 counted, the start before the client and the end before the loop reads the status. On the journal of
E39's last row (64,064 events) `itl run --events -- true` takes 0.8 s.

The wrapped path has no test in the commit (`test_feature_loop.py` names neither variable); the results page
says it was exercised by hand in a disposable checkout. Signals are in order: the compaction watch ends a turn by
its process tree (`loop-common.sh:84-110`), and `itl run` waits with the signals blocked and passes a child's
signal on as its own (`harness.rs:39-56`, `capture.rs:299-311`).

*Suggested fix.* The loop's turn is not a step whose cause must be durable before it may run, which is what
`--once` and `--context-from` protect; it is a turn that will run anyway and is better recorded than not.
1. Give `itl run --events` a form that launches when the start cannot be written, with the gap on standard error
   and no `ITL_EVENT_INVOCATION` for the child (so the client's recorder stands down, as it already does without
   one), and have the loop use that form.
2. Or keep the refusal and have the loop treat it: exit 2 with an empty stream and `skipped launch` on standard
   error is the wrapper's, not the client's, and the turn can be started once more without the wrapper.
3. Say in `llm-dlc/factory-events.md` what a skipped launch does to a run, whichever is chosen, and add the
   wrapped turn to `test_feature_loop.py` with a stand-in `itl` that refuses.

### E41, briefly

- **E41, a listing keeps the decoded history for a link few events need (low, measured).** `863654a6af25` lets an
  application event cite an `itl pick` decision, and `itl events`, `events inspect` and `replay` then print the
  selected invocation beside it. To know the winner they take the verified history from the store
  (`read_with_history`, `events.rs:611-615`, `main.rs:234-235,255-256`) and keep it in `Links` until the first
  cited pick, where the whole workflow is projected from it once (`events.rs:314-324`), or until the listing ends
  when no event cites a pick. `--json` drops it at once (`:615`). On the journal of E39's last row, where no event
  cites a pick, the text of `itl events` prints the same 10.8 MB and its largest process holds 45 MB where the
  cycle 12 binary held 36; `--json` holds 47 MB with both. The price is small today and it is paid by every text
  listing for a link few will print. Fix: decide before the listing whether any event in range cites a decision
  (the view answers that by ID), and drop the history when none does; when one does, the projection is the same
  one `itl show` now gets from the same history.

Read and found correct in cycle 13: `run_events.record` (`llm-dlc/tools/run_events.py:21-71`) opens the writer's
ledger read-only, takes the three or four rows of one launch by their primary keys, and refuses unless they are
there in order and the run's own state names the same launch, generation, queue entry and parent; it records the
binding once, and a second call returns the same binding with the inputs it had (`:57-63`). `legs` joins a turn to
a launch only through the binding the turn cites, and refuses a turn whose run, session or phase differ
(`:146-154`); a session reused under a second reservation is refused a binding whose exit is already recorded
(`client_events.py:33-47`). `writer_events.observe_records` is `snapshot` without its cut, so the targeted read
shares the scan's identities and moves no delivery progress. With `ITL_EVENT_LEGS` set the controller removes
every `ITL_EVENT_` variable from the loop's environment (`single_run.py:1023-1027`), so a watcher's own journal is
not the agent's. In `863654a6af25`, `Pick::is_decision` reads the topic alone and the winner comes from the
replayed group, never from the extension's cause, which is the first candidate (`events.rs:306-307`); an event
that names a pick and one of its candidates counts once for each (`:355-360`); a pick with no winner prints `no
selection` and belongs to no session. `itl show` now takes the workflow from the history the store verified and
no longer verifies the journal a second time, which is E8's first half for that command; `itl why` still does
(`sessions.rs:298`). On the boundary: the run controller (`single_run.py`) and the loop script every run uses
(`feature-loop.sh`) are edited in this cycle. Both changes are opt-in by `ITL_EVENT_LEGS`, and with it unset the
loop's command for a turn is the one before (`wrapper` is empty) and the controller calls the loop as it did. The
operational writer is read (its ledger, read-only) and not driven; no file of the queue, an external service or
the publication settings changed. `engine/standard/src/workflow/pick.rs`, which an earlier refactor of this run
changed by two lines, is now also the events run's: the two changes are in different places and merge without a
conflict (tried with `git merge-file` on the three versions), and this run leaves the file alone from here.

### E42, briefly

- **E42, three views stop at one row (low, reproduced).** `a93bee969987` has `factory_events.py turns`, `legs`
  and `jobs` share one join (`job_activity`, `llm-dlc/tools/factory_events.py:396-423`): each of the three now runs
  both projections, `client_events.turns` and `job_events.progress`, over every row, and one `try` around the pair
  turns a `KeyError`, `TypeError`, `ValueError` or `AttributeError` of either into `inconsistent client or job
  observations` (`:528-532`). E13's row therefore stops three views where it stopped one, and the message names
  neither the row nor the stream it was in. *Reproduced* with the tools of both cycles on one journal: a turn's
  selection, a direct submission that cites it and its resolution, then one row of kind `JobResolved` under
  `jobs/direct` with nothing returned. With cycle 13's tools `turns` and `legs` print what they printed before it
  and `jobs` ends in `KeyError: 'returned'`; with cycle 14's all three exit 2 with that sentence and print
  nothing. The other way round, one `ToolStarted` under `agent-client/codex` without an `attempt`: cycle 13's
  `jobs` prints as before and its `turns` and `legs` end in `KeyError: 'attempt'`; cycle 14's three exit 2. Both
  projections index `data[...]` on rows that any program may append under those source names
  (`jobs/job_events.py:194-212`, `llm-dlc/tools/client_events.py:162`), so the join made the reach of each
  projection's strictness the other's as well. *Fix:* as for E13, a projection passes over a row it cannot read
  and reports it as a gap with its ID, so a view prints what it can and says what it left out. Short of that,
  `turns` and `legs` can print their turns without jobs when the job projection refuses, `jobs` its requests
  without linked turns when the turn projection does, and the message can carry the exception's text and the row.
  *Cycle 15 widens it.* To follow a pinned result to its producer, `progress` no longer passes over the rows of
  other jobs when one job is asked for (`jobs/job_events.py:251-258,279-321` at `20ccd315586c`), and the new
  join indexes by job and receipt with no allowance for a row it cannot place (`jobs/job_input_events.py:127,
  136,149`). *Reproduced* with the tools of cycles 14 and 15: two jobs, each submitted once, then one receipt row
  of the second whose key is not its receipt's digest. `jobs one` prints the first job with cycle 14's tools and
  exits 2 with cycle 15's, with the same sentence.

#### Read and found correct in cycle 14, and the merge with this run's line

**The queue's program.** `a93bee969987` changes ten lines of `jobs/pipeline.py`, all in the observation hook and
its two callers. `observe_submission` still returns at once when `ITL_EVENT_CLI` is unset (`:6323-6324`); what
the callers now pass are values they already hold (`old` inside the reuse branch, and `followed`, which is `False`
before the batch branch); and `batch.Problem` joins the errors that end in an `observation gap` line, where it
used to end a submission whose file was already written (`:6329`). With the variable unset a submission does
what it did. `capacity_versions.py` adds the new program's signature to the ones its review reads as the same
admission and clocks, which is the events run vouching for its own edit, as it did for the first observer; the
ten lines bear it out. Nothing of the operational writer, an external service or the publication settings
changed, and no new hook was added.

**Who asked for a reused job.** `direct` now records the requester's own run in `JobSubmitted` and the stored
file's in `storedRun`, and takes the specification digest from the file on disk, the only bytes a receipt can
match (`jobs/job_events.py:44-53`). A reuse that the earlier observer recorded is read as "requester unknown,
written by that run", no longer as a request by the run that wrote the file (`:213-217`). A direct retry of a
batch row is matched by its own specification and not by the row (`:257-259`), so two retries of one row with the
same work do not share a receipt. A turn lists a job only when the submission cites its selection, its supplied
context or its thread binding; a shared session or wrapper ID links nothing.

**A view at a revision.** `History::into_revision` (`engine/src/journal.rs:314-322`) takes a verified whole
history, finds the group whose head is the revision, drops the groups after it and rebuilds the owner from the
prefix. The store verifies the whole file against the physical tip first and selects afterwards
(`engine/local/src/lib.rs:218-240`), so a read at a revision is never a read of an unverified prefix, and the
view, the count and the attachment index all come from the selected history. Nothing is written. Run on a build of
`7140d130bfa6`:

- A revision the journal does not have is refused before anything is printed: a prefix of a head, a head in
  capitals, 64 `f`, a commit ID in its place, and any revision asked of an empty history (`unknown journal
  revision`, `unknown revision in empty history`). The revision echoed into the printed commands is therefore
  always a head the journal has.
- In ten views at the first of four heads (`sessions`, `show 1`, `show --tools`, `events`, `why COMMIT`, live and
  from a snapshot), every printed `itl` command carries the revision, and the snapshot's folder where there is one.
- Of 26 argument forms run with the cycle 13 and the cycle 14 build, every form the earlier build accepted prints
  the same bytes with the later one. `--offline` is now also taken before other words (`show --offline DIR 1`), and a second one is
  refused by name where it was a usage line.
- On the journal of E39's last row (64,064 events), best of five:

  | Command | At the head | At the head, by its revision | At the first group |
  |---|---:|---:|---:|
  | `itl events --json` | 360 ms, 46.8 MB | 355 ms, 46.9 MB | 137 ms, 16.2 MB |
  | `itl events` | 342 ms, 44.5 MB | 342 ms, 44.6 MB | 135 ms, 16.4 MB |
  | `itl sessions` | 160 ms, 31.3 MB | 159 ms, 31.3 MB | 139 ms, 16.2 MB |

  A read at a revision costs one verification of the whole file, as its pages say, and holds no more than the
  selected part once the tail is dropped. It is one read however old the revision, so nothing here grows as E34
  does; the factory reports at a revision now make this one read where they read page by page
  (`llm-dlc/tools/factory_events.py:513-517`), which takes E34's square away from them. `pages` is as it was, for
  a caller that must bound its memory.

**The merge with this run's line.** `7140d130bfa6` (committed 06:18:45 UTC) edits `engine/src/journal.rs` (13
lines added), `engine/tests/event_engine.rs` (12) and `engine/README.md` (1). This run's refactor
[above](#a-rule-reads-its-own-inputs) changed the same three files and was committed in the same minute
(06:19:10), from a list of the events run's files taken when cycle 13 was its last. Neither workspace was touched
to find out what that means: the two tips were merged in a scratch object folder (`git merge-tree`). All five
source files that both lines now change (those three, `ARCHITECTURE.md` and `engine/standard/src/workflow/pick.rs`)
merge without a conflict; the two conflicts are `lib/tests/costs.json`, which is generated, and one trace
manifest, which the landing writes. The merged `engine` builds with `--locked` and passes its tests: 260 in 12
suites (`event_engine` 161, `consequences` 45, `adoption` 29 with the events run's additions, `observations` 8). With
the merged build the commands of the table above print the same bytes and take 284, 259 and 97 ms at the head
where cycle 14's own build takes 360, 342 and 160, and 80 to 81 ms at the first group where it takes 135 to 139: the reader of
the refactor serves the events run's new reads as it serves the old. The three files are the events run's from
here, and this run leaves them alone.

### E43. The runner writes a field into every such receipt, with no switch (low, a boundary)

The brief: "Keep the existing operational writer, live queue, external services and publication settings
untouched." Every earlier change to the queue's program sits in `observe_submission`, which returns at once unless
`ITL_EVENT_CLI` is set (E10, and cycle 14's ten lines). `20ccd315586c` adds one statement to `Runner.prepare`, the
step every job passes before its first command: once `result_inputs.export` has returned,
`result["runnerRoles"]["preparation"]["resultInputsExported"] = True` (`jobs/pipeline.py:2587-2592`). No variable
guards it. From the first runner started on this line, the receipt of every job that names `resultInputs` carries
the field, in the immutable `result.json` the collector publishes and in the attempt's own record, whether or not
anything records events.

Read, not run (it needs a runner at work), and by reading nothing fails:

- The role record is made before `prepare` is called and is the same object the result holds (`:2375-2380`,
  `:2414`), so the statement cannot raise in the runner.
- The receipt schema leaves `runnerRoles` open (`jobs/schema/result.schema.json`), so collection accepts the
  receipt, and so does a checkout whose tools are older.
- A receipt without the field is read as "export unknown", never as "not exported"
  (`jobs/job_input_events.py:48-50`), which is right for every receipt made before and for a runner that was not
  restarted.

What does change: `Runner.prepare` now needs its caller's result to hold `runnerRoles.preparation`, and the one
other caller, the writer-staging test, passed `{}` and was edited to pass one (`test_writer_staging.py:40-44`); the
queue's durable record gains a field whose reader is an observer; and the capacity review's list of programs it
reads as "the same admission and clocks" gains this program's signature in the same commit
(`capacity_versions.py:191-192`), for the third time on the word of the run that made the edit. Its comment, no
admission or clock changes, is true of the diff.

The field is not redundant. A preparation that completed, or a first step that started, implies the export
returned; but a preparation that stops for a missing requirement, or fails while linking, ends between the export
and the next stage the runner names (`:2593-2604`), and there the receipt says the same with and without the
export having happened. *Fix, and it is a person's choice:* accept the statement as a deliberate exception to the
brief's sentence, in the events run's own results where ARCHITECTURE.md already calls the field the runner's; or
keep the runner as it was and have the observer report the export as known only where the receipt already proves
it, leaving those two cases unknown.

#### Read and found correct in cycle 15

`job_input_events.selected` copies a pin's job, canonical commit and receipt digest and leaves out the staged
review a pin may carry, at submission and at collection alike (`jobs/job_input_events.py:21-30`); the job schema
already holds a pin to those three patterns. `observations` adds its facts beside the original `JobCollected`,
under keys of their own that cite it, so a journal recorded before this cycle gains them on the next import and
changes nothing it had (`:40-62`); the bundles it records are the runner's own rows, one for each readiness need in
the order the job names them, which is how `lay_readiness` lays them (`jobs/pipeline.py:2656-2706`). A resolver
that reported no verdict for an operation is matched to a consumer only through `ReadinessReceiptChecked`, which
an explicit `import-job` writes after hashing the step's output against the digest the collector pinned and
reading in it the same key, a ready state and no other resolver (`:96-113`); the view prints the resolver's own
verdict and the checked output as two lines, so the bundles of the retained history that rest on a checked
output (25 of 782 by the events run's count) are told apart from those the resolver reported. A retry that added a source pin under an unchanged
batch registration is accepted only by the explicit import, from both job files and their adjacent entries in the
batch's history, and its receipt is then kept out of matching by batch row (`jobs/job_events.py:90-134,158-160`);
the live collector passes no root and refuses it as before (`:184`). A link from a consumer to a producer is made
from the pin or from resolver job, operation and bundle digest together, never from a scheduling prerequisite
alone. No hook was added: the submission and collection observers are the opt-in ones of earlier cycles, and the
import is a command a person runs. The operational writer, external services and publication settings are not
touched; the queue's program is, by the one statement of E43.

### E44 and E45, briefly

- **E44, an observation that stops takes its unwritten tools with it (low, reproduced).** The client recorder
  keeps a turn's tool rows in memory and writes them at 128 rows or with the result
  (`llm-dlc/tools/client_events.py:153-154`). `5ffd5976025d` has the agy recorder stop when a conversation ID
  disagrees with the one it holds: `check_conversation` raises (`:90-97`), the adapter's `observe` drops the
  recording (`llm-dlc/tools/agent_client.py:781-788`), and the rows not yet written are gone with it. The
  disagreement the commit was written for arrives last, in the result (`llm-dlc/tools/agy_client.py:372`). Run
  through `agent_client.py` under `itl run --events`, with a script that prints a stream in the provider's place:
  an init, N commands each with its start and its finish, and a result that names another conversation. The
  client's own result is `success` and its exit 0 every time, as the commit intends. The journal holds a bound
  turn with no result and, for N = 60, no tool; for N = 70, 64 tools; for N = 130, 128. For a turn under 64
  tools `factory_events.py turns` reports no tool entry and `itl show` prints `outcome unknown  ·  tool entries
  0`, which by reading is also what a turn that used no tool and was killed before its result would print. No
  row says the observer stopped. Two more of the same family, on the same harness:
  - An init that names no conversation, steps of one conversation with one step of another among them, and a
    result that names the first: the observer stops at the foreign step, and the turn is recorded unbound, with
    no result and no tool. The same foreign step after an init that did name the conversation is passed over
    (`:118-120`) and the turn is recorded whole. Which of the two a turn gets depends on where the provider first
    printed the ID.
  - A start that names no conversation and a finish that names it are recorded as two entries, a start with no
    finish and a finish with no start: the pairing key holds the conversation the recorder knew at each
    (`:123`). A recording has one conversation or stops, so that part of the key can only split a pair. The
    provider's stand-in names the conversation in every step, so this needs a stream nobody has shown.

  *Fix:* write the held rows before the recording is dropped (each was consistent when it was observed), and add
  one row that says the observation stopped and at which stage, so that both views can print it; pass over a step
  of another conversation before the binding as after it; pair on the tool's name and step index alone.
- **E45, a declared agy stream is refused at the first row the adapter passes over (low, reproduced).**
  `4dc1a24a776c` adds `itl events import-agy INVOCATION`, with one importer for both providers
  (`engine/cli/src/events/stream.rs`) and E39's rule for both: one edition, whole or nothing. The agy reader
  answers "malformed" to seven shapes that the factory's adapter reads past, and each refuses the whole stream
  with `expected one agy-stream JSON turn, check line N` (`engine/cli/src/events/agy.rs:48-57,60-67,79-80`,
  `stream.rs:63-70`). Run on the cycle's build:

  | The stream has | The adapter (`llm-dlc/tools/agy_client.py`) | `import-agy` |
  |---|---|---|
  | an init that names no conversation, a result that does | binds at the result (`:373-377`) | refused at line 1 |
  | no init | binds at the result | refused at line 1 |
  | a step of another conversation, named on the row or in the step | shows it; the observer passes over it once bound | refused at that line |
  | a tool step without a name | shows it as `tool` (`:287`) | refused at that line |
  | a line that is not JSON | skips it (`:344-345`) | refused at that line |
  | a line after the result | reads on | refused at that line |
  | a result without a status | a failed turn | refused at that line |

  The README states two of them: "The first record must be an `init` with a conversation ID" and "Conflicting
  IDs stop the import" (`engine/cli/README.md:196-197`). The third row is the one that matters. The observer's own
  comment expects another conversation's tools in a turn's stream (`client_events.py:120`), and a turn that has
  one can never be declared: the refusal is final for those bytes. Whether the provider prints such steps in
  print mode was not checked, since no stream of a real turn was read for this review. The same commit changes
  the wording of `import-codex`'s refusals, which now name the event source where they named the provider:
  `expected one codex-exec JSON turn, check line 10` where cycle 15's build says `expected one Codex exec JSON
  turn, check line 10` (`stream.rs:63`), and `provider line N exceeds 2 MiB` (`:60`). *Fix:* pass over a step
  that names another conversation, as the observer does once bound, and count such steps in the declared turn's
  row; accept an init without a conversation when the result names one; print the provider's name in a refusal.

#### Read and found correct in cycle 16

The loop's change is one condition. `feature-loop.sh:510` no longer asks for `CLIENT == codex`, inside the branch
that only Codex and agy turns reach, and still asks for the two variables that `single_run.py` sets only when a
controller's observation was requested (`llm-dlc/tools/single_run.py:1028-1029`). Claude Code's turns start as
before. So nothing new is on by default, and two earlier findings now hold for an agy turn as for a Codex one:
E40 (the wrapper starts nothing when it cannot record) and E16 (the selection, the delivery and the binding are
each an append on the turn's own path). In `agent_client.py` the observer's set-up moved into `event_observer`
for both clients (`:758-790`): with no event command and invocation in the environment it makes no recording and
every `observe` call returns at once, and it now removes `ITL_EVENT_LEG` from the child's environment in every
case, where the variable used to be removed only while a recording was being made. The prompt check reads agy's
prompt at its place on the command line (`agy_client.py:200-202`). In the ten turns run through the adapter on
made-up streams, the client's exit and its result were the same with the observer stopped as with it recording.

The recorder requires an agy conversation ID to be a UUID in its canonical form (`client_events.py:95-96`). The
names of all 3,516 conversation folders in this machine's agy home have that form (names counted, nothing
read). By reading, the two readers of a turn, `client_events.turns` and `engine/cli/src/events/turns.rs`, apply
the same rules: a selection must cite its own invocation first, a row belongs to a turn by its first input, its
source and its attempt, a finish joins the start it cites when both name the same tool, and an agy tool carries
a status and never an exit code.

A Codex stream declared by cycle 15's build and declared again by cycle 16's adds no event, and the same the
other way round; `itl events --json` prints the same bytes from both builds, before and after. `itl show --tools`
differs in one line of twelve: a declared turn's line gains the pointer to its own event, 55 bytes for each
declared turn. One invocation takes one stream of one provider: the other provider's import is refused with a
sentence that says so, in both orders, and another edition from the same provider with `conflicting occurrence`.
At the limit of 4,094 observations a first Codex import takes 66 ms with cycle 15's build and 69 with cycle
16's, and an agy import 88 ms; a repeat takes 32 to 34 ms and `itl show --tools` of that turn 24 to 25 ms. Both
demonstrations (`event_demo.py` with `--client codex` and with `--client agy`) end with 93 application events
and a repeat import that adds none.

The three views that share E42's join stop at an unexpected row under the new source as under the others: after
one `ToolStarted` under `agent-client/agy` with no `attempt`, `turns`, `legs` and `jobs` each exit 2 with the
same sentence. The two lines still merge without a conflict in any source file: a trial merge of this run's tip
with `4dc1a24a776c` conflicts in `lib/tests/costs.json` and one trace manifest, both generated. The operational
writer, the queue's program, external services and publication settings are not touched in this cycle.

### E46. A follow-up costs two appends for each parent (medium)

`fbc436ec6067`, `engine/python/itl_events.py:206-279`. `Subscription.then` installs a handler for the committed
result of another. `emit_many` now walks the reactions depth first: it requests the batch's reactions 256 at a
time as before (`:252-255`), runs a handler, appends its outcome (`:275`), and when that outcome is new and the
step has follow-ups it requests them at once, for that one parent (`:245`), before the next sibling runs. So a
follow-up's request is never shared with another parent's, and each follow-up costs two appends for each parent
where a first-level reaction costs one and a 256th. An append is a process that verifies the whole journal twice
and syncs (E1), which is what made E31 medium; this is the same cost with a larger factor, in new code.

Reproduced with builds and clients of `4dc1a24a776c` and `fbc436ec6067`, a program in the binary's place that
counts each `events append` before running it, handlers that return at once, and one batch of 64 events:

| The subscription | Appends | Empty journal | Behind 20,000 events |
|---|---:|---:|---:|
| one handler, cycle 16's client | 66 | 2.0 s | 8.1 s |
| one handler, cycle 17's client | 66 | 2.0 s | 8.0 s |
| a handler and a follow-up | 194 | 6.4 s | 23.9 s |
| a handler and a chain of two follow-ups | 322 | 10.7 s | 40.6 s |
| a handler and two follow-ups side by side | 258 | 14.7 s | 44.2 s |

The counts are exact and are 2 + N for one handler, 2 + 3N for one follow-up and 2 + 5N for a chain of two; the
times vary with the disk's syncs from run to run (the fourth row made more appends than the fifth in less time).
Nothing changed for a client that installs no follow-up: the same 66 appends and the same time.

The guide states what an interruption leaves: "An interruption can leave a completed parent with no follow-up
request" (`engine/python/events.md:138-139`), and a repeated emit adds nothing and starts nothing, so that
follow-up is then never requested by this client. That is E31's other half, one level down, and it is documented.

**Fix.** Carry a parent's completion and the requests of its follow-ups in one append. That is one append for
each parent where there are two, and it closes the gap the guide states, since a completion is then never
recorded without its follow-ups' requests. The rule that only this client's fresh completion starts a follow-up is
kept by running the follow-ups only when the completion is among the rows the append reports as added. Or keep
the two appends and request the follow-ups of a page of completed parents together, which bounds memory as the
depth-first walk does and costs one append a page. E31's fix (outcomes recorded in groups) applies at every level.

### E47, briefly

- **E47, the session view points past its own selection (low, reproduced).** `f3c6aea50a4c` has `itl show` print
  the reactions downstream of a session: a count, three of them, and for more the line `All worktree reactions  →
  itl events reactions` (`engine/cli/src/events/reactions.rs:89-98`, from `engine/cli/src/sessions.rs:283`). That
  command prints every request of the worktree, three lines each, with no limit and no count
  (`reactions.rs:102-127`): 223 KiB for 1,000 requests, 894 KiB for 4,000 and 3,578 KiB for 16,000, in 16, 56 and
  234 ms. A reader who wanted the other six of a session's nine is given all of them. The selection the
  preview counts cannot be asked for by the session: on a session of one invocation with nine reactions, `itl
  events reactions --from SESSION` lists none (it follows events that cite the session itself) and `--from
  INVOCATION` lists the nine. The line above the preview already points by invocation (`application references 3
  → itl events --from INVOCATION`). `itl show` itself grows by five lines, 385 bytes, for a session that has
  reactions, and by nothing for one that has none. *Fix:* point to `itl events reactions --from INVOCATION` for
  each invocation that has some, or let a session as the focus mean what the preview counts; give the listing a
  first page and a count, as the views beside it have.

#### Read and found correct in cycle 17

The reader refuses a focus that is neither an event nor an observation, and reports a request's outcome by the
same rules as `Events.reaction` in Python: for four requests made by hand it answers invalid where the Python
reader raises (an outcome under the right identity with the wrong input, or of another kind), failed for a
`Failed` outcome and unknown for none. A request keeps the identity it had before follow-ups existed (the source
`reaction/NAME`, the trigger as its key), so journals recorded by earlier clients read the same, and for one
handler cycle 16's client and cycle 17's make the same 66 appends. By reading, a follow-up starts only from a
completion that this client's own append reported as added (`itl_events.py:275-276,242-245`); `append`, which is
the import path, dispatches nothing, and a repeated `emit_many` returns before it looks at a handler (`:219-220`).
The subscriptions of one emit are frozen before its first append (`:72-83,216`), so a handler that installs
another changes later emits only.

The follow-up in the writer's observer is opt-in twice: `writer_events.refresh` takes `backlog=False` by default
(`llm-dlc/tools/writer_events.py:537,558-559`) and only the demonstration passes it. No file of the queue, the
loop or the client adapters is changed in this cycle, and of the writer only that observer module (E27), by the
option above. No hook is added: a handler runs only in a process that subscribed it and then emitted.

On the journal of 64,064 events `itl sessions` takes 169 ms with cycle 16's build and 172 with cycle 17's, and
`itl show` 352 and 337: the extra pass for reactions costs nothing that shows. `itl events reactions` there
takes 337 ms, one verification and one pass over the application events, and the listing is linear in what it
prints. The two lines still merge without a conflict in any source file (a trial merge of this run's tip with
`fbc436ec6067` conflicts in the generated test inventory and one trace manifest).

### E48 and E49, briefly

- **E48, what a Claude stream says about a result (low, reproduced).** `ce9257f01658` gives a tool result a
  verdict only when its row carries `is_error` (`engine/cli/src/events/claude.rs:82-88`), and the README says so:
  "A result without `is_error` shows a finish with no verdict" (`engine/cli/README.md:216-217`). This run's own
  session is such a turn (the loop starts Claude Code with `-p --output-format stream-json --verbose`), and its
  transcript holds the message blocks the stream prints. Counting keys there and reading nothing else: 1,192 of
  1,192 Bash results carry `is_error`, and none of the 80 results of Read, Edit, Write and Agent does, none of
  which failed. So for a turn of this client the view says `completed` or `failed` for a command and `finished`
  for every file read, file change and agent call. The README's example gives a Read result `"is_error":false`
  (`:201`), a shape this client did not write once. The second half is the label. `category` calls a Bash, Task
  or Agent call a `background_dispatch` only when its input says `run_in_background: true` (`claude.rs:19-21`).
  The Agent tool of this client runs in the background when the flag is left out (its description in this
  session: "Agents run in the background by default"), and the session's one Agent call left it out. A stand-in
  stream with such a call shows `agent_call  finished`, and the README's caution that "a background dispatch
  result covers only the request to start the work" belongs to a label this call does not get. Nothing here is
  overstated to `completed`; the view is weaker than the stream allows for files, and for an agent it reads as
  one that returned. *Fix:* for an agent call, name the dispatch from the flag only when it is present, and
  otherwise give a label that claims neither (or read the client's version from the init row, where the default
  is known); say in the README which of the client's tools carry `is_error`, and give the example's Read result
  the shape the client writes.
- **E49, one declared stream for each invocation, by each build's list (low, reproduced).** `ce9257f01658`
  replaces the check for the one other format's root by a list of three sources
  (`engine/cli/src/events/stream.rs:46`, `engine/cli/src/events.rs:212-217`). The rule in the comment there, "an
  invocation has a single declared recording, even across formats", is then a property of the build that writes
  and not of the journal. On an invocation that holds a Claude stream, `itl events import-codex` from cycle 17's
  build is accepted, "7 new events": that build looks for an agy root only. Cycle 18's `itl show INVOCATION`
  then lists a Claude turn and a Codex turn, both "declared import", and its `import-claude` of the same Claude
  bytes, which answered "0 new events" a moment before, is refused: "another provider stream is already
  associated with this invocation". Two builds on one journal is the state of a machine between an upgrade of
  one checkout and the next, and the next format added will find the same gap in cycle 18's build. *Fix:* reserve
  the edition under an identity that does not name the format (one row keyed by the invocation alone, in the
  import's group), so that a build excludes a format it has never heard of; look for the importer's own root
  before the others, so that a repeated import stays a no-op; and have the view say that an invocation holds two
  declared streams where it now prints two turns.

#### Read and found correct in cycle 18

**Earlier streams.** The shared loop of the importer now inserts an event's keys in another order and gives a
finish the name of the start it pairs with. Neither reaches a stored event: a Codex stream and an agy stream
declared by cycle 17's build and then by cycle 18's, and in the other order, add "0 new events" the second time,
`itl events --json` is the same bytes from both builds before and after (2,180 and 1,921 B), and `itl show
--tools` is the same twelve and ten lines.

**The Claude stream.** A stand-in stream of 19 lines was declared: a hook row before the init, text, a command
and its result, two calls in one line with their results in the other order in one line, a background command,
an agent call with a subagent's call and result inside it, an MCP tool, a tool the importer has no name for, a
rate-limit row and the result. It gives 15 events and seven tool entries. The results pair with their calls
across the reversed order, the subagent's rows are not counted, and none of the strings marked private (text,
arguments, outputs, the working folder, the MCP server's and both tools' names, the session's name) is in `itl
events --json` (4,922 B). Without its result line the turn's outcome is unknown. Other bytes for the same
invocation are a conflicting occurrence, and a Codex or an agy stream for it is refused by this build. The
README's own example runs as printed. A stream is refused whole at a second init or a second turn, a line after
the result, a line that is not JSON, a row of another session ID, an assistant row before the init and an
`is_error` that is null: E45's rule for a third format, and here the README states it (one init, one turn). A
result for a call the stream never opened, a result with no ID and the same call line twice are kept, unpaired
(the last as three entries). Cycle 17's build reads a journal that holds these events without an error in
`sessions`, `show`, `events` and `events --json`, and shows no turn for a source it does not know: E38's kind
of failure did not come back.

**One invocation.** `itl show INVOCATION` cannot shadow a session: a session's ID is not its first invocation's,
`itl run --once SESSION` is refused ("ID already used by a different kind of observation"), `--session
INVOCATION` is an unknown session (the program runs, unrecorded, as for any unknown session), and `--once X
--session X` is refused. The view of one step is 972 B where its session of six processes is 1,687 B, which is
the direction this run's output proposals go. On the journals of both demonstrations `sessions`, `show`, `show
--tools`, `events --json` and `events reactions` print the same bytes from cycle 17's build and cycle 18's;
the text of `events` grows by 126 B, three lines that now name the session and open the invocation. E47 is taken
for this view: it points to `itl events reactions --from INVOCATION`, which lists the five of five on a
stand-in; the session view still points to every reaction of the worktree.

**The view's new lookup.** `View::invocation` (`engine/standard/src/view.rs:48`) replaces three scans of every start
by a table lookup: in each import, in `compare`, and where `itl run --once` refuses an ID already used.
`Details::read`, `link --invocation` and the scope printed for an event's input now ask for an applied start where
they asked for a start record. No reader can newly fail on that: a detail whose start was rejected is itself
rejected, and the store lists accepted extensions only (`engine/local/src/payload.rs:62-70`).

**Cost.** A turn of 4,094 observations: the first import takes 67 ms with cycle 17's build and 80 with cycle
18's for Codex (one run each; repeats 33 and 33), and 72 to 73 ms for Claude, whether a call a line or 2,047
calls in one line; `show --tools` 23 to 25 ms. On the journal of 64,064 events `sessions` takes 164 and 161 ms,
`show` 338 and 327, and `show INVOCATION` 339: one step costs what its session costs, since the whole workflow
and every application event are read to print it (E8 and E34's kind, not new).

**The boundary and the merge.** Outside the engine the cycle changes the demonstration and its page
(`llm-dlc/tools/event_demo.py`, `llm-dlc/factory-events.md`): no file of the queue, the loop, the client adapters
or the writer, no hook and no switch. `import-claude` is a command a person runs on a stream they supply, and
the adapter that starts Claude Code is as it was. Both demonstrations end with exit 0 and 95 events, and a
repeated import adds none. The cycle edits `engine/standard/src/view.rs` and
`engine/standard/tests/observations.rs`, which this run's commits also changed (the test file two commits ago);
both are the events run's from here on. A trial merge of this run's tip with `7c955c108dfd` still conflicts
only in the generated test inventory and one trace manifest, and the merged engine builds and passes its 265
tests.

### E50, briefly

- **E50, what the relay does when the client has gone and its pipe has not (low, reproduced).** With `--tools`
  the child's stdout is a pipe that `itl run` reads and writes on (`engine/adapters/src/harness.rs:146-213`). When
  the direct child has exited and another process still holds the pipe, the relay asks how many bytes are queued,
  forwards those, and ends with "stdout still open after child exit" (`:190-201`); the observation is then staged
  as a `ToolCaptureFailed` row (`engine/cli/src/events/stream.rs:71-91`). Run as `itl run --tools codex -- sh -c
  '(sleep 2; echo late) & cat TURN'`, where TURN is a complete Codex turn: `itl` exits at once as it does without
  the flag, the turn arrives whole on stdout, and the session shows "tool capture unavailable" for a stream that
  ended with its own `turn.completed`. Two seconds later the background process writes to a pipe nobody reads and
  dies of it; without `--tools` its line arrives and it lives. The README says to "keep background processes
  from inheriting the pipe" (`engine/cli/README.md:174-178`), so this is the documented limit and not a surprise.
  It is still the shell's ordinary `> >(filter)` and any helper a wrapper script leaves behind, and for those the
  flag changes what the programs under it see, where everything else about it only watches. *Fix:* judge the
  recording by the stream: when the bytes read before the exit parse as a whole turn with its closing row, record
  it, since the importer refuses a line after that row anyway; and give the pipe a short, bounded drain after the
  exit before closing it, so that an output filter's last write is not lost.

#### Read and found correct in cycle 19

**The relay.** Random bytes of eight sizes from none to 33 MiB, among them 4,095, 4,096 and 4,097, come out as they
went in, and so do 3 MiB through a reader that sleeps between reads; the stream is then not a turn, and the step
shows "tool capture unavailable" with the reason on standard error, while the process outcome is recorded as
before. A reader that leaves after 100 bytes gives the same exit, the same recorded outcome and the same time
with the flag and without it. SIGTERM and SIGINT sent to `itl` while the child runs reach the child in both
forms, the outcome is the signal, and a turn already complete on stdout is kept. Above 32 MiB the bytes still
pass and the recording is refused. The relay moves 512 MiB in 0.54 s to `/dev/null` and its peak memory is
39 MiB, for a valid stream of 30 MiB and for 512 MiB of other bytes alike.

**The turn.** A Codex turn read from stdout is four events whose cause is the invocation, which is what marks
them as observed: `itl events --json` gives such a row a `stdout` key and gives no other row one, so earlier
journals export the same bytes. They are appended with the process outcome in one group: there is no append of
the recorder's own on the turn's path, where E16 counted four for the factory's observer, and a small turn costs
52 ms with the flag where it costs 46 without. An import of the same bytes afterwards answers "0 new events ·
matched", other bytes are a conflicting occurrence, and another format is refused. After an invalid stream the
valid one can be declared, and the failure stays visible beside it. The group's limit is as documented: 4,092
observations are recorded, 4,094 are refused and can then be declared. Cycle 18's build reads such a journal
without an error, shows no turn for it, and refuses both the same bytes (the root is of another kind) and
another format, so E49's gap does not widen. A stream declared by cycle 18's build and then by cycle 19's, in
both orders and for Codex and agy, adds nothing and exports the same bytes.

**E40's rule, for a person's command.** `--tools` needs the start recorded before the launch, as `--once` and
`--events` do, and the README says so (`engine/cli/README.md:168,2831`). With the journal's lock held for four
seconds by another process, plain `itl run` warns after two and runs the child unrecorded; `itl run --tools`
exits 2 after two, "skipped launch for --tools", and the client is not started
(`engine/cli/src/capture.rs:284-286`). No file of the loop uses the flag, so this is a person's command that
does not start, and E20 says what holds that lock: any reader, for a whole verification.

**The example.** The second commit is two documents. The checklist program of `engine/python/events.md` runs as
printed against the README's fixture with the exported client: it prints the one failed command, and run again
it reads the recorded checklist and adds no event.

**The boundary and the merge.** No file of the queue, the loop, the client adapters or the writer changes, and
`llm-dlc/factory-events.md` by five lines. The flag is opt-in and plain `itl run` leaves stdout alone, as the
README says and as the tests above show. Both demonstrations end with exit 0 and 95 events. A trial merge of this
run's tip with `f7124870873f` conflicts only in the generated test inventory and one trace manifest. The merged
engine builds and passes its 268 tests, and it is the first measure of this run's engine work under the events
run's own commands. On the journal of 64,064 events, cycle 19's build against the merged one, with the same
bytes out of each command:

| Best of 10, interleaved | Cycle 19 | Merged with this run's line |
|---|---:|---:|
| `itl sessions` | 164 ms | 83 ms |
| `itl log` | 170 ms | 87 ms |
| `itl show` | 332 ms | 221 ms |
| `itl events` | 339 ms | 236 ms |
| `itl events --json`, 20.9 MB | 347 ms | 241 ms |
| `itl events reactions` | 337 ms | 224 ms |
| `itl replay` | 350 ms | 230 ms |

### E51 and E52, briefly

- **E51, the queue's round handoff hosts the recorder (low, a boundary, reproduced).** The brief: "Keep the
  existing operational writer, live queue, external services and publication settings untouched." Cycle 20 adds
  `observe_round` to `llm-dlc/tools/round_handoff.py`, the module that releases a brief's round to the queue and
  seals it (`:334-345`), and calls it in three places: in a release that is not finished, after the commit of
  the memberships so far and before the queue's own note of what holds the release (`:432`, the note at `:433`);
  at the end of a release (`:443`); and at settlement, after the receipt's commit and before the queue takes its
  lock to mark the round sealed (`:1059`, the transition at `:1060-1064`). It is opt-in by `ITL_EVENT_CLI`, which
  every child of `itl run --events` inherits (E27), it records only a round whose positions are all merge
  selections, and whatever it raises becomes one line, "ITL round history gap". With the variable unset the
  three calls return at once. What it runs is the whole adapter (the declaration, the frozen registration and
  provider recordings, every membership, the linked cases' files, the results) and one `itl events append`
  through `Events._call`, which is `subprocess.run` with no time limit (`engine/python/itl_events.py:106-108`).

  | The hook on the seven retained merge rounds, in a scratch repository | Time |
  |---|---:|
  | variable unset | 0 ms |
  | at a release, first time, journal of 0 to 104 events | 56 to 94 ms |
  | at a settlement already recorded | 7 to 27 ms |
  | at a settlement, the journal's lock held by another process | 2,040 ms, then the gap line |
  | at a settlement, the events command replaced by a program that sleeps 6 s | 6,037 ms, then the gap line |

  *Failing scenario.* A queue whose environment carries the variable settles a round while a snapshot or a
  long reader holds the worktree's journal (E3, E20): the receipt is committed, and the round stays `awaiting`
  for two more seconds, or for as long as the events command takes when a disk stalls, before the queue marks it
  sealed and the brief's return becomes due. A call cut off there is finished by the next one, as the module's
  own comment says, so nothing is lost; it is the queue's settlement waiting on an observer. E10 and E27 are the
  same shape in the job queue and the writer. *Fix:* leave `round_handoff.py` as it was. The round's records are
  immutable and committed, so nothing is lost by recording later: the watcher runs `factory_events.py
  import-round PARENT ROUND` after a release or a settlement lands, which is also the recovery the gap line
  names. If the hook stays, call it after the queue's own note and transition, in a child with a time limit.
- **E52, a linked review must still be the working copy's edition (low, reproduced with the later edition
  simulated at the read).** For a membership that links an existing source review (`existingIntake` with a
  `sourceReviewSha256`), `Wave.release` opens the linked case in the working copy and reads its `review.json`
  as it is now (`llm-dlc/tools/round_events.py:142-151`, `llm-dlc/tools/factory_events.py:302-304`), and
  `source_review` requires that file's digest to equal the membership's (`round_events.py:20-39`, called at
  `:169`). The membership record itself pins the publication: the commit, the path and the digest. Three of the
  27 retained memberships are of this kind, the three of round 2 of `in-the-loop-continuous-merged-pr-verific`,
  and today each linked review is still the edition on disk. With one of them read as a later edition (one key
  added, by a patch of the read), the import of that round records nothing: not the declaration, not the two
  other memberships, not the seal. The adapter raises "source handoff differs from the linked publication", the
  command says "cannot verify the merge declaration, discovery inputs, memberships or results", and `--runs`
  fails the same way.

  *Failing scenario.* A round links the published review of a case, and the case's review is published again
  before the round is sealed, or at any time after. From then on the hook prints its gap line at the
  settlement, and the recovery it names, `import-round PARENT ROUND`, fails with the message above. The
  documented way out, `--root CHECKOUT` with another trusted copy (`llm-dlc/factory-events.md:555-556`), needs
  one checkout that holds both the linked edition and the seal, and the seal was committed after the edition
  changed. The round's own records never changed. *Fix:* read the linked review at the commit the membership
  pins, as `import-java --history-rev` does for a case; or, when the working copy holds another edition, record
  the member as `RoundMemberLinked` from the publication's reference alone, which needs no file, and leave the
  source handoff's check to the Java importer.

  Two cautions by reading, not findings. `verify_seal` reproduces the receipt with today's `rounds.results` and
  compares every key it returns (`round_events.py:209-217`): a later change to the receipt's shape, as on
  2026-12-06 (`llm-dlc/tools/rounds.py:853-855`), makes earlier rounds unimportable unless the adapter keeps the
  old shape. And a linked source review is recorded as `RoundMemberAdmitted` with `existing` set, the identity
  the case importer has used since cycle 3: the journal of the seven rounds holds 22 events of that kind for
  19 admissions and three links, so a count by kind overstates admissions, and the reader's `disposition` is
  what tells them apart.

#### Read and found correct in cycle 20

Two commits, `53e12466da90` and `ea596607df0e`, all of it Python under `llm-dlc/tools` and two documents: no
engine file changes. Checked on an export of `ea596607df0e` with cycle 19's release binary, which is still the
engine, in a scratch repository with a state folder of its own.

**The seven retained merge rounds.** `factory_events.py import-round PARENT ROUND` records 29, 11, 14, 17, 17, 11
and 5 observations for rounds 1 and 2 of `in-the-loop-continuous-merged-pr-verific` and rounds 1 to 5 of
`in-the-loop-merge-intake-hardening-2`, 104 in all, in 117 to 182 ms each; a second import adds nothing. With
`--runs` it adds 26, 0, 24, 35, 33, 27 and 9 more, and nothing the second time. The journal then holds 258
events: 27 memberships (19 admitted, three linked to an existing review, three refused, two observation
requests), seven seals with 16 reported, five blocked, three refused, two observed and one held by policy, and
22 reports of work with 52 runs, each checked against its phase start and effort decision, two of them without a
recorded finish. That is what the commits say. No event carries a `by`, `why`, `decision`, `prompt`, `reason`,
`title`, `effective` or `forkOf` key; `session` appears only as the name of a setting.

**The readers.** `rounds`, `cases` and `briefs` exit 0 at each of the journal's 13 heads, and the round view
grows with them: seven rounds by the seventh head, then 9, 17, 29, 40, 49 and 52 checked runs. Live and from a
snapshot the three views print the same bytes (73,695 for `rounds --json`). `rounds.py show --history SNAPSHOT
--json` lists the seven rounds with the same rows `rounds.py show --json` gives them from the checkout, and
gives the same from an empty folder as its root; the checkout's 16 other rounds, which select no merge, are not
in the journal, as documented. `--at` without `--history` is refused. The documented example holds: Jackson Core
#1807 is refused in round 1 and linked in round 2 under one discovery and two selections, as seven other merges
are in more than one round. Importing `round_events` adds 16 ms to the start of `merge_discovery.py status
--history`.

**The same identities from both importers.** `import-java CASE --workflow` for the Commons Text case of round 5
with cycle 19's tools records 86 events; cycle 20's tools then add none to that journal, and record the same 86
rows into an empty one, record time apart. `import-round` then adds three and `--runs` three more, and cycle
19's importer adds none after them. In the other order (cycle 20's round with `--runs`, then its case import,
then cycle 19's) the journal ends with the same 92 events, position and record time apart. So the move of the
selection and the membership from `workflow_events.py` into `round_events.py` changed no recorded byte.

**The moved checks.** `merge_wave_view.py` gains `checked_launch` and `check_run`, cut out of `phase_launches`
and `executions` with the same conditions, paths and messages, by reading; its nine tests pass, as do the six
new ones of `test_round_events.py`, seven of `test_merge_discovery.py`, ten of `test_merge_intake.py`, 28 of
`test_factory_events.py` and the 116 of `test_round_handoff.py`, which take 221 seconds.

**The boundary and the merge.** `round_handoff.py` is E51. `rounds.py` gains a reading option, and
`merge_discovery.py` a reading option and three kinds of line in a report; with neither option both do what
they did, by reading. No file of the writer, an external service or the publication settings changes. Both
demonstrations end with exit 0, 95 events and nothing added on a repeat. A trial merge of this run's tip with
`ea596607df0e` conflicts only in the generated test inventory and one trace manifest; the merged engine passes
its 268 tests, and the 201 tests of this run's four Python test files pass on the merged tree.

### E53, briefly

- **E53, five views behind one check (low, reproduced).** Cycle 21 records a `RoundPlanLinked` row for each
  retained revision of a merge case's plan, and `round_plans.index` checks every such row in the journal against
  its membership, selection, discovery, plan registration, claims and executions, raising at the first that
  differs (`llm-dlc/tools/round_plans.py:25,43,51,57,60,81`). Three readers call it before they print:
  `claims` for every plan (`claim_events.py:311`), `rounds` for every round (`round_events.py:301`), and the job
  join behind `jobs`, `turns` and `legs` whenever the journal holds one link (`factory_events.py:416-425`). Each
  turns the error into one line that names neither the row nor the plan (`:599,640,651`). On the journal of the
  seven retained rounds (1,616 events, 42 links) all nine factory views exit 0. After one more row of that kind,
  appended through the Python client with a real link's data and another membership as its first input,
  `claims`, `rounds`, `jobs`, `turns` and `legs` exit 2 ("inconsistent claim observations", "inconsistent round
  observations", "inconsistent client or job observations") for every case and every job; `cases`, `briefs`,
  `submissions` and `releases` still answer. Before this cycle `claims` read only a case's own rows, and
  `rounds` only the rounds'.

  *Failing scenario.* Any writer of the worktree's journal records one link the reader does not accept: a
  later build that shapes the row differently, an import from a checkout whose records moved on, or a program
  using the documented `Events.append`. The journal is append-only, so the row stays, and from then on no
  claim, round, job, turn or leg of that worktree can be listed at any head that includes it; `--at` an earlier
  head is the one way back. *Fix:* check a link where it is shown. `index` returns, for a link that does not
  check, an entry that says so (the link's ID and the reason), the plan it names is shown as unlinked, and the
  rest of the view prints; the same for E42's join. A view that must refuse names the row.

#### Read and found correct in cycle 21

Two commits: `2cd4c596bdac`, Python under `llm-dlc/tools`, and `cc74e8b91850`, five documents. The engine's
code does not change; three of its documents gain links (`engine/README.md`, `engine/guide.md`,
`engine/python/README.md`). Checked on an export of `cc74e8b91850` over the same records, with cycle 19's
release binary and cycle 20's tools beside the new ones.

**The retained rounds.** After the seven rounds, `import-java CASE --plan-only --workflow` for the 19 admitted
cases records 398 observations for 18 of them and 42 links; the round view then shows 18 memberships with 42
plans, 42 revisions and 314 claims, before any setup or review is read. The nineteenth, a blocked case of round
3, is refused for its own plan (its controls name a claim that is not one), by cycle 20's importer as well. The
three linked source reviews are refused in this form with "an existing owner requires the full --workflow
review", as documented. The full `--workflow` import then succeeds for 17 of the 22 cases, the five others
having no handoff, no review or the plan above, exactly as under cycle 20's tools, and adds 1,043 observations;
the views show 30 executions, three of them with no claim rows. A second pass of each form adds nothing. Those
are the counts of the commit message.

**The walkthrough.** The commands of *Follow a retained merge through review* in `llm-dlc/factory-events.md`,
run as printed on an empty journal, add 14, 8, 65 and zero observations; `claims accent-score-is-zero --at
REGISTERED` shows the merge, the admission and the link before setup, and `jobs JOB --at COLLECTED` shows the
execution with its plan, membership and matching revision. The 14 links that the two commits add to five
documents resolve, anchors included.

**Two builds, one journal.** On a journal that cycle 20's tools filled (the seven rounds with `--runs`, then
every case with `--workflow`, 1,542 events), cycle 21's importer adds 38 observations, all of them links, with
no conflict, and cycle 20's importer adds none after it. Cycle 20's readers print the same bytes before and
after the new rows (`rounds` 74,239, `claims` 555,199, `jobs` 68,841, `cases` 249,182), so an older build is
not disturbed by a kind it does not know. Against the journal cycle 21 built alone, the two differ by the 36
events of the four cases that have a plan and no review, which only the plan-only form reaches, and otherwise
in position and record time.

**The plan observer.** `claim_events.record`, the hook of E26, now makes the link after its own append, in a
second one, so that a checkout without the discovery inputs still records the plan and its caller. For the
Commons Text case that is 128 ms where it was 77 for a first record, with appends of 47 and 33 ms, and 12
where it was 10 once recorded (19 and 13 behind 1,580 events). A failure is one line that names the recovery
command. The link could share the first append, with the rows it added dropped when it fails; at these sizes
that is 33 ms for each plan revision of a merge case, and not a finding.

**The boundary and the merge.** No file of the queue, the writer, an external service or the publication
settings changes; the hook sits where E26 found one. Both demonstrations end with exit 0, 95 events and nothing
added on a repeat. The nine tests of `test_round_events.py`, 28 of `test_factory_events.py` and seven of
`test_merge_discovery.py` pass. A trial merge of this run's tip with `cc74e8b91850` conflicts only in the
generated test inventory and one trace manifest.

### E54, briefly

- **E54, the job view behind every Java row, and three views behind every writer view (low, reproduced).**
  Cycle 22's `job_evidence.connect` runs for `jobs`, with a job named or without
  (`llm-dlc/tools/factory_events.py:419-420,588`). Before it attaches anything to the results it was asked
  about, it checks every Java plan in the journal, linked to a merge or not (`job_evidence.py:148`), every
  `WorkerOutput` and `CheckerExecuted` row against its registration, collector and execution (`:11-31`), every
  `MeasurementReused` row (`:123-135`) and every judgment against the worker rows it cites (`:61-120`), and
  raises at the first that differs. `writer_events.review_editions` reads every `ViewPublished` row of a review
  and raises when its payload names another repository than its source (`writer_events.py:64-81`); `claims`
  now calls it for every claim (`claim_events.py:314`), `jobs` through `connect` (`job_evidence.py:176`) and
  `submissions` at its start (`writer_events.py:323`). Each command turns the error into one line that names no
  row (`factory_events.py:590,622,645`).

  Tried on copies of two journals, with cycle 21's tools beside cycle 22's: the demonstration's journal after
  the documented imports (430 events) and the seven retained rounds (1,580 events). As imported, the nine
  factory views, `jobs JOB` and `claims CLAIM` exit 0 under both builds.

  | One row appended through `Events.append` | cycle 21's views | cycle 22's views |
  |---|---|---|
  | a copy of a real `WorkerOutput` or `CheckerExecuted` row under a key of its own | all answer | `jobs` exits 2 for every job, a job of another case included |
  | a `ViewPublished` row of a review under another repository's source | `submissions` ends in a traceback; the rest answer | `claims`, `jobs` and `submissions` exit 2, for every claim and job |
  | E53's row, a `RoundPlanLinked` that names another membership | `claims`, `rounds`, `jobs`, `turns` and `legs` exit 2 | `claims`, `rounds` and `jobs` exit 2 |

  Two things improve in the same commit: `turns` and `legs` no longer read the links, because the job join
  reads evidence for `jobs` alone (`factory_events.py:588`), and `submissions` words its refusal where it ended
  in a traceback.

  *Failing scenario.* As for E42 and E53: a later build that shapes a worker row, a reuse or a writer view
  differently, an import from a checkout whose records moved on, or a program using the documented
  `Events.append`, leaves one row the reader refuses. The journal is append-only, so from then on `jobs` lists
  no job of that worktree, a job of an unrelated case included, and after a writer view no claim and no
  submission either, at any head that includes the row. *Fix:* check a row where it is shown. `connect` was
  asked about some results: it can take the worker rows whose second input is one of them and the judgments
  that cite those rows, mark on the result a row that does not check, and leave other cases unread, which also
  makes `jobs JOB` cost what that job has. `review_editions` leaves out, and reports, a view it cannot read. A
  view that must refuse names the row.

#### Read and found correct in cycle 22

Two commits, `5d197dbeb536` and `f9add472bb52`: Python under `llm-dlc/tools` with one new module,
`job_evidence.py`, two documents and the events run's own page. No engine code changes, and only readers
change: what the importers append is what it was. Checked on an export of `f9add472bb52` with cycle 19's
release binary, and the tools of cycles 19 and 21 beside the new ones.

**Every retained review.** `import-java FOLDER` for each of the 325 folders that hold a `review.json`: 259
import and 66 are refused for their own records (34 have no handoff, 16 miss worker evidence for a reviewed
side, 12 need prior evidence at a commit the export does not hold, three have a plan that does not identify the
pull request and one names no public pull request), the same counts under cycle 19's tools, and either build
leaves 12,771 events and adds none on a second pass. The claims view then holds 323 plans, 3,644 reviewed sides, 3,189 of them of a finite kind, and
608 pairs. The job view holds 323 results, 307 with a Java execution, 3,917 worker rows and 3,972 judgment
entries: 3,346 sides, 608 pairs, 12 caller qualifications and six admissions. Every finite side and every pair
names a job result there. The 12 sides with a caller qualification name two, their own job and the job that
checked the caller, and the 292 sides that name none are all open. The commit counts 3,151 sides and
608 pairs over 244 reviews, a narrower choice of folders than this one.

**Older journals.** Cycle 22's importer adds nothing to the journal cycle 19's tools wrote from those folders,
and nothing to the one cycle 21's wrote from the retained rounds, where it records by itself what cycle 21
did (398 observations before review, 1,043 with it, none on repeat). Its nine views exit 0 on both. Cycle
19's `claims`, `jobs` and `cases` and cycle 21's `rounds`, `claims`, `jobs` and `cases` print the same bytes
after its import as before. The layouts the new reader depends on have not moved since they were introduced:
a plan's key and an execution's two inputs in cycle 6, a reuse row's two inputs in cycle 10.

**The walkthroughs.** Both demonstrations end with exit 0, 95 events and nothing added on a repeat. *Follow the
checker into the accepted review*, run as printed: at the execution head the job shows six worker rows and no
judgment; at the end it shows six judgments under the review's digest, "bytes parent refuted" and "bytes fix
established" among them, and the acceptance; `submissions` shows that review with its one selected receipt and
"6 recorded judgments", and `claims bytes` the same acceptance ID. *Find who made a measurement* imports 116,
48, 81 and 90 observations; the original job then says "measurements reused by" and the consumer "measured by",
through one event, only the consumer has judgments, 22 of them, and each side of Q1 lists "2 selectors ·
control Q3". The nine reports print the same bytes from the live journal of 430 events and from its snapshot.

**A reassessment.** That branch of the reader needs the selected commit in Git, which the export does not
have. In a scratch clone with history and a sparse checkout of `f9add472bb52`, the two Guava 8921 assessments
import (84 and 21 observations, none on repeat) and give 14 reassessments. The job view puts five on the job
of their fresh measurement and one on the job of its replacement inspection, and none on the jobs of the
original observations, as its comment says.

**Cost and size.** On the 12,771 events, best of three: `jobs --json` takes 329 ms where cycle 21's took 261,
`jobs JOB --json` 321 where 259, `claims --json` 334 where 315, and the other views what they took; on the
retained rounds `turns` takes 80 ms where it took 125. All of it is linear in the journal. What `jobs` prints
grows more: the JSON of every job from 365,906 to 3,039,246 bytes and of one job from 1,258 to 12,208, the
text of every job from 204,152 to 303,351. The text lists worker rows and judgments only when a job is named
(3,367 bytes for one), so a reader with a budget names the job.

**The boundary and the merge.** No file of the queue, the operational writer, an external service or the
publication settings changes; `writer_events.py` is the events run's own adapter, and no hook changes. The 29
tests of `test_factory_events.py` and the nine each of `test_round_events.py` and `test_merge_wave_view.py`
pass. A trial merge of this run's tip with `f9add472bb52` conflicts only in the generated test inventory and
one trace manifest.

### E55. A Claude Code turn is not started when it cannot be recorded (medium)

`0a0f7a871095`. With `FEATURE_LOOP_EVENT_CLI` and `FEATURE_LOOP_EVENT_BINDING` set, which `single_run.py` does
only when a controller asked for the observation (E40), `run_claude` now takes an invocation ID from the binary
before a Claude Code cycle or summary (`llm-dlc/tools/feature-loop.sh:468-477`) and starts the client as
`itl run --once ID --events --tools claude -- python3 -I claude_events.py launch N KIND claude -p …`
(`:528-533`). Two things must now succeed before the client starts.

- `itl id` must print an ID. When it does not, the function empties the turn's stream file, logs "Claude
  invocation unavailable, skipped launch" and returns 1 (`:472-475`).
- `itl run` must record the start. Under `--once`, `--events` or `--tools` it launches nothing when it cannot
  (`engine/cli/src/capture.rs:276-285`), as E40 found for the Codex turn.

In both cases the cycle's stream is empty, `turn_failure` answers "the client left no result (it was cut off, or
it died)" (`feature-loop.sh:583-604`), and the loop writes "Stopped …: the turn of cycle N did not end well" and
exits 1 (`:1016-1017`).

*Reproduced* with the function's own command lines around a stand-in for `claude`, in a new repository, with
cycle 19's binary (no engine file has changed since):

| The journal of the worktree | The turn |
|---|---|
| in order | the client's status, 0.12 s where the bare stand-in takes 0.02, and confirmed 0.06 s later |
| its folder's lock held 1 s by another process | the client's status after 0.9 s |
| the lock held 5 s | exit 2 after 2.0 s, client not started, stream empty: `itl: skipped launch for --once ID (lock acquisition failed because the operation would block)`; the confirmation then waits two more seconds and fails |
| the binary's path names no file | no ID, client not started, stream empty |

`itl id` takes no lock: it answers in 4 ms while the lock is held.

*Failing scenario.* E40's, for the client most runs here use. A run of many hours with the observation on: the
worktree's journal is the one the agent's job submissions, the controller and every view the agent opens all
use, and each holds the folder's lock for a whole verification (E20), a snapshot for longer (E3). The next
cycle's command asks for the lock behind them and, two seconds later, has not started the client. Or the
controller was given the worktree's own build of `itl`, as the examples of `llm-dlc/factory-events.md` name it
(`engine/target/debug/itl`), and the agent's last cycle left that build broken or cleaned. The loop writes that
the turn did not end well and ends, for a person. Nothing was wrong with the session, the client or the work.

*Suggested fix.* The turn runs anyway and is better recorded than not, as for E40.
1. When `itl id` fails, start the client unwrapped (`wrapper` stays empty) and log the gap, where the function
   now returns.
2. E40's first or second fix for the wrapper itself: a form of `itl run` that launches when the start cannot
   be written, or a second start without the wrapper when it exits 2 with an empty stream and "skipped launch"
   on standard error.
3. The wrapped Claude turn in `test_feature_loop.py`, with a stand-in `itl` that refuses.

The two other steps are isolated, each at the cost of one line: a selection that cannot be recorded prints
"Claude selection unavailable, continuing client" and the client starts (`claude_events.py:26-27`), and a
confirmation that fails is logged after the turn (`feature-loop.sh:538-539`).

#### Read and found correct in cycle 23

One commit, `0a0f7a871095`: the loop script, a new observer (`llm-dlc/tools/claude_events.py`), the turn reader
(`client_events.py`), the demonstration, its tests and two documents. No engine code changes. Checked on an
export of that tree with cycle 19's release binary.

**A run that did not ask.** Without the controller's two variables `run_claude` starts the same command as
before: `wrapper` is empty, a `/compact` turn is never wrapped, and the function returns the pipeline's status,
which it now keeps in a local before returning (the script runs with `set -uo pipefail` and no `-e`, so the
extra line changes nothing). The three call sites all pass the stream file that the new lines read.

**The wrapped turn.** Around the stand-in: the client's exit status reaches the loop (7 as 7) and is recorded
beside the outcome the stream reports, "result success · shell status 7", the two kept apart as the page says.
A first turn, a resumed one and a summary each end with a selection, the observed stream, the supply, the
binding and the result, and `turns` shows the session, "observed stdout", the tool and the result. The prompt is
recorded as a digest; the demonstration checks that its text is nowhere in the journal.

**What it cannot confirm, it leaves unconfirmed.** A turn of a kind other than cycle or summary starts with
"Claude selection unavailable, continuing client". A client that reports another session than the one asked
for, one line of 3 MiB, and 40 MB of lines each reach the loop whole, as many bytes as the bare client
writes; the recorder says "tool capture unavailable", the confirmation exits 1 and is logged, and `turns` shows
the selection with "no recorded result". The documentation says as much. How near that limit is: this run's
own turn, read for its sizes alone, stood at 14.4 MB in 8,526 lines after 4.7 hours, its longest line 267 KB.
At that rate a cycle passes the recorder's 32 MiB after about eleven hours, and the factory then shows it with
no result and no tool, though the loop has both.

**The outcome's name.** A turn the recorder calls failed is recorded as `error_during_execution` whatever
subtype its result row carried (`claude_events.py:90`), the word the other two clients' rows use; the stream's
own row keeps `failed`. Not a finding.

**Cost.** One turn pays 0.16 s on an empty journal, 0.10 before and around the client and 0.06 after it, and
0.5 s behind 12,771 events (0.31 and 0.17).

**The demonstrations, the tests and the merge.** The three demonstrations end with exit 0 and 95, 95 and 96
events, and add none on a repeat. The documented Claude walkthrough shows "observed stdout" in `itl show
--tools` and in `turns`, with the same tool event in both, and the nine reports exit 0 on its snapshot. The 30
tests of `test_factory_events.py` and the 15 of `test_feature_loop.py` pass. A trial merge of this run's tip
with `0a0f7a871095` conflicts only in the generated test inventory and one trace manifest.

**The boundary.** The host is the loop script, as for E40, and the switch is the controller's. No file of the
queue, the operational writer, an external service or the publication settings changes.

### E56, briefly

- **E56, five views behind every writer view (low, reproduced).** Cycle 24's `claim_events.connect_turns` gives
  each turn the plans it checked or revised. It reads only the plans those turns name, which is the scoped
  form E53 and E54 ask for, and then builds them with the claims reader, `_plans`, whose first act is to read
  every writer view of a review in the journal (`llm-dlc/tools/claim_events.py:345-351,446-458`). `turns` calls
  it for the turns it prints and `legs` for all of them (`factory_events.py:443-445,605-610,638-641`). On the
  demonstration's journal (96 events), with cycle 23's tools beside cycle 24's on copies: as recorded all nine
  views exit 0 under both. After one `ViewPublished` row of a review under another repository's source,
  appended through `Events.append`, cycle 23 stops `claims`, `jobs` and `submissions` (E54) and cycle 24 stops
  those and `turns` ("inconsistent plan observations for client turn") and `legs` ("inconsistent client, plan or
  job observations"). E54's worker row still stops `jobs` alone. Without a turn that checked a plan, `turns`
  and `legs` do not reach the reader.

  *Failing scenario.* E54's, with two more views lost: the session's turns and the controller's legs, which
  are the views a person opens first to see what a run did. *Fix:* E54's. `review_editions` leaves out and
  reports a view it cannot read; or `connect_turns` asks for the editions of the cases it shows.

#### Read and found correct in cycle 24

Two commits. `cf54444f0ce0` is Python under `llm-dlc/tools` and two documents: the plan observer, the claims
reader, the turn and leg reports. `f38257a327ad` adds `itl why --json` to the engine's command line
(`engine/cli/src/main.rs`, `report.rs`, `sessions.rs`, one test in `tests/adoption.rs`), `Events.contributions`
to the Python client and `turns --commit` to the factory tool. Checked on an export of `f38257a327ad` with a
release build of it.

**The JSON form of `why`.** In a new repository: on an empty journal it prints the schema, the commit, no
assertion and a null head, as documented; with a recorded step and no link, the head and no assertion; with a
whole-session link, the assertion with scope `session` and the session's one invocation; from inside an
invocation that is still running and links itself, both assertions and that invocation with a null outcome;
after the link is withdrawn, the assertion with `withdrawn_by` set and the invocation gone. From a snapshot and
at the head it returned, it prints the bytes the live journal prints. With `--at`, a missing or symbolic
revision is refused ("expected a full lowercase Git object ID"), `--file --json` takes `--json` for the path as
its comment says, and `HEAD --file f --json` is refused with the usage. `Events.contributions` refuses a
revision that is empty, not a string or starts with a dash. The text form prints the same from cycle 19's
build and from cycle 24's, live, from a snapshot and at a head, and the new binary reads a journal that cycle
19's wrote.

**From a commit to a plan check.** The block of *Follow a plan check from a commit*, run as printed on the
demonstration: `why COMMIT --offline` shows the one-invocation assertion; `turns --commit` shows that turn with
the commit, the assertion, "PlanChecked … revision 0", three claims, the matching execution and six judgments,
each under its accepted review; `turns --invocation STEP` shows no review at the submission head, the matching
execution at the execution head, and the judgments at the end.

**The plan observer.** `claim_events.record`, E26's hook, now looks up the slot an older build would have used
before it appends (`claim_events.py:79`), one more call of the binary for each check made under a recorded
invocation: 2 to 4 ms of a first record of 110 ms and of a repeat of 11. The key and the inputs of a plan
action have not changed since cycle 6, so the new check of each action in the claims reader accepts the rows
of every earlier build, by reading.

**The retained journals.** On the seven retained rounds (1,580 events) and on every retained review (12,771),
neither of which holds a client turn, cycle 24's `claims`, `rounds`, `jobs`, `turns`, `legs`, `cases` and
`submissions` print the bytes cycle 22's print.

**The demonstrations, the tests and the merge.** The three demonstrations end with exit 0 and 96, 96 and 97
events, and add none on a repeat. The 32 tests of `test_factory_events.py`, 28 of `test_project_plan.py` and
nine of `test_round_events.py` pass, and the 36 of the engine's `adoption` test. A trial merge of this run's
tip with `f38257a327ad` conflicts only in the generated test inventory and one trace manifest. No file of the
queue, the operational writer, an external service or the publication settings changes, and no hook is new.

#### Read and found correct in cycle 25

Two commits. `a5c12325ed31` changes the engine's journal and the local recorder (`engine/src/journal.rs`,
`engine/local/src/lib.rs`, one test of each). `c6db9146880e` adds `Events.append_batches` to the Python client
and pages to the discovery adapter (`llm-dlc/tools/discovery_events.py`), and has the import commands of
`factory_events.py` and `writer_events.py` use the client's batches. Checked on an export of `c6db9146880e` with a
release build of it.

**One decode an append, where E1 counted two.** A writer used to read the journal to build its view
(`Store::history`) and again to open it for writing (`Journal::resume`), each time decoding every frame and
replaying every event. `LocalResume::prepare` (`engine/src/journal.rs:97-112`) now does the first for both: it
keeps the checked state for the writer, hands the caller a fork of it as the history, and remembers the digest
of the header and of every frame. `LocalResume::resume` (`:117-128`) then locks the file, reads every frame
again, recomputes its digest (`read_frame`, `checksum`), requires the same sequence and the exact end, and
attaches the state. What is no longer done twice is the decoding and the replay; a frame's digest is over its
whole payload, and a batch's payload names its parent, so the same sequence of digests is the same content. The
read in `prepare` holds no lock on the file, as the reader's never did; the recorder's lock on the folder is
held throughout, and `resume` would refuse a file that changed in between. The recorder's only writers come
through `indexed` (`engine/local/src/lib.rs:132-140,216-238`), so the "missing verified writer" of `:288` cannot
be reached from outside.

Measured in a scratch repository whose journal holds 34,900 events in 10.9 MB, nine appends of one event
from each build in turn: median 212 ms for cycle 24's build and 167 ms for cycle 25's (the commit says 219 and
169 on 40,000). The seven syncs of E1 are as they were. `events --json` prints the same 77 MB from the builds
of cycles 19, 24 and 25 after the two newer ones appended in turn, so the file's format has not moved. On
copies of that journal the two builds do the same, to the word and the exit status, and leave the file as it
was: a stale tail ("journal continues past the expected head"), one bit changed in an early frame ("corrupt
journal frame"), the last 200 bytes gone ("failed to fill whole buffer"), the file's lock held by another
process ("operation would block", and the next append goes through). An append killed between its intent and
its end, found by killing at a moving point until the `tip` held a pending batch: a read and a lookup refuse
("unfinished append, next recording will reconcile it"), an empty append reconciles it, the event is then
found, and the next append goes through, under both builds. The engine's `event_engine` test passes with 162
tests and the recorder's one test passes.

**The merge with this run's line.** Both lines change `engine/src/journal.rs` since they parted (this run's
`c21346980e17` and the events run's `a5c12325ed31`), and git merges the file without a conflict. The merged
engine was written out and built: the 162 tests of `event_engine` and the recorder's test pass, and its
binary appends to the same journal in about 100 ms (three appends: 106, 94 and 106 ms) and prints the bytes
cycle 25's prints. The whole trial merge conflicts only in the generated test inventory and one trace
manifest.

**`append_batches`.** The client cuts a stream at 4,095 rows or 8 MiB of the bytes it sends, and the engine
refuses a batch over 4,096 observations or 8 MiB of its own encoding of them (`engine/local/src/lib.rs:276-278`),
so the two measures could disagree. They did not where tried, on the real binary: 9,000 rows of 300 B (two
batches of 4,095 rows and one of 811, with the closing row), 9,000 rows of 2.1 KB (batches of 8,387,425 and
8,388,535 B, the limit being 8,388,608), 40 rows of 400 KB, and 4,200 rows whose size is in what the journal
keeps of a row, 55 to 57 inputs each (a batch of 8,388,322 B in 4,047 rows): every batch was accepted.

**Paged discovery cuts.** A scan adds one row for each receipt, in the receipts' order, and refuses a repeated
one, so the slices `_cut` takes from the group by position are the receipts its pages name
(`discovery_events.py:10-83,124-161`). On the real binary, with the retained export of 106 receipts: a poll of
100 offers 102 rows (the receipts, one page, the cut); the export then offers 44 (the 42 receipts after the
page, the cut and the export's receipt) and adds 8; the export again adds none; a poll of 36, under one page,
writes a flat cut as before. With the page set to 8 in the test process, to have 13 pages: polls of 5, 20, 21,
30, 64, 100, 106, 106, 50 and 104 receipts leave nine cuts and 13 pages, `status` answers each cut with its own
count and the longest with the export's roster digest, and a poll that only completes what the journal holds
offers one to three rows. The same after two flat cuts of 100 and 106 written first, as an installation from
before the pages would hold: the flat cuts keep their form, a repeat of one offers every row again as the
comment at `:142-143` says it must, and the shorter cuts beside them are paged and read. A poll that moves
more than two pages ahead of the journal offers everything, since only the last two pages are looked up
(`:138-139`); the journal takes the repeats as unchanged. `merge_discovery.py` catches whatever the recording
raises, the new `HistoryError` included (`merge_discovery.py:617-623`), and records only when
`ITL_EVENT_CLI` is set, as before.

**An earlier version of the tools on a paged journal.** Cycle 24's tools on the journal cycle 25's wrote (cuts
of 36, 96, 100 and 106 receipts, three of them paged): `status` stops with "independent discovery histories,
select --cut from …", which is not what happened, and an import of the same export stops with "conflicting
occurrence", since a paged cut has the identity of the flat one. Neither writes. The cut row carries version
2, which is what a later reader would check. Not a finding: nothing in cycle 25's code can change what the
earlier code says. A line in `llm-dlc/factory-events.md` beside "linked pages of 64" (`:644`) would tell a
reader that a checkout moved back before this commit cannot read such a history.

**The reports, the demonstrations and the tests.** On the journal of every retained review (12,771 events), on
the two of the retained rounds and on cycle 24's demonstration journal, cycle 25's `claims`, `rounds`, `jobs`,
`turns`, `legs`, `cases`, `submissions`, `briefs` and `releases` print the bytes cycle 24's print. The three
demonstrations end with exit 0 and 96, 96 and 97 events, and add none on a repeat. The 33 tests of
`test_factory_events.py`, 28 of `test_project_plan.py`, nine of `test_round_events.py` and three of
`engine/python/test_events.py` pass. No file of the queue, the operational writer, an external service or the
publication settings changes: `writer_events.py` is the events run's reader of the writer's records, and the
discovery hook is the one that was there.

#### Read and found correct in cycle 26

Two commits. `80ddb12eff79` adds `--events-if-available` to `itl run` (`engine/cli/src/capture.rs`, one line of
help in `main.rs`, one test in `tests/adoption.rs`) and has the loop use it (`llm-dlc/tools/feature-loop.sh`,
`claude_events.py`). `dbc370e453c3` is Python: the plan observer and the claims reader (`claim_events.py`), two
lines of `project_plan.py`, and the reports. Checked on an export of `dbc370e453c3` with a release build of it.

**E40 and E55 are fixed.** With the flag, a start that cannot be recorded prints "itl: capture gap (…),
continuing without recording", takes every `ITL_EVENT_` variable out of the environment and replaces the
recorder with the command (`capture.rs:220-230,292,304-306`). It refuses `--once`, `--request` and
`--context-from` (`:286-288`), and plain `--events` is as strict as it was. The loop asks the binary's help for
the flag before it starts anything, and goes on without a wrapper when the binary does not answer or does not
know it (`feature-loop.sh:468-481`). For Claude Code the invocation now comes back from the turn itself: the
helper writes it to a file the loop made for this turn (`claude_events.py:32-36`), and the loop confirms the
turn only with what it reads there (`feature-loop.sh:537-545`); `itl id` and `--once` are gone from the path.

The turn was driven by hand as the script does, around the stand-in client of cycle 23's check. Recorded as
before when nothing is in the way: status 0 and 7 passed on, the first and the resumed turn confirmed, a lock
held one second waited out. With the journal's lock held five seconds: the client runs once after 2.1 s, its
624 bytes reach the loop, status 0 or 7 comes back, the gap is on standard error, and no confirmation is
tried, where cycle 23's script ended the run. With a binary path that names no file, and with cycle 25's
binary: the client runs unwrapped in under 50 ms. The recorder alone under a held lock: with the new flag the
child runs with none of three stale `ITL_EVENT_` variables and its status 5 comes back; `--events` exits 2 and
starts nothing; a plain `run` starts the child, as before. With `--once` the flag is refused, and a program
that does not exist gives 127. No file of a turn is left behind. An un-opted loop passes through none of the
new lines, and the 16 tests of `test_feature_loop.py` pass.

**A plan check that stops at a blocker.** The observer in `project_plan.py` is the one that was there, behind
`ITL_EVENT_CLI`, and now says `PlanCheckBlocked` when the check's answer holds a first blocker
(`project_plan.py:436`). The export holds 26 plans with a blocker, with 127 claims, as the commit says. On the
document's example, Spring Boot 51173, with the real binary: a check under `itl run --events` exits 0 with its
question and its blocker and records the plan, a `PlanBlockerRecorded` row and one `PlanCheckBlocked`; a second
check adds one more action, as a second `PlanChecked` did; `claims offline-smoke` prints both and the registered
blocker. On a journal in which cycle 25's tools recorded the same plan and a check of it (as `PlanChecked`):
cycle 26's `claims` prints the bytes cycle 25's prints, an import with `--plan-only` adds the one blocker row
and nothing else, and later checks are `PlanCheckBlocked`. Cycle 25's tools read every one of these journals
and print what they printed before the new rows, which they pass over. Under an invocation the journal does
not hold, the check exits 0, the registration is saved and standard error says "ITL plan action unconfirmed
(ValueError). Registration saved." (`claim_events.py:94-105`). A check takes 124 ms with the observer and 95
without. A blocker row that is not the plan's would stop `claims`, `turns` and `legs` as the rows of E53 to E56
do (`claim_events.py:341-350`), by reading; it is the same family and has the same fix.

**The reports, the demonstrations, the tests and the merge.** On the journal of every retained review (12,771
events) and of the retained rounds, cycle 26's nine reports print the bytes cycle 25's print. The three
demonstrations end with exit 0 and 96, 96 and 97 events, and add none on a repeat. The 33 tests of
`test_factory_events.py`, 30 of `test_project_plan.py` and nine of `test_round_events.py` pass, and the 37 of the
engine's `adoption` test, one of them new. A trial merge of
this run's tip with `dbc370e453c3` conflicts only in the generated test inventory and one trace manifest. No
file of the queue, the operational writer, an external service or the publication settings changes; the two
hooks are the ones that were there, each behind its variable.

### E57, briefly

- **E57, one client row that does not read ends the linking of captures (low, reproduced).** Cycle 27 gives the
  turn reader a callback for a row it cannot read, and the three views pass one
  (`llm-dlc/tools/client_events.py:219-224,304-306`, `llm-dlc/tools/factory_events.py:404-406,648`). Without a
  callback the reader raises, as it did, and `import_capture` calls it without one, over every row of the
  journal, to find the one turn whose result it was given (`factory_events.py:100-101`). The command turns any
  error into "cannot verify the result binding, main-stream receipt and sealed capture" (`:754-759`). On a copy
  of the demonstration's journal, with the demonstration's own result, receipt and private store, the import
  answers "0 new observations", the capture being linked already. After one `ToolStarted` row under
  `agent-client/codex` with no `attempt`, appended through `Events.append`, the same command is refused with
  that sentence, by cycle 26's tools and by cycle 27's, while cycle 27's `turns` prints the turn and names the
  row. After a `JobResolved` row with nothing returned the import still answers: the turn reader does not read
  job rows.

  *Failing scenario.* Any program may append under a client's source name, and the journal keeps what it is
  given. From the first such row no capture of any turn can be linked in that worktree's journal, and the
  message sends a person to the binding, the receipt and the store, none of which is at fault; `turns` would
  show the cause. *Fix:* the import passes the callback and prints the gaps as the views do. It gives nothing
  up: it still requires the one turn it was asked for, with a binding and the receipt's thread, and a turn
  whose own selection or binding row does not read has neither.

#### Read and found correct in cycle 27

Two commits, both Python, with no change to the engine: checked on an export of `1c56cf67aca8` with cycle 26's
build of the binary, and with cycle 26's tools and job reader in a folder beside its own.

**E52 is fixed.** `7a6dffdef112`: for a membership that links a published source review, the round reader
first reads the case in the trusted copy. When any part of it does not check, it reads the six case files, and
the routing and plan revisions that are there, from the commit the membership pins, through local git objects
alone (no fetch: `GIT_NO_LAZY_FETCH`, no protocol allowed), into a folder of its own, and applies the same
Java checks there (`llm-dlc/tools/round_events.py:50-68,181-207,234`). The routing's digest is now checked
against the pair as well (`:37`). An explicit `import-java --workflow` stays bound to the case it is given.
Tried in a copy of the export that is a git repository holding the three pinned commits, on round 2 of the
first retained parent, whose three memberships all link a review. As retained: 14 observations and no git
call. With a later edition of one review, with its review one newline longer, its routing gone, its admission
an empty object, its plan gone, and with every file of the case gone: the same 14 observations, row for row,
after four git calls and about 10 ms more; `--runs` gives the same. From the command line, with the review on
disk really replaced: 14 events with the ids of the intact import, none on a repeat or with `--runs`, and
`rounds --json` prints the same bytes. In a copy whose git folder does not hold the commit: "cannot verify
linked source review for SLOT at COMMIT. Restore the matching case files or the local publication commit.",
exit 2, nothing appended. The queue's opt-in hook (E51) calls the same reader, so it recovers the same way
and may now read git objects and write that folder under the temporary directory. The recovery says nothing:
no line tells a person that the copy's edition was passed over.

**E13 and E42 are fixed for the rows a client or a submission writes.** `1c56cf67aca8`: the turn reader checks
the fields it will use before a row can open a turn, bind a thread or close a tool call
(`client_events.py:189-216`), the job reader the same for a submission and a resolution
(`jobs/job_events.py:229-285,309-323`), and each hands a row that fails to a callback. The three views pass one
that prints "ITL history gap · skipped ID SOURCE KIND" on standard error (`factory_events.py:404-406`).

- *The findings' own rows*, appended to copies of the demonstration's journal: one `JobResolved` row under
  `jobs/direct` with nothing returned, and one `ToolStarted` row with no `attempt`. Cycle 26's `jobs`, `jobs
  JOB`, `turns` and `legs` exit 2 after either. Cycle 27's print the 10,516, 2,959, 5,005 and 4,847 bytes they
  print on the intact journal and name the row.
- *Six more*: a tool finish that names no tool, a thread binding with no thread, a resolution that returns no
  job (each stops the three views under cycle 26); a selection with no session (cycle 26 prints a turn of it
  and stops `legs`), a submission with no request (cycle 26 links it to the turn), a capture with no digest.
  Cycle 27 names each and prints the intact journal's bytes.
- *One field at a time.* Each of the 40 client, capture, submission and resolution rows of the three
  demonstrations' journals was damaged in one field (gone, null, 0, empty text, a list, an object, another
  text, true; one level down; the inputs emptied, cut, reversed, lengthened), and the three views run in
  process as the command line runs them, as text and as JSON: 2,183 damaged rows, 13,098 runs. None ended in
  an exception nobody caught. `turns` and `jobs` never stopped. 1,988 runs of each view named a gap. `legs`
  refused 66: a selection that names a controller's binding while its run, phase or session is not the
  controller's ("turn refers to a different controller", `run_events.py:153`), which the cycle's document
  counts as controller evidence and leaves strict.
- *What still stops, as the commit says.* E54's worker row stops `jobs`, and E54's and E56's writer view stops
  `claims`, `jobs`, `turns`, `legs` and `submissions`, under cycle 27 as under cycle 26 (both run again). E53's
  link was not run again; `round_plans.py` is unchanged.
- *The default is strict.* `job_activity(rows)` and `client_events.turns(rows)` raise without a callback, which
  is what the demonstration relies on, and what the capture import meets (E57).

A remark, not a finding: a report with a gap exits 0 and its `--json` is the array it always was, so a program
that reads standard output alone takes a partial report for a whole one. The document says so. A count of the
gaps in the JSON form, or an exit code a caller can ask for, would let a program tell.

**The reports, the demonstrations, the tests and the merge.** On 26 journals, each of the nine reports, as text
and as JSON, prints under cycle 27 the bytes, exit code and standard error it prints under cycle 26: the
journal of every retained review (12,771 events, 11.4 MB printed in 5.4 s against 5.5), the two of the round
above, and 23 demonstration journals kept from cycles 20 to 27. The three demonstrations end with exit 0 and
96, 96 and 97 events, and add none on a repeat. The 34 tests of `test_factory_events.py`, ten of
`test_round_events.py` and ten of `jobs/test_batch_observation.py` pass. A trial merge of this run's tip with
`1c56cf67aca8` conflicts only in the generated test inventory and one trace manifest. No file of the queue,
the operational writer, an external service or the publication settings changes: `jobs/job_events.py` changes
in its reader `progress` alone, which the views and the demonstration call.

#### Read and found correct in cycle 28

Two commits. `13f373aae1af` is Python: `--at HEAD` for the `--history` views of the writer's status, the brief
intake and the test-cost history, the same option's checks in merge discovery and rounds, and a demonstration
that saves eight journal heads. `cd6013584db1` is the engine's command line: `itl events reactions --session
ID`, the same selection for the preview in `itl show`, and `Events.reactions(session=...)`. Checked on an
export of `cd6013584db1` with a release build of it and cycle 27's tools in a folder beside its own.

**Reactions within a session.** `session_inputs` collects the session, the invocations recorded under it and
each pick whose winner is already among them, in one pass over the steps in their order
(`engine/cli/src/events.rs:372-383`). The preview and `events reactions --session` both take that set
(`:385-390,658-675`), and the reader takes a set of roots where it took one ID
(`engine/cli/src/events/reactions.rs:104-110`). Tried by hand in a disposable repository, cycle 26's binary
beside cycle 28's: a first step that emits two events citing itself under four handlers, a second step,
another session with two steps, a pick between the two sessions' steps that the first session's step wins,
and five more events that cite the session, its steps, the other session's steps and the pick: 13 reactions.
Of 46 commands (`events reactions` alone and with `--from` each of seven IDs, as text and JSON, at the head
and at an earlier one; `show` for each session and step; `sessions`, `log`, `events`), 43 print the same
bytes with the same exit under both binaries. The three that differ are `show` of the first session, in the
line the commit rewrites: "All worktree reactions → itl events reactions" is now "See all reactions → itl
events reactions --session ID", with the `--at` it was asked with. `--session` lists 11 for the first session
(its eight, the shared one, the decision's and the one that cites the session itself) and 3 for the second,
each request once, and `show` says 11 and 3. At the earlier head the first session has its 8, and the second,
which did not exist then, is refused. An invocation's ID, an unknown ID, both selectors in either order, one
selector twice and `events --session` end with exit 2 and "unknown session" or the usage line. The Python
client returns the same lists (11; 2 with `focus` on the session; 9 on the step) and refuses both selectors
together before it starts the binary. `itl pick` refuses a pick as a candidate ("expected a prior
invocation"), so no decision can win another and the one pass is enough.

**Views at a saved head.** The three demonstrations end with exit 0 and 97, 97 and 98 events, one more than
before (the last scan's backlog summary), add none on a repeat, and save eight heads. In the Codex
demonstration's snapshot the heads hold 9, 15, 20, 34, 49, 64, 93 and 97 events. Each of the nine reports, as
text and as JSON, exits 0 at each of them (144 runs), and at the final head prints the bytes it prints with no
`--at`. The document's walk at the pending review holds: one intake decision for the brief, two `review-intake`
deliveries outstanding, one test timing, and the `bytes` claim with both attempts and no judgment; with no
`--at` both deliveries are done, the test-cost history has its estimate, the claim its two reviewed sides, and
the writer's own test-cost delivery is still pending. An empty revision, one that is not hex and one of
another journal are refused ("unknown journal revision"), by `test_costs.py history` in one line with exit 1
(`lib/tools/test_costs.py:1751-1755`), and a writer cut recorded after the selected head is refused
("expected a recorded DeliveriesObserved event ID"). The writer's status and the intake's `show` were read
through the calls their command lines make, not through `sync.py` and `brief_queue.py` in the export.

**The boundary.** `13f373aae1af` edits the operational writer's command file again, in the argument checks of
`status` (`llm-dlc/tools/sync_commands/writer.py:260-272`): a plain `status` passes the new loop as it passed
the old line, `status --history` gains `--at`, and `status --itl PATH` with no `--history`, which was accepted
and ignored, is now refused, as `--cut` was and `--at` is. `brief_intake.py`, `merge_discovery.py` and
`rounds.py` change in the same checks alone: an empty `--at` with no `--history` is refused where it passed.
Nothing the writer, the queue or the discovery does changes, no hook is added, and no file of an external
service or of the publication settings is touched.

**The reports, the tests and the merge.** On 23 journals (the 12,771 events of every retained review, the
round of cycle 27 and 21 demonstration journals kept from cycles 20 to 28) each of the nine reports, as text
and as JSON, prints under cycle 28's tools the bytes, exit code and standard error it prints under cycle
27's, both with cycle 28's binary. The 35 tests of `test_factory_events.py`, 18 of `test_brief_intake.py` and
four of `lib/tools/test_cost_observations.py` pass, and the 37 of the engine's `adoption` test. A trial merge
of this run's tip with `cd6013584db1` conflicts only in the generated test inventory and one trace manifest.

### E58, briefly

- **E58, `legs` and `briefs` end in a traceback at one row that lacks a field (low, reproduced).** The
  controller reader takes a launch, a continuation, a start or an end from any row under a `writer/` source
  with one of those kinds, and reads `data["payload"]["repository"]` before it checks anything
  (`llm-dlc/tools/run_events.py:110-113`). The command line catches `ValueError` from it, the reader's own
  refusals, and nothing else (`llm-dlc/tools/factory_events.py:663-668`). The intake reader builds an admission
  from `data["commit"]` of any `BriefAdmitted` row under `intake` (`llm-dlc/tools/intake_events.py:161-163`),
  and `briefs` calls it with no handler at all (`factory_events.py:649-651`). Both are as their first commits
  left them (`ba945700bd15`, `4159166d79bf`); cycle 29 is where the other reports learned to name such a row,
  and where its review damaged these rows for the first time. Reproduced from the command line on copies of
  the demonstration's journal, with one row appended through `Events.append`, under cycle 28's tools and under
  cycle 29's alike:

  | The appended row | `legs` | `briefs` |
  |---|---|---|
  | a `LaunchAgentLeg` under `writer/local-factory` with no `payload` | exit 1, a ten-line traceback ending `KeyError: 'payload'` | as on the intact journal |
  | a `ContinueRun` there whose `payload` is null | exit 1, a traceback ending `TypeError: 'NoneType' object is not subscriptable` | as on the intact journal |
  | an `AgentLegBound` under `writer-run/local-factory` without its `brief` | exit 2, "unmatched controller binding" | as on the intact journal |
  | a `BriefAdmitted` under `intake` without its `commit` | as on the intact journal | exit 1, a traceback ending `KeyError: 'commit'` |

  `turns` and `jobs` print the intact journal's bytes after each. In the damage of one field at a time
  ([below](#read-and-found-correct-in-cycle-29)), 66 of 30,762 runs end this way under either version, 53 of
  `legs` and 13 of `briefs`.

  *Failing scenario.* Any program may append under these source names, and the journal keeps what it is given.
  From the first such row `legs`, or `briefs`, prints a traceback for every run and every brief of that
  journal, with exit 1 where a caller that tells a refusal from a failure expects 2, and the traceback names a
  line of the reader, not the row. The cycle's document allows a controller row to stop a report; it does not
  describe a report that ends in an exception. *Fix:* the two readers check a row's fields before they use
  them, as the turn and job readers do since cycle 27, and hand a row that fails to the callback; or, at the
  least, `legs` and `briefs` catch what the other reports catch and refuse in one line.

#### Read and found correct in cycle 29

Two commits, both Python, with no change to the engine: checked on an export of `8f6c9ed9a7a5` with cycle 28's
build of the binary, and with cycle 28's tools in a folder beside its own.

**E53, E54 and E56 are fixed.** `2d0a1be00927` builds one checked index of the evidence rows for each read
(`llm-dlc/tools/job_evidence.py:11,70,184,216`). A worker row, a measurement reuse or a judgment is read whole
before any part of it is attached (`llm-dlc/tools/factory_events.py:409-417`); one that fails goes to the
caller's callback, and what relied on it is withheld: a judgment on a rejected worker observation, a review
edition with a rejected judgment. Merge links and review editions go the same way
(`llm-dlc/tools/round_plans.py:40-60`, `llm-dlc/tools/writer_events.py:94-126`). `claims`, `rounds`,
`submissions` and the plan reader of `turns` and `legs` pass the callback that prints "ITL history gap ·
skipped ID SOURCE KIND" (`factory_events.py:657-733`, `llm-dlc/tools/claim_events.py:385-390,464-465,492-504`).

- *The findings' own rows*, appended to copies of two journals and read from the command line by both
  versions. E54's worker row, a `CheckerExecuted` row of a job under another key, on the demonstration's
  journal: cycle 28's `jobs` and `jobs JOB` exit 2; cycle 29's `claims`, `jobs`, `turns`, `legs`, `submissions`
  and `jobs JOB` print reports of the intact journal's sizes (12,336, 10,516, 5,005, 4,847, 3,559 and 2,959
  bytes), each with one gap line. E54's and E56's writer view, a `ViewPublished` row of a review under another
  repository's source: cycle 28 exits 2 in those six; cycle 29 prints the same six, each with one gap line.
  E53's link, a second `RoundPlanLinked` row that names another membership, on the journal of the seven
  retained rounds (1,616 events): cycle 28's `claims`, `rounds` and `jobs` exit 2; cycle 29's print the intact
  journal's bytes, each with one gap line. The rows of cycle 27's check behave under cycle 29 as under cycle 28.
- *One field at a time.* Each of the 83 rows of the Codex demonstration's journal that no client, capture,
  submission or resolution wrote was damaged in one field (gone, null, 0, another text, an object; one level
  down; the inputs emptied, cut, reversed, lengthened), 3,418 damaged rows, and the nine reports run in process
  on each as the command line runs them, with `--json`: 30,762 runs for each version.

  | What a run did | Cycle 28 | Cycle 29 |
  |---|---:|---:|
  | refused in one line, exit 2 | 2,207 | 1,235 |
  | printed, and named the row | 0 | 2,230 |
  | printed other bytes than the intact journal's, and named nothing | 1,600 | 1,183 |
  | ended in a traceback (E58) | 66 | 66 |
  | printed the intact journal's bytes, and named nothing | 26,889 | 26,048 |

  Of cycle 28's 2,207 refusals, 933 now print and name the row, 1,233 stay and 41 print without naming it. Of
  the 1,600 runs in which it printed less, or otherwise, without a word, 456 now name the row. In 841 runs that
  printed the intact bytes under cycle 28, cycle 29 names a row and withholds what relied on it: `submissions`
  no longer lists a judgment whose checker row does not read, for one. No damaged `CheckerExecuted`,
  `ClaimReviewed` or `ViewPublished` row stops a report any more (907 refusals under cycle 28).
- *What still stops, as the document says.* The 1,235 refusals are a collector's row in `jobs`, `turns` and
  `legs` (420); a plan, claim, execution or setup registration in `claims`, `jobs`, `turns` and `legs` (480);
  a controller row, or the admission its binding cites, in `legs` (112); the writer's own submission rows in
  `submissions` (98); and a disclosure or delivery row in `releases` (125), a report that has no gap
  convention. On the rounds journal a second `RoundMemberAdmitted`
  row for a slot already admitted still stops `rounds`, under both versions. `import-capture` reads the turns
  as strictly as it did (E57, now `factory_events.py:101`).
- *The 41 that print without naming the row.* In 36, a judgment's plan digest is damaged and the report is
  `turns` or `legs`: those two read the judgments of the plans a turn checked, a row that no longer names its
  plan is outside that selection, and the turn is printed with one judgment fewer and no line, where `claims`,
  `jobs` and `submissions` name the row. In four, a plan check carries no digest and the turn is printed
  without that check. In one, a `ViewPublished` row's payload is an empty object, which is no review's view by
  its shape. A remark, not a finding: the journal only grows, so such a row arrives beside the intact one, and
  the two reports then print what they printed before it.
- *The default is strict.* With one judgment that names no plan, `claim_events.claims(rows)`,
  `writer_events.submissions(rows)` and `factory_events.job_activity(rows, None, evidence=True)` raise; with
  `on_gap=gaps.append` each returns and hands over that one row.

**The queue's rounds command.** `llm-dlc/tools/rounds.py:1055-1059` changes in the one branch that reads a
round's history from a journal, which a person asks for with `--history`: it passes the same callback. Called
as that branch calls it, on the rounds journal with E53's link, the reader returns the seven rounds it returns
from the intact journal (3,488 bytes as JSON) and prints one gap line, where cycle 28's raises and the command
answers "cannot read the selected ITL round history". Nothing the queue does without that option changes, no
hook is added, and no file of the operational writer, an external service or the publication settings is
touched.

**A repeated estimate sends no timing.** `8f6c9ed9a7a5`: `cost_events.timings(history, samples, reuse=True)`
looks its candidates up by ID in groups of 4,096 and leaves a row out only when every field it would send
equals the stored one, compared as canonical JSON so that 1, 1.0 and true stay apart
(`lib/tools/cost_events.py:15,33-50`). A lookup that fails sends its group to the append, which decides as it
always did. The estimator's path asks for reuse (`:91-93`); collection keeps the plain append, now through
`append_batches` (`:67`). Tried in process on a new journal with made-up timings:

| Call | Sent | New events |
|---|---|---:|
| 4,500 timings, collected | two appends, 1,611,739 bytes | 4,500 |
| the same, collected again | the same two appends | 0 |
| the same, by an estimate | two lookups, 157,502 bytes, no append | 0 |
| one timing more, by an estimate | two lookups and one append of 359 bytes | 1 |
| one duration changed, by an estimate | two lookups and one append, which the journal refuses: "conflicting occurrence" | 0 |
| the estimate before it, again | two lookups, no append | 0 |

Each call returns every reference it considered, in the order given. A remark on its cost, not a finding: the
reuse spares the request's bytes and the journal's write lock, not time. With 30,000 timings in the journal
an estimate that reuses them takes 1.18 s, best of three, and a replay of the append 0.97 s. Under a profiler,
0.90 s of the estimate's 1.31 s is the eight lookups, each a process that reads the journal, and 0.24 s the
60,008 encodings of the comparison. At 4,500 timings, about the size of the commit's own walk, both take a
tenth of a second.

**The reports, the demonstrations, the tests and the merge.** On 27 journals (the 12,771 events of every
retained review, the seven retained rounds, the round of cycle 27 and 24 demonstration journals kept from
cycles 20 to 29) each of the nine reports, as text and as JSON, prints under cycle 29's tools the bytes, exit
code and standard error it prints under cycle 28's: 5.4 s against 5.2 on the largest. The three demonstrations
end with exit 0 and 97, 97 and 98 events, and add none on a repeat. The 36 tests of `test_factory_events.py`,
ten of `test_round_events.py` and five of `lib/tools/test_cost_observations.py` pass. A trial merge of this
run's tip with `8f6c9ed9a7a5` conflicts only in the generated test inventory and one trace manifest.

### E59, briefly

- **E59, readers that share the lock can keep a writer out (medium, reproduced).** `Store::lock` takes the
  directory lock shared for a reader and exclusive for a writer, and either kind tries every 5 ms for two
  seconds (`engine/local/src/lib.rs:177-191`). A shared lock is granted while any other reader holds one, so
  a writer gets in only at a look that finds no reader at all, and a reader that arrives while the writer
  waits goes ahead of it. Under cycle 28 every holder was exclusive, a writer's look competed with one
  reader's at each release, and readers delayed an append by about one read each. Measured in a new repository
  and state folder, with loops that run `itl events --json` back to back and single-event appends made one
  after the other through the Python client:

  | Journal | Reader loops | Appends made, cycle 28 | Appends made, cycle 30 |
  |---|---:|---|---|
  | 3,000 events, 1.9 MB, a read 22 ms | 2 | 30 of 30, median 77 ms | 30 of 30, median 125 ms |
  | | 4 | 30 of 30, median 96 ms | 13 of 30 |
  | | 8 | 30 of 30, median 133 ms | 0 of 30 |
  | 30,000 events, 19 MB, a read 152 ms | 1 | 12 of 12, median 312 ms | 12 of 12, median 294 ms |
  | | 2 | 12 of 12, median 480 ms | 6 of 12 |
  | | 3 | 12 of 12, median 647 ms, slowest 1.57 s | 1 of 12 |

  Each refusal comes after 2.0 s with "itl: lock acquisition failed because the operation would block". The
  commit's gain is as real, and measured on the same journals. Of 16 readers started at once on the 30,000
  events cycle 28 refuses 2, and of 32, 18; cycle 30 refuses none and all 32 are done in 0.36 s. Behind loops
  of the factory's own job report, which spends most of each turn in Python and so leaves the lock free
  between reads, cycle 28 makes 12 of 12 appends with 4 loops, 8 with 9 and 6 with 18, and cycle 30 makes all
  12 each time, at a median of 347 to 498 ms.

  *Failing scenario.* What holds the lock nearly all the time is a program that reads in a row: a script that
  looks events up one call after another (the run's own check of this commit makes 105 such lookups), a view
  that walks the journal a page a process, a watch on `itl log`. Two of them on a journal that a few weeks of
  factory work reach, and every recorder beside them fails half the time: `itl run --events` starts nothing
  (E40's refusal), or with `--events-if-available` runs the turn unrecorded; an observer in a host loses its
  observation; an import ends with nothing written. Nothing tells the readers they are in anyone's way.
  *Fix:* let a waiting writer stop new readers. One way with locks alone: a second lock file that a writer
  takes exclusively before it asks for the directory lock and holds until it has it, and that each reader
  takes shared, and releases, before it asks for the directory lock. Readers at work finish, new ones queue
  behind the writer, and an append waits one read at most, as it did, while readers still overlap each other.

#### Read and found correct in cycle 30

Three commits. `886a4dd5eda3` is the engine's command line and the Python client: an append can name the
launch it comes from. `35a96213316f` is Python: what the factory's observers and the client adapter do when
that launch is of another journal. `1d6979e6e0dd` is the store's lock (E59). Checked on an export of
`1d6979e6e0dd` with a release build of it, and with cycle 29's tools, client and job reader in a folder
beside its own.

**An append checked against its own start.** `itl run --events` now gives the child `ITL_EVENT_START`, the
journal revision at which the start was committed (`engine/cli/src/capture.rs:323-326`), and `itl events
append --launch INVOCATION HEAD` opens the writer, looks for the group that ends at that revision and holds a
start of that invocation, and refuses without one, with exit 4 and "launch unavailable in this journal",
before anything is staged (`engine/cli/src/events.rs:225-236,666-673`). `Events.launched()` passes the pair
with every append (`engine/python/itl_events.py:100-125`). Tried by hand in a repository with a second
linked worktree, one state folder for both:

- The same `--once` ID starts a run in each worktree, as before, and each child appends to its own journal.
- A child started in the first worktree that writes into the second (`Events.launched(root=B)`), where the
  ID is the start of another launch: refused, `LaunchUnavailable`, the second journal holds what it held. So
  are an emit with a handler, which does not run, and nine thousand rows in batches, of which none is written.
  The earlier binary and client add the row there.
- In its own journal: two appends with a plain append between them, an emit whose handler runs, and nine
  thousand rows in batches all go through.
- From the command line: the pair of one launch is taken, and refused in the other worktree; a head in
  capitals, one of 63 digits, a missing head and an unknown option end with exit 2 and the usage line; a word
  that is no ID with exit 2; another launch's ID with this head, and this ID with a head of zeros, with exit 4.
- A wrapper from before the variable (the two older variables alone) appends as it did.
- The check reads the groups the writer has already decoded: a one-event append on 30,109 events takes
  152.5 ms with it and 149.7 without, median of fifteen. An unrecorded launch still clears every
  `ITL_EVENT_` variable it inherited (`capture.rs:224`), the new one with them.

**What an observer does without its launch.** `engine/python/factory_launch.py` is the one place the hosts'
opt-in observers now go through (`observe`, `:36-50`): the job submission, the cost request, the intake, the
writer's request and the discovery scan lose their own copies of the same lines. Called from a launch in the
first worktree: observing there, the chosen row cites the launch and the second row does not; observing in the
second worktree, both rows are appended without it, beside one `LaunchUnconfirmed` row that cites the
observation, and one line on standard error says so. The same observation again from another launch adds
nothing. Cycle 29's form of the same call is refused whole ("unknown earlier input"), which is the loss the
commit describes. An observation first recorded without its launch and seen again from a launch of that
worktree is a conflicting occurrence, as two launches of one observation were before. The client adapter
records a Codex or agy turn's selection with `invocation` null and `launch: "unconfirmed"` and passes that
selection on, and refuses to do so for a Claude turn or under a controller's binding
(`llm-dlc/tools/client_events.py:74-88,209-218`); a plan check then cites the selection alone
(`llm-dlc/tools/claim_events.py:61-65,72-75,107-124`). Read, and covered by the two-worktree test among the
38 of `test_factory_events.py`; not run by hand.

**The boundary.** `jobs/job_events.py`, `lib/tools/cost_events.py`, `intake_events.py`, `writer_events.py`
and `discovery_events.py` change in their opt-in observers alone, each behind `ITL_EVENT_CLI` as before. No
file of the queue, the operational writer, an external service or the publication settings changes.

**The reports, the demonstrations, the tests and the merge.** On eleven journals (the 12,771 events of every
retained review, the seven retained rounds and nine demonstration journals of cycles 28 to 30) each of the
nine reports, as text and as JSON, prints under cycle 30's tools the bytes, exit code and standard error it
prints under cycle 29's, both with cycle 30's binary. The three demonstrations end with exit 0 and 97, 97 and
98 events, and add none on a repeat. The 38 tests of `test_factory_events.py`, ten of `test_round_events.py`,
five of `lib/tools/test_cost_observations.py`, ten of `jobs/test_batch_observation.py` and 18 of
`test_brief_intake.py` pass, and the engine's two store tests and 38 `adoption` tests. A trial merge of this
run's tip with `1d6979e6e0dd` conflicts only in the generated test inventory and one trace manifest.

#### Read and found correct in cycle 31

Two commits, and no finding. `12a96fe70c86` is the engine: `itl why REV --changed`. `640f6385e288` is the
engine's view of a client turn and the Python reader of the same rows: a turn that has its result stays what
it was. Checked on an export of `640f6385e288` with a release build of it, and with cycle 30's tools in a
folder beside its own.

**A completed attempt stays as it was, and E57 is fixed.** The Python reader names as a gap, and passes over,
a row that arrives for an attempt already past it: anything after the result, a second supplied context, a
second binding (`llm-dlc/tools/client_events.py:351-358`). A result that does not cite the turn's own binding
leaves the turn without one (`:379-380`), and `import-capture` then refuses it with a sentence of its own
(`llm-dlc/tools/factory_events.py:91-108`, exit 2). The command passes the gap callback, so a stray row is a
line on standard error and no longer the end of the import (`:776`). The engine's view does the same with two
flags and a guard on the result (`engine/cli/src/events/turns.rs:131-147`). Tried on copies of the Codex
demonstration's journal, 97 events, with rows appended by hand, each stage under cycle 30's tools and binary
and under cycle 31's:

| Appended | Cycle 30 | Cycle 31 |
|---|---|---|
| nothing | turn as recorded; import exit 0, 0 new observations | the same |
| a `ToolStarted` row with no attempt (E57's row) | import exit 2, "cannot verify the result binding, main-stream receipt and sealed capture" | import exit 0, one gap line, 0 new observations |
| a second `ThreadBound` of the attempt, another thread | the turn takes the late binding and thread; import exit 2 | the turn keeps its binding and thread; one gap line; import exit 0 |
| a second `ClientAttempt` of the attempt, a failure | `turns` shows the failure and `itl show` "outcome unknown · child exit 1"; importing for the first result exit 2; importing for the second exit 0 with **1 new observation**, a capture linked to the wrong result | `turns` and `itl show` keep the success; first result exit 0; second result exit 2, "capture requires a result with a matching confirmed provider thread. Check the result event and binding in turns --json" |
| the late binding and a result that cites it | the turn takes both | the turn keeps the original; the late result is refused |

The fourth row is the defect the commit names, seen here before the fix: a duplicate result changed a
completed turn, and a capture went to it. E57's own scenario, one unreadable tool row ending every later
`import-capture` in that journal, now prints the row and imports. A program that calls
`client_events.turns` or `factory_events.import_capture` without the callback still gets the refusal, as the
commit says.

**`itl why REV --changed`.** For each parent of the commit, `git diff-tree --raw -z --no-renames
--diff-filter=AMT` lists the regular files added or changed, and one `git cat-file --batch-command` reads
them (`engine/adapters/src/git/changed.rs:53-116`); the command line hashes each and looks the digests up
among the outputs recorded for steps that started on that parent (`engine/cli/src/sessions.rs:357-466`).
The Git objects are read before the journal's lock is taken (`engine/cli/src/main.rs:354`), so a large
commit does not hold a writer. Tried by hand in a new repository and state folder:

- A step run with `--output out.txt`, a second step with no recorded output, and a commit of three files:
  one suggestion, 8 lines and 685 bytes, that names the path, the step and `itl link --invocation ID COMMIT`.
  After that link: "No new matches among steps started on a parent of this commit". The journal's bytes are
  the same before and after two lookups.
- The root commit: 0 comparisons. An unknown revision, `--changed` with `--file`, and `--changed` with
  `--json`: the usage line and exit 2.
- The limits, each refused in one line with exit 2, "change exceeds the local comparison budget, select one
  file instead", before anything is printed: 4,096 files are compared and 4,097 are not; 32 MiB of content,
  with 33 MiB refused in 0.13 s. A file over 1 MiB is passed over and counted ("1 over 1 MiB skipped").
- The cost: 4,000 files of 32 MB in all take 340 to 600 ms. Without the option `itl why` takes 6 ms as
  before, and its hint now reads "Compare recorded outputs with itl why COMMIT --changed or select one file
  with --file PATH".
- A merge: each parent is compared on its own, and a step counts only when it started on a parent of the
  commit itself.

Two remarks, neither a finding. The budget is one for all the parents together, so a merge whose second
parent is far behind (33 MiB of difference in the trial) is refused whole, though the difference from the
first parent is three files; the refusal's advice, one file with `--file`, still works there. And a group
lists every path that holds the same bytes: 301 files equal to one recorded output are one suggestion of
308 lines and 6,280 bytes, about 20 bytes a path, which at the limit of 4,096 files is some 85 kB for one
link. A group could print its first few paths and the number of the rest, as `itl show` does with tool
entries.

**The boundary.** `12a96fe70c86` changes the engine's Git adapter and command line alone, and the lookup
writes nothing. `640f6385e288` changes how recorded rows are read and what `import-capture`, an opt-in
command, refuses. No file of the queue, the operational writer, an external service or the publication
settings changes.

**The reports, the engine's views, the demonstrations, the tests and the merge.** On fourteen journals (the
12,771 events of every retained review, the seven retained rounds and twelve demonstration journals of
cycles 28 to 31) each of the nine reports, as text and as JSON, prints under cycle 31's tools the bytes, exit
code and standard error it prints under cycle 30's, both with cycle 31's binary. `sessions`, `log`, `events`,
`events --json`, `events reactions` and `show ID --tools` print the same under the two binaries on six
demonstration journals, 48 commands of 48. The three demonstrations end with exit 0 and 97, 97 and 98 events,
and add none on a repeat. The 38 tests of `test_factory_events.py` and 26 of `test_capture_store.py` pass, and
the engine's 39 `adoption` tests. A trial merge of this run's tip with `640f6385e288` conflicts only in the
generated test inventory and one trace manifest.

### E60, E61 and E62, briefly

- **E60, the observers' time limit kills an append halfway (low, reproduced).** `Events(timeout=…)` passes its
  limit to `subprocess.run`, which kills the recorder when the time is up (`engine/python/itl_events.py:123-129`),
  and every optional observation of the factory now sets five seconds (`engine/python/factory_launch.py:8-17`).
  For a read that is harmless. An append is written in steps: the payload files, the intent (the head's file
  with the batch pending), the journal's frames, the head again without it
  (`engine/local/src/lib.rs:284-290,321-325`). A reader that finds a pending batch refuses, "unfinished append,
  next recording will reconcile it" (`:232-233`). That state took a kill aimed at the right moment when cycle
  25 was reviewed; the client now makes such kills itself. On a journal of 30,147 events, 150 single-event
  appends through `Events(timeout=T)`, each `T` drawn between 5 and 300 ms where an append takes 150:

  | Outcome | Appends |
  |---|---:|
  | answered | 80 |
  | killed, nothing written | 62 |
  | killed after the commit, the reply lost | 1 |
  | killed between intent and end: an unfinished append | 7 |

  After each of the seven, `itl sessions` ends with exit 2 and that sentence, and the client's `lookup`, the
  check the new document recommends after a timeout, raises it. The next append completes the batch each time,
  and the row is then found: the caller was told "outcome unknown", and the row appears whenever another
  program next writes. At the end the journal reads whole, 30,242 events, and its folder holds four `new-…`
  and five `tip-…` files that killed writers left (`engine/local/src/payload.rs:30-34`, `lib.rs:285`),
  which nothing removes. What the commit documents holds: with a stand-in recorder that never answers, the
  call ends in `TimeoutError` at its limit and nothing is written; with one that commits and then never
  answers, the row is there and the same append again adds nothing; `factory_launch.observe` behaves the same;
  a limit that is zero, negative, infinite, a Boolean or text is refused.

  *Failing scenario.* A five-second append is a stalled disk or a very large journal (an append's time grows
  with the journal, E1: 170 ms at 30,000 events, so three seconds behind a two-second wait for the lock near
  half a million). A stall is the nearer of the two, and it holds an append in its syncs, of which those after
  the intent (the folder's, the journal's, the new head's) are at least as many as those before, so a kill
  that a stall brings falls in the window more often than one in ten. From then on `itl sessions`, `itl log`,
  `itl why`, every report and every lookup refuse until something appends. In a busy worktree that is the
  next observation; after the last observation of a run it is until a person reads the sentence and records
  something. An observer that reads before it writes (the client adapter's check of a controller binding,
  `llm-dlc/tools/client_events.py:60-70`, a cost estimate's lookups) gives up on that state and records
  nothing, so it does not clear it either.
  *Fix:* do not kill a writer. Either the client stops waiting for an append at its limit and leaves the
  process to end by itself (its output to files, so that nothing blocks on a pipe nobody reads), or the
  recorder takes the limit (`itl events append --within 5s`) and gives up only before its intent is written.
  A reader could also take what the head's file says is committed and say that a batch is pending, as the
  views name a gap, since the pending batch changes nothing before the head.

- **E61, writers that keep arriving refuse every reader (low, reproduced).** `directory_lock` gives a writer a
  second lock, `writer.lock`, which it holds exclusively from its arrival until it has the directory lock, and
  which a reader must find free at each of its looks (`engine/local/src/lib.rs:117-143`). Readers at work
  finish, new ones wait, and the writer gets in: E59 is fixed by it. The same rule has no end when writers
  follow one another. While one appends, the next arrives and takes the second lock; when the first is done,
  the second has the directory before any reader may look, and the first, back for its next append, holds the
  second lock again. A reader finds one of the two locks held at every look for its two seconds. Measured in
  a new repository and state folder, with programs that make single-event appends back to back through the
  Python client, and reads (`itl events --json`) made one after the other:

  | Journal | Writer loops | Reads made, cycle 28 | cycle 30 | cycle 32 |
  |---|---:|---|---|---|
  | 3,000 events, a read 22 ms | 1 | 30 of 30, median 92 ms | 30 of 30, 85 ms | 30 of 30, 142 ms |
  | | 2 | 30 of 30, 159 ms | 30 of 30, 163 ms | 0 of 30 |
  | | 3 | 30 of 30, 187 ms | 30 of 30, 185 ms | 0 of 30 |
  | | 4 | 30 of 30, 178 ms | 30 of 30, 162 ms | 0 of 30 |
  | 30,000 events, a read 170 ms | 1 | 12 of 12, 352 ms | 12 of 12, 330 ms | 12 of 12, 349 ms |
  | | 2 | 12 of 12, 355 ms | 12 of 12, 489 ms | 0 of 12 |
  | | 3 | 12 of 12, 493 ms | 12 of 12, 593 ms | 0 of 12 |

  Each refusal comes after 2.0 s with "itl: lock acquisition failed because the operation would block", and
  the writers lose nothing: two loops made 528 and 529 appends in the minute their thirty refusals took. The
  writers need not be in a tight loop. On the 30,000 events, where an append takes 170 ms, under cycle 32:

  | Each writer rests | 2 writers | 3 writers | 4 writers |
  |---|---|---|---|
  | 0.1 s between appends | 0 of 12 reads | 0 of 12 | 0 of 12 |
  | 0.2 s | 12 of 12 | 0 of 12 | 0 of 12 |
  | 0.4 s | 12 of 12 | 12 of 12 | 11 of 12 |
  | 0.8 s | 12 of 12 | 12 of 12 | 11 of 12 |

  So about six appends a second, from more than one program, refuse every reader of a journal of this size,
  and fewer as appends grow slower with the journal (E1).

  *Failing scenario.* Two imports at once, an import beside a client adapter that records a tool row a call,
  the observers of several jobs that end together. While they last, `itl sessions`, `itl log`, `itl why` and
  every report end with the lock's refusal, and so does an observer's own read: the client adapter looks its
  controller binding up before it records a turn (`llm-dlc/tools/client_events.py:60-70`), and a refused
  lookup leaves the turn unrecorded. A read can be asked again, which is why this is low where E59 was
  medium: there the refused party was an append, and its row was lost.
  *Fix:* bound the preference. A reader that has waited at the second lock for half its budget goes on to the
  directory lock without it, as a reader from before the commit does. Against writers in a row that is cycle
  30's behaviour, in which every read above was made; and a writer still gets past readers in a row, since
  each of them defers for a second, which is longer than a read takes on any journal under 170,000 events.

- **E62, the readers' turn comes out of the writers' two seconds (low, reproduced).** Since `d418db39a686` a
  reader that finds a writer at work keeps its shared hold of `writer.lock` while it waits for the directory
  (`engine/local/src/lib.rs:120-142`), so the next writer cannot take that lock ahead of it, and every reader
  that waited goes in together when the writer leaves. That fixes E61 (below, under cycle 39). A writer now
  waits for the writer before it and for the readers that came meanwhile, and both still have two seconds in
  all. On the journal of 30,500 events, where an append takes 136 ms alone and a read 75 ms, importers that
  each make eight single-event appends back to back beside readers that read 50 ms apart, four runs of each
  mix:

  | Importers and readers | Build | Appends refused | Slowest append made | Reads refused |
  |---|---|---:|---:|---:|
  | 4 and 4 | cycle 38 | 0 of 128 | 1,394 ms | 32 of 50 |
  | | cycle 39 | 2 of 128 | 1,837 ms | 0 of 192 |
  | 5 and 3 | cycle 38 | 0 of 160 | 1,758 ms | 24 of 45 |
  | | cycle 39 | 5 of 160 | 1,954 ms | 0 of 162 |
  | 6 and 6 | cycle 38 | 5 of 192 | 2,028 ms | 72 of 126 |
  | | cycle 39 | 17 of 192 | 2,157 ms | 0 of 366 |

  Below that nothing is lost: two importers and one reader, three and three, and one writer under four
  continuous readers (E59's case) make every append under both builds. Eight importers with no reader lose
  3 and 4 of 64, which is E1's limit and not this commit's: two seconds hold fifteen appends of 136 ms.

  *Failing scenario.* Several jobs end together and their observers record beside a report or two being read,
  on a journal of this size or larger (an append's hold grows with the journal, E1). A read that is refused is
  asked again. An append that is refused is a row the factory's optional observers drop, and through
  `itl run --events` it is a turn that does not start (E40).
  *Fix.* The reader does not need the lock for what takes it time. `tip` is replaced by a rename, `events`
  is opened for appending only and nothing truncates it (`engine/src/journal.rs:133`), and payload files are
  written whole under their hashes before the intent. A reader can therefore read `tip`, refuse a pending
  intent as now, and verify `events` up to the head's offset with no directory lock at all, as the snapshot
  of cycle 35 already copies beside writers and as `Store::detach` already lets a verified reader go. Then no
  reader delays a writer and no writer refuses a reader, and E20, E59, E61 and this one end together. Short
  of that, give an append a budget of its own, longer than a read's. Read, not built.

#### Read and found correct in cycle 32

Three commits. `e25857a16fdb` is the Python client and the factory's observers: a time limit for each call of
the recorder (E60). `9f76b8d7e165` is the store's lock (E61). `3b081fc0a62c` is Python: the controller's and
the intake's readers name a row they cannot read. Checked on an export of `3b081fc0a62c` with a release build
of it, and with cycle 31's tools in a folder beside its own.

**E59 is fixed.** The scenario of E59 again, on new journals, with the builds of cycles 28, 30 and 32:

| Journal | Reader loops | Appends made, cycle 28 | cycle 30 | cycle 32 |
|---|---:|---|---|---|
| 3,000 events | 4 | 30 of 30, median 108 ms | 11 of 30 | 30 of 30, median 96 ms |
| | 8 | 30 of 30, 136 ms, slowest 751 ms | 0 of 30 | 30 of 30, 100 ms, slowest 161 ms |
| 30,000 events | 2 | 12 of 12, 432 ms | 3 of 12 | 12 of 12, 353 ms |
| | 3 | 12 of 12, 871 ms, slowest 1.13 s | 1 of 12 | 12 of 12, 343 ms, slowest 386 ms |

An append now waits for the readers at work and no longer, so it is quicker behind readers than under cycle
28, where it took its turn among them. Of 8, 16 and 32 readers started at once on 30,000 events none is
refused, as under cycle 30. A journal written before the commit has no `writer.lock` and is read as before;
the first append of the new build makes the file, mode 600, and the builds of cycles 28 and 30 read and
append beside it (they did all through the measurements of E61). The copies the demonstrations keep hold no
`writer.lock`, and their live journals do. A reader whose output nobody consumes does not hold the lock: with
`itl events --json`, `events`, `log` or `sessions` stalled on a pipe, an append is made in 0.2 to 0.3 s.

**E58 is fixed.** `intake_events.briefs` and `run_events.legs` now read each row through the shared
`checked_link`, which hands a row that raises to the gap callback (`llm-dlc/tools/factory_events.py:415-423`,
`llm-dlc/tools/intake_events.py:155-216`, `llm-dlc/tools/run_events.py:84-162`), and the two reports and
`brief_intake.py show --history` pass one. The cycle 29 damage run again, 83 rows of the Codex
demonstration's journal damaged one field at a time, each of the nine reports run on each, 30,762 runs a
version:

| What a report does | Cycle 31 | Cycle 32 |
|---|---:|---:|
| ends in a Python traceback | 66 | 0 |
| refuses in one line | 1,235 | 1,123 |
| prints, with the row named | 2,230 | 2,461 |
| prints other bytes without a word | 1,183 | 1,140 |
| prints the same bytes | 26,048 | 26,038 |

A decision that does not read is remembered as one, so its admission is not taken for an admission of the
earliest form, which carried no decision (`intake_events.py:210-212`): the admission and the starts that cite
it are then named as gaps too. A controller binding is checked whole before any of it is attached to its
leg. A program that calls either reader without the callback gets the error, as the commit says.

**The time limit, apart from E60.** The limit is each call's, set by the observers alone: a report, an import
and a program that builds `Events` itself have none. On a lost reply the plan recorder no longer falls back
to a second write (`llm-dlc/tools/claim_events.py:117-119`: `TimeoutError` is an `OSError`, which the clause
below it would have caught), and the two client launchers drop the inherited `ITL_EVENT_INPUT` when their
selection fails, so a nested client's jobs are not attributed to the turn above
(`llm-dlc/tools/agent_client.py:776-779`, `llm-dlc/tools/claude_events.py:28`). The loop's question to the
recorder before a turn, `itl help`, is given five seconds by `timeout` (`llm-dlc/tools/feature-loop.sh:472`);
it opens no journal.

**The boundary.** `feature-loop.sh`, `single_run.py`, `agent_client.py` and `claude_events.py` change inside
branches that an absolute `ITL_EVENT_CLI` or `ITL_EVENT_LEGS` opens, and `brief_intake.py` in `show
--history`, a read. No file of the queue's state, the operational writer, an external service or the
publication settings changes.

**The reports, the engine's views, the demonstrations, the tests and the merge.** On seventeen journals (the
12,771 events of every retained review, the seven retained rounds and fifteen demonstration journals of
cycles 28 to 32) each of the nine reports, as text and as JSON, prints under cycle 32's tools the bytes, exit
code and standard error it prints under cycle 31's, both with cycle 32's binary. `sessions`, `sessions
--json`, `log`, `events`, `events --json`, `events reactions`, `show ID --tools` and `why HEAD` print the same
under the two binaries on six demonstration journals, 48 commands of 48. The three demonstrations end with
exit 0 and 97, 97 and 98 events, and add none on a repeat. The 39 tests of `test_factory_events.py`, 18 of
`test_brief_intake.py`, ten of `test_round_events.py`, 31 of `test_project_plan.py`, 44 of
`test_agent_client.py`, five of `engine/python/test_events.py`, five of `lib/tools/test_cost_observations.py`
and ten of `jobs/test_batch_observation.py` pass, and the store's three tests and the engine's 39 `adoption`
tests. A trial merge of this run's tip with `3b081fc0a62c` conflicts only in the generated test inventory and
one trace manifest.

#### Read and found correct in cycle 33

Three commits, and no finding. `43e84809ea81` and `0446ab6e96ab` are the Python client. `0a1b10fcde5e` is the
client adapter, the agy launcher's calls of it, and the engine's and the factory's views of a turn. Checked on
an export of `0446ab6e96ab` with a release build of it, and with cycle 32's tools and client beside its own.

**Rows are frozen as they are yielded.** `append` and `emit_many` now encode each row before they ask the
producer for the next, as `append_batches` did, and count the group's rows and bytes themselves
(`engine/python/itl_events.py:53-75,264-267,311-320`). With a producer that yields one dictionary three
times, changing its key and a nested value between yields:

| | Cycle 32's client | Cycle 33's |
|---|---|---|
| `append` | 1 row added, the last state | 3 rows added, each as it was yielded |
| `emit_many` with a handler | 1 row recorded, the handler sees one page | 3 recorded, the handler sees the three pages |
| `append` of 4,096 rows | refused by the recorder, nothing added | refused by the client before any call, nothing added |
| `append` of 9 rows of 1 MiB | `InvalidPayload` from the recorder | `InvalidPayload` from the client |

The first two rows are a loss the earlier client made without a word, now gone. 4,095 rows are taken and an
empty group still answers `[]`. The refusals keep their exception classes; their words are the client's now
("event batch exceeds 4095 application events per group" for the recorder's "at most 4095 application events
per group").

**A saved journal without its worktree.** A read with `offline=` no longer runs in the client's root
(`itl_events.py:145-168`). With the root deleted, and from another repository's folder, `read`, `inspect`,
`lookup`, `reactions` and `changes` on a kept copy answer as before the deletion, where cycle 32's client
raises `FileNotFoundError` for each. A live read with the root gone still fails, as it should. The recorder
is still found from the root: named relative to it (`bin/itl-copy`), or by a bare name through a relative
`PATH` entry, live and offline. `contributions("HEAD", offline=…)` is refused by the recorder in both
versions ("expected a full lowercase Git object ID"), so no revision is resolved in the caller's folder.

**An observation that stops.** When the adapter can no longer confirm the provider's identity (a second
conversation ID for an agy turn, a second thread after a binding), it now writes the tool rows it holds with
one `TurnObservationInterrupted` row that names the stage, and stops
(`llm-dlc/tools/client_events.py:118-143`); before, the buffered rows were dropped with the error. A turn
with that row is closed for the readers as a turn with a result is (`:377-381,401-405`,
`engine/cli/src/events/turns.rs:154-163`), and since it has no result no capture can be linked to it. The launcher
catches whatever an observer raises and goes on without it (`llm-dlc/tools/agent_client.py:784-790`), so the
client's turn is not touched. Read, and covered by the new cases among the 45 tests of `test_agent_client.py`,
the 21 of `test_agy.py` and the engine's `adoption` tests; not run by hand.

**The boundary.** `agy_client.py` changes in what it passes to the opt-in observer. No file of the queue,
the operational writer, an external service or the publication settings changes.

**The reports, the engine's views, the demonstrations, the tests and the merge.** On twenty journals (the
12,771 events of every retained review, the seven retained rounds and eighteen demonstration journals of
cycles 28 to 33) each of the nine reports, as text and as JSON, prints under cycle 33's tools the bytes, exit
code and standard error it prints under cycle 32's, both with cycle 33's binary. The engine's eight views
print the same under the two binaries on six demonstration journals, 48 commands of 48. The three
demonstrations end with exit 0 and 97, 97 and 98 events, and add none on a repeat. The 39 tests of
`test_factory_events.py`, 45 of `test_agent_client.py`, 21 of `test_agy.py`, 26 of `test_capture_store.py`
and eight of `engine/python/test_events.py` pass, and the engine's 39 `adoption` tests. A trial merge of this
run's tip with `0446ab6e96ab` conflicts only in the generated test inventory and one trace manifest.

#### Read and found correct in cycle 34

Three commits, and no new finding. `306748d592c0` is the engine's reader of an agy stream, `44dfd1558c6c` a
report of a session's tool calls for programs, `2aed08bb4188` one rule of that report and the demonstration's
use of it. Checked on an export of `2aed08bb4188` with a release build of it, and cycle 33's binary beside it.

**E45, taken for the most part.** E45 listed seven shapes of an agy stream that `itl events import-agy` refused
whole and the factory's adapter read past. The reader now keeps a conversation as provisional until a named
init or the result's own `conversation_id` confirms it, and after a named init passes over a tool step that
names another conversation, counting it in the turn's first row (`engine/cli/src/events/agy.rs:37-64`,
`engine/cli/src/events/stream.rs:221-224`). The seven shapes, the third split by the kind of step, each given to
the import of both builds:

| The stream has | Cycle 33 | Cycle 34 |
|---|---|---|
| an init that names no conversation, a result that does | refused at line 1 | taken |
| no init | refused at line 1 | taken |
| a tool step of another conversation | refused at that line | taken, the step counted |
| a step of another conversation that is not a tool step | refused at that line | refused at that line |
| a tool step without a name | refused at that line | refused at that line |
| a line that is not JSON | refused at that line | refused at that line |
| a line after the result | refused at that line | refused at that line |
| a result without a status | refused at that line | refused at that line |

The foreground reader (`itl run --tools agy`) does the same on each: where the import refuses, it records
`ToolCaptureFailed` and relays the stream whole. Two tool steps of another conversation on the turn's own step
index leave its pair linked and a count of two, which `itl show` prints. A first step that names one
conversation and a result that names another are refused, as is a stream with no ID that confirms. An edition
imported by one build is matched by the other ("0 new events" both ways), and cycle 33's binary prints a
journal that holds the new count without it. No conversation ID reaches the journal, a message or the report.

**What is left of E45's third row.** A step of another conversation is passed over only when it is a tool
step: `agy.rs:55` refuses the stream when `step_type` is anything else. A conversation that calls a tool also
answers, and its answer arrives as `agent_response` steps. The stream "named init, the turn's tool start,
another conversation's tool step, that conversation's answer text, the turn's tool finish, the result" is
refused at line 4 by the import and leaves `ToolCaptureFailed` in the foreground. The factory observer's step
rule returns at a step that is not a tool step before it looks at any ID
(`llm-dlc/tools/client_events.py:145-148`): given the step rows of the six streams of the check that begin
with a named init, it records the turn's pair in each, the three with another conversation's text included.
So the isolation works for a second conversation that only calls tools. The README says as much in one
sentence ("Other ID conflicts stop the import"), and nothing wrong is recorded: the turn has a visible gap.
*Fix:* in `agy.rs:55` pass over any `step_update` that names another conversation once the init has named
this one, and count it; keep the refusal for an init or a result that disagrees. Whether the provider prints
another conversation's steps in print mode is still unchecked, as under E45.

**A program reads a session's tool calls.** `itl show [SELECTOR] --tools --json` prints one `itl-tools/v1`
object: the journal's head, the session, and for each invocation its process outcome, the gap flag, a failed
capture's event, and its turns with their basis (`stdout`, `declared` or `client`), event IDs and tool calls
(`engine/cli/src/events/turns.rs:254-294`, `engine/cli/src/sessions.rs:221,247`). The client's
`tools(selector, offline=, at=)` calls it (`engine/python/itl_events.py:195-206`). Read and run:

- The report is built by the turn reader that `itl show` prints from, and the text view did not move: 130 of
  134 session views print the same bytes under the two binaries, on six demonstration journals and two
  journals made for this review, and the other four differ by the new count alone ("other conversation tool
  updates skipped 2").
- A finish that closes a start replaces the open call whole, so a closed call always has its
  `finish_offset` (`turns.rs:77-83`), which the documented checklist sorts by.
- With no session the default selection answers a null session and an empty list. An unknown selector is
  refused by the engine, and the client refuses `True`, `0`, a negative number, a float, an empty string and
  a selector that begins with `-` before any call. `tools()`, `tools(1)` and `tools(SESSION)` give one answer.
- The process outcome is written as the journal's other JSON writes it (`{"Exit": 0}`).
- The cost is `itl show`'s: a pass over every application event for one session's turns. On a journal grown
  to 30,000 events: `show --tools --json` 134 ms, `show` 145 ms, `sessions` 75 ms, `events --from ID --json`
  139 ms, each for under 1 kB of answer (16, 16 and 9 ms for the first three at 3,000 events). The report
  saves the session details and the reaction index, 8% of the view. It is E8's cost, not a new one: a program
  that polls the report decodes every application event each time.

**A result and the binding it cites.** A client result that cites the supplied context directly, though a
binding row was observed, now reports no binding, as the factory's reader has it
(`turns.rs:189-194`, `client_events.py:407-408`); the factory's own adapter always cites the binding when it
has one, so the rule is for rows another producer makes. To see whether the two readers agree beyond the
four cases the commit names, 3,100 made-up attempts were appended under one invocation of a new journal,
each a random sequence of up to nine rows of the eight kinds (selection, supply, binding, tool start, tool
finish, interruption, result, failed launch) whose inputs already exist, for Codex and for agy. The engine's
report and `factory_events.py turns --json` agree on all 3,100, in the supply, the binding, the result, the
interruption and every tool's five fields; 214 of the 1,011 attempts with a result saw a binding row and
report none. The factory's reader prints 2,415 gap lines on the way, where the engine's passes over those
rows in silence, which is each reader's documented manner.

**The boundary.** The commits change the engine's CLI, the exported client, their documents, the demonstration
and the architecture page. No file of the queue, the operational writer, an external service or the
publication settings changes, and nothing new runs unless it is asked for.

**The demonstrations, the tests and the merge.** The three demonstrations end with exit 0 and 97, 97 and 98
events, and add none on a repeat; each now reads its commit's invocation through `tools()` at the commit
report's journal head (`llm-dlc/tools/event_demo.py:683-697`), and stops if they disagree. The engine's 41 `adoption` tests pass, the
eight of `engine/python/test_events.py` and the 39 of `test_factory_events.py`. A trial merge of this run's
tip with `2aed08bb4188` conflicts only in the generated test inventory and one trace manifest.

#### Read and found correct in cycle 35

Three commits, and no new finding. `0d1ebf5e3ecb` is the local store's snapshot, `167d157f0c8e` the Python
client's reactions, `b1c4487bfe03` the session views of a journal with a file missing. Checked on an export of
`b1c4487bfe03` with a release build of it, and with cycle 34's binary and client beside its own.

**E3 is fixed.** A snapshot held the journal's lock while it wrote and synced every payload file, so a recording
beside it waited two seconds and gave up. It now takes the clean head, the open journal file and its length
under the shared lock, lets the lock go, copies that many bytes, verifies the copy against the head and reads
the payloads to copy from the copy's own index (`engine/local/src/snapshot.rs:24-58`). A journal only grows and
a payload file is never replaced, so the bytes it reads are the ones the head covers; bytes already past the
head at the capture, a journal cut short and a changed payload each fail the verification, in its new test. A
journal with an unfinished append is refused at the capture as before (`engine/local/src/lib.rs:232-233`). On a
journal of 2,000 single-event appends, a payload file each, with a second program appending one event after
another for as long as the snapshot runs and `itl run --events -- true` started beside it:

| | Cycle 34 | Cycle 35 |
|---|---|---|
| the snapshot alone | 9.4 s | 9.1 s |
| the snapshot beside the writer | 8.8 s | 13.5 s |
| appends made meanwhile | 7, the slowest 0.73 s | 208, the slowest 0.16 s |
| appends refused | 4 (the lock) | none |
| `itl run --events -- true` beside it | exit 2 after 2.0 s, the launch skipped | exit 0 in 0.18 s |

Each copy holds the events up to the head the command printed, the same bytes as the live journal read at that
head, and none appended later (203 of them under cycle 35); `itl replay COPY` passes on all four. `--at` with a head that is not
the current one is refused as before. What the snapshot costs is unchanged: one sync a payload file
(`engine/local/src/payload.rs:36-46`), 4.5 ms each here, which now delays nobody.

**Half of E2 is taken.** E2 was that one missing or unreadable payload stopped every reader. The store now tells
an absent file from a wrong one (`payload.rs:15-31`), and the four text views of sessions go on without an
absent one (`engine/cli/src/sessions.rs:59-114,295-305`). A repository with two labelled steps, a scoped
assertion on each, the second withdrawn, and two application events; each of eleven views under both builds:

| The store | Cycle 34 | Cycle 35 |
|---|---|---|
| whole | eleven views print | the same bytes |
| without one step's label | `sessions`, `show`, `why`, `log`, `why --json`, `replay` exit 2 | the four text views print, with "Incomplete session details" and "step links unknown" for that step; `why --json` and `replay` exit 2 and name the file |
| without the withdrawal of a step's assertion | the same six exit 2 | the same; the assertion is shown nowhere, and no link is suggested for that step |
| without the application events' file | `show`, `events --json`, `show --tools --json`, `replay` exit 2 | `show` prints the processes and says the application part is left out; the other three exit 2 |
| one byte of a label's file changed | every view that reads details exits 2 | the same bytes |

The case that could overstate is the third: a missing file may be the withdrawal of an assertion that is still
on disk. The reader hides every scoped assertion of a step with a missing detail and suggests no new one for it
(`sessions.rs:100-113`), so nothing withdrawn comes back; whole-session assertions and their withdrawals are
journal records and are shown. `itl link` and `itl withdraw` now read the details of the one step they change
(`engine/cli/src/main.rs:186-190`, `sessions.rs:53-55,134`): with the first step's label missing, an assertion
for the second step is recorded, and one for the first is refused, naming the file. What is left of E2 is by
design and stated in the README: a file whose bytes do not match stops every reader of it, and the JSON views,
`replay` and a new snapshot want every file. One thing for a reader in that state: the refusal for a changed
file is "extension payload does not match journal" and names no file, where the one for an absent file does
(`payload.rs:25-31`).

**Reactions in groups.** `emit_many(rows, reaction_batch_size=N)` requests up to `N` handlers in one append,
runs them, and records their outcomes in one append; follow-ups are requested the same way once their parents'
outcomes are committed (`engine/python/itl_events.py:332-440`). One workflow of 24 pages, a handler and a
follow-up each, with one handler that raises, one that returns a list and one that returns more than the
recorder takes, on a new journal under each form:

| | Rows | Appends | Handlers run |
|---|---:|---:|---|
| cycle 34's client | 114 | 69 | 45, each once |
| cycle 35's, as it is by default | the same rows in the same order | 69 | the same calls in the same order |
| in groups of 1 | the same rows | 92 | the same calls in the same order |
| in groups of 4 | the same rows | 31 | each once |
| in groups of 16 | the same rows | 21 | each once |
| in groups of 256 | the same rows | 17 | each once |

Every form raises the same three errors and records the same three `Failed` rows, and no handler runs twice.
The default is cycle 34's behaviour to the row. Two things a caller would not guess: a group size of 1 is not
the default but one request at a time, 92 appends where the default makes 69 (the README says "requests one
action at a time"); and a result the recorder refuses costs its group a search by halves, which is where 12 of
the 17 appends of the last row go (a clean run of that size makes five). Where it pays is E1's cost, an append
that replays the journal: 64 pages and their follow-ups on a journal grown to 30,000 events take 26.0 s and
194 appends by default, 2.2 s and 17 appends in groups of 16, and 0.7 s and five appends in groups of 64. A
group that is interrupted leaves up to `N` requests whose handlers ran with no outcome on record, which the
document says. `subscribe` now refuses a version that is not a whole number from 1 (`True` and `1.0` used to
replace the version 1 handler) and a source or kind that no event can have (`itl_events.py:317-324`).

**The boundary.** The commits change the engine's local store and CLI, the exported client and their documents.
No file of the factory's tools, the queue, the operational writer, an external service or the publication
settings changes.

**The views, the demonstrations, the tests and the merge.** On nine journals (six demonstration copies of
cycles 34 and 35 and three made for this review) 180 session and event views of 180 print the same bytes under
the two binaries, and `events --json` of the 12,771 retained review events and of the retained rounds is the
same, so the factory's nine reports, whose files did not change, read what they read. The three demonstrations
end with exit 0 and 97, 97 and 98 events, and add none on a repeat. The engine's 42 `adoption` tests pass, the
local store's four and the eleven of `engine/python/test_events.py`. A trial merge of this run's tip with
`b1c4487bfe03` conflicts only in the generated test inventory and one trace manifest.

#### Read and found correct in cycle 36

One commit, `35c89c250bcd`, and no new finding. `itl events changes --stream` writes every remaining page as a
line of JSON from one process; the Python client's `pages()` reads that stream; and the test inventory's
`history` reads through `pages()`. Checked on an export of it with a release build, and with cycle 35's binary
and client beside its own.

**E34 is fixed.** A paged read was one process a page, each of which verified the whole journal, so a traversal
grew with the square of the journal. The command now verifies once, lets the lock go while it keeps the verified
index (`Store::detach`, `engine/local/src/lib.rs:219-223`), and loads and checks the payloads of one page at a
time before it writes that page whole (`engine/cli/src/events.rs:636-672`). E34's table again, on a repository
grown by one append of one event at a time, the same rows read each way:

| Groups | One `read()` | `pages(at=HEAD)`, cycle 35 | `itl` processes | `pages(at=HEAD)`, cycle 36 | `itl` processes |
|---:|---:|---:|---:|---:|---:|
| 500 | 0.007 s | 0.07 s | 16 | 0.01 s | 1 |
| 1,000 | 0.015 s | 0.21 s | 32 | 0.01 s | 1 |
| 2,000 | 0.033 s | 0.72 s | 63 | 0.02 s | 1 |
| 4,000 | 0.055 s | 2.29 s | 125 | 0.05 s | 1 |

The pages are the same objects in the same order at every size. A paged read now costs what one read costs.

**The client and an earlier binary.** `pages()` starts the stream, yields each page as its line is complete,
keeps the last one back until the process has ended with exit 0, and stops the process when its caller stops
(`engine/python/itl_events.py:137-194,343-364`). A binary that does not know `--stream` refuses it with its usage
line before it opens the journal, and the client then reads page by page as before; the check is the exact
text of that line, and each of the nineteen binaries kept from cycles 10 to 35 answers with it. On the
4,000-group repository and a snapshot of it, 66 traversals (group sizes 1, 7, 32 and 1,000; cursors at the
start, after a hundred groups, sixty groups before the head and at the head; no revision, the head, and an
earlier one) give the same pages under cycle 35's client and binary, this client on cycle 35's binary, and
this client and binary, twelve of them the same refusal. Without `--stream` the command prints the bytes it
printed.

**A reader that is slow, stops, or meets a missing file.** With a reader that rests a quarter of a second
after each of ten pages and a second program appending throughout, no append is refused under either build
(57 and 50 appends, the slowest 0.10 s and 0.07 s), and the read holds exactly the events up to its pinned
head. A traversal closed after two pages leaves no recorder process. With the newest payload file moved away,
both builds yield the 4,000 events of the whole pages before it and then raise the recorder's refusal, which
names the file; no part of the failed page is printed.

**The inventory's history.** `lib/tools/test_costs.py history` now reads pages and keeps only the cost rows
of each, and prints nothing unless the traversal ends well (`lib/tools/test_costs.py:1749-1756`). Read, and
covered by the five tests of `test_cost_observations.py`.

**The boundary.** The commit changes the engine's local store and CLI, the exported client, the inventory's
reader of cost events and documents. Nothing of the queue, the operational writer, an external service or the
publication settings changes.

**The views, the demonstrations, the tests and the merge.** On eight journals 164 session and event views
print the same bytes under the two binaries; the one invalid call in the list is refused by each with its own
usage line, which now names `--stream`. `events --json` and one page of `events changes` are the same on the
retained review and round journals. The three demonstrations end with exit 0 and 97, 97 and 98 events, and
add none on a repeat. The engine's 42 `adoption` tests pass, the local store's four, the thirteen of
`engine/python/test_events.py` and the five of `lib/tools/test_cost_observations.py`. A trial merge of this
run's tip with `35c89c250bcd` conflicts only in the generated test inventory and one trace manifest.

#### Read and found correct in cycle 37

Two commits, `a76a5dd8672a` and `008f58a94d9f`, and no new finding. The first makes an unfinished append
something a person can end; the second lets a paged read ask for chosen sources, and has the writer's two
progress readers and the test inventory's history use it. Checked on an export of `008f58a94d9f` with a release
build, and with cycle 36's binary, client and tools beside its own.

**Part of E60 is taken.** E60 is the append killed between its intent and its end: every reader is refused
until some later append completes the group. Two things change. The refusal names what to run, "unfinished
append, run this in the original worktree to reconcile it" and then `echo '[]' | itl events append`
(`engine/local/src/lib.rs:243-245`). And an empty append returns once the writer is open, before it looks for
the worktree's commit (`engine/cli/src/events.rs:257-259`). An empty append wrote nothing in either build; the
earlier one resolved `HEAD` first whenever the journal held no application event yet.

The unfinished appends here were left by writers that really ended in the middle of a write: a small preloaded
library (`crash_at_tip.c`) ends the recorder just after the first replacement of the head's file, when the
intent is written and no frame is, or just before the second, when the frame is written and the intent is
still there. Six journals (a branch with a commit or without one, an application event already recorded or
none, the ended write an event or an `itl run`), so twelve unfinished appends, each then given to both builds
from the same saved bytes:

| After the ended write | Cycle 36 | Cycle 37 |
|---|---|---|
| `itl sessions` | exit 2 | exit 2, and names the command |
| the empty append, ten of the twelve | exit 0, `{"added":[]}` | the same |
| the empty append on a branch with no commit, no application event yet (two) | exit 2, "Git commit history unavailable locally", after it completed the group | exit 0, `{"added":[]}` |
| the journal afterwards, all twelve | whole: no pending row, `sessions` and `replay` pass, the ended write's event there once | the same bytes |
| a second empty append | changes nothing | changes nothing |

With no journal at all an empty append leaves the lock file and nothing else, in both builds. Through the
client, `append([])` returns an empty list, the pending event is recorded and its handler is not called, as
the document says; `append_batches([])` and `emit_many([])` start no process and leave the unfinished append
where it is, which the document says of the first. `--launch` with a start the journal does not hold still
ends with exit 4.

What is left of E60:

- The observers' five-second limit still ends a slow recorder with a kill.
- A writer that ended before its second replacement leaves its `tip-…` file: one in each of the six journals
  of that kind here and in each of the six cut short below, after the recovery as before it. Nothing removes
  them.
- A frame cut short behind an intent (six more journals of that kind with five bytes taken off the end) is
  refused by both builds as before: `itl: failed to fill whole buffer`, from the reader's new advice as from any other
  append. That is the behaviour `engine/local/README.md` describes (a torn frame stops automatic recording,
  keep both files), but the sentence names neither the journal nor the files to keep, and it is now where the
  reader's advice leads. A sentence of its own in `Journal::resolve` would finish the change, for instance
  "the journal ends inside the unfinished group: keep `events` and `tip`, see the storage contract". Low, and
  part of E60 and not a finding of its own.

**Source selection.** `itl events changes` takes `--source NAME` and `--source-prefix TEXT`, each any number of
times, and the client's `changes` and `pages` take `sources` and `source_prefixes`
(`engine/cli/src/events.rs:612-689`, `engine/python/itl_events.py:138-168,369-415`). The command reads and
checks every pack of a page as before and leaves out the rows that were not chosen, so the cursors, the page
boundaries and the refusals are those of an unfiltered read. Checked on a repository of 972 events in 310
groups from twelve sources (a name of 1,024 bytes, one with a leading space, one in letters outside ASCII,
`docs` beside `docs-old` and `Docs`), ten of the groups with no application event:

- 672 traversals (14 selections, four page sizes, six pairs of cursor and endpoint, live and from a snapshot)
  give the pages and the single page that a filter of my own gives over the unfiltered pages, under three
  binaries. Cycle 37's takes one process a traversal. Under cycle 36's the client reads the unfiltered stream
  and filters it, two processes. Under cycle 35's it reads page by page, 27,440 processes for the 672.
- The raw stream holds the unfiltered rows key for key and in order under the same heads and cursors, 64,619
  bytes where the whole is 307,419.
- 14 bad values (empty, blank, a line break, a control character, 1,025 bytes, a flag with no value) are
  refused with exit 2 and no output; a name and a prefix of exactly 1,024 bytes are taken. The client refuses
  40 bad selections (an empty list, an empty name among good ones, bytes, a number, 513 two-byte letters)
  before it starts a process.
- One byte changed in a pack that holds only rows of a source left out: the selected read stops after the
  same 276 pages as the unfiltered one, with the same sentence, under the three binaries.
- Every binary kept from cycles 10 to 35 answers the new options with the first usage line the client knows,
  cycle 36's with the second, and the client reads the same pages from each. Cycle 9's has no `changes`, and
  its refusal is passed on.

What the selection saves is what crosses the pipe. On the journal of 30,000 events, best of five:

| Read | Time | Bytes out |
|---|---:|---:|
| the whole stream | 175 ms | 11,183,526 |
| `--source agy-stream`, 68 rows | 144 ms | 24,356 |
| `--source absent` | 144 ms | 660 |

Through the client: 229 ms for every row, 160 ms for the 68 chosen by the command, 235 ms for the 68 chosen by
the client from cycle 36's stream. The 144 ms that remain are the command's reading and checking of every
pack, which the commit keeps on purpose.

**The writer's progress reader.** `sync.py writer status --history` and the automatic refresh now read
through one function, `read_progress`, which asks for the `writer-progress` source and the `writer/` prefix
(`llm-dlc/tools/writer_events.py:454-484`). The change to `llm-dlc/tools/sync_commands/writer.py` is inside the
`--history` branch (`:270-273`), which returns before the writer's authority is opened, so the operational
writer does what it did. Before, the status read the whole journal, or the ancestry of the chosen scan, and
the refresh read the whole journal and cut it at its trigger. The two were compared on made-up histories
written with the importer's own `snapshot` and `flush_scan`: one of 44 scans of a growing ledger, with scans
imported late, other programs' events between them and a competing scan near the end; one of six scans over
4,014 facts and 8,018 deliveries, four of them paged, 56 delivery pages. Cycle 36's tools and cycle 37's
each answered the same queries from a snapshot: every scan as a trigger; as `--cut` a third of the scans, a
writer fact, another program's event, a delivery page and an ID the journal does not hold; four consumers;
five endpoints.

| History | Queries | The same view | Refused by both | Different |
|---|---:|---:|---:|---:|
| 44 scans | 406 | 196 | 210 | 0 |
| six scans, four paged | 228 | 98 | 130 | 0 |

Four refusals change their words. An ID the journal does not hold was "itl: unknown event or observation"
and is "unknown event or observation, expected a recorded DeliveriesObserved event ID", and so is an event
outside the writer's sources, which was the second half alone. A trigger that is no scan and a trigger that
is absent, neither of which a subscription can produce, have sentences of their own where one borrowed the
no-scan sentence and the other ended in a bare `StopIteration`. With cycle 36's binary the shared reader gives
the same 634 answers in twice the processes.

In time there is nothing to choose on a history that is all writer rows: without a cut 126 and 123 ms, the
refresh at the last scan 127 and 125 ms, the last scan as `--cut` 87 and 95 ms. The first scan as `--cut` goes
from 52 to 83 ms, because the shared reader reads on to the head to see the stream end whole where the earlier
one read five rows. The gain is on a journal shared with other programs, where the reader now receives the
writer's rows alone; the commit measured that on its factory copy, 30 rows of 3,042. E35 stands as it was:
without a cut every recorded scan is decoded and checked on every read.

The test inventory's `history` asks for `test-costs` and `test-costs/timing`, the two sources
`cost_events.observations` keeps (`lib/tools/cost_events.py:99-102`), so it reads what it read.

**The views, the demonstrations, the tests and the merge.** On seven journals 155 of 162 session and event
views print the same bytes under the two binaries; the other seven are the one invalid call in the list,
whose usage line now names the new options. The nine factory views print the same bytes from the three
demonstration snapshots under cycle 36's tools and binary and under cycle 37's. The three demonstrations end
with exit 0 and 97, 97 and 98 events, and add none on a repeat. The engine's 42 `adoption` tests pass, the
local store's four, the fourteen of `engine/python/test_events.py`, the 39 of `test_factory_events.py` and the
five of `lib/tools/test_cost_observations.py`. A trial merge of this run's tip with `008f58a94d9f` conflicts
only in the generated test inventory and one trace manifest.

#### Read and found correct in cycle 38

Two commits, `f3e7c4b5f673` and `0611a7073d17`, both on the reader of the writer's progress, and no new
finding. No engine file changed, so cycle 37's binary served; cycle 37's tools were kept beside cycle 38's.

**E35 is fixed.** E35 was the reader checking every delivery page of every recorded scan on every read, 16 ms
for each scan of 12,000 deliveries, although successive scans of one ledger share all but their last page.
The reader now goes through the writer's rows once, in journal order, keeps each checked page for the length
of the read (`_Coverage.page`, `llm-dlc/tools/writer_events.py:444-452`), ranks each scan from its pages'
counts and expands only the one it selects (`_scan`, `:479-514`). One journal of 4,096 writer facts and 12,288
settled deliveries, then 32 scans one fact apart, read without a cut at four endpoints, best of three:

| Scans recorded | Cycle 37, one report | Page checks | Cycle 38, one report | Page checks |
|---:|---:|---:|---:|---:|
| 1 | 71 ms | 16 | 72 ms | 16 |
| 8 | 137 ms | 135 | 76 ms | 23 |
| 16 | 214 ms | 271 | 78 ms | 31 |
| 32 | 412 ms | 543 | 82 ms | 47 |

Reading the journal alone is 55 to 66 ms of each. A scan now costs a third of a millisecond where it cost
eleven, and the number of checks is the number of distinct pages, as the commit says (27 for 192 on its own
example).

*The same answers.* Three comparisons of cycle 37's reader with cycle 38's:

- Every journal kept under this run's cache from the reviews of cycles 16 to 37, written by those cycles'
  importers and binaries: 469 folders, of which 161 hold a writer scan (339 scans, eight of them paged, 112
  delivery pages). Each was read without a cut, with up to ten of its scans as `--cut` and the same as a
  refresh's trigger: 703 reads, the same view from both in 695, the same refusal in the other eight
  ("incompatible writer snapshots, select --cut ID", from the made-up history of the cycle 37 review that
  ends in a competing scan).
- The two made-up histories of the cycle 37 review, 634 queries: the same 294 views and the same 340 refusals,
  word for word.
- One change at a time to three recorded histories, 1,518 changed histories of 20 kinds, a third of them read
  with a `--cut`. Where a changed page had to keep a valid key it was given the key of its new contents, and
  the scans that cite it theirs.

  | | Changed histories |
  |---|---:|
  | the same view from both | 616 |
  | refused by both | 470 |
  | read by cycle 37, refused by cycle 38 | 432 |
  | refused by cycle 37, read by cycle 38 | 0 |
  | two different views | 0 |

  The 432 are of nine kinds, and each is a rule the commit states. A scan placed before the rows it cites, or
  all rows shuffled (143): the reader takes journal order as given, which is the order the importer writes
  (`Group.flush_scan` appends a scan's pages and facts before its closing observation,
  `llm-dlc/tools/factory_events.py:48-54`). A page's or an inline scan's inputs reversed, repeated, or a fact's
  sequence changed (171, "unordered writer events in delivery page"). An input removed, or a delivery moved to
  a page that does not hold its event (54, "missing writer events or delivery outside its page"). A scan's
  cutoff changed (51) or its pages reversed (13). Cycle 37 read these because it checked order and ownership
  for the scan it selected and counted the others; cycle 38 checks every scan it ranks.

A read that fails after the chosen scan still fails the report under both: with one byte changed in the pack
of the last scan, `--cut` the first scan, a refresh at the first scan and a read without a cut each end with
the journal's refusal and no view.

**The third part of E36 is fixed, as it was suggested.** The history reader ended by importing one function
from the viewer's exporter, which loaded twelve of its modules and read `llm-dlc/site/policy.json`. The two
pure functions, `classify_changed_paths` and `coalesce_ledger_events`, are now in
`llm-dlc/tools/viewer_invalidations.py`, which imports nothing of the exporter, and `writer_events.py` imports
them from there (`:11`). A saved report of the demonstration, in a new process: 28 ms where it took 41, with
one module loaded where the exporter's package and `sqlite3` came to fifteen. From a tree that holds the
tools and no `llm-dlc/site`, cycle 37's tools end in `FileNotFoundError` on the policy file and cycle 38's
print the same 19 deliveries and seven invalidations, with the exporter's package removed as well.

For that the commit edits two files of the viewer, the first this run has touched:

- `llm-dlc/tools/viewer_export/ledger_reader.py` loses the two functions and imports them back under the same
  names (`:20`). By their syntax trees the functions are the code they were; one docstring is reworded. The old
  names are the same objects as the new, and the exporter's three callers reach them as before
  (`viewer_export/disclosure.py:288`, `viewer_export/records_engine.py:263,383`).
- `llm-dlc/tools/viewer_snapshot/snapshot_inventory.py` adds the new file to the readers' digest (`:18`).

Nothing the exporter does changes, and the 52 tests of the eight viewer test files pass on the export. One
thing follows for whoever lands it, as from any change to a reader's file: the readers' digest of a viewer
snapshot is another (`291689826347…` before, `714a1f7c1723…` after), so an output root whose inventory was
staged before is refused at the next stage with "inputs changed for inventory, select a new output root"
(`viewer_snapshot/files.py:72-73`). The exporter that runs as `itl-viewer-export-dev` runs from the default
checkout and loads its modules when it starts, so it meets the moved functions at its first start after the
landing, with the same behaviour. The writer's command file and the queue are not in either commit.

**The views, the demonstrations, the tests and the merge.** The nine factory views print the same bytes from
the three demonstration snapshots under cycle 37's tools and cycle 38's. The three demonstrations end with
exit 0 and 97, 97 and 98 events, and add none on a repeat. The 40 tests of `test_factory_events.py` pass. A
trial merge of this run's tip with `0611a7073d17` conflicts only in the generated test inventory and one
trace manifest.

#### Read and found correct in cycle 39

Three commits: `78a1979db2ed` (`itl why` with overlapping assertions), `b976759d8415` (reactions selected by
a commit) and `d418db39a686` (the store's locks). One finding, E62, [above](#e60-e61-and-e62-briefly).
Checked on an export of `d418db39a686` with a release build, beside cycle 37's binary, which is the build of
cycle 38 as well.

**E61 is fixed.** E61 was writers that follow one another refusing every reader. On the journal of 30,000
events (an append 127 ms alone, a read 72 ms), importers of single-event appends back to back and readers
50 ms apart:

| Mix | Importers' build, readers' build | Appends made | Reads made |
|---|---|---|---|
| 2 importers of 20, 1 reader | cycle 38, cycle 38 | 40 of 40, median 257 ms | 1 of 3, 1,193 ms |
| | cycle 39, cycle 39 | 40 of 40, median 293 ms | 17 of 17, median 298 ms |
| | cycle 39, cycle 38 | 40 of 40, median 258 ms | 2 of 4 |
| | cycle 38, cycle 39 | 40 of 40, median 355 ms | 19 of 19, median 320 ms |
| 3 importers of 12, 3 readers | cycle 38, cycle 38 | 36 of 36, median 413 ms | 6 of 12 |
| | cycle 39, cycle 39 | 36 of 36, median 354 ms | 45 of 45, median 299 ms |
| 1 writer of 12 under 4 continuous readers | cycle 38, cycle 38 | 12 of 12, median 218 ms | 63 of 63 |
| | cycle 39, cycle 39 | 12 of 12, median 219 ms | 64 of 64 |

It is the reader's build that decides: a reader of cycle 39 is served between importers of cycle 38, and a
reader of cycle 38 is still refused between importers of cycle 39, so the two builds mix without harm and the
gain comes with the reader. E59's case, one writer under continuous readers, is as it was. At the end the
journal replays and holds no pending row. The cost of the turn is E62.

**`itl why` with a session and its step both linked.** The text listed a session's steps under each
whole-session assertion and again under each step's own, and now walks the recorded starts once
(`covered`, `engine/cli/src/sessions.rs:414-427`). Four random histories of 90 operations each (new sessions
and steps, whole-session and single-step links to three commits, withdrawals, events that cite a session, a
step or an assertion and start two handlers), checked after every sixth operation for every commit:

- `why COMMIT --json` prints the same bytes under both builds, 182 of 182;
- the text shows every covered step once, in the JSON's order, and every assertion's ID once, active or
  withdrawn, 182 of 182, where the earlier build showed a step more than once in 88;
- for a commit whose object is gone after a reset and a `gc`, both builds print the recorded history with
  the same warning, and refuse a short ID and an unknown one with the same words.

Nothing outside the engine reads the text of `why`. The text ends with one more line wherever a commit has
an active assertion, "Check for automatic work → itl events reactions --commit COMMIT", printed 166 times in
these histories and 20 of them for a commit whose selection holds no reaction; on a journal with no handler at
all it is printed for every linked commit and leads to "No recorded reaction requests in this selection". A
remark for the output's size and not a finding: the command knows whether the journal holds a reaction
request when it prints the line.

**Reactions by commit.** `itl events reactions --commit REV` and `Events.reactions(commit=…)` select the
sessions of a commit's active whole-session assertions with their steps, each active single-step assertion
with its step, and the assertions themselves (`commit_inputs`, `engine/cli/src/events.rs:428-445`). On the same
four histories the answer equals the union of `--session` for each such session and `--from` for each
assertion and linked step, in the journal's order, 166 of 166 (1,264 rows); a commit with no active assertion
is refused 16 of 16 ("no active contribution assertions"); the client returns what the command prints; and the
answer from a snapshot is the live one for each of the twelve commits. `--commit` with a value that starts
with a dash, or beside `--session`, is refused with the usage line. An event that cites an assertion is shown
with "→ itl why COMMIT" in `itl events`.

**The views, the demonstrations, the tests and the merge.** On seven journals 162 of 162 session and event
views print the same bytes under the two binaries. The nine factory views print the same bytes from the three
demonstration snapshots under cycle 38's tools and binary and under cycle 39's. The three demonstrations end
with exit 0 and 97, 97 and 98 events, and add none on a repeat. The engine's 44 `adoption` tests pass, the
local store's five, the fourteen of `engine/python/test_events.py` and the 40 of `test_factory_events.py`. A
trial merge of this run's tip with `d418db39a686` conflicts only in the generated test inventory and one
trace manifest.

#### Read and found correct in cycle 40

Two commits: `c05167667d0a` (source and kind filters on traces and pages) and `d7c8844c3a03` (the factory
readers ask for the events they read). No finding, two remarks. Checked on an export of `d7c8844c3a03` with a
release build, beside cycle 39's binary and cycle 39's tools.

**The filters on a trace.** `itl events [--from ID]` takes `--source`, `--source-prefix` and `--kind`, and the
pages take `--kind` beside the two they had (`Filters`, `engine/cli/src/events.rs:478-504`). A row is shown
when its kind is one of those named and its source is one of those named or starts with a prefix named; a
list left empty admits every row. With a focus the traversal runs over every row and the filter decides only
what is printed (`read`, `:506-579`). One journal of 435 made-up events from eleven sources and seven kinds,
331 of them with one to three inputs, and labels that are option names among them (`--at`, `--offline`,
`--json`, `--kind`):

- without a filter, 120 focused traces are the bytes cycle 39's build prints;
- with each of thirteen selections, a focused trace is the rows of the unfiltered trace that match, 1,560 of
  1,560 in JSON and 1,560 of 1,560 in text (each row with its link lines, and the closing line when a row is
  shown); in 959 of them rows are shown while the focus itself is hidden;
- unfocused, at the head and at two earlier heads, the listing, the pages' rows and the text are the matching
  rows of the whole listing, 39 of 39 each;
- after a filter flag a label that is an option's name is taken as the label (`--kind --json`,
  `--source --at --at HEAD`); a flag with no value, an empty or blank label, a control character and 1,025
  bytes are refused with exit 2 and a sentence that names the flag, and 1,024 bytes are taken;
  `events reactions` and `events inspect` refuse the flags with their usage lines, and `inspect` has a usage
  line of its own now;
- the client's `read(sources=, source_prefixes=, kinds=)` returns the matching rows of `read()`, 13 of 13: in
  one process with this build; with the builds of cycles 37 to 39, which know the source filters and not the
  kind, after one refusal and the whole stream filtered in the client for the nine reads that name a kind
  (22 processes for the 13); with cycle 36's, which knows neither, for all of them (26); and page by page
  with the builds before the stream (91). The client refuses 36 of 36 bad selections before it starts a
  process.

*A remark.* A focused read with a filter is the one new read with no such fallback: with every earlier build
`read(focus=ID, kinds=…)` raises a `ValueError` that carries the build's usage line, 156 of 156, where this
build answers 156 of 156. `engine/python/events.md` says so. The fallback is at hand, since the filter only
limits what is printed (the 1,560 above): the unfiltered trace of the earlier build, filtered by the
`_Filters.select` that the pages already use. In the factory's tools only `event_demo.py:290` asks for such
a read.

**The factory readers' selections.** Seven readers that took the whole journal now name what they read:
the briefs (`BRIEF_EVENTS`, `llm-dlc/tools/intake_events.py:155-157`), the rounds (`ROUND_EVENTS`,
`round_events.py:360-367`), the releases (`RELEASE_EVENTS`, `writer_events.py:731`), the discovery roster
(`roster_events`, `discovery_events.py:246-251`), the capture import (`TURN_SOURCES`, `client_events.py:266`,
read at `factory_events.py:104`), the writer's evidence links (`read_evidence_links`, `writer_events.py:139-141`)
and the disclosure scan (`writer_events.py:590`). A selection is wrong in two ways: it leaves out a row its
projector reads, and a report changes; or it leaves out a row its projector would refuse, and a report that
was stopped goes through. Three checks:

1. *By reading.* The briefs' loop takes five pairs of source and kind and the disclosure scan two, all inside
   their selections. The round projector and its two indexes (`round_work.py`, `round_plans.py`) name no kind
   and no source outside `ROUND_EVENTS`.
2. *On the events run's own histories.* A harness placed on Python's path wrapped the client's `read` and the
   seven projectors. Under the three demonstrations each of the 27 filtered reads made through the real
   client (three of them focused) equals the filter of the whole read made right after it. Under the
   demonstrations and the tests of eight files (198 tests, which pass under it), every history a projector
   was given was kept with its arguments: 192 distinct ones, 7,806 rows (88 for the turns, 30 for the
   evidence links, 29 for the rounds, 23 for the roster, 14 for the briefs, 8 for the releases). Each was
   then replayed unchanged; with each row's kind changed in place (an ID covers the source and the key, not
   the kind); and with every reference to a row re-pointed to a look-alike from a source no selection names:
   13,561 histories, each given to cycle 40's projector whole and as its reader now selects it.

   | Whole rows beside selected rows | unchanged, 192 | changed, 13,369 |
   |---|---:|---:|
   | the same report | 179 | 10,308 |
   | refused by both | 13 | 3,061 |
   | one reads and the other refuses | 0 | 0 |
   | two reports | 0 | 0 |

   Where both refuse in other words (1,058), the whole read says what is wrong with the row it found, a
   `ValueError`, and the selected one that the row is not there, a `KeyError`; each command catches both
   (`factory_events.py:720,739`, `rounds.py:1061`, `merge_discovery.py:627`).
3. *Across the two cycles.* The same 13,561 histories through cycle 39's projectors, whole. On the histories
   that are whole journals the two cycles give the same verdict, but for four changed forms of the test's
   own case: a selection of another subscription names this roster's enrollment and its observation is
   broken, cycle 39 refused the roster, and cycle 40 leaves the other subscription's selection alone
   (`discovery_events.py:305`). The 56 other differences are in three histories the tests had already
   selected, which cycle 39's readers were not written for: such a history lacks a row it references, and a
   whole journal cannot (`itl events append` refuses "unknown earlier input").

A saved copy that lacks one late payload file is still refused whole: each of the nine factory reports, from
each of the three demonstrations' copies, is refused with no output under both cycles, 27 of 27, and read at
a middle head as from the intact copy, 27 of 27. A selected read checks the packs it does not print.

**The plan-link check, a remark.** For the selected read to refuse what the whole one refuses, `_link` no
longer fails on a claim reference that is missing or of another kind (`round_plans.py:36-40`) and leaves it
to `index()`, which refuses the report (`:104-108`). That moves one case of the whole read as well. In the 14
whole round histories of the kept ones, each claim reference of a linked plan given to another event, 295
changed histories a row:

| The reference names | cycle 39 | cycle 40, whole and selected alike |
|---|---|---|
| another kind with the claim's data | refuses 227, reads 68 | refuses 227, reads 68 |
| another kind with other data | reads 270, the link reported as a gap; refuses 25 | refuses 227, reads 68 |
| another kind with no data | reads 270, the link reported as a gap; refuses 25 | refuses 227, reads 68 |

The answer no longer depends on what the other event happens to carry, which is the more consistent rule, and
the whole read and the selected one agree in all 885. The price is 202 histories of each kind that cycle 39
read, with one link reported as a gap, and that are now refused: one plan registered with a wrong reference
stops the round report of every parent, in `factory_events.py rounds` and in `rounds.py --history`.
`ARCHITECTURE.md` says such a claim "still stops a round report", which was so for the first row alone. No
adapter registers such a plan, so this is a remark for when the file is next open: with `on_gap`, skip that
registration and report it, as the link beside it is skipped. (The 68 that read under both hold links that
are gaps for another reason.)

**What the selection saves.** On the journal of 30,700 made-up events from cycle 34, none of them a brief, a
round or a release, the best of five:

| Report | cycle 39's tools and build | cycle 40's |
|---|---:|---:|
| `factory_events.py briefs --json` | 317 ms | 218 ms |
| `rounds --json` | 340 ms | 235 ms |
| `releases --json` | 287 ms | 207 ms |
| `turns --json`, which has no selection | 294 ms | 287 ms |

The binary prints 9 KB where it printed 11.6 MB, and takes 155 ms where it took 173: it reads and checks
every pack as before (E1), so what a selection saves is the rows that Python no longer parses, a third of the
report's time at this size.

**The views, the demonstrations, the tests and the merge.** On seven journals 155 of 162 session and event
views print the same bytes under the two binaries; the seven others are one invalid call a journal, whose
usage line now names `--kind`. The nine factory views print the same bytes from the three demonstration
copies under cycle 39's tools and binary and under cycle 40's, at the head and at a middle head, and so does
the discovery roster read from each copy (`merge_discovery.py status --history`, 6 of 6). The two commands
`llm-dlc/factory-events.md` now gives print what it says on each of the three copies: the two submission
outcomes of the step, and the six side judgments behind the accepted review, of 48 rows in its whole trace.
The three demonstrations end with exit 0 and 97, 97 and 98 events, and add none on a repeat. The engine's 44
`adoption` tests pass, the local store's five, the fifteen of `engine/python/test_events.py`, the 40 of
`test_factory_events.py`, the ten of `test_round_events.py`, the 18 of `test_brief_intake.py` and the 26 of
`test_capture_store.py`. The selections are in readers a person asks for (`factory_events.py`, the `--history`
forms of `rounds.py`, `merge_discovery.py` and the intake's `show`) and in the import hooks; no code of the
live queue or the operational writer changed besides those `--history` branches. A trial merge of this run's
tip with `d7c8844c3a03` conflicts only in the generated test inventory and one trace manifest.

#### Read and found correct in cycle 41

Two commits: `d35f7a381e09` (event traces from a session or a commit) and `fb1bc61fd8d8` (the lock released
before a report is rendered). No finding; a part of E62's remedy is taken; three remarks. Checked on an
export of `fb1bc61fd8d8` with a release build, beside cycle 40's binary.

**The lock is released before a report is rendered.** `print` detaches the store first
(`engine/cli/src/report.rs:88-105`, `Store::detach`, `engine/local/src/lib.rs:217-221`): the verified index
stays, the directory lock goes, and the payloads are read and checked against their digests with no lock.
That is safe as the store writes them: a payload goes to a `new-` file, is synced and renamed onto its name,
one that is there already is read and left (`engine/local/src/payload.rs:36-50`), and no command of the
engine removes one. Measured on the journal of 30,000 events, with an exclusive lock on the directory tried
every half millisecond while one report runs alone, the middle of five:

| One report | cycle 40 keeps the directory | cycle 41 |
|---|---:|---:|
| the whole listing, `itl events --json` | 165 ms of its 170 | 74 ms of 166 |
| a session's report, `itl show 1` | 163 ms of 168 | 75 ms of 166 |
| a session's events, `itl events --session 1` | (new) | 76 ms of 163 |
| a page, `itl events changes --groups 1` | 74 ms of 78 | 75 ms of 80 |

Each of thirteen reports was then stopped before it opens its first payload file (a preloaded shim), on a
journal of three sessions and thirty events, and something done meanwhile:

| While the report is stopped | cycle 40, 11 reports | cycle 41, 13 reports |
|---|---|---|
| the directory is free | 1 | 13 |
| `itl events append` goes through | 1; the others are refused after two seconds | 13, each answer within 60 ms |
| `itl run --once` records its command | 1; the others skip the launch | 13 |
| the report then printed is the one of its own head | 11 and 11 | 13 and 13 |
| the payload it was about to open is moved away: refused, nothing printed | 11 | 13 |
| a byte of that payload is changed: refused, nothing printed | 11 | 13 |

(The eleven are the listing in JSON and in text, `--from`, `reactions`, `inspect`, `show` with and without
`--tools`, `sessions`, `why`, `replay` and `log`; the two more are the new `--session` and `--commit`. The
one report of cycle 40 that had let go already is `why`, since cycle 39.) Beside importers that append while
four readers print the whole listing, each of 52 listings is a prefix of the last one that ends at a row's
end, and 30 of 30 appends are made.

**A part of E62's remedy.** E62 is the readers' turn coming out of the writers' two seconds. Its suggested
fix is that a reader does not need the lock for what takes it time, and a report now holds it for the
verification alone. The mixes of E62 with report readers in place of page readers, four runs each:

| Readers | Importers and readers | Build | Appends refused | Median append | Reads refused |
|---|---|---|---:|---:|---:|
| the whole listing | 1 and 4 continuous | cycle 40 | 0 of 48 | 323 ms | 0 of 224 |
| | | cycle 41 | 0 of 48 | 231 ms | 0 of 224 |
| | 4 and 4 | cycle 40 | 4 of 128 | 589 ms | 0 of 200 |
| | | cycle 41 | 0 of 128 | 500 ms | 0 of 191 |
| | 6 and 6 | cycle 40 | 27 of 192 | 650 ms | 0 of 420 |
| | | cycle 41 | 11 of 192 | 655 ms | 0 of 374 |
| a session's report | 1 and 4 continuous | cycle 40 | 0 of 48 | 340 ms | 0 of 224 |
| | | cycle 41 | 0 of 48 | 253 ms | 0 of 221 |
| | 4 and 4 | cycle 40 | 3 of 128 | 653 ms | 0 of 208 |
| | | cycle 41 | 0 of 128 | 515 ms | 0 of 176 |
| | 6 and 6 | cycle 40 | 26 of 192 | 659 ms | 0 of 414 |
| | | cycle 41 | 14 of 192 | 567 ms | 0 of 388 |

What is left of E62 is the 75 ms: every reader still verifies the whole journal under the lock, a page's
reader as before, so the table under E62, which was taken with page readers, stands as it is, and so does
its fix (pin `tip`, verify the append-only `events` with no lock). At the end the journal replays and its
head holds no pending row.

**Traces from a session or a commit.** `itl events` takes `--session NUMBER_OR_ID` and `--commit REV`
(`run`, `engine/cli/src/events.rs:775-866`), `reactions --session` takes a number too (`select`,
`engine/cli/src/sessions.rs:310-314`), and the client's `read` takes `session=` and `commit=`
(`engine/python/itl_events.py:101-110,346-361`). Such a selection starts at observations and goes forward
alone (`Roots`, `events.rs:512-526`). Four random histories of 90 operations each (sessions and steps,
whole-session and single-step links to three commits, withdrawals, events that cite a session, a step or an
assertion and start two handlers), checked after every ninth operation:

- `--session ID` equals the union of cycle 40's `--from` answers for the session and each of its steps, in
  the journal's order, 237 of 237 (1,155 rows); by its number it is the same, 237 of 237; with each of three
  filters it is the matching rows, 711 of 711; the text lists the same IDs, and prints "No matching
  application events in this selection" when there are none, 237 of 237; the client returns it, 237 of 237;
- `--commit REV` equals the union for each active assertion, its session with its steps when it covers a
  whole session, and its step otherwise, 119 of 119 (1,805 rows); with a filter, 119 of 119; the client, 119
  of 119; a commit with no active assertion is refused, 9 of 9;
- from a snapshot the answers are the live ones, for 38 of 38 sessions and 12 of 12 commits;
- what was there prints as it did: `--from ID` for 501 sessions, steps and events, the whole listing 44
  times, `reactions --session ID` 237 times and `reactions --commit` 119 times are the same bytes and exit
  under both builds;
- a number is resolved at the selected head: at three heads of another journal, `--session N --at HEAD` is
  `--session ID --at HEAD` for the session `itl sessions --at HEAD` lists under N, 23 of 23, and six of
  those numbers name another session at the live head.

`--session 0` and a number past the list are refused with "unknown session number, see itl sessions", an
ID that is no session with "unknown session", two scopes at once and `inspect` with a scope with the usage
line.

**Three remarks, none a finding.**

- `itl why` ends with one more pointer, "Follow linked work → itl events --commit COMMIT", wherever a commit
  has an active assertion: 119 times in these histories, 30 of them to a selection with no event. `itl show`
  prints its new pointer, "Follow this session's events", only where the session has one (108 times, none
  to nothing, and no session with events lacks it). The same rule would serve `why`, as said of its other
  pointer under cycle 39.
- `itl events --session x` answers "itl: invalid digit found in string", which names neither the option nor
  what it takes.
- A payload that is gone when a report opens it is refused with "itl: No such file or directory (os error
  2)", under both builds, where the same loss found by a page says "missing extension payload data-…". Both
  belong with the sentences of E60.

**The views, the demonstrations, the tests and the merge.** On seven journals 78 of 162 session and event
views print the same bytes under the two binaries, and the 84 others (`show`, alone or with a number or an
ID, with and without `--tools`) differ by one added line each, the pointer to the session's events. The nine
factory views print the same bytes from the three demonstration copies under cycle 40's tools and binary and
under cycle 41's. The three demonstrations end with exit 0 and 97, 97 and 98 events, and add none on a
repeat. The engine's 44 `adoption` tests pass, the two unit tests of the binary (the new one tries the
directory's lock from inside a report), the local store's five, the fifteen of `engine/python/test_events.py`
and the 40 of `test_factory_events.py`. A trial merge of this run's tip with `fb1bc61fd8d8` conflicts only in
the generated test inventory and one trace manifest.

### E63, briefly

- **E63, the recovery of an older layout verifies the journal once for every lookup (low, measured).** When
  an import is refused for a conflict, `keep_request_inputs` looks up the collector's rows and then the
  requests they cite (`jobs/job_events.py:187,193`), and `_keep_claim_inputs` the Java rows and then their
  setups (`llm-dlc/tools/claim_events.py:40,45`): three or four `events lookup` calls between the refused
  append and the revised one. Each opens the journal as an append does and verifies all of it (E1), so each
  costs what an append costs. One Java case of 20 rows, imported again over a journal that holds it in an
  older layout behind made-up events, lowest of five, cycle 42's binary under both:

  | Events before the case | Older layout | Cycle 41's tools (one whole read) | Cycle 42's tools (lookups) |
  |---|---|---|---|
  | 30,000 | registration, worker | 370 ms (appends 74 and 75, the read 168), 102 MB | 368 ms (appends 73 and 72, three lookups of 74 or 75), 47 MB |
  | 120,000 | registration, worker | 1,473 ms (the read 658), 251 MB | 1,507 ms (three lookups of 303 to 316), 48 MB |
  | 120,000 | and the collector's request | refused, as before cycle 42 | 2,160 ms on a busier machine (four lookups of 366 to 391) |

  What cycle 42 gains is memory: the adapter no longer holds the whole history. The time is the same, and
  with the collector's citations a fourth lookup is added. Over 195 small journals the lookups take 14.5 ms
  a case where the read took 10.

  *Failing scenario.* An adapter's edition changes the inputs it cites, and the 200 retained cases are
  imported again into a factory journal of 120,000 events: each waits 1.5 to 2.2 s, of which 0.9 to 1.5 s
  are lookups that verify the same journal three or four times over. *Fix:* one lookup for both sets of
  candidates (the collector's rows and the Java rows of the group, at most 4,096 together, since a group
  holds no more) and one for what they cite (the requests and the setups): two verifications where there
  are four, by the calls measured about 290 ms where 368 on 30,000 events and 1.2 s where 1.5 on 120,000.
  E1's remedy would take the rest. Low: the path runs only when an import meets an older layout.

#### Read and found correct in cycle 42

Two commits: `4b31a9f56866` (a conflict has its own exit status and its ID; older citations kept from
lookups) and `2e2907670918` (the factory's imports say how to inspect it). One finding, E63, low; three
remarks. Checked on an export of `2e2907670918` with a release build, beside cycle 41's export and binary.

**A refused group answers 5 and names one ID.** `stage` returns a typed error where it returned a text
(`engine/cli/src/events.rs:107-115,295-314`) and `main` turns it into exit 5 for `events append` alone
(`engine/cli/src/main.rs:388`). Eight conflicting groups on a new journal (a stored event with other data,
another kind, other inputs, another version, another time; the same after a new row; two new rows that
disagree; the same after an unchanged retry), three others, under six binaries:

| Binary | The eight conflicts | Journal's files the same bytes, nothing printed | The ID named last | An unchanged retry, an unknown earlier input, a payload that is no event |
|---|---|---|---|---|
| cycle 42 | exit 5 | 8 of 8 | 8 of 8 | 0, 2, 3 |
| cycles 41, 40, 37, 24, 9 | exit 2 | 8 of 8 each | 8 of 8 each | 0, 2, 3 |

The client raises `OccurrenceConflict` with the right ID 48 of 48 under those six binaries
(`engine/python/itl_events.py:338-344`: exit 5, or exit 2 with exactly the older text), and the two other
refusals stay a `ValueError` and an `InvalidPayload`. Cycle 41's client reads cycle 42's exit 5 as the
`ValueError` it was, with "conflicting occurrence" in its text, 8 of 8, which is what the earlier adapters
test for: a checkout between the two keeps recovering. A launched append adds its `--launch` after
`append`, so both tests of the arguments hold for it (`itl_events.py:310-311`, by reading). One case moved
out of the conflict: a retry whose stored pack does not hold its ID is now "application identity differs
from journal", exit 2 (`events.rs:312`); I could not make one.

**An older layout is recovered from lookups, and gives the journals the whole read gave.** For each of the
200 cases under `verification/projects` that the adapter reads (of 239 folders), the rows it writes today
were taken, a new journal was written as an older edition would have left it, and the case was imported
again through the real binary, as `import-java` does (`JavaGroup.flush`) and, for the collector's rows, as
`import-job` does (`append_collection`). The rules are the four the adapters carry: a registration that
cited its setup first (1,383 rows), a worker's or checker's output that cited its claim and collector alone
(2,310), a review without its qualification or population (4), a collector's row that cited the request
which returned its job (252). 1,254 trials, each under cycle 41's tools and cycle 42's:

| Import | Older layout | Trials | Cycle 41's tools | Cycle 42's tools |
|---|---|---|---|---|
| Java | none (a plain repeat) | 200 | adds none | adds none |
| Java | registration, worker and review together | 195 | recovers, adds none | the same journal |
| Java | one of the three alone | 39, 39 and 1 | recovers | the same journal |
| Java | the three, and one review's conclusion changed | 195 | refused, journal as it was | refused, journal as it was |
| Java | the collector's request | 195 | **refused** | recovers, adds none |
| Java | all four | 195 | **refused** | recovers, adds none |
| job | the collector's request | 195 | recovers | the same journal |

No trial ends in anything but an import or a conflict, and the journal's rows after a trial are the rows
before it in all of them. The two rows in bold are the cycle's correction: the same receipt passed
`import-job` and stopped `import-java`. Cycle 42's tools with cycle 41's binary give the same answers and
journals as with cycle 42's, 1,254 of 1,254 (the older text, read as the conflict). By reading: the rules
are the earlier ones with the tail of a worker's inputs now checked against the execution and measurement
the row itself names (`claim_events.py:61-70`), which every row the adapter writes satisfies
(`factory_events.py:313-316`); a failed second append leaves the group's rows as the caller proposed them
(`claim_events.py:27-31`), where the earlier code had rewritten them in place.

**The factory's imports stop with one line and the command.** A journal that holds a receipt under another
time, then `import-job` and `import-java --job` in that worktree:

| | Exit | Traceback | Names the ID and `itl events inspect ID` | Prints the stored value | Journal's files |
|---|---|---|---|---|---|
| cycle 42's tools, binary 42 or 41 | 5 | none | yes | no | the same bytes |
| cycle 41's tools, binary 42 or 41 | 1 | ends `ValueError: itl: conflicting occurrence ID` | the ID alone | no | the same bytes |

`itl events inspect ID` then shows the stored event there. By reading, all seven import commands reach the
one handler (`factory_events.py:760-765`): their appends are at `:781`, `:792`, `:815`, `:834` and `:874`,
none inside a `try` that takes a `ValueError` but the discovery's, which hands the conflict on first
(`:793-794`), and no adapter they call appends a row on its own. The commit says seven were exercised and the
events run's page names three; two were run here.

**Three remarks.** (1) After a conflict between two rows of one group, no event is stored under the ID,
and the command the diagnostic gives answers "itl: expected an application event ID, see itl events", exit
2, as it does for any ID it does not hold: `events.md` says a group can conflict with itself, and the
message does not say that the ID is simply not there. The diagnostic names `itl` whatever `--itl` was
given. (2) Of the rules carried over, the retained cases exercise the review's in four rows and never the
two others: no worker's output here has a fourth input and no review is withheld at admission, and the new
test covers the registration, the collector and the checker. Those branches came through the rewrite
unexercised. (3) The recovery's cost is E63.

**The views, the demonstrations, the tests and the merge.** On seven journals 124 of 124 session and event
views print the same bytes under cycle 41's binary and cycle 42's (first written here as 118 of 118: that
run named the folder above each demonstration's saved copy, so eighteen of its views were the same refusal
from both binaries; it was repeated on the copies themselves, and the factory views with it, each read with
exit 0). The nine factory views print the same
bytes from the three demonstration copies under cycle 41's tools and binary, cycle 42's, and cycle 42's
tools with cycle 41's binary. The three demonstrations end with exit 0 and 97, 97 and 98 events, and add
none on a repeat. The engine's 44 `adoption` tests pass, the two unit tests of the binary, the local
store's five, the sixteen of `engine/python/test_events.py`, the 42 of `test_factory_events.py`, the ten of
`test_round_events.py` and the eighteen of `test_brief_intake.py`. A trial merge of this run's tip with
`2e2907670918` conflicts only in the generated test inventory and one trace manifest.

#### Read and found correct in cycle 43

Two commits: `2f7770f079f8` (the session list as an index: `itl sessions --json`, `Events.sessions()`, and
more on each line of the list) and `7ad7aa29df1a` (an event's inputs by type: `itl events inputs ID`,
`Events.inputs()`). No finding; four remarks. Checked on an export of `7ad7aa29df1a` with a release build,
beside cycle 42's binary, on seven journals: the three demonstrations' saved copies and four repositories
of made-up sessions, commits and assertions.

**The index says what the list and `itl why` say.** `list` builds one table for both forms
(`engine/cli/src/sessions.rs:306-380`): sessions by their most recent start, each with its steps in the
journal's order and the commits of its active assertions, whole-session and by step.

| Check | Holds |
|---|---|
| A line of the list starts with the line cycle 42 printed | 41 of 41 |
| The line names the index's session, its `· N steps` is the index's count, its `· linked commits N` too | 41, 41 and 41 of 41 |
| A session's steps are in start order; sessions are by most recent start | 41 of 41; 7 of 7 |
| The index read again `--at` the head it names is the same bytes | 7 of 7 |
| A commit's sessions in the index are the sessions of `itl why COMMIT --json`'s active assertions (every commit of the four repositories, and the copies' linked ones) | 15 of 15 |

**An event's inputs by type.** `inputs` shares the reader with the text of `inspect` and of the listing
(`engine/cli/src/events.rs:398-445,649-690`). For the 597 application events of the seven journals:

| Check | Holds |
|---|---|
| The report is read, names the index's head, and lists the event's inputs in declared order with repeats | 597, 597 and 597 of 597 |
| An `event` input is an application event of the journal | 785 of 785 |
| An `invocation` input is a step of the session it names; a `session` input is a session | 28 of 28; 25 of 25 |
| An `assertion` input is one of its commit's in `itl why`, with that scope | 21 of 21 |
| `events inspect ID` prints the same bytes as under cycle 42, in text and in JSON; the listing in text too | 597 and 597 of 597; 7 of 7 |

**A copy that lacks a payload.** From the Claude demonstration's copy (36 payloads, 98 events), one
payload removed at a time:

| The copy lacks | `sessions` | `sessions --json` | `events inspect`, `events inputs` |
|---|---|---|---|
| an application pack (34 copies) | as the whole copy, both binaries | the whole copy's bytes, 34 of 34 | refused for the events of that pack alone (98 reads of 3,332), by both commands and both binaries |
| a session detail (2 copies) | reads on, with "Incomplete session details" above and `step links unknown  · incomplete links` on the line | **refused**, exit 2, "missing extension payload data-…", 2 of 2 | all read (196 of 196) |

**Four remarks.** (1) The index has no word for a session whose details are missing, so it is refused
whole where the list in text reads on and marks the one session: a script gets nothing from a copy a
person can still read (E2's family; the events run's page says the list works without application packs,
which holds). (2) `Events.sessions()` and `Events.inputs()` have no fallback: with cycle 42's binary, or
cycle 37's, each ends in a `ValueError` that carries the earlier usage line, as cycle 40's filtered read
does. (3) No event of the seven journals cites a pick or another observation, so those two types are
read here only: the pick is now told apart before the assertion (`events.rs:408-415`), which no record can
be both. (4) Commit `7ad7aa29df1a` records that its 24 review-phase tests "passed on the verified retry
after the dirty-fixer stand-in returned not-running while waiting for its end": that reads like the
instant in `single_run.py wait` described [below](#findings-that-need-a-file-this-run-leaves-alone),
met by the events run itself.

**The views, the demonstrations, the tests, the cost and the merge.** Of 124 session and event views,
117 print the same bytes under cycle 42's binary and cycle 43's, and the seven others are the session list
of each journal, whose lines gained what the index holds. The nine factory views print the same bytes
from the three copies under cycle 42's tools and binary, cycle 43's, and cycle 43's tools with cycle 42's
binary, each read with exit 0. The three demonstrations end with exit 0 and 97, 97 and 98 events, and add
none on a repeat. The engine's 44 `adoption` tests pass, the two unit tests of the binary, the local
store's five, the sixteen of `engine/python/test_events.py` and the 42 of `test_factory_events.py`. On the journal of
30,000 events and 54 sessions the list takes 87 to 89 ms under both binaries and the index 88. A trial
merge of this run's tip with `7ad7aa29df1a` conflicts only in the generated test inventory and one trace
manifest.

#### Read and found correct in cycle 44

Two commits: `92e251a38fbf` (`itl link --invocation ID [--invocation ID ...] [REV]`: the selected steps
checked once and their new assertions committed together) and `1a7db3b4a3be` (`itl why --tools`,
`Events.contributions(tools=True)`: the recorded tools of every contributing step in one report). No
finding; three remarks. Checked on an export of `1a7db3b4a3be` with a release build, beside cycle 43's
binary.

**Several steps in one update.** `link` reads the steps, refuses before it writes when one is unknown,
reads the details of the selected steps alone, and stages one payload for all the new assertions, which go
into one `append` with the commit's observation (`engine/cli/src/sessions.rs:174-231`,
`Store::stage_attachment`, `engine/local/src/payload.rs:55-66`). The journal's form does not change: a link's
payload is the commit it names, so two links to one commit already shared a file by its digest, and the
records still carry one ID and one step each. In a new repository with eight recorded commands and one
commit, nineteen of nineteen expectations hold:

| Scenario | What came |
|---|---|
| Three steps in one command | three receipts, each with its step and the commit; `itl why` holds exactly those three, active; no pending group at the head |
| A mixed retry (one linked, one new) | the existing assertion named with its step, one new one, and no new payload file |
| All four again | four `existing assertion` lines, the journal's files the same bytes |
| After a withdrawal, that step and another | a new assertion for the withdrawn step alone |
| An unknown step among them; no ID; a word after the revision; a flag after it | each refused, exit 2, nothing printed, the files the same bytes |
| One step named twice; one step alone, again | one receipt in the single form, which is cycle 43's; then `existing assertion ID` alone |
| Cycle 43's binary on the result | `why HEAD --json` and `sessions --json` the same bytes as cycle 44's |
| A selected step whose detail's payload is gone | refused, "missing extension payload data-…", nothing printed or written |
| Two other steps linked meanwhile | linked, and the commit's payload is written again, after which `why` reads all eight |

By reading: the details' reader now keeps the bytes of the payload it read last
(`sessions.rs:110-128`), and a payload that is missing is asked for again at the next record, so a present
one after it is never taken for it; `pack` stages an application pack through the same function
(`engine/cli/src/events.rs:179-185`), with the records it made before.

**The tools behind a commit.** For the 16 commits of eight journals (the three demonstrations' copies,
four repositories of made-up sessions, the one above):

| Check | Holds |
|---|---|
| `why COMMIT` in text and in JSON prints the same bytes as under cycle 43 | 16 and 16 of 16 |
| `why COMMIT --tools --json` without its turns is the plain report; each step is there once | 16 and 16 of 16 |
| The same bytes with the flags the other way round, and again `--at` the head it names | 16 and 16 of 16 |
| A step's `turns` and `capture_failure` are those of `show STEP --tools --json` at that head | 127 of 127 |
| The report in text is read | 16 of 16 |

**Three remarks.** (1) Only three of the 127 steps have a turn, one tool call each (the demonstrations'):
the equality with the separate reads is shown on those and on 124 empty lists. (2)
`Events.contributions(tools=True)` has no fallback: with cycle 43's binary it ends in a `ValueError` that
carries the earlier usage line, and the plain call still answers. (3) A step one of whose details has lost its payload cannot be linked again
while it is missing; linking another step to the same commit writes the payload back, since it is named by
its digest, which is what cleared it here. The refusal is what the commit message promises; its text names
the file and not that remedy.

**The views, the demonstrations, the tests and the merge.** 124 of 124 session and event views print the
same bytes under cycle 43's binary and cycle 44's, and the nine factory views from the three copies under
cycle 43's tools and binary, cycle 44's, and cycle 44's tools with cycle 43's binary, each read with exit
0. The three demonstrations end with exit 0 and 97, 97 and 98 events, and add none on a repeat. The engine's
44 `adoption` tests pass, the two unit tests of the binary, the local store's five, the sixteen of
`engine/python/test_events.py` and the 42 of `test_factory_events.py`. A trial merge of this run's tip with
`1a7db3b4a3be` conflicts only in the generated test inventory and one trace manifest.

### Where E1 to E14 stand at the end of cycle 4

Cycles 3 and 4 changed none of `engine/local`, `engine/python/itl_events.py`, `jobs/` or
`llm-dlc/tools/writer_events.py`, so E1 to E5, E9 to E11, E13 and E14 stand as written. E6 is now at
`factory_events.py:203-204`. E7 is taken in part: `itl log` prints one line with a count of other extensions
(`report.rs:7-25`, `2a82ddb98aa2`); `itl compare` and `itl replay` list them as before, and `itl replay` printed
20,851 lines and 1.63 MB on a journal of 20,428 events built with the cycle 4 binary. E8 stands: `itl show` took 153 ms on that
journal where `itl sessions` takes 57, and it now also walks every step's declared inputs to find the sessions that
used this one (`sessions.rs:135-147,175`). E12 has two more places (`brief_intake.py:454`, `factory_events.py:253`).
Cycle 5 changed `writer_events.py`, where E5's cut still cites every event (`:126-127`) and E11's file is still
restricted after it is made (`:290`), and the four report files of the CLI, as E20 and E21 say.

## What `itl` costs, measured

| Path | Before | After | How |
|---|---:|---:|---|
| `itl questions list`, `inspect`, `--help`; `itl ask --help` | 130 to 159 ms | 50 to 55 ms | [The build compiles the embedded catalog](#the-build-compiles-the-embedded-catalog) |
| The same commands, then | 56 ms, median of 41 | 44 ms | [One command declared](#what-was-changed), [rare modules loaded when used](#rare-modules-load-when-they-are-used) |
| Eleven catalog commands through the binary, sum of the best of 40 | 471 ms | 430 ms | [Sources and code cross the pipe as bytes](#sources-and-code-cross-the-pipe-as-bytes) |
| Read and check an inventory (`votes.jsonl`, 648 rows, 172 KB), in process | 5.6 ms | 3.3 ms | [Rows decoded once, as canonical](#an-inventorys-rows-are-decoded-as-canonical) |
| 211 read-only catalog commands in one process, sum of the best of five | 2,079 ms | 1,596 ms | the same |
| Project a 200,000-record history into the standard view | 85 to 96 ms | 43 to 52 ms | [Lookup tables hashed, IDs without allocation](#lookup-tables-hashed-ids-without-allocation) |
| SHA-256 of the journal's 59 MB | 153 ms, 383 MB/s | 127 ms, 464 MB/s | [Rounds unrolled](#sha-256-with-its-rounds-unrolled) |
| Verify a 200,000-record journal (`recover`) | 424 to 431 ms | 375 to 383 ms | both |
| One read at 200,000 records (verify, decode, project) | 515 to 518 ms | 421 to 434 ms | both |
| One append at 200,000 records (two scans and a projection) | 939 to 950 ms | 796 to 817 ms | both; the second scan is E1 |
| `itl inference`, a workflow journal of 8,000 steps (24 MB), best of 7 | 282 ms | 223 ms | [The projection after verification](#the-projection-after-verification) |
| `itl inference --json`, the same journal | 344 ms | 287 ms | the same |
| The same export, then, on a quieter machine | 268 ms | 210 ms | [The export without a tree of values](#the-export-without-a-tree-of-values) |
| Peak memory of that export | 121 MB | 61 MB | the same |
| Peak memory of `itl inference`, 8,000 and 32,000 steps | 61 and 235 MB | 48 and 180 MB | [What a reading command holds](#what-a-reading-command-holds) |
| The standard view's replay, 287,954 records, one process | 108 ms | 80 ms | the same |
| `itl impact ID`, `impact --protect ID`, `impact --export`, the same journal | 255, 281, 291 ms | 243, 248, 272 ms | the same |
| The same three forms of `impact`, then | 243, 249, 286 ms | 228, 232, 262 ms | [One writer for `impact`, `pick` and the demo](#one-writer-for-impact-pick-and-the-demo) |
| `itl inference`, a journal of 2,000 and of 32,000 steps that declare no inputs (2.3 and 36.5 MB), best of 15 | 18.7 and 334 ms | 16.4 and 301 ms | [A step's keys when an edge asks for them](#a-steps-keys-when-an-edge-asks-for-them) |
| The workflow projection of those two journals, in process | 2.1 and 61.7 ms | 0.7 and 30.1 ms | the same |
| Verification alone, the same journal (`impact --head`) | 179 ms | 177 ms | unchanged: what the others are measured against |
| Verification alone, then, a dense journal of 8,000 and of 32,000 steps (24 and 97 MB), best of 11 | 168.7 and 670.3 ms | 110.1 and 433.2 ms | [A rule reads its own inputs](#a-rule-reads-its-own-inputs) |
| `itl inference` on those two journals | 208.5 and 841.1 ms | 148.5 and 617.0 ms | the same |
| `itl impact --export` on those two journals | 234.5 and 1,069 ms | 179.1 and 800 ms | the same |
| A 200,000-record journal in groups of 512 (58.9 MB), in process: verify, read, append | 397 to 409, 444 to 455, 842 to 864 ms | 240 to 244, 283, 523 to 526 ms | the same; an append's second scan is E1 |
| `itl impact --replace ID --since HEAD --export`, the head ten groups back, dense journals of 2,000, 8,000 and 32,000 steps, best of 8 | 39.9, 171.4 and 738.3 ms | 33.3, 141.6 and 619.8 ms | [A pair of prefixes in one replay](#a-pair-of-prefixes-in-one-replay) |
| Peak memory of that command | 20.7, 70.1 and 268.8 MB | 15.4, 50.8 and 191.3 MB | the same |

Machine: AMD EPYC 9V74, release builds, best of five in memory for the journal rows, three runs each for the
commands. The journal benchmark is a scratch crate outside the checkout; the two tests added to the repository
are named under the headings below.

### The build compiles the embedded catalog

`itl questions`, `itl ask` and `itl init` run a Python interpreter on six embedded sources, about 10,600 lines, and
compiled all of them at every start: 90 of each command's 150 ms. `engine/cli/build.rs` now compiles them once, at
build time, with the builder's `python3`, and the launcher in `engine/cli/src/catalog.rs` takes a module's code
only when the interpreter is the very build that made it (its version string and bytecode magic) and the code's
recorded source digest equals the digest of the embedded source it is about to stand for. Any other interpreter,
and a build made without Python, compiles at start as before. Nothing is written at run time, the sources still
cross the pipe for their digests, and the `implementation` an answer records is unchanged. The binary grows from 4.6
to 5.7 MB.

The test `catalog::tests::the_build_compiled_each_embedded_module_for_this_interpreter` guards the cost and not a
behaviour: it fails when the build's code would not be taken (wrong interpreter tag, a missing module, a digest that
differs), which is the way this optimisation would silently stop working, and checks that both paths print the same
bytes. It asserts no timing; it prints both (46 ms and 109 ms in the debug build).

### Sources and code cross the pipe as bytes

The launcher handed the interpreter one JSON document of 1.7 MB at every start: the six sources as JSON strings,
and the build's code as base64 inside JSON. The Rust side escaped 558 KB of source to make it; the Python side
parsed all of it (1.4 ms) and decoded the base64 before it could load a module. Both now move bytes: a line that
names the sources and their sizes, the sources, the build's line (the interpreter it was made for, each module's
source digest and code size), and the code as `marshal` wrote it, 1.4 MB in all. Nothing is escaped and only the
two lines are parsed. The checks are the ones before: a module's code is taken only under the interpreter build
that made it and when the digest of the source that crossed the pipe equals the one the build recorded; anything
else compiles that source at start.

Through the binary, 146 runs print the same bytes as the build before, the recorded `implementation` digests
included. Interleaved with that build, eleven commands take a best-of-40 sum of 430 ms where they took 471
(`questions list` 36.3 to 31.8 ms, `ask java/review` 37.7 to 33.9), and the battery's 41 commands that exit 0 a
sum of minima of 1,533 ms where they took 1,701. The guard test loads both ways as before (44 ms with the build's
code, 129 ms compiling, in the debug build). The binary is the same size, 5.76 MB: the code is 282 KB smaller
without base64, and three sources that `engine/cli/src/main.rs` embeds a second time for its export command, which
the linker used to fold into the catalog's copies, are 290 KB again. One table of sources for both would take that
back; `main.rs` is the events run's to edit.

### Rare modules load when they are used

After the build-time compile, most of a command's 50 ms was the standard library. Four modules were loaded by every
command and used by almost none:

| Module | Cost at start | Loaded by | Needed for |
|---|---:|---|---|
| `_colorize` (with `dataclasses`, `inspect`) | 7.3 ms | `argparse`, since Python 3.14, at the first declared argument | help, usage and error text |
| `shutil` | 3.0 ms | `argparse`, for the terminal's width | the same |
| `subprocess` | 2.6 ms | `itl_inference.py`, `itl_catalog.py` | reading the local journal, the native index |
| `tempfile` | 0.9 ms more | `itl_inference.py` | a spooled read |

`subprocess` and `tempfile` are now imported at their four uses. For the other two, `argparse` makes a help
formatter for each parser as soon as an argument is declared, to check the declaration, and setting the formatter up
is what loads them. The catalog's parsers now name a formatter (`_Help` in `itl_catalog.py`) that keeps the set-up
calls and makes them, in order, at the first attribute they would have set; each group of commands is also given its
prefix (`prog`), which `argparse` otherwise works out by formatting a usage line. Help, usage and errors are printed
by the standard formatter after its standard set-up, so they read the same: the 146 runs below include the help of
every command and eighteen usage errors.

Declaring one command took 8.7 to 9.0 ms and takes 1.0 to 1.3; a plain command loads 91 modules where it loaded
131. Through the binary, 73 commands run from the root and from `engine/python` (146 runs, 525 KB) print the same
bytes as the build before this section and the last, apart from the digests of the three edited modules that an
answer records; the 41 of them that exit 0 took a median of 56 ms and take 44 on a busy machine (`questions list`
54 to 36, `ask java/review` 62 to 43). The test added,
`Catalog.test_declaring_a_command_sets_up_no_formatter_and_names_no_rarely_used_module`, runs in process in 7 ms
and guards the cost: it fails when declaring commands sets a formatter up or when one of the modules is imported at
the top of a file again, as it does on the code before, and it checks that formatting still gives the standard text.

### An inventory's rows are decoded as canonical

Every `ask` and every replay reads its inventory through `Ledger.read` in `itl_inference.py`, which checks each
row and keeps its canonical bytes; every later lookup decodes a row again from those bytes, so that no caller holds
a recorded object. On the repository's largest question (`pelican/winner`: 648 rows read, 1,134 lookups) that was
about 8 of the command's 13 ms of work, and it grows with the inventory where the start of a command does not. Three
things were paid for each row and bought nothing:

- **`json.loads` on bytes** works out the encoding and matches white space before and after the value, in Python,
  at more than the cost of the scan itself for a row of 260 bytes. A row the ledger holds is ASCII and starts at its
  value, so `_row` hands it to the scanner directly.
- **The check for a repeated key** ran as a Python function for every object of every row. A row with a repeated
  key cannot equal its own canonical encoding, which the read compares next, so the read decodes without the check
  and, when a row is refused for any reason, decodes it again as before to report its first defect. The errors are
  the same, in the same order.
- **`json.dumps`** made an encoder for each call; `encode` keeps one.

Checked three ways. The read before and the read now were given 55,054 inventories (the 25 under `.itl/`, each also
spooled, with a wrong pin and a wrong header, and twelve rows of each broken in some seventy ways, in three
positions: a repeated key, white space, another encoding, a byte order mark, a field missing or of the wrong type,
a bad link, a number spelled differently) and gave the same ledger or the same error class and words for every
one. In process,
349 commands print the same bytes. Through the binary, 146 runs print the same bytes as the build before. The
round-trip test in `test_inference.py` was extended with four refused rows and their words (the engine had no test
of either `duplicate JSON key` or `expected canonical observation` at a read); without the second decode it fails.

| Measure | Before | After |
|---|---:|---:|
| `Ledger.read`, `votes.jsonl` (648 rows) | 5.6 ms | 3.3 ms |
| `Ledger.read`, `pool.jsonl` (345 rows, 208 KB) | 4.7 ms | 3.4 ms |
| Every row of `votes.jsonl` looked up once | 1.1 ms | 0.7 ms |
| `ask pelican/winner`, in process, best of 30 | 13.3 ms | 8.7 ms |
| 211 read-only commands in one process, sum of the best of five | 2,079 ms | 1,596 ms |
| Eleven commands through the binary, sum of the best of 30 | 465 ms | 433 ms |

What is left of a read is the scan (1.1 ms of the 3.3), the canonical encoding it is compared with (1.2) and the
row's checks (0.9). The first two are C already. A read not bounded by Python would be an inventory check in
the Rust binary. It is not built or measured here: starting the binary from Python costs about 3 ms (0.7 for the
process, 2.6 to import `subprocess`), which is what reading 170 KB costs now, so it could pay only for an inventory
well above the size of today's.

### Lookup tables hashed, IDs without allocation

The standard view kept every record in an ordered map that is only ever looked up by ID, and the set of accepted IDs
likewise; both are hash tables now (`engine/standard/src/view.rs`). An `Id` was decoded through an owned `String`
and encoded through `format!`; both directions now work on a 32-byte stack buffer
(`engine/standard/src/model.rs`), with the same text, the same errors and the same `Display`. Iteration order was
never observable for either table.

### SHA-256 with its rounds unrolled

Every frame, payload and fingerprint goes through the engine's own SHA-256 (`engine/src/digest/sha256.rs`), which
was 36% of a verification. Its compression function now keeps a rolling window of sixteen schedule words in place of
the table of 64 and runs eight rounds at a time with the working words renamed instead of moved: 464 MB/s where it
was 383, in safe Rust and with no dependency. The engine had no test of its digests against anything but
themselves, and a digest that only agrees with itself would orphan every journal written before; the one test
added checks published digests at each padding boundary and over a million bytes.

A second pass took it from there, once the rule's own reader had made hashing more than half of a verification.
The compression function now writes all 64 rounds out, so that each reads its schedule word and its constant at
a fixed place; reads a block's words in the rounds that use them, where a loop before the rounds filled the
window; takes the block as an array of 64 bytes (`as_chunks` in both callers), so that no index is checked; and
computes the choice between two words with one AND. Each step was measured alone in a scratch program, on 32 MB,
with every variant's digest compared with the function's as it was: 460 MB/s as it was, 484 with the words read
in their rounds, 520 with the first sixteen rounds in a loop of their own, 574 with every round written out, 593
with the shorter choice and 632 on a fixed array. A shorter majority made it slower. In the engine, the checksums
of every frame of four journals:

| Journal | Before | After |
|---|---:|---:|
| Workflow, dense, 2,000 steps: 4,002 frames, 5.8 MB | 12.9 ms, 445 MB/s | 9.6 ms, 597 MB/s |
| The same at 8,000 steps: 16,002 frames, 23.1 MB | 52.7 ms, 438 MB/s | 38.6 ms, 597 MB/s |
| The same at 32,000 steps: 64,002 frames, 92.4 MB | 210.0 ms, 440 MB/s | 153.1 ms, 603 MB/s |
| Application events, 64,064 of them: 265 frames, 20.2 MB | 44.1 ms, 458 MB/s | 31.8 ms, 635 MB/s |

A verification in process (`recover`) takes 98.2 to 79.9 ms at 8,000 steps and 393.3 to 323.2 at 32,000, 18 to
19% less. Through the binary, old and new interleaved, the output is the same bytes on 23 commands: `itl impact
--export` takes 36.1 to 32.8 ms, 140.5 to 129.8 and 607.0 to 544.8 at the three sizes (8 to 10% less), `itl
inference --json` 34.6 to 31.4, 146.0 to 133.5 and 604.6 to 579.4 (4 to 9% less), and `itl replay` on the
journal of 64,064 events 102.9 to 92.2 (10% less). The test of published digests is as it was and passes. The
resumable digest (`engine/src/digest/incremental.rs`) takes whole blocks the same way, and with one block
skipped there six tests of the series fail. The engine's 258 tests pass.

A caution for whoever chooses build flags: built with `-C target-cpu=x86-64-v2`, the function runs at half
speed on rustc 1.99.1, 230 MB/s before this pass and 240 after it. At `x86-64-v3` and `x86-64-v4` it runs as at
the default level.

What these do not reach is the shape of the cost. A verification is hashing (33% at that point), JSON decoding
(35%) and canonical re-encoding (15%) of every byte ever written. The last two were taken down later
([below](#a-rule-reads-its-own-inputs)), and hashing is 47% of a verification after the second pass (152 of 323 ms).
Three proposals follow from that, none applied:

- **Hardware SHA-256.** The CPU's SHA instructions would give about three times the 600 MB/s and take a third off
  every verification. They need `unsafe` or a dependency, and the engine forbids the first and has none of the
  second. A decision for a person.
- **The frames' checksums on several threads.** A frame's checksum covers its own bytes and nothing else: the
  parent's digest is text inside the payload, compared and not hashed in. So the checksums of a journal's frames
  can be computed in any order, on `std::thread::scope`, with no `unsafe` and no dependency. A scratch program
  that finds the frames as `read_frame` does and checks every checksum, on the two shapes of journal measured
  here:

  | Journal, with the digest of the second pass | One thread | Two | Four | Eight |
  |---|---:|---:|---:|---:|
  | Workflow, dense, 2,000 steps: 4,002 frames, 5.8 MB | 9.3 ms | 4.9 | 3.5 | 2.0 |
  | The same at 8,000 steps: 16,002 frames, 23.1 MB | 38.1 ms | 19.3 | 9.9 | 5.4 |
  | The same at 32,000 steps: 64,002 frames, 92.4 MB | 153.0 ms | 77.1 | 40.8 | 22.1 |
  | Application events, 64,064 of them: 265 frames, 20.2 MB | 31.7 ms | 16.1 | 8.7 | 4.9 |

  A verification of the third journal takes 323 ms in process, so four threads would take it to about 210, a
  third less, and about 30 ms would go from the 161 that `itl sessions` takes on the fourth with the events
  run's build, which has the digest of the first pass. Those two figures are sums of measurements and not a build: the change is to the frame loop of `engine/src/journal.rs`, which the events run
  edits. What it has to keep: a frame's refusal still comes before the replay of that frame and after the replay
  of the one before it, so the checks are computed ahead and read in order; the read ahead is bounded in bytes;
  a scan that stops at a pinned head leaves the frames after it unread, as the resolving reader needs. Whether a
  recorder may take more than one core is a person's to say, and a setting if not always.
- **Eight frames at once, in lanes.** The same independence allows another form on one thread. SHA-256 over
  eight messages at a time, each working word an array of eight, is a loop over lanes that the compiler turns
  into vector instructions: safe Rust, no dependency, no second core. A scratch program does it for a journal's
  frames, with a lane taking the next frame when its own ends, and is checked against the engine's digest at
  every padding boundary and on messages of unequal length:

  | Journal | The engine's digest, second pass | Eight lanes, built for `x86-64-v3` | Built for `x86-64-v4` |
  |---|---:|---:|---:|
  | Workflow, dense, 2,000 steps: 4,002 frames, 5.8 MB | 9.6 ms | 3.4 ms, 1,700 MB/s | 2.5 ms |
  | The same at 8,000 steps: 16,002 frames, 23.1 MB | 38.6 ms | 17.0 ms, 1,358 MB/s | 11.9 ms |
  | The same at 32,000 steps: 64,002 frames, 92.4 MB | 153.1 ms | 81.2 ms, 1,137 MB/s | 66.4 ms |
  | Application events, 64,064 of them: 265 frames, 20.2 MB | 31.8 ms | 10.6 ms, 1,905 MB/s | 7.5 ms |

  It pays only in a build that may use AVX2. At the default level the compiler leaves the lanes scalar and they
  are slower than the engine's digest (347 MB/s for four lanes, 332 for eight), so the form would be chosen at
  compile time (`cfg!(target_feature = "avx2")`, no `unsafe`) and a default build would hash as it does now. Two
  things wait: a person's word on the level the binary is built for (`x86-64-v3` is every x86 processor since
  about 2015 and none before), and the frame loop of `engine/src/journal.rs`, which would hand frames over in
  eights and is the events run's. With both, half to two thirds of the hashing that is left would go, a fifth
  to a third of a verification, on one core.
- **The store, not the codec.** E1's fixes are worth more than any constant factor: one scan for each append is 45%
  off every recording at any size, and a checkpoint takes the cost from the size of the history to the size of what
  is new. Both are in `engine/local/src/lib.rs`, which the events run edits.

### The projection after verification

Every command that reads the workflow (`itl run` before it records, `pick`, `impact`, `inference`, `why`, `show`)
verifies the journal and then projects it: `Workflow::through` in `engine/standard/src/workflow.rs` replays the
standard view group by group, to tell a first delivery from a repeated one, and builds the steps from the
decisions. On a synthetic workflow journal of 8,000 steps (24 MB) the verification is 155 ms and that projection 36.
`itl inference` then replayed the view a second time from the first record (15 ms), built a JSON row for every step
whatever it was asked to print (10 ms), and wrote each line with a system call of its own. Four changes, none in a
file the events run edits:

- **The view keeps one table where it kept two.** A record's first delivery and whether it was applied are one
  entry (`seen` in `view.rs`), found and filled by one probe; the set of accepted IDs is gone. The table of
  invocations is hashed: it is listed in start order through `starts`, never by walking the table.
- **The workflow's two lookup tables are hashed, and a dependency's key is built on the stack.** `key` hashed a
  heap vector for every declared input of every step; it is a 64-byte buffer now, with the same bytes in. The list
  of a group's decisions is reused between groups.
- **A reader of both gets both from one replay.** `Workflow::at_with_view` returns the view the projection built,
  which is the view of exactly that prefix; `Workflow::at` is the same call with the view dropped.
  `itl inference` uses it in place of its own replay.
- **`itl inference` builds what it prints.** It checks every step as before, with the same errors in the same
  order, and builds a row for the export or for the one or two steps a text report names. Its output goes through
  one buffer of 64 KB.

One behaviour changed, and it is a defect's: `itl inference | head -c 1` ended with `failed printing to stdout:
Broken pipe`, a panic's trace and exit 101, whenever the reader had left before the last line was written. It now
ends with exit 0 and nothing on standard error, for the text and for `--json`, as the events run made `log`,
`show`, `sessions`, `why`, `replay`, `compare` and `events` end in its first cycle. Any other failure to write is
still reported.

Checked four ways.

- **The view, against the view before.** Both were given 60,000 generated streams of 150 records each, 9,000,000
  records, well-formed often enough that each of the six decisions occurs hundreds of thousands of times: the same
  decision for every record, and the same issues, invocations, claims, records, sessions, parents and contributors
  at the end of every stream. Two wrong versions of the new table (a finished invocation not marked applied; a
  record marked applied when it is first seen) are both caught in the first stream.
- **The binary, against the binary before, on generated journals.** 37 commands on each of two journals (2,000 and
  8,000 steps): 74 runs, the same bytes and exit codes.
- **The same, on journals the binary itself recorded.** Two disposable repositories with 48 starts, picks with
  pending candidates, failures, conversations, byte inputs, instructions and repeated `--once`, one recorded by
  each binary; 656 commands on each, with `--offline` and without, about 134 of them refusals. 655 print the
  same bytes and exit the same from both binaries. The other is `pick --json`, which records a pick under a fresh
  random ID each time it runs and differs between two runs of one binary in that field alone.
- **The tests.** `a_trial_keeps_the_original_gap_and_cannot_use_a_late_prerequisite` now also compares the
  returned view with a replay of its own at every head. Two were added, both for the closed pipe: a unit test
  that the error is recognised from a report line and from inside the JSON encoder, which wraps it, and that a
  full disk is not taken for it; and `a_report_reaches_its_reader_whole_and_ends_quietly_when_the_reader_has_left`
  in `engine/cli/tests/queries.rs`, which runs the binary twice in 3 ms.

| Measure, best of 7, old and new interleaved | 2,000 steps | 8,000 steps | 32,000 steps |
|---|---:|---:|---:|
| Verification alone (`impact --head`) | 45 to 46 ms | 179 to 177 | 689 to 690 |
| `inference` | 72 to 52 | 282 to 223 | 1,201 to 893 |
| `inference FIRST MID` | 64 to 54 | 283 to 214 | 1,121 to 872 |
| `inference --json` | 79 to 72 | 344 to 287 | 1,414 to 1,150 |
| `inference --json --questions` | 83 to 70 | 354 to 287 | 1,383 to 1,143 |
| `inference --source ID`, `--bypass ID ID ID` | 54 to 59, 56 to 53 | 235 to 229, 237 to 228 | 894 to 858, 904 to 854 |
| `impact ID` | 59 to 57 | 255 to 243 | 986 to 923 |
| `impact --protect ID` | 67 to 61 | 281 to 248 | 1,025 to 973 |
| `impact --export` | 68 to 64 | 291 to 272 | 1,149 to 1,080 |

In process, the projection of the 32,000-step journal takes 164 to 176 ms where it took 205, and the view alone,
on the 200,000-record history of the table above, 51 to 55 ms where the same run measured 66 to 72 for the code
before. The machine was shared with the events run throughout, so only pairs taken together are compared; one
row at 2,000 steps went the other way by 5 ms, within what two runs of one binary differ by.

What is left after verification is the projection and the report, about a fifth of an `inference` at 8,000 steps
and more. The other four fifths are verification, and that is E1's: a checkpoint in the store ends it, and nothing
outside the store does.

### One writer for `impact`, `pick` and the demo

`itl impact`, `itl pick` and `itl demo` printed through `println!` at 129 places in eleven files, each line a
system call, and `println!` panics when the pipe is closed: `itl impact --export | head -c 1` ended with a panic's
trace and exit 101, which is what an agent that pipes a long report to `head` got. The events run's own fix for a
reader that leaves is a list of seven command names in `main.rs` and does not name these three.

Every one of those lines now goes to a writer its function is handed, and the three commands run their report
through the buffer `inference` uses, now one function (`to_reader` in `engine/cli/src/inference.rs`): 64 KB at a
time, flushed at the end, quiet when the reader has left and loud for any other failure to write. The format
strings and their arguments are untouched; the change was made by a script that rewrites the macro and nothing
else, and then by hand in a dozen signatures. Three things are deliberate:

- **What a command saves, it saves before its first line.** `pick` records its decision, `impact --prepare` and
  `--successor` write their request, `--html` its page and `demo` its folder before anything is printed, as
  before, so a reader that leaves loses text and nothing else. `pick` keeps its exit code, which says whether it
  selected.
- **Lines on standard error stay where they were,** five in `pick`, unbuffered.
- **`--stdio` is not buffered here.** It answers line by line to a caller that waits for each answer.

Checked against the binary before, byte for byte and exit code for exit code:

- 74 runs on the generated journals of 2,000 and 8,000 steps.
- 656 commands on each of two journals the binaries recorded themselves: 655 the same, and `pick --json` with its
  fresh ID, as [above](#the-projection-after-verification).
- 600 commands on the demo's synthetic history, for the forms the other two do not reach: a pinned request at
  two heads, the default one and one that does not exist, with `--status`, `--budget 0` to `3`, `--html` with and without labels, `--successor`, `--prepare`,
  `--fresh` with `--since` and `--handoff`, `--file-budget`, each also as `--json` where it has one. 305 exit 0 and
  295 are refusals; 54 write a file, compared as well. All 600 are the same; the 96 that prepare a request name
  fresh random attempts, as two runs of the binary before also do, and are compared with those masked.
- The test `a_report_reaches_its_reader_whole_and_ends_quietly_when_the_reader_has_left` now also makes the demo
  with nobody reading, checks its files are there, and runs four forms of `impact` on it with a reader and with
  none. It takes 50 ms. The 26 tests of `engine/cli/tests/adoption.rs`, which read `pick` and the request forms as
  text, pass unchanged.

| Measure, best of 7, old and new interleaved | 8,000 steps | 32,000 steps |
|---|---:|---:|
| `impact ID` | 243 to 228 ms | 1,052 to 1,015 |
| `impact --protect ID` | 249 to 232 | 1,078 to 999 |
| `impact --export` | 286 to 262 | 1,174 to 1,079 |

Both exports still built their whole document as a tree of JSON values before a byte was written; the next
section takes that out of one of them.

### The export without a tree of values

`itl inference --json` is what the catalog's Python reads whenever a question is asked of the local journal
(`Ledger.local` in `engine/python/itl_inference.py`). It made a JSON value for every field of every step, kept all
of them, and printed the tree at the end: about 60 ms of the command at 8,000 steps, and as much memory again as the
history it was reading. A tree prints an object's keys sorted, and a structure prints its fields as declared, so
the export could not simply serialise the engine's types: `Pick`, for one, is hashed in its declared order.

The row was already written out by hand, field by field, in `engine/cli/src/inference.rs`. It is now a structure
there, `Row`, with its fields declared in the order of their names, borrowing the step's lists and going to the
writer as it is made; the document around the rows is a second one, `Export`. Two things still pass through a small
tree, because they are rare and nested: a pick, and the alternative selection that `--questions` adds to one. The
text comparison reads its two rows by name, from the same `Row`.

Checked against the binary before, byte for byte and exit code for exit code: 111 runs on the generated journals
of 2,000, 8,000 and 32,000 steps; 656 commands on each of two journals the binaries recorded themselves, with
eight picks each (655 the same and `pick --json` with its fresh ID, as before); 600 on the demo; and by hand the
text for one attempt and for three, which the batteries do not reach. One unit test is added,
`an_export_prints_its_keys_in_the_order_a_tree_of_values_would`: it prints a bare row as a literal, and a full
row, a started row and the document both directly and through a tree, and fails when a field is declared out of
order (tried with two fields swapped). It runs in microseconds. The 257 tests the change selects pass.

| Measure, best of 7 to 9, old and new interleaved | 2,000 steps | 8,000 steps | 32,000 steps |
|---|---:|---:|---:|
| `inference --json` | 67 to 55 ms | 268 to 210 | 1,278 to 985 |
| `inference --json --questions` | 70 to 53 | 278 to 211 | 1,237 to 967 |
| `inference`, for comparison | 53 to 51 | 210 to 208 | 963 to 964 |
| Peak memory of `inference --json` | | 121 to 61 MB | 473 to 235 MB |

The export now costs 2 ms over the report at 8,000 steps. `impact --export` was looked at and left: its tree is
derived from the engine's own `Workflow`, not written by hand, so a new field of a step reaches the export without
anyone listing it, and a structure in the CLI that repeated the step's ten fields in sorted order would lose that.
It costs about 20 ms of 230 at 8,000 steps, and 34 MB of the command's peak at 32,000, which showed only once
the view below it had shrunk.

What the measurement shows beside it: a command that projects the journal peaked at 235 MB for a journal of 97 MB
at 32,000 steps, where `impact --head`, which reads and verifies the same history, peaks at 79. The next section
says where that was.

### What a reading command holds

A scratch program with a counting allocator, on the journal of 32,000 steps and 287,954 records:

| After | Live heap | Peak |
|---|---:|---:|
| The history read and verified | 76 MB | 76 MB |
| The view and the workflow projected from it | 194 MB | 236 MB |

Of the 118 MB the projection adds, the view was 102 and the workflow 16, and 42 more were live only while the
view's table doubled. The view kept every first delivery in one hash table whose bucket was the record itself
beside its ID, 176 bytes: 524,288 buckets, every one of them touched, and the old table and the new one both
alive each time it grew.

`engine/standard/src/view.rs` now keeps the records in a list, in the order they arrived, and in the table a
record's position: 32 bytes to a bucket. A list grows in place and never touches its unused end. `View::record`,
the check for an earlier delivery and the check of an extension's cause read through the position, and marking a
record applied no longer probes the table a second time. Two views are equal as before, when they hold the same
deliveries in whatever order; that is now written out, since a list compares in order.

Checked: 7,300 random streams of 186,000 records through the view before and the view now give the same
decisions, issues, invocations, claims, records, sessions and parents, and 21,900 pairs of views made from
reordered or shortened streams compare equal exactly when the views before did (430 do, 100 of them
reordered). The three batteries print the same bytes as the binary before: 111 runs on the generated journals,
656 commands on each of two recorded ones, 600 on the demo. One existing test is extended, none added:
`invalid_provenance_and_missing_causes_do_not_create_dependencies` now reads every delivery back by its ID
whatever was decided about it, and compares the views of two unrelated records in either order and of one of
them alone. The 257 tests the change selects pass.

| Measure | 2,000 steps | 8,000 steps | 32,000 steps |
|---|---:|---:|---:|
| The view's replay, one process each, best of 21 | 3.8 to 3.1 ms | 19.6 to 15.9 | 107.6 to 79.6 |
| Peak memory, `inference` | | 61 to 48 MB | 235 to 180 MB |
| Peak memory, `impact --export` | | 61 to 56 MB | 235 to 214 MB |
| `inference`, the whole command, best of 7 | | 216 to 213 ms | 876 to 847 |
| `replay DIRECTORY` | | 212 to 205 ms | 880 to 838 |

A fifth to a quarter less memory, and 1 to 5% of a whole command, of which the view is a tenth. Every command
that opens the store builds this view (`Store::read` and `Store::writer` in `engine/local`), so the events run's
commands have the same gain once the two lines meet. One caution on the first row: replayed nine times over in
one process, where the allocator hands the old table's pages back warm, the layout before was the faster one at
18,000 records (1.3 ms against 2.2) and the slower one above that. A command replays once, in a new process.

What is left is the history itself, 76 MB that a projection fed group by group as the store verifies would not
hold. The engine feeds its own history that way, through a trait it keeps private (`Projection` in
`engine/src/journal.rs`); the entry point that would offer it to a command is `Store::offline_history` in
`engine/local/src/lib.rs`, the events run's.

### A step's keys when an edge asks for them

A declared input names the step it came from by a digest: of the step's ID for a context, of the ID and the
output's bytes for a file (`key` in `engine/standard/src/workflow.rs`). The projection cannot turn a digest back
into a step, so it kept a table from every digest an edge could name to its step, and filled it as steps
completed: two SHA-256 computations and two entries for every completed step with an output, whether or not any
step of the journal declares an input. It also built two ordered sets for each group, of the steps the group
started and of those it completed, to check that an input, a request or an output arrives with its start or its
completion.

`Workflow::through` now keeps the completions in a list, in the order they were committed and each with the output
it had then, and computes their keys when the first edge after them is looked up (`publish`). An edge is matched
against what the groups before its own committed, which is what the list holds when the edge arrives, so the table
an edge sees is the table it saw before, entry for entry. A journal that declares no inputs, which is what a plain
recorder writes, computes no key and builds no table. The two sets are gone: a group's starts are the steps added
since the group began, found through the table that already maps an ID to its step, and a completion carries the
number of its group.

Journals of three shapes were generated for this, each at 2,000, 8,000 and 32,000 steps: the dense one of the
sections above (every step declares five inputs), one whose steps declare none (a start, then a completion with
its output), and one where every fifth step declares five.

| Best of 15, old and new interleaved | No inputs, 2,000 steps | No inputs, 32,000 | Every fifth, 32,000 | Dense, 32,000 |
|---|---:|---:|---:|---:|
| Verification alone (`impact --head`) | 16.7 to 16.2 ms | 244 to 246 | 328 to 329 | 660 to 662 |
| `inference` | 18.7 to 16.4 | 334 to 301 | 424 to 426 | 816 to 823 |
| `inference --json` | 21.1 to 19.7 | 368 to 329 | 439 to 443 | 843 to 837 |
| `inference --source ID` | 20.2 to 18.3 | 338 to 300 | 421 to 413 | 825 to 816 |
| `impact ID` | 19.2 to 17.6 | 356 to 320 | 428 to 430 | 861 to 863 |
| `impact --protect ID` | 21.2 to 19.1 | 354 to 322 | 439 to 445 | 883 to 890 |
| `impact --export` | 22.5 to 20.6 | 435 to 406 | 530 to 534 | 954 to 967 |

Without declared inputs a reading command takes 5 to 12% less at either size (the ten forms timed; seven are
shown). In process the projection of those journals takes 0.7, 5.9 and 30.1 ms where it took 2.1, 11.2 and 61.7,
and most of what is left of it is the replay of the view. Where steps declare inputs the rows move by under 2%
either way, which is what two runs of one binary differ by: every key is then asked for, since the first edge
publishes all the completions before it.

Checked: 37 commands on each of the nine journals, 333 runs, print the same bytes and exit the same from the binary
before and after; so do 655 of 656 commands on each of two journals the binaries recorded themselves (the other
is `pick --json`, as [above](#the-projection-after-verification)) and the 600 runs of the demo comparison. The
test `a_trial_keeps_the_original_gap_and_cannot_use_a_late_prerequisite` was extended by three groups, for the
order this depends on: an input declared in the group that completes its producer names nothing and leaves a gap;
one group later a context, a file by the output's bytes and a context of an older step all resolve; and bytes a
step never produced leave a gap. It passes on the code before, and fails on two wrong versions of the new code (a
completion published in its own group; the output of a completion not kept). No test was added.

What the projection still does for itself on the dense journal was measured apart, to say where a later pass
would have to look: at 32,000 steps it is about 67 ms beside 77 for the view's replay, of which 20 are SHA-256
(two keys a step, and a marker for each conversation), 28 the table of keys (10 to fill, and 116 ns for each of
160,000 lookups in a table of 8 MB) and 6 the table of positions. A table keyed by part of a digest would be a
quarter the size and would need the whole digest checked somewhere else. That is under 3% of a command at a size no
journal on this machine approaches, and was not built.

### A rule reads its own inputs

After the changes above, three quarters and more of a command that reads a journal was verification, and a
verification does three things to every frame: it hashes the frame, decodes its input line with the general JSON
decoder, and encodes what it decoded to compare that with the line. Timed inside the frame loop, with counters that
are not in the commit, on the dense journal of 8,000 steps (24.2 MB, 71,954 records): 159 ms, of which the hash is
52, the decoding 46, the encoding 40, and the rest (reading, the rule, the outcome lines, the comparisons) about 20.
Two changes, in `engine/src/journal.rs`, `engine/src/lib.rs` and `engine/standard/src/model.rs`, none a file the
events run edits:

- **A rule may read its own inputs.** `Rule::read_input` is a new method whose default reads nothing. The journal
  reads the input line by its shape (`template`: the parent, the offset, then each event's slot and input) and asks
  the rule for each input. `Archive` answers with `Record::read`, which takes a record by position: each field's
  name where the encoder puts it, an ID as 32 digits, a digest as 32 numbers. That is 15 ms where the general
  decoder took 46. **The check is the one before.** The journal encodes what it was given with the general encoder
  and takes it only when that is the line on record, byte for byte. Everything else goes to the general decoder as
  before, which also words every refusal: a rule without a reader, a reader that returns nothing, a byte out of
  place, a number spelled another way. So a reader that is wrong is only slower. The one thing it owes is never to
  return a value the general decoder would refuse from that value's own encoding, which for a record means that a
  commit ID goes through the decoder's check.
- **The frame's writer is compiled into the encoder.** The encoder hands the frame its bytes a few at a time, a
  hundred times for one record, and each was a call into the standard library's general `write_all` loop around
  the frame's bounded `write`. The frame now provides `write_all` itself, small enough to be inlined, with its
  refusal out of line: encoding the same lines takes 20 ms where it took 40. This one serves every rule, and the
  writer as well as recovery.

One detail of the reader is a third of its time (24 ms to 15): it reads an ID's 32 digits with no branch that
depends on the digit. An ID's digits are as good as random, and a branch on "digit or letter" is mispredicted
nearly half the time. The same treatment of a digest's bytes, which have one to three digits, measured slower and
was left out.

Checked five ways.

- **Changed journals, both binaries.** 48,053 journals whose last frame differs from a valid one, each under a
  checksum and a head of its own so that the verification is what judges it: one byte changed to each of six
  others, dropped, doubled, or a `0` or a space put before it, at every position of six frames, and the
  respellings one byte cannot make (a number as `1.0`, `1e0`, `+1`, `01`, or out of range; a field repeated,
  missing or unknown; an escape in a name; an ID in capitals, short or long; a digest byte of 256; white space; a
  trailing comma; a line doubled). `impact --head` and `inference --json` on each: 96,106 runs, and the binary
  before and the binary after agree on every exit code, output and message. 6,747 runs accept (a changed digit is
  another valid record); the rest refuse in at least forty wordings, from `expected a 32-digit lowercase ID at
  line 1 column N` and `broken parent link` to `outcome differs at offset N`.
- **Generated journals.** 37 commands on each of nine journals (three shapes at 2,000, 8,000 and 32,000 steps): 333
  runs, the same bytes.
- **Recorded journals.** The 656 commands on a history recorded by each binary: 655 print the same from both, and
  the other is the random ID of `pick --json`. The demo's 600 commands print the same.
- **The reader against the general decoder.** `v1_session_bytes_and_identifier_spelling_are_stable` was extended,
  and no test added. All fourteen kinds of record (each fact, each outcome, both widths of commit ID, the largest
  numbers) are read from their own encoding, which is what keeps a history on the faster way. Then eight changes at
  every position of each, 21,656 inputs: 3,138 are read and encode to what was read, 164 are read and encode to
  something else (which the journal's comparison turns away), and every record that is read comes back unchanged
  from the general decoder. It takes 0.06 s in a debug build.
- **The journal's check.** `journal_inputs_decode_once_on_recovery_and_must_round_trip_on_commit` already counted
  the general decoder's calls. It now also recovers the same bytes under a rule with a reader (no call), under a
  reader that is wrong by one in every number (the same head, and three calls: the general decoder read them), and
  a frame whose input is spelled `+3`, which that reader takes for a number: the refusal is the general decoder's,
  word for word. With the comparison taken out of `verify` this test fails; with a reader that mistakes a negative
  exit code the first one fails.

| In process, best of 7 | Before | After |
|---|---:|---:|
| Verification (`recover`), dense journal of 8,000 steps, 24.2 MB | 159 ms | 96 to 98 ms |
| Of which the input lines decoded | 46 ms | 15 ms |
| Of which the input lines encoded again | 40 ms | 20 ms |
| The same journal at 32,000 steps, 96.7 MB | 620 ms | 385 ms |
| 8,000 steps without declared inputs, and with a fifth of them declaring | 51.5 and 72.9 ms | 36 and 49 ms |
| A 200,000-record journal in groups of 512, 58.9 MB: verify, read, append | 397 to 409, 444 to 455, 842 to 864 ms | 240 to 244, 283, 523 to 526 ms |

| Through the binary, best of 11, old and new interleaved | 2,000 steps | 8,000 steps | 32,000 steps |
|---|---:|---:|---:|
| Verification alone (`impact --head`), dense | 45.2 to 29.8 ms | 168.7 to 110.1 | 670.3 to 433.2 |
| `inference`, dense | 53.8 to 37.0 | 208.5 to 148.5 | 841.1 to 617.0 |
| `inference --json`, dense | 54.3 to 39.6 | 218.9 to 155.5 | 919.0 to 695.3 |
| `impact TENTH`, dense | 53.0 to 37.6 | 216.4 to 156.8 | 942.2 to 686.7 |
| `impact --export`, dense | 56.5 to 40.0 | 234.5 to 179.1 | 1,069 to 800 |
| `inference`, no declared inputs | 19.3 to 13.2 | 74.2 to 54.7 | 322.9 to 242.1 |
| `inference`, a fifth with inputs | 27.0 to 20.2 | 111.4 to 79.1 | 455.6 to 345.1 |

Across the 90 pairs of that run, verification alone takes 31 to 35% less and the other commands 18 to 34% less.

What is left of a verification is the hash, now 54% of it (52 of 96 ms), the encoding, 21%, and the reader, 15%
(47% after the [second pass over the digest](#sha-256-with-its-rounds-unrolled), 38 of 80 ms).
The hash is the hardware proposal above. The encoding could go the reader's way only if a hand-written encoder
checked a hand-written reader, and the general encoder is what makes the reader safe to believe: not done. The
events run's store reaches the journal through the same three functions (`journal::history`, `Journal::resume`,
`Journal::resolve`) and writes the same records, so each of E1's two scans and every reader's one is this much
shorter there once the two lines meet.

### The saved workflow without a tree of values

`itl impact --export` is what the Python client reads for a local workflow (`_local` in `engine/python/itl.py`),
and with `--since` it saves a trial or a fresh attempt. Each of the three forms was built as a tree of values and
printed from it (`serde_json::json!` in `engine/cli/src/impact.rs`), as `inference --json` was
[before](#the-export-without-a-tree-of-values): at 32,000 dense steps the tree takes 29 ms to build and 50 to
print, holds two to six times the bytes it prints (the difference in the largest resident size below), and is
then freed value by value.

The three forms now go to the writer a step at a time, from types in a new `engine/cli/src/impact/export.rs` that
borrow from the projection and declare their names in the order the tree printed them. The two things a workflow
holds whose own types declare another order, a pick and the starts of a fresh attempt, still pass through a small
tree each, since there are few of them and one of the types is the events run's. The bytes are the same:

- A test builds a journal in memory with every name a saved step can have (a conversation that is also a use,
  bytes, a request, a gap, a pick made while a candidate was pending and the arrival that follows) and holds each
  of the three forms to what the tree prints for the same value. It is one test, in process, and the binary's five
  unit tests take 0.19 s together. Declaring two names out of order in a step or in a trial, printing a pick that
  is not there, and printing arrivals that are empty each make it fail.
- Against the binary before, byte for byte and exit code for exit code: 333 runs on the generated journals of
  2,000 to 32,000 steps, dense, sparse and without edges; 656 commands on a workflow the binaries recorded
  themselves, with 8 picks, 655 the same and `pick --json` with its fresh ID as before; 648 on the demo's history,
  where the fresh form and, for each of its 12 steps as the one tried, a trial are asked at four heads. Of the
  forms asked there, four come back as `itl-fresh/v3`, four as `itl-trial/v6`, three as a workflow and the rest
  are refusals, the same ones.

| `impact --export`, best of 9, old and new interleaved | Printed | Before | After | Time | Memory |
|---|---:|---:|---:|---:|---:|
| dense, 2,000 steps | 1.1 MB | 42.4 ms, 17.3 MB | 36.1 ms, 15.2 MB | -15% | -12% |
| dense, 8,000 | 4.3 MB | 180.5 ms, 56.7 MB | 151.2 ms, 47.9 MB | -16% | -16% |
| dense, 32,000 | 17.0 MB | 793.4 ms, 214.6 MB | 639.8 ms, 180.6 MB | -19% | -16% |
| sparse, 2,000 | 0.7 MB | 24.2 ms, 13.9 MB | 20.5 ms, 12.7 MB | -15% | -9% |
| sparse, 8,000 | 2.6 MB | 106.9 ms, 43.5 MB | 81.8 ms, 33.3 MB | -23% | -24% |
| sparse, 32,000 | 10.5 MB | 445.0 ms, 161.1 MB | 343.2 ms, 121.1 MB | -23% | -25% |
| no edges, 2,000 | 0.6 MB | 17.6 ms, 13.2 MB | 15.6 ms, 12.6 MB | -12% | -5% |
| no edges, 8,000 | 2.2 MB | 82.0 ms, 40.1 MB | 61.1 ms, 27.1 MB | -26% | -32% |
| no edges, 32,000 | 8.9 MB | 340.9 ms, 147.8 MB | 240.9 ms, 97.3 MB | -29% | -34% |

`impact --head`, which only verifies, was run in the same rounds as a control and is within 3% either way. In
process, building and printing take 12 ms at 32,000 dense steps where the tree took 79. What the command still
holds is the decoded history and the report it prints at the end, as [above](#what-a-reading-command-holds).

### The client's own build of a workflow

`History.local` in `engine/python/itl.py` runs that export, parses it and builds a `History` from it: a node or
two and a claim for each step, a continuation for each conversation, and a pin, the SHA-256 of the history's own
canonical inventory, which every `History` computes when it is made. At 32,000 dense steps the build took as long
as the engine's whole export, verification included. Two things in it were work done again for every record:

- The inventory was made with `dataclasses.asdict`, which copies each record through a recursive walk: 128,000
  records at 32,000 dense steps. The five kinds of record a history holds in number (node, claim, choice, arrival,
  continuation) each check, when made, that their fields hold names, numbers, Booleans, None or tuples of them, so
  the fields themselves are what `asdict` returns; `_row` now takes them as they are. An output keeps `asdict`.
- Each step's verdict is its outcome as canonical JSON, and each was encoded by an encoder made for it. A journal
  has a handful of distinct outcomes; each is now encoded once.

The inventory, the pin, the order of nodes, the topological order and every verdict are the same, compared
between the module before and after on 14 stores: the nine generated journals, a recorded workflow with 8 picks
and four demo histories, each also as seven or more narrower histories of one subject. `test_costs.py run
--changed` chose 860 tests in 84 targets, among them the adoption suite's cross-language contract
(`engine/python/check_queries.py`), and all pass.

| Best of 5, old and new interleaved | Build, before | Build, after | A local read, before both changes | After both |
|---|---:|---:|---:|---:|
| dense, 2,000 steps | 34.0 ms | 25.1 | 96.0 ms | 76.3 |
| dense, 8,000 | 154.7 | 129.9 | 420.5 | 326.0 |
| dense, 32,000 | 864.2 | 647.6 | 2,011.9 | 1,690.1 |
| sparse, 2,000 | 27.0 | 19.5 | 68.7 | 52.7 |
| sparse, 8,000 | 113.4 | 86.9 | 293.1 | 229.3 |
| sparse, 32,000 | 564.0 | 368.0 | 1,255.8 | 1,017.9 |
| no edges, 2,000 | 24.6 | 17.7 | 55.0 | 44.4 |
| no edges, 8,000 | 100.8 | 74.9 | 220.6 | 167.8 |
| no edges, 32,000 | 459.5 | 330.8 | 993.6 | 827.1 |

The last two columns are `History.local` with the binary and the module before this section and the one above,
and with both after: 16 to 24% less. By its profile at 32,000 dense steps the build then spent about a quarter in
the standard library's topological sorter, about a quarter in the checks each record makes of its own fields and
a fifth on the inventory and its hash.

**A second pass took the first two.** Nine loops of the client follow the sorter's order and results list their
nodes in it, so the order has to stay exactly the standard one. The sorter keeps an object for each node and
walks the graph once more to look for a cycle. `_static_order` is its procedure on two dictionaries: a node
takes its place where it is first named, as a key or as a need; those that wait for nothing go first; each
group releases its successors in the order they were declared, a repeated need counting each time. When some
node is never released there is a cycle, and the standard sorter is asked, for the error it raises and the
cycle it names. `_names` checks a history's names in a loop of its own, where it made a generator and a call
for each, and raises what it raised at the same element.

The contract the adoption suite already runs (`engine/python/check_queries.py`) now starts with 720 small
graphs, their needs named before their entries, after them or anywhere, repeated, outside the keys and with
cycles, and holds `_static_order` to the standard sorter on each, the cycle named included; it takes 16 ms.
Five mistakes made on purpose in the function (a group released in reverse, a repeated need counted once, a
need given no place until it is a key, the ready nodes sorted, a cycle answered with what was released) each
make it fail. The first version of that check let the third mistake through; the graphs whose needs are all
named ahead of their entries were added for it. On the 14 stores above the inventory, pin, both orders and the
verdicts are again the same, and the 860 tests chosen from the change pass.

| Best of 5, interleaved | Build, before either pass | After both | A local read, before all three changes | After |
|---|---:|---:|---:|---:|
| dense, 2,000 steps | 36.7 ms | 22.0 | 95.7 ms | 70.5 |
| dense, 8,000 | 198.7 | 137.5 | 441.6 | 323.3 |
| dense, 32,000 | 977.4 | 635.5 | 2,060.2 | 1,524.6 |
| sparse, 2,000 | 28.7 | 16.7 | 63.5 | 43.3 |
| sparse, 8,000 | 142.6 | 88.7 | 285.4 | 188.7 |
| sparse, 32,000 | 715.0 | 396.7 | 1,216.2 | 924.8 |
| no edges, 2,000 | 27.7 | 16.5 | 53.8 | 38.7 |
| no edges, 8,000 | 121.6 | 74.9 | 218.1 | 155.2 |
| no edges, 32,000 | 616.4 | 310.5 | 1,031.4 | 706.8 |

The machine was busier for this table than for the one above (its first column is the same module, 6 to 34%
slower here), so only the pairs within a table compare: the build takes 31 to 50% less than before either pass
and a local read 24 to 34% less than before the three changes. The build still grows a little faster than the
workflow, 4.1 to 4.6 times for 4 times the steps. The engine builds
the same graph for its own commands (`local_graph` in
`engine/cli/src/impact.rs`), from the same projection, by index; a client that received that inventory and its pin
would build nothing but the records a caller asks for. That moves a responsibility and adds a saved form, and is
[next](#next) rather than here.

### A pair of prefixes in one replay

`itl impact --since HEAD`, with `--replace`, `--fresh` or a request's `--status`, `--budget` and `--successor`,
asks what was added to the journal since an earlier head. It reads the journal at both heads
(`TrialWindow::read` in `engine/standard/src/workflow.rs`), and it did that by projecting the history twice from
its first group: once up to the earlier head and once up to the later. The earlier head of such a question is
usually recent, so the second projection repeated nearly all of the first, and the view of the first (every
record, cloned) stayed in memory until both were done.

The projection is a fold over the committed groups, and what one group hands to the next is seven values. They are
now a value of their own, `Replay`, with three operations: `advance` replays the groups up to a count, `snapshot`
copies the workflow as it stands, and `finish` gives the workflow and the view away. One prefix is
`advance` and `finish`, the code it was. Two prefixes are `advance`, `snapshot`, `advance`, `finish`: one replay,
and a copy of the earlier steps in place of a second view. `advance` takes and returns the value, so the loop
works on locals as it did, and a single prefix measures as before: 5.8, 33.4 and 157.5 ms in process at the three
sizes below, and 5.4, 30.5 and 148.7 after.

Checked four ways. The workflows of both prefixes, serialised and hashed, are the same from the code before and
after at five earlier heads of three generated journals (the first group, a quarter, half, ten groups and one
group before the head), with the three refusals in the same words. Through the two binaries, the trial export and
its refused text form print the same bytes on those journals, the 648 commands of the demo's request forms print
the same, and the 656 commands on a freshly recorded history print the same but for the random ID of `pick
--json`. The existing test `a_trial_keeps_the_original_gap_and_cannot_use_a_late_prerequisite` was extended, and
no test added: for every pair of the journal's nine heads, the pair read together is each prefix read alone
(revision, steps, opaque count and arrivals), and the journal gained two commitments the projection does not
interpret, so that a prefix's own count of them is checked. Five mistakes were then made on purpose in the new
code: the earlier workflow copied after the later replay, a group dropped on resuming, the previous head
forgotten, the pending completions forgotten, the count of uninterpreted commitments restarted. Each fails a
test, the last one only since the extension. The engine's 258 tests pass.

| The earlier head is | 2,000 steps | 8,000 steps | 32,000 steps |
|---|---:|---:|---:|
| ten groups back: both prefixes, in process, best of five runs | 9.9 to 4.9 ms | 58.1 to 24.9 | 285.3 to 151.7 |
| ten groups back: `impact --replace ID --since HEAD --export`, best of 8 | 39.9 to 33.3 ms | 171.4 to 141.6 | 738.3 to 619.8 |
| ten groups back: the same question as text, refused after the read | 39.4 to 33.3 ms | 167.3 to 139.6 | 728.1 to 594.3 |
| ten groups back: peak memory of the export | 20.7 to 15.4 MB | 70.1 to 50.8 | 268.8 to 191.3 |
| half the journal back: the export | 35.3 to 33.7 ms | 154.2 to 141.0 | 680.5 to 588.6 |
| no earlier head (`impact --export`, the control) | 32.4 to 33.2 ms | 141.5 to 144.5 | 606.2 to 611.6 |

A pair of prefixes now costs what one does. What is left above verification in such a command is one projection
and the print; the request forms (`--status`, `--budget`) gain the same, by the same function.

### A trial on a branch builds one history

`History.trial` in `engine/python/itl.py` asks the engine for the pair of prefixes above and attaches the new
evidence to the history it was called on. It first built the parent a second time, from the engine's projection,
to compare that history's pin with its own. For a history read from a journal this is the check that the engine's
parent is this inventory, and it is what refuses a hand-made inventory under a real head. A branch of an earlier
trial keeps the projection it was built from, and there the second build was made from that same projection and
the branch's own claims: the same inputs, so the same pin, every time. That build is gone. The journal head still
names the parent, and the check of new evidence against an excluded or updated start is as it was. Nothing
changes for a history read from a journal.

The contract `check_queries.py` now holds what the removal relies on, in the check that already makes a branch of
a branch: a branch built again from its projection and its own claims has the branch's pin. Negated once, it
fails `guard_competing_experiments_and_reconcile_every_attempt_at_its_own_head`. On three generated journals a
trial on a local history and a trial on its branch give the same pins, exports, evidence and recorded trials from
the module before and after, with the same three refusals. The tests chosen for the change pass, 860 in 84
targets.

| Best of 3 | 2,000 steps | 8,000 steps | 32,000 steps |
|---|---:|---:|---:|
| A trial on a local history, the control | 98 to 92 ms | 393 to 386 | 1,998 to 2,040 |
| A trial on its branch | 91 to 70 ms | 418 to 310 | 2,019 to 1,342 |

`History.replay`, which rebuilds a review trial by trial, saves one build for each trial after the first. One
pair is still read twice in a file this run may edit and was left: `--successor` reviews the same two heads for
the predecessor and for the successor (`engine/cli/src/impact/request/recovery.rs:29,96`), in a command that runs
once for a failed experiment.

### A restored inventory is encoded once

`History.restore` takes the bytes of a saved inventory and the pin its keeper expects. It checked the digest of
the bytes against the pin, built the history, and then encoded the history again to compare the result with the
bytes. Building a history already encodes it, for its own pin. The two encodings are equal exactly when the two
digests are, and the first check has said that the bytes have the expected digest, so the comparison is now of
the history's pin with the expected one. The message for bytes that are not the canonical form is the same.

That refusal had no test: the contract only gave `restore` bytes under another inventory's pin, which the first
check refuses. `check_queries.py` now also restores the canonical bytes with a space after them under their own
digest and expects "expected a canonical history"; with the check taken out, `cargo test -p itl --test queries`
fails on that line. On three generated inventories the module before and the module after agree on eight cases
each: the export under its pin, and seven that are refused or change the inventory (a space after it under either
digest, indented, keys in another order, a key more, a claim fewer, another pin). The tests chosen for the change
pass, 860 in 84 targets.

| Best of 5 | 4,000 nodes, 1.5 MB | 16,000 nodes, 5.8 MB | 64,000 nodes, 23 MB |
|---|---:|---:|---:|
| `History.restore` | 28 to 21 ms | 144 to 124 | 765 to 590 |

The readers of a saved review are its callers (`session_review.py`, `review_order.py`, `replay_limits.py`). What
is left of a restore at the largest size is the decoding of the bytes, the rows' own checks and the one encoding.

### A support question reads each evidence row once

A support question (`itl ask` of a question whose operation is `support`, and every form that withdraws evidence
from one) selects its evidence with a watch over the inventory. The watch, `Requirements` in `itl_inference.py`,
decodes each required row to judge it. `_Selection` in `itl_support.py` then decoded every row that met the
question a second time, by ID, to take its value, source and origin; it asked the watch for its whole answer to
read four lists of it, for which the watch decoded its own question back from canonical JSON; and each answer
copied every citation with `deepcopy`, though a citation of the catalog's is a dict of two to four scalars.

- `Requirements.observing(visit)` names a visitor before the first observation, and the watch hands it each row
  that meets the question, from its own decoding. The selection builds its evidence there.
- `Requirements.statuses()` gives the four lists alone. `answer()` is built on it and says what it said.
- A citation that holds scalars alone is copied with `dict()`, and any other with `deepcopy` as before (`_own`).
  The value a case agreed on is copied the same way.

`ask pelican/winner` decoded 1,134 rows by ID and now decodes 648, one for each of its 162 cases and 486 evidence
rows. A row that is a gap is still decoded a second time, for its source; this question has none.

A battery of 234 catalog commands, run in process with the module before and the module after, prints the same
bytes and exits the same (4,215,457 B in all), and so do the five commands below on the inventories repeated a
hundred times. No test was added. Two were extended:
`test_shared_requirements_count_absence_and_update_only_declared_inputs` gives its watch a visitor and expects the
three inputs that meet the question with their facts, eight decodes for eight observed rows, `statuses()` equal
to the answer's four lists, and a visitor named after an observation refused;
`test_nested_conclusions_do_not_share_mutable_objects_with_the_index` counts the decodes of a study and its
answer (six, for two cases and four evidence rows), changes a scalar citation and a nested one in the answer it
was given, and expects the next answer as it was. Eight mutations in a copy each fail one of the two or more: a
citation given out as the index's own dict, a nested value or a nested citation not copied deeply, a second
decode for each row, a visitor never called, called for every row, or accepted late, and `statuses()` without an
update. The tests chosen for the change pass, 830 in 75 targets.

| The question alone, in process; old and new in turn, each in its own process | today's inventory, best of 25 | a hundred times, best of 9 |
|---|---:|---:|
| `ask pelican/winner` | 7.5 to 6.7 ms | 952 to 866 |
| `ask pelican/winner --withdraw-each` | 9.5 to 8.7 | 1,231 to 1,151 |
| `ask pelican/winner --json` | 7.5 to 6.9 | 946 to 856 |
| `ask pelican/winner --without 1325` | 7.2 to 6.8 | 922 to 862 |
| `questions fields --project pelican`, which asks no support question | 2.5 to 2.5 | 157 to 155 |

That is 6 to 11% of the question and, at today's size, under a millisecond of a command that takes 36. The
profile had promised a tenth to a fifth at the larger size: it charges each call more than the call costs, so it
overstates the parts that are many small calls. What is left of a support question at the larger size is the
read of the inventory, about 60%, which is `Ledger._append` and the one encoding of each row.

### What grows with the journal and with the catalog

Both halves of `itl` were run at three sizes to look for a cost that grows faster than its input.

- **The catalog** (`.itl/` copied with its inventories repeated 10 and 100 times; 132 commands in process): every
  command is linear, between 7 and 13 times slower for ten times the rows. `ask pelican/winner` takes 8.8, 75 and
  839 ms. The inventory read is about 60% of a question at the largest size.
- **The journal** (generated workflow journals of 2,000, 8,000 and 32,000 steps; 6, 24 and 97 MB): every reading
  command is linear and is mostly verification, as the table above shows.

Three things were considered there and not built:

- **Verification on several cores.** 83% of a scan is work on one frame at a time (hash, decode, re-encode), and
  the machine has 30 cores. The journals on this machine are at most 54 KB, where a thread costs more than the
  scan; at the sizes where it would pay, a checkpoint removes the scan instead; and it needs the codec's types to
  be sendable between threads and a read-ahead in the store, which is the events run's to edit.
- **An inventory check in the Rust binary.** It pays only above about a thousand rows, as the section on the
  inventory says, and would be a second implementation of every row check.
- **The row checks in `Ledger._append`.** 0.9 ms of a 3.3 ms read, in a dozen conditions that each word one of
  the read's errors.

## The `itl questions` command line

### What is there

Seventeen commands, read from the parser in `engine/python/itl_catalog.py`: `itl init`, `itl ask`, and fifteen under
`itl questions`.

| Command | Flags |
|---|---|
| `init` | `--history` |
| `ask SCOPE/NAME` | one of `--project`, `--all`, `--local`, `--answer`, `--file`; `--pin --inventory --at --input --id --source --via --group-by --against --measure`; one of `--without`, `--without-origin`; `--withdraw-each --case --draft --save --json` |
| `questions list`, `inspect` | `--project --json` |
| `questions private` | `--json --recent N` |
| `questions where ID` | one of `--project`, `--local`, `--answer`, `--file`; `--pin --inventory --at --input --json --question` |
| `questions fields` | the same target group; `--pin --inventory --at --input --json`; one of `--id`, `--values`, `--template`, `--support`; one of `--complete`, `--agreement`, `--threshold`; `--outcomes --by --pair --also --expect --same-as --repeats --matches --where --when --group-by --draft` |
| `questions bind PROJECT FILE` | `--input --replace` |
| `questions copy`, `diff SCOPE/NAME TRIAL` | `diff` only: `--as --check --project --input`; one of `--without`, `--without-origin` |
| `questions check SCOPE/NAME` | `--project --draft --json` |
| `questions compare [FIRST] [SECOND]` | `--left-file --left-pin --left-inventory` and the same for the right; one of `--id`, `--case`, `--roster`, `--members`; `--withdraw-each --upstream --values-for --cross --json` |
| `questions challenge [NAME]` | `--file --pin --json --inventory`; one of `--template`, `--with`, `--draft`; `--save`; one of `--case`, `--id`, `--roster`, `--members` |
| `questions verify [NAME]` | `--file --pin --json`; one of `--inventory`, `--local`; `--show`; one of `--case`, `--export`, `--roster`, `--members` |
| `questions impact [NAME]` | one of `--id`, `--by-origin`; `--group-by --by-link --case --inventory --file --pin --json` |
| `questions recovery [NAME]` | one of `--case`, `--restore-each`, `--id`; `--inventory --file --pin --json` |
| `questions resume [NAME]` | `--draft --as --inventory --file --pin --json` |

### "What if this evidence were missing?"

Besides `questions impact`, six forms ask it: `ask --without ID`, `ask --without-origin NAME`,
`ask --withdraw-each`, `compare --withdraw-each` (and `compare --id`), `challenge --id`, and
`diff --check CASE --without ID`. `where ID --answer`, `fields --answer --support` and `recovery` are neighbours.

The calculation is already one: every form reaches `Study.answer`, `_impact`, `_uses` or `_origin_impact` in
`engine/python/itl_support.py`, and the text of each goes through one `show_impact`. A search for repeated blocks
across the four catalog modules found none. What differs is what a form reads (a declaration, one saved answer, two)
and the report it prints. On the repository's own example (`pelican/winner`, 162 cases, 486 votes):

| Form | Reads | Text | `--json` |
|---|---|---:|---:|
| `ask pelican/winner --without 1325` | the declaration and the bound inventory | 1,899 B | 163,771 B |
| `ask pelican/winner --withdraw-each` | the same | 2,461 B | 401,808 B |
| `questions impact openings` | a saved answer | 1,696 B | 348,210 B |
| `questions impact openings --id 1325` | a saved answer | 1,208 B | 4,486 B |
| `questions impact openings --by-origin` | a saved answer | 1,082 B | 139,332 B |
| `questions compare openings limited --id 1325` | two saved answers | 508 B | 19,618 B |
| `questions compare openings limited --withdraw-each` | two saved answers | 1,183 B | 17,700 B |
| `questions recovery limited` | a saved withdrawal | 2,457 B | 298,765 B |

`ask --withdraw-each` and `impact` print the same sweep (`Single hypothetical withdrawals 486 · case and record
pairs 486`) under two different headings, and `ask --without ID` and `impact --id ID` the same case from two
directions. None can become an alias of another without changing what it prints, so none was made one. The
proposal, for a person: `impact` is the one form for a withdrawal (`impact NAME` on a saved answer, and
`impact SCOPE/NAME --project P` on a declaration, which would be new); `ask --withdraw-each` stays as an alias
of it; `ask --without` and `--without-origin` stay, because they are also how a withdrawal is saved;
`compare --withdraw-each` and `compare --id` stay, because they compare two answers; the help of `ask` names
`impact` instead of describing the sweep a second time.

### What was changed

Nothing a command prints, and nothing it accepts. In `itl_catalog.py`:

- **One command is declared, not seventeen.** `parser(argv)` declares only the command the invocation names; the
  others' declarations go to an object that keeps none. Help for a group, an unknown command and `parser()` with no
  argument build everything, as before. The parser took 3.3 ms to build and takes 0.5 to 0.7.
- **`ask` reads one declaration.** `discover(only=)` reads the file the question's name leads to and falls back
  to the whole scan when it is not there, so the message that lists every choice is the same.
- **`compare` reads a shared inventory once.** Two answers over one file and pin share one checked read
  (`replay(loaded=)`), keyed by path and pin together.
- **One table for the replaying commands.** Twelve repeated tests of `args.action` and `args.command` in `run`
  became the table `REPLAYS` and a function `verify`; three copies of the withdrawal check in `resolve` became one
  loop with the same messages in the same order.
- `tomllib`, `difflib` and `secrets` (in `itl_workspace.py`) are imported where they are used.

Checked three ways. In process, against the files before: 349 commands (234 on the repository's `.itl/` with each
also as `--json`, 115 edge cases) and 1,056 parses (every verb with help, a bad flag, a missing argument, each
exclusion) give the same bytes, exit codes and usage text. Through the two binaries: 46 commands from the root and
from `engine/python`, 92 runs and 492 KB of output, differ only in the digests of the two edited modules that an
answer records under `implementation`. And the tests: 200 pass in 1.1 s. Two existing tests were extended, none
added: the export test now parses as `main` does and compares the result with the full parser's, and the compare
test counts inventory reads (3 where the code before made 4).

| Measure | Before | After |
|---|---:|---:|
| 211 read-only commands in one process, best of 7 | 2,509 ms | 1,966 ms |
| `ask`, mean of 42, in process | 10.0 ms | 6.5 ms |
| `compare`, mean of 42, in process | 18.7 ms | 13.1 ms |
| 30 commands through the binary, sum of the best of five each | 1,622 ms | 1,515 ms |
| `itl ask java/review`, through the binary | 58 ms | 51 ms |

Through the binary a command is now 43 to 63 ms, and the interpreter's own start and the standard library's
imports are most of it.

### Proposals not applied, because they change what is printed

1. **JSON for a focused question.** `ask … --withdraw-each --case ID --json` prints 401,840 B where its text is
   2,257 B, and `impact NAME --json` 348,210 B against 1,696 B: `--json` prints the whole report whatever the
   focus, and only two shapes have a focused form (`focused_challenge`, `focused_upstream`). An agent that asks for
   JSON gets a hundred times what the text reader gets. A focused form for `--case` and `--id` would be the largest
   saving, and it removes keys a consumer may read today.
2. **Compact JSON.** `indent=2` is 40% of the bytes of the 87 JSON outputs of the battery (3,994,455 B, 2,385,735
   without it). Every consumer in the repository parses it.
3. **Text.** `questions fields --project java` is 8,197 B, of which ` · 0 gaps` 95 times and
   ` · 0 with multiple matches` 21 times are 1,517. `questions list` is 3,100 B, of which 13 definition paths that
   the ID gives and 8 hint lines are a third.

The fourth proposal of the first pass, paths away from the root, was a defect and is applied:
[below](#text-names-a-file-by-a-path-that-opens-from-where-you-are).

### Text names a file by a path that opens from where you are

`.itl/` is found from any subfolder, and `engine/cli/README.md` says of the listing that its text "gives paths you
can open from there" while JSON keeps them relative to the root. The listing did; the headings of `itl ask` and
`itl questions check` printed the root's path, so from `engine/python` the definition `itl ask java/review` names
did not open. The listing's rule is now one function, `here` in `itl_catalog_render.py`, used by every text line
that names a file of the worktree.

From the root nothing changes: 349 commands in process and 73 through the binary print the same bytes. From
`engine/python`, 39 of 234 commands in process and 9 of 73 through the binary differ, each on one line and only by
`../../` before `.itl/`, and the paths open; JSON is the same from both. Two things still name a file from the
root, on purpose: the patch `questions diff` prints, whose paths "start at the Git root" as it says, and the
diagnostics of unreadable declarations, which are part of the report and the same in JSON. The listing test in
`test_catalog.py` was extended to render from a subfolder and open every file the text names; it fails on the
renderer before. The README's sentence stays true and could now say "text" where it says "the text listing"; that
file is the events run's to edit.

### Findings that need a file this run leaves alone

- **Two ways to find the root.** The catalog asks Git (`engine/cli/src/catalog.rs`, through
  `engine/adapters/src/git.rs`), and `main.rs`, `inference.rs`, `impact.rs` and `pick.rs` walk up to the first
  `.git`. Under `GIT_DIR`, or in a checkout Git refuses as unsafe, `itl questions` fails where `itl inference`
  works. One function in the adapter, used by all five, when `main.rs` is free. The events run's `main.rs` now
  asks Git in ten places and still walks up in one (`main.rs:240` at `044a1520f029`); `inference.rs`, `impact.rs`
  and `pick.rs` are as they were.
- **A reader that leaves is handled in two places.** The events run's `main.rs` ends quietly on a closed pipe for
  seven commands it names (`main.rs:344-347` at `fd4091db165f`), and only when the error reaches it as an
  `io::Error`: a command it does not name, or one that still prints with `println!`, panics first. `inference`,
  `impact`, `pick` and `demo` now handle it where they write
  ([above](#one-writer-for-impact-pick-and-the-demo)), through a function that sits in `inference.rs` because a
  module of its own would have to be declared in `main.rs`. The durable form is one writer made in `main.rs` and
  handed to every command, with the one test of the error, when that file is free. `main.rs` itself has 15
  `println!` at `fd4091db165f`, which panic whatever its list says.
- **`itl why` and `itl show` project the journal twice.** E8 says so for verification; with `at_with_view` the
  second replay of the view in `sessions.rs` could go as it did in `inference.rs`. That file is the events run's.
  Since cycles 13 and 14 both commands take the workflow from the history the store verified, so the second
  verification is gone; the view is still projected by the store and the workflow by the command.
- **A recorded start under a request projects twice.** `itl run --request` reads the whole workflow before it
  records the start (`engine/cli/src/capture.rs:102`), and the request's guard then projects the parent prefix
  from the first group again (`engine/cli/src/impact/request/guard.rs:53,72`). One `TrialWindow::read` in the
  recorder would give both from one replay ([above](#a-pair-of-prefixes-in-one-replay)); `capture.rs` is the
  events run's.
- **`single_run.py wait` can say that a loop is gone while its controller records the end (low, reproduced).**
  The controller writes the run's record with the loop's end and then appends the end's event
  (`llm-dlc/tools/single_run.py:1082-1101`). `next_thing` reads the record first (`:1510`), looks for a pending
  event, and then asks `run.running()`, which reads the record again (`:1555`, `run_record.py:136-138`). When the
  controller's first write falls between those two reads and its event is not there yet, the guard for exactly
  this moment (`:1559`: the record says ended and the controller is alive, so wait) judges by the record read
  before the end, finds no end in it, and `wait` answers `{"kind": "ended", "note": "the loop's process is gone
  and recorded no end: read the end of its output (`output`), and `single_run.py start NAME` continues the
  run"}` (`:1563-1566`) for a run that ended as it should. The next `wait` gives the real end. Reproduced on a
  made-up run in a temporary folder, with the record rewritten between the two reads: that answer, then
  "ended" with its event and status 0; with the record read once, the same moment answers nothing and waits.
  Met once in the tests, in a loaded run on 2026-12-20
  ([below](#the-single-run-tests-look-twenty-times-a-second)), and, by its own account, once by the events
  run that day (commit `7ad7aa29df1a`: its review-phase tests passed on a retry "after the dirty-fixer
  stand-in returned not-running while waiting for its end").

  *Failing scenario.* A watcher's `wait` falls in that instant at the end of a run whose cycles ran out. It is
  told the loop died without a record and that `start` continues the run, and a watcher that follows the note
  starts a leg nobody asked for. At one look every two seconds the instant is seldom met. *Fix:* judge by one
  reading of the record, taken after the check that the loop runs (`loop = (run.read().get("loop") or {})`
  inside the branch), or have the controller append the event before it writes the record's end.
  `single_run.py` is the events run's file (since `ba945700bd15`), though these lines are older (2026-12-15).
- **A Codex or agy turn that starts in the second of an earlier call is charged that call again (low,
  reproduced).** A turn's cost is the calls in its thread's log at or after the turn's start
  (`llm-dlc/tools/agent_client.py:619,623` at `2e2907670918`, `priced_turn`), and the start is kept to the
  whole second (`:335`; the same at `:648` for the compactions read as a turn goes and at `:1144` for a
  fork's compaction), while the log's stamps carry fractions. A call made at 12:00:05.400 is therefore at or after the start of a
  turn that begins at 12:00:05.900, and is counted in both turns. The loop's tests show it as soon as the loop
  loses its accidental second of waiting
  ([below](#a-question-looks-for-its-verdict-once-a-second-and-a-cost-depends-on-it)): the compaction after a
  cycle, which calls no model in the stand-in and reads "cost unknown", is priced at the cycle's $0.50, and
  the turn after it at $1.00.

  *Failing scenario.* A compaction ends and the next cycle's turn begins within the same second (nothing but
  the loop's own work is between them), or a watcher that answers at once is asked through a conductor that
  looks more often than once a second: the later turn's row in the cost journal holds the earlier call too,
  and the run's `spent` counts it twice. With the conductor as it is, a question between a cycle's turn and
  its compaction keeps them at least a second apart, so the stand-in's turns never meet; I have no figure from
  a real run, whose logs this run does not read. *Fix:* keep the three starts to the millisecond (the
  comparison stays one of strings), and have the stand-in stamp a call with the time it is made, where it
  writes `SECOND.999` (`codex_standin.py:183,217,252,301`) to sit after a start cut to the second. With both,
  in the fixture's own copies, the cost test passes 30 of 30 under the faster conductor, where 7 of 15 failed
  in the same hour without. The patch is kept:
  `~/.cache/in-the-loop/review-refactor/patches/turn-start-milliseconds.patch` (SHA-256 `e1500acbfd7e…`,
  made on this run's tree, where the three lines are the same). `agent_client.py` is the events run's file;
  these lines are older (2026-11-27).
- **The journal's own file.** `engine/src/journal.rs`, `engine/tests/event_engine.rs` and `engine/README.md` are the
  events run's since cycle 14. What is left in a verification after the rule's own reader is the hash (47% since the
  second pass over the digest), the encoding of the witness and the reader; a further step there (a hardware
  SHA-256, which needs `unsafe` or a dependency and is a person's decision, or a frame checked as it is read) is a
  change to that file and waits for the events run's line to land. So does the one step that needs neither: the
  frames' checksums computed on several threads, which a scratch program puts at a third off a verification with
  four, or eight frames at a time in lanes on one thread, in a build for AVX2
  ([above](#sha-256-with-its-rounds-unrolled)).

## What the tests cost

### The queue tests' world does not wait for the disk

The slowest file among the tests of the tools was `llm-dlc/tools/test_round_handoff.py`, 221 s for 116 tests, and
it runs for every change to the queue or the handoff. A profile of one of its tests showed 549 calls of
`os.fsync` taking 2.34 of its 3.2 s. The queue, the handoff and the records under them sync every file they
write, which is right for the live queue and buys nothing in a checkout that a test makes and removes.

Five test files build that checkout from one fixture, `World` in `test_queue_kinds.py` (through `Agents`,
`Campaign`, `Forks` and `Views`). Its `setUp` now replaces `os.fsync` with a function that does nothing, for the
length of the test. One test already did this for itself, the whole Kafka campaign on stand-ins in
`test_worker_view.py`, with the reason "2,600 durable writes of a queue in a temporary folder"; its line is gone,
since the fixture now does it for every test. No product file changed, no test was added or removed, and each
file passes the tests it passed.

| One file alone, `python3 -m unittest` | tests | with real syncs | with the stub |
|---|---:|---:|---:|
| `test_round_handoff.py` | 116 | 221 s, 27,843 syncs | 54 s |
| `test_forked_proving.py` | 34 | 86.5 s, 6,739 syncs | 5.7 s |
| `test_queue_agents.py` | 10 | 9.8 s, 520 syncs | 0.7 s |
| `test_queue_kinds.py` | 21 | 3.3 s, 296 syncs | 0.6 s |
| `test_worker_view.py` | 46 | 2.6 s of it in 216 syncs | 22.6 s |

The first four take 61 s where they took 320. None of the five files tests a sync: the five test files that do
(`test_capture_store.py`, `test_early_setup.py`, `test_loop_evidence.py`, `test_loop_exchange.py` and
`test_loop_ownership.py`) build worlds of their own and are as they were. A child process that a test starts
syncs as before. The rule is in
[the operating notes](../operating-notes.md#a-test-on-a-made-up-checkout-does-not-wait-for-the-disk).

Where the rest is, measured the same day by running each of the other 184 test files of `llm-dlc/tools/` and
`jobs/` alone with a counter around `os.fsync` (six files at a time, so the walls are those of a loaded
machine): 2,049 s of wall in all, of which the tests' own syncs were 84 s in 11,679 calls. The largest are
`test_brief_queue.py` (8.0 of 85.5 s), `test_wave_operations.py` (7.3 of 13.0), `test_artifacts.py` (7.2 of
43.1), `test_promotion.py` (7.2 of 98.9), `test_brief_batch.py` (5.9 of 9.3) and `test_review_phase.py` (5.0 of
75.3); each has several fixtures of its own, and none was changed. The slowest files spend their time on
something else: `test_performance.py` (297 s), `test_single_run.py` (170 s) and `test_landing.py` (81 s) made
12, one and 53 syncs of their own. The first two are taken up below.

### The single-run tests look twenty times a second

`single_run.py wait` looks for the loop's next event every two seconds (`llm-dlc/tools/single_run.py:1622`), a
watcher's pace. The tests call it in their own process through one helper, `SingleRunTest.wait` in
`test_single_run.py`, and a stand-in's cycle is over in about a second: a profile of one test showed 6.0 of its
6.7 s in three sleeps. The helper now caps the command's sleep at 0.05 s for the length of the call and leaves
its deadline alone. `test_review_phase.py` had found the same and capped it in a wrapper of its own around that
helper; the wrapper is gone, and the file takes the helper as `test_brief_queue.py` does. `single_run.py` is the
events run's file and is as it was. No test was added or removed.

| One file alone | tests | before: wall, of which the test's own sleeps | after |
|---|---:|---|---|
| `test_single_run.py` | 53 | 164 s, 149 s (70 sleeps of 2 s) | 99 s, 83 s |
| `test_brief_queue.py` | 63 | 54 s, 20 s (ten sleeps of 2 s) | 42 s, 8 s |
| `test_review_phase.py` | 24 | 60 s, 24 s (478 sleeps of 0.05 s) | 62 s, 24 s |

Wall times on this machine move with what else runs on it, so the table also counts what the test process
sleeps itself. The processor time of the first file is the same before and after, 71.6 and 71.3 s with its
children's. What a test still waits for is the stand-in loop's own work; one look costs 5 ms. The rule is in
[the operating notes](../operating-notes.md#a-test-of-a-command-that-polls-looks-more-often-than-a-person-would).

A test that looks more often also looks more often in a bad instant. On 2026-12-20, in a run of the 190 test
files that read `sync.py`, beside another run's tests and a build, one test of `test_single_run.py` failed and
passed when the runner tried it again: `self.wait("earlier", kind="ended")["event"]` found no `event`, because
`wait` had said that the loop's process was gone, in the instant between its controller's record of the end and
the end's event ([the finding](#findings-that-need-a-file-this-run-leaves-alone)). The helper now takes that
answer for what it is: when an "ended" comes without an event it looks once more, for at most two seconds,
and returns the end with its event if that is what follows; a loop that is really gone has none, and the
first answer stands. Counted afterwards on a quieter machine, in three runs of the file, none of its 73 waits
met the instant: two runs at a look every 0.05 s (103 and 97 s) and one at a look every 0.005 s (96 s, so
looking more often still buys nothing).

### One test asked jj twice for every session

`test_performance.py` was the slowest test file of the tools, 298 s for 149 tests run alone, and it runs for
every change to `sync.py`. One test took 250 of them: `Incremental.test_the_span_covers_what_jj_counts_as_made`,
which reads this checkout's own history and checks, for every session with a start and an end, that the commit
index the sync builds in one `jj` call covers the changes jj itself counts as made in the session's span and
the commits that name the session. It asked jj twice a session, so it grew with the repository: 2,598 `jj`
processes for 1,299 sessions on 2026-12-20, 213 s of them when timed apart (30 ms for a span, 140 ms for a
trailer, which reads every ancestor's description). Its row in the inventory still says 22.9 s.

The test now asks once for every commit below `@` with a trailer and matches the session ids itself, as
`substring:"LLM-Trace: ID"` does, and asks once for each 300 sessions which mutable changes fall in their spans,
with a template that prints one mark a session from `author.timestamp().after(START) && .before(END)`: six `jj`
processes. What it compares with the index is the same: for all 1,299 sessions the two ways name the same
changes made (one session with 48) and the same commits naming a session (927 sessions, 22,463 pairs), in 0.79 s
where the old way took 213. A template's `after` and `before` were also compared with the revset's
`author_date` over every ancestor of `@`, not the mutable ones alone: 186 of the spans over 9,135 commits give
the same sets (114 spans hold a commit, 4,039 pairs). The test fails as before when a session's trailer is not
read. A mistake in the span is seen only where some session's span holds a change without its trailer, which
depends on the checkout as it did before, and the test now fails if no session had any change to compare.

| `python3 -m unittest`, alone | before | after |
|---|---:|---:|
| the one test | 250 s | 14.8 s |
| `test_performance.py`, 149 tests | 298 s | 47.8 s |

Eight of the 14.8 s were the index's own `jj` call, which is taken up
[below](#the-commit-index-asks-whether-a-change-is-empty-only-where-that-is-read): the test now takes 6 s. The
rule is in
[the operating notes](../operating-notes.md#a-test-that-reads-the-checkouts-history-asks-jj-a-fixed-number-of-times).

### The readiness tests waited for loops to look

`jobs/test_door.py` took 48 to 50 s on under 3 s of its own processor time. Counted inside one run of it
(44.7 s, with the second and third change below already made): 324 child processes took 27.1 s between them,
and 112 calls of `server.shutdown()` took 15.4 s, 137 ms each. Three waits, none of them for work:

- **A server is stopped when its loop next looks.** `socketserver`'s `shutdown()` sets a flag and waits for the
  serving loop to see it, which the loop does when its `select` returns: every half second by default, every
  tenth of a second for a door (`jobs/door.py`, `Door.serve`). The tests' stand-in repositories are served with
  the default and stopped in each test's cleanup, 18 places in five files, three of them a fixture's `setUp`
  that every test of its file runs: a quarter of a second a test on average. The resolver stops an open door's loop after
  every command it ran behind it (`jobs/readiness.py`, `through`): a twentieth of a second each, in production
  as in the tests.
- **A short command ends when Python next looks.** `subprocess.run(..., timeout=T)` and `Popen.wait(T)` do not
  block on the child: they look, sleep, and look again, doubling the sleep from half a millisecond to 50 ms
  (`subprocess.Popen._wait`). An end is seen 1, 3, 7, 15, 31, 63 or 113 ms after the wait began and then every
  50. The children of one test, timed: every command behind a door took 114 ms, or 164, whatever it did. The
  resolver ran each step and each probe behind a door that way (`readiness.py`, `run_consumer` and `through`).
- **`door.py enter` loaded a server it does not serve with.** It is the first thing started in a task's
  sandbox: it listens, hands the socket out or forks the closed door, and execs the command. Importing the
  module took 33 of the 49 ms it needed to reach the command, 22 of them `http.server`, which only the forked
  door uses, after the fork.

What was changed, all in files the events run does not change:

- `door.stop(server)` shuts the listening socket down before `shutdown()`, which wakes the loop's `select`: 0.1
  to 0.3 ms where the median was 59 ms, tried twelve times each way, and the same with a loop that looks every
  five seconds. `through` calls it. Where a socket cannot be shut down the loop's next look ends it, as before.
- `sandbox.wait(process, timeout)` waits on a pidfd and `sandbox.run(argv, timeout, **popen)` is
  `subprocess.run(...).returncode` over it, with the same kill at the time limit: a command of 70 ms is over
  after 72 ms where it was over after 114. `run_consumer` and `through` use them. A host with no pidfd gets
  Python's wait.
- `door.py` imports `http.server`, `email.utils` and `hashlib` where a door serves and digests. `enter … -- true`
  takes 33 ms where it took 49 (median of 30). A closed door's listening socket is bound before the fork, so a
  request made while the forked door is still loading waits in the socket's queue, and is answered no later
  than before.
- The 18 stand-in servers of the tests are served with `poll_interval=0.01`.

| Test file | tests | before | after |
|---|---:|---:|---:|
| `jobs/test_door.py` | 34, now 36 | 49.6 s | 28.4 s |
| `jobs/test_door_vouching.py` | 15 | 11.6 s | 5.2 s |
| `jobs/test_readiness.py` | 55 | 21.1 s | 7.9 s |
| `jobs/test_delayed_setup.py` | 10 | 37.4 s | 34.0 s |
| `jobs/test_setup.py` | 42 | 27.7 s | 20.4 s |

The last three "before" figures were taken with the pidfd wait and the lighter `enter` already in place, so
they understate the change. In `test_door.py`, with one change taken out at a time: 32.7 s without the pidfd
wait, 36.3 s without the door's stop, 39.1 s without both; the rest of the way to 49.6 is the stand-in servers
and `enter`. What is left of its 28 s is the children themselves, 201 waits of 100 ms on average: the sandbox,
two interpreters and their imports. Two things were left there. `enter` builds an `argparse` parser, 13 of its
33 ms, and a second reader of the same arguments beside it would have to be kept in step with it. The probe
behind a door imports `urllib.request`, 23 ms, to ask the door as a tool would, and its error text is part of a
receipt.

Three tests pin the changes, 0.6 s together: `sandbox.wait` under a `time.sleep` that raises, and again on a
host made to have no pidfd, with the same answers; `door.stop` on a loop that looks every 30 s; and a new
interpreter that imports `door` and holds no `http.server`. Each fails with its change taken out. The tests
chosen for the change pass: 191 files, 3,142 tests, none skipped. The rule is
in [the operating notes](../operating-notes.md#a-tests-stand-in-server-looks-often-and-a-short-command-is-waited-for-exactly).

### The runner looks once a second, and a finished job waits for the look

A proposal, measured and not applied: `jobs/pipeline.py` is among the files the events run's commits change (its
opt-in observer of a submission), so this run leaves it alone.

`pipeline.py run` ends each turn of its loop with `time.sleep(1)` (`jobs/pipeline.py:4174` here, `:4177` at the
events run's `640f6385e288`). A worker thread that finishes its job tells nobody: the loop finds the job gone
at its next turn. A run of one stub job therefore takes a second and more whatever the job takes, the next job
of a full runner starts up to a second after the room is free, and the tests, which start a runner for nearly
every case, wait out those seconds. `verification/test_pipeline.py` alone takes 116 s on 46 s of CPU.

The trial: a `threading.Event` the worker sets as its last act, after the job is released, and the loop waits
for it for up to a second in place of the sleep. One thing in the loop relied on the second, and the first
form of the trial showed it: the memory floor. Under the floor the runner stops the newest job, "one at a
time: the next goes only once this one is gone and the machine is still short" (`relieve`, `:2271`); woken the
instant the stopped job's worker ended, the loop read the machine's memory again before anything had been
given back, and stopped the older job too
(`test_under_the_floor_the_newest_job_is_stopped_runs_again_and_the_second_time_is_a_result_to_regroup`:
"cancelled" where "passed" was expected). So the memory is read once a second as before, by its own clock.
Everything else the loop does is either by a clock already (the queue's scan, a landing seen steady) or said
once (`told`). The whole change, which applies to the events run's tip as it is:

```diff
--- jobs/pipeline.py
+++ jobs/pipeline.py
@@ -1974,6 +1974,7 @@
         self.threads = []      # the workers that have not ended: one outlives its job's place in `running` by its release
         self.broken = set()    # ids whose run the pipeline itself failed around: released, and not taken again by this runner
         self.stopping = False
+        self.ended = threading.Event()   # set by a worker as it ends: the loop looks again at once
         self.told_elsewhere = set()
         # The free-disk floor (disk_look): since when admission is held for disk and by which job, what was said of
         # each job, and how many admissions were reported or deferred, for `status`.
@@ -2341,6 +2342,12 @@
         released, its room is given back, and the runner says what was raised. It is not taken again by this
         runner; the next one runs it again, which is right for a full disk and loud for a fault of the pipeline's."""
         try:
+            self._execute_or_release(job, path, source, job_plan, entry)
+        finally:
+            self.ended.set()
+
+    def _execute_or_release(self, job, path, source, job_plan, entry):
+        try:
             self._execute(job, path, source, job_plan, entry)
         except Exception as e:  # noqa: BLE001
             job_id = job["id"]
@@ -3965,8 +3972,10 @@
     last_scan, queue, blocked, nudged, last_look = None, [], None, nudge_time(runner.state), False
     landed, since, refused = None, None, None       # the code on disk when it is not this runner's, since when it is that, and one not handed over to
     wants_landed = False                            # a job in the queue needs a level the landed code reads and this runner's does not
+    measured = float("-inf")                        # when the machine's memory was last read: once a second, as before the loop woke early
     while not runner.stopping:
-        if r["memory_floor"] and runner.running:
+        if r["memory_floor"] and runner.running and time.monotonic() - measured >= 1:
+            measured = time.monotonic()
             available = mem_available()
             if available is not None and available < r["memory_floor"]:
                 runner.relieve(available)
@@ -4171,7 +4180,8 @@
                 break
             last_scan, last_look = None, True  # one more look: a job may have come in since the last one
             continue
-        time.sleep(1)
+        runner.ended.wait(1)
+        runner.ended.clear()
     for entry in list(runner.running.values()):
         entry["thread"].join()
     (runner.state / "scheduling.json").unlink(missing_ok=True)   # nobody is deciding any more
```

Measured on two exports of this run's tip, one with the change, each test file run alone, one after the other
(`python3 -m unittest`, wall time of the whole process):

| Test file | Tests | Before | With the wait |
|---|---:|---:|---:|
| `verification/test_pipeline.py` | 62 | 106.6 s | 86.0 s |
| `verification/test_capture.py` | 13 | 41.8 s | 23.4 s |
| `jobs/test_delayed_setup.py` | 10 | 40.7 s | 24.9 s |
| `jobs/test_formats.py` | 18 | 36.7 s | 23.9 s |
| `jobs/test_view.py` | 27 | 58.3 s | 45.6 s |
| `jobs/test_setup.py` | 42 | 21.0 s | 16.5 s |
| `jobs/test_fanout.py` | 2 | 12.0 s | 7.7 s |
| `jobs/test_disk_admission.py` | 19 | 18.6 s | 14.9 s |
| `jobs/test_case_task.py` | 30 | 16.7 s | 13.0 s |
| `jobs/test_job_times.py` | 11 | 9.7 s | 6.9 s |
| the other 25 files of `jobs/` | | 80.2 s | 67.1 s |
| **all 35** | | **442.3 s** | **329.7 s** |

Each file ends the same in both exports: the same number of tests, and the same few errors where a test reads
a part of the repository the export leaves out. A first pair of runs of `test_pipeline.py`, before the memory
look was put back on its clock, gave 101.9 and 73.8 s, so its row varies by some ten seconds between runs. The
tests of `llm-dlc/tools/` that start a runner (the round handoff's, the agent client's) were not measured. In
a run of the changed tests, which takes three files at a time, 112 s of file time is some 37 s of the nine and
a half minutes the last one took here, and every Python change of the events run chooses nearly the same 190
files. In the factory the gain is the start of the next job up to a second sooner, which nobody would notice.

What is left in `test_pipeline.py` after it is the jobs' own `sleep` (eight seconds in the slowest test, four
jobs of two in the next, six and five in the two after: each waits for a second job to be found and started
beside the first) and some 0.15 s a test in which the first command in each throwaway repository compiles the
28 modules it imports.

### Two tests asked the real checkout for its job queue

`jobs/setup.py` runs `jobs/pipeline.py` of the checkout its own file is in, whatever root its caller works on
(`pipeline`, `queue_view`, `jobs/setup.py:1666-1676`). The queue asks for that view when it writes a handoff
again after a landing (`llm-dlc/tools/brief_queue.py:3588-3603`) and when it repairs one. Two tests of
`llm-dlc/tools/test_round_handoff.py`, built on the made-up checkout of `test_queue_kinds.py`, reach those
lines: `test_a_landing_neither_returns_nor_starts_a_member_of_a_sealed_round_and_rewrites_no_handoff_for_it`
and `test_a_views_pin_ends_when_its_round_is_abandoned_and_a_staged_round_pins_from_its_parents_own_checkout`.
Each then ran the real repository's `pipeline.py view`, three calls between them at 7.6 to 7.9 s and 2.7 GB a
call ([below](#what-the-job-queues-view-costs)), and handed the answer to `project_evidence.write_handoff`,
which fails on the made-up comparison (`KeyError: 'setup'`) before it reads the view. A profile of the first
test shows 15.9 of its 16.9 s in those child processes. The calls also wrote the 934 MB cache again whenever a
head was new, from a test.

`World.setUp` now stands in for both functions: `queue_view` answers with an empty view, which is what a
checkout without jobs has and what the other test files give it, and `pipeline` raises an `AssertionError`
that names its arguments, so a test that reaches the real pipeline fails. With an empty view the two tests do
what they did (the same `KeyError`, nothing written, the same assertions pass). Across the 227 tests of the
five files built on that world, no other test reaches either function.

| | Before | After |
|---|---:|---:|
| the two tests | 31.5 s | 0.4 s |
| `llm-dlc/tools/test_round_handoff.py`, 116 tests, wall | 58.2 s | 21.9 s |
| the same, CPU of the process and its children | 58.8 s | 19.6 s |

One test pins it, in a millisecond: the world's view is empty and its `pipeline` raises. With the two
stand-ins taken out it fails after 8.8 s, on the real view. The rule is in
[the operating notes](../operating-notes.md#a-test-on-a-made-up-checkout-stands-in-for-the-job-pipeline).

### A test's own SQLite commits waited for the disk too

The count of syncs above was a counter around `os.fsync`, and by it `test_promotion.py` spent 7 of its 99 s
syncing. A profile of the file says otherwise: 96 s for 35 tests, of which the process and its children use
33 s of CPU. The rest is waiting, and most of it in one place the counter could not see. The archive's journal
is a SQLite file in WAL mode at `synchronous=FULL` (`llm-dlc/tools/artifacts.py:951-954`, "an acknowledged
capture survives a power cut"), so every commit of it is a sync made inside SQLite, and so is the checkpoint
when its last connection closes. The 35 tests open that journal 1,058 times. The same tests, run with one or
both kinds of sync replaced in the test's process:

| `test_promotion.py`, 35 tests | Wall |
|---|---:|
| as it was | 90.7 s |
| `os.fsync` does nothing | 79.3 s |
| SQLite at `synchronous=OFF` | 55.4 s |
| both | 47.9 s |

`lib/tools/unsynced.py` is that, as one call for a fixture: `unsynced(self)` replaces `os.fsync` and has every
connection that `sqlite3.connect` then opens run at `synchronous=OFF`, setting the level again after any
statement or script of the code under test that sets another. No statement is rewritten, a caller's own kind of
connection is kept, and both replacements end with the test. It reaches the test's process alone. `Sandbox` in
`test_checkpoint.py` (the repository with a remote that the checkpoint, promotion, guard and change-note tests
are built on), `Case` in `test_artifacts.py` and `World` in `test_queue_kinds.py` call it, the last where it
replaced `os.fsync` alone; `test_brief_queue.py`, `test_wave_operations.py` and `test_brief_batch.py`, whose
classes share no fixture, call it once in `setUpModule`. No product file changed. Two tests of the helper were
added, both in process, 30 ms together.

| One file alone, `python3 -m unittest` | tests | before | with `unsynced` |
|---|---:|---:|---:|
| `test_promotion.py` | 35 | 96.2 s | 40.6 s |
| `test_brief_queue.py` | 63 | 45.1 s | 38.1 s |
| `test_artifacts.py` | 59 | 23.7 s | 9.3 s |
| `test_publication_guard.py` | 11 | 14.1 s | 10.7 s |
| `test_wave_operations.py` | 68 | 9.1 s | 3.8 s |
| `test_brief_batch.py` | 15 | 4.0 s | 0.6 s |

The six take 103 s where they took 192, and pass the tests they passed. The other files on `Sandbox` hardly
move (`test_checkpoint.py` 28 s to 24 s, `test_commit_writer.py` 5.4 s to 4.5 s, `test_change_log.py` 4.3 s
both ways), and `test_landing.py` and `test_round_handoff.py` not at all: their time is elsewhere. The tests of
what changed and of everything built on the three fixtures pass: 69 files, 1,339 tests, none skipped.

What these files still wait for is jj. Their children take 52 s of `test_promotion.py`'s wall and 23 s of CPU:
127 calls of `jj commit` at 167 ms each, 175 of `jj git` at 63 ms. In an empty repository on this disk a
`jj commit` takes 76 ms of wall and 24 ms of CPU, with or without git's `core.fsync=none`, where a `git commit`
takes 5 ms; the wait is jj's own and no setting of ours shortens it. What can shrink is how often a test
asks: `Sandbox.setUp` builds the same repository for every test (a bare remote, `jj git init`, a commit, a
bookmark, a push) in 0.51 to 0.55 s, and the promotion tests' own on top of it take 0.64 to 0.73 s; about 110
tests are built on it, a minute of the default run in set-up alone. That was taken next
([below](#a-tests-repository-was-built-again-for-every-test)), where the count is 89 tests and, on a quiet
machine, a quarter of a second each.

Two more places were measured and left. The queue's check of what a worker was shown
(`llm-dlc/tools/worker_view.py:1047-1088`, `unseen`) compares every path with every path a leg hides: 1.39 s for
30 legs that each hide 1,740 paths, where a form that looks a path's folders up in a set answers in 0.03 s and
gives the same answer and the same problems on 20,000 random cases. In the tests it is 0.55 s of
`test_worker_view.py` in 133 calls, so it was not changed: it is the queue's code at a round's seal, and the
gain waits for a campaign of that size. And every `brief_queue.py` command builds its parser of 65 commands,
6.1 ms, of which 2.6 ms are argparse's 195 lookups of a translation under `LANG=en_US.UTF-8` (0.4 ms under
`LANG=C`); the command takes 160 ms, 76 of them imports, so the parser is not where its time is.

### A test's repository was built again for every test

`Sandbox.setUp` (`llm-dlc/tools/test_checkpoint.py`) made its repository for each test: a bare remote,
`jj git init --colocate`, the remote's entry, a commit, a bookmark and a push, four jj commands and two of git.
Eight test files are built on it (the checkpoint, the promotion and its records, the publication guard, the
change notes, the commit writer, and one class each of the writer's metrics report and the viewer snapshot),
and 89 of their tests start from it. Nothing in what it builds depends on the test.

The repository is now made once a process, by the first test that asks (`prepared_sandbox()`, in a temporary
folder that the process removes when it ends), and each test copies the two folders and sets `origin` to its
copy of the remote. Whether a copy is the repository a built one is was checked first, on jj 0.47.1. No file
under `.jj` or `.git` names the folder it is in: jj's link to its git store is the relative `../../../.git`, and
the remote's folder is in `.git/config` alone, which `git remote set-url` puts right. A built fixture and a
copied one then give the same answers to nineteen questions, with IDs, times and the folder's name replaced:
jj's log, operation log, status, bookmarks, workspaces, root and remotes; git's remotes, configuration, status
and refs; the remote's refs and configuration; `git fsck --strict` on both sides; the tree of `main`; the files
outside `.jj` and `.git`; a fetch from the remote. The one answer that differs is the list of jj's own object
files, whose names are hashes of commits made at another moment; there are as many, in the same folders.

Each file alone in one process, with the fixture as it was and as it is, the lower of two rounds run turn
about on a quiet machine:

| One file alone | tests | on the fixture | before | copied | the fixture before | copied |
|---|---:|---:|---:|---:|---:|---:|
| `test_promotion.py` | 35 | 35 | 40.6 s | 33.1 s | 8.7 s | 0.5 s |
| `test_checkpoint.py` | 38 | 32 | 24.7 s | 16.7 s | 8.2 s | 0.5 s |
| `test_publication_guard.py` | 11 | 11 | 10.7 s | 8.4 s | 2.8 s | 0.3 s |
| `test_commit_writer.py` | 5 | 4 | 4.3 s | 3.7 s | 0.9 s | 0.2 s |
| `test_change_log.py` | 6 | 4 | 4.2 s | 3.6 s | 1.0 s | 0.3 s |
| `test_writer_metrics_report.py` | 9 | 1 | 2.0 s | 2.1 s | 0.3 s | 0.2 s |
| `test_viewer_snapshot.py` | 5 | 1 | 0.8 s | 0.8 s | 0.3 s | 0.3 s |
| `test_promotion_records.py` | 2 | 1 | 0.6 s | 0.6 s | 0.3 s | 0.3 s |

The eight take 69 s where they took 88, and the fixture 2.6 s where it took 22.5 over its 89 uses: a quarter
of a second to make the repository, once a process now, and 0.01 s for a copy. On the busier machine of an
hour before, the same comparison was 106 s to 70 s, with 30 s in the fixture. Every file passes the tests it
passed, in file order; 60 tests of four of the files together and the 37 of the promotion's two pass in two
shuffled orders each; and the tests of what changed pass: 55 files, 1,070 tests, none skipped. Only the test
file changed (`test_commit_writer.py`, a file of the events run, is faster by what it inherits).

What a test on this fixture may no longer assume is that its base commit is its own: every test of a process
now starts from the same one, where each made a commit with an ID of its own. No test told two repositories
apart by it. For the code under test, `sync.py` and `promotion.py` were read for anything kept between two
calls under a commit ID alone, and nothing is: what they keep in the process is a count of `jj describe`
calls, the two rule sets of a comparison, and the promotion's publications under a file's path and stamp. The
rule and its reason are in `llm-dlc/operating-notes.md`.

What these files wait for now is the tests' own jj commands, 0.1 to 0.2 s each: `test_promotion.py` still
took 33 s for 35 tests.

#### The promotion tests' own first two steps

A profile of `test_promotion.py` on the copied fixture put a third of that in `Promotion.setUp`
(`llm-dlc/tools/test_promotion_records.py`), which ran two steps of its own after `Sandbox.setUp` for every
test: a commit that ignores the logs' folder (`jj commit`, 0.17 s) and the bootstrap checkpoint (one `jj git`,
a `jj log`, a `git push`, three `git ls-remote` and two `jj config`). The rest is the children the test
bodies start, 3,967 of them: 57 `jj commit`, 263 `jj log`, 70 `jj git`, 383 `jj config`, 133 `git push`, 117
`jj workspace`, 287 `git ls-remote`, and 2,657 shorter ones, 2 ms each on average.

The two steps change the repository and its remote and nothing else. After `Promotion.setUp` alone the
fixture's folder holds `root`, `remote.git` and the empty jj configuration: no state of the tools, no archive,
no original. So the first promotion test of a process runs them as before and keeps the two folders as they
then are (`kept(root, remote)` in `test_checkpoint.py`, a copy in a temporary folder that the process removes
when it ends), and every later one copies that folder where it copied the prepared base: `Sandbox.setUp` asks
`self.prepared()` for the folder to copy, and `Promotion.prepared()` answers with the kept one once there is
one. The first fixture of a process and the second and third, copied from the kept folder, give the same
answers to fourteen questions (jj's log with the bookmarks, operation log, status, bookmarks and remotes;
git's refs, configuration and status; the remote's refs; `git fsck --strict` on both sides; the tree and the
ignore file of `main`; the files outside `.jj` and `.git`), with IDs, times and the folder's name replaced.

`test_promotion.py` alone in one process, with the two files as they were at `ec123e4bfe` and as they are, the
lower of two rounds run turn about: 32.8 s before and 27.7 s after, with 5.9 s and 0.7 s of it in
`Promotion.setUp` over its 35 uses. Two earlier pairs on a busier machine were 39.1 s to 28.5 s and 45.3 s to
37.2 s. `test_promotion_records.py` has one test on the fixture and takes what it took, 0.9 s. The 35 and the
2 pass in file order; the 37 together pass in two shuffled orders, and 92 tests of five files on `Sandbox`
(the two, the checkpoint, the publication guard and the change notes) in a third; no temporary folder is left
when a process ends; and the tests of what changed pass: 25 files, 248 tests, none skipped. The bootstrap is
still examined where it is the subject: `test_checkpoint.py` runs it in its own tests, which this leaves as
they were.

### A question looks for its verdict once a second, and a cost depends on it

`conductor.py ask` writes the loop's question and then looks for its verdict once a second
(`llm-dlc/tools/conductor.py:269-274`), so an answer given a tenth of a second after the question is read
nine tenths later. A stand-in's watcher answers at once: in `test_review_phase.py` the process tree showed
`conductor.py ask` as the deepest live process for 8.7 of the file's 65 s. A pause that grows with the wait
(a twentieth of the time waited, between 20 ms and a second: an answer after T seconds is read within T/20,
and from 20 s on the pause is the second it was) was written with a test on a clock that moves only while
the question sleeps, and measured:

| | As it is | With the growing pause |
|---|---|---|
| `test_conductor.py`, 20 tests | 2.2 s | 0.9 s |
| `test_review_phase.py`, 24 tests, a quiet hour | 61.0 s | 51.6 s |
| the same, two rounds in turn on a busy machine | 87.2 and 95.7 s | 73.2 and 67.1 s |
| `test_single_run.py`, 53 tests, a quiet hour | 98.5 s | 93.5 s |

**It was not taken.** With it `test_single_run.py` failed in two of five runs, always in
`test_a_codex_runs_turns_each_cost_what_they_report_and_the_log_gives_both_figures`, and that test alone
fails 20 of 30 times with the pause and 0 of 30 without, in turns. The test is right and the pause is not
the defect: a Codex turn's start is kept to the second in `agent_client.py`, so a turn that begins in the
second of an earlier call is charged that call again, and the question's one-second look is what has kept
the stand-in's turns a second apart
([above](#findings-that-need-a-file-this-run-leaves-alone), with the fix and its check: 30 of 30 pass).
`agent_client.py` is the events run's file, so the order is theirs: the turn's start first, then the pause.
Both patches are kept (`conductor-ask-pause.patch`, SHA-256 `d762601be32e…`, beside the other), and
`conductor.py` and its test are as they were.

## What the session sync costs

### The commit index asks whether a change is empty only where that is read

`sync.commit_index` (`llm-dlc/tools/sync.py`) lists, in one `jj log`, every change that carries a session's
trailer and every mutable ancestor of `@`, with seven fields a row. On 2026-12-20 that was 8,720 rows and
8.1 s, on this machine with other work running. Timed a field at a time, six of the seven take 0.15 to 0.19 s
for all the rows, and `empty` takes 7.9: to say it, jj compares each change's tree with its parents'.

The answer is read in one place. `link_commits` leaves out of a session's changes the ones that are empty
and have no description (`~(empty() & description(exact:""))`), and `session_state` keeps the flag in the
state it compares, so that a session is synced again when such a change gains content. For a change with a
description, which is every row with a trailer, the flag decides nothing. The template now says
`if(description, false, empty)`: jj compares trees only for a change with no description, of which the index
holds the working copy and little else. The call takes 0.15 s and `commit_index` 0.5 s with the reading of
its rows. Of the 8,720 rows three differ, all three described, immutable and empty, where the flag was true
and is now false. A sync cache made before this is not read again in any case: an edit to a tool has every
session synced once more, as it always has.

`sync.py sync`, a push and a promotion build the index at least once, and again after each session whose
sync described a change; so does `sync.py commit` in a checkout with no writer configured. A commit that
goes through the writer, as in every workspace of a run, does not build it.

The test that compares the index with jj on this checkout's history
([above](#one-test-asked-jj-twice-for-every-session)) now also checks that the rows the index calls empty are
the changes `mutable() & ::@ & description(exact:"") & empty()` names, at the same operation.

### Where a warm check spends its time

`sync.py check` with every cache warm takes 10.3 s here, 7.7 s of them processor time of its own process, and
it is run after every commit. Two things are seven tenths of that, and neither was changed: one is in a file
of the events run, the other in the commit writer's custody checks, which this run leaves alone.

| In a warm check of 1,301 sessions | processor time | what it does |
|---|---:|---|
| the captured logs' custody | 3.5 s | restores each of 59 captured logs from its stream's index: 237,190 segments, 364 MB |
| the sources outside the list | 2.1 s | decodes every receipt of the readiness store: 620 files, 701 MB |
| everything else | about 2 s | 1,301 manifests, the trailers, the global files |

- **Every check decodes every readiness receipt (low; cost).** `proposed_sources`
  (`jobs/pipeline.py:3541-3566`) reads and decodes each receipt in the machine's readiness store and each
  `pins.json` of the checkout, to list the sources fetched from outside the allow list that nobody has
  answered. On 2026-12-20 that is 550 receipts and 70 pin files, 701 MB: 246 receipts are over 1 MB, the median
  is 0.9 MB, and one is 196.5 MB, of which 176.6 MB is its `offline` part. The call takes 2.1 s and the
  process's memory rises from 31 MB to 483 MB while the largest is decoded. 42 of the files name a source and
  one row is printed. `sync.py check` makes the call each time (`llm-dlc/tools/sync_commands/check.py:108-112`,
  `sync.py:1615-1625`), and so do the pipeline's `status` and `sources`. Looking for the word first does not
  help: 537 of the files hold the key, nearly all with an empty list. *Fix:* keep what each receipt names under
  `unlisted`, by the file's name, size and time, in a small file beside the store, and decide what is allowed
  from that at each call as now; a receipt is written once. `jobs/pipeline.py` is the events run's file.
- **Every check restores every captured log that is not yet in ordinary custody (low; cost, and a decision).**
  For a log bound to a capture cut, the check asks the capture store to restore it
  (`llm-dlc/tools/writer_checks.py:138-150`), which rebuilds the cut's chain and recomputes each observation's
  identity (`capture_index.py:114-158`), reads each segment with a query of its own and hashes it
  (`capture_index.py:65-73`, `capture_store.py:96-103`), hashes the whole and joins it
  (`capture_store.py:453-484`), though the check then reads only its length and two fields. Timed inside a
  real check: 59 restores, 237,190 segments, 364 MB, 3.5 s, of which 1.7 s for the chains and 1.0 s for the
  segment queries. It grows with every captured log until its upload. Three steps, in the order of what they
  ask: the segments of a chain read by the query that already walks it, in place of one query a segment; the
  bytes hashed and counted without being joined, which `verify` can do when told (`return_plain=False`); and,
  for a person to decide since it changes what a check proves, a cut verified once for each state of its
  index file, by the file's size and time, as the same check already takes a snapshot it finds by `stat`
  ("snapshots found by stat, not hashed"). `capture_store.py` is the events run's file, and the three files
  are the commit writer's.

## What a workspace lookup costs

`run_common.workspaces` (`llm-dlc/tools/run_common.py`) is how the tools of a run find the folder of a jj
workspace. It has 25 call sites: `handover`, `workspace_place`, `skip`, `land_phase` and `guard` in
`brief_queue.py`, `workspace_folder`, `fork_source` and `cmd_review` in `single_run.py`, `onto_line` in
`landing.py`, `register` and `reserve` in `writer_runs.py`, `land` in `writer_workspace.py`, the portability
check of a durable brief. It asked jj for the list of workspaces and then, in a process of its own, for the
folder of each. `sync.workspace_roots` (`llm-dlc/tools/sync.py`), which a sync, a check or a promotion calls
once when it looks for a session's log in another workspace, did the same. This repository has 36 workspaces.

jj's listing takes a template, and `root` in it is the workspace's folder, empty when none is recorded (jj
0.47.1 here). Both functions now make one call, `jj --ignore-working-copy workspace list -T 'name ++ "\0" ++
root ++ "\0"'`. A jj whose listing cannot name the folder refuses the template, and only then is each
workspace asked for as before, so nothing depends on the version.

| | Before | After |
|---|---|---|
| `run_common.workspaces` here, 36 workspaces, best of five | 37 jj calls, 544 ms | 1 call, 31 ms |
| `sync.workspace_roots` here | 37 calls, 550 ms | 1 call, 37 ms |
| `test_review_phase.py`, 24 tests on made-up checkouts of two workspaces | 2,324 jj and git calls, 689 of them to list workspaces or name a folder | 1,957 and 322 |

The answers are the same. Both forms were run, the earlier one through a stand-in that refuses the template,
on this repository and on a scratch repository in five states: three workspaces, one of them in a folder with
a space in its name; one folder moved away, where both give the recorded path; one workspace forgotten, which
neither lists; and no record of folders at all, as a repository made by an earlier jj has, where both give
none for each name. A name with white space or a colon was never listed and is not now.

That test file's time did not move with it: its tests wait for the disk in 113 commits and 44 descriptions,
and took 70 to 93 s over the day on 54 to 58 s of CPU. The gain is in the commands, and grows with the
number of workspaces a repository has: half a second at each lookup here.

The test of the listing in `test_run_common.py` now also counts the calls, one, and four from a jj that
refuses the template with two workspaces, and compares the two answers. `test_performance.py` has one new
test, of `sync.workspace_roots` against a stand-in jj: one call, the same list from a jj that refuses, no
snapshot. Each fails with its change taken out. `prune_workspaces.py` and `vm_inventory.py` ask in the earlier
form still: a person runs them, seldom.

## What the job queue's view costs

A proposal, measured and not applied: the reader is in `jobs/pipeline.py`, which the events run's commits
change. It is landed code from before that run (`269ea890bd`, 2026-12-14).

`python3 jobs/pipeline.py view` gives every job one state. The queue asks for it at a domain start, at a
review's publication, at a landing's look at the dead-letter list and at a repair
(`llm-dlc/tools/brief_queue.py:2711,3010,3086,3599,5076,5088`), agents ask for it as `status`, and the runner
asks the same question of the heads at each scan (`jobs/pipeline.py:1068,2025,4272`). On this repository, with
4,062 jobs and 211 visible heads, one call takes 7.8 s (5.2 s of CPU in the process, 2.8 s in the system) and
prints 8.9 MB.

**The recorded-heads cache.** `recorded_on_heads` answers which jobs some head records, so that a job whose
result is one merge away is not run again. It keeps, for each head it has seen, the sorted list of every job
id under that head's `verification/results/`, in `recorded-heads-cache.json` in the repository's store, up to
4,096 heads (`jobs/pipeline.py:921-957,959-1000`). Measured on 2026-12-20:

| | The file as it is | Keyed by results tree (trial) |
|---|---:|---:|
| size | 934 MB | 14.7 MB |
| entries | 4,096 heads | 74 trees |
| job ids held | 15,643,474 | 245,302 |
| different lists among them | 157 | 74 |
| `recorded_on_heads()`, cache warm | 2.7 s | 0.14 to 0.18 s |
| peak memory of the process | 2,674 MB | 72 to 120 MB |
| written when a head is new | the whole file, 934 MB | the whole file, 14.7 MB |
| first call with no cache | (not measured) | 6.0 s, 74 listings |

The heads differ; the jobs they record mostly do not. The line's tip alone records all 3,897 jobs, and the
4,096 lists are 157 different ones, 29 times less. Every process that asks reads and decodes the whole file (1.8 s
for the JSON, the rest to check 15.6 million strings one by one, `:939`), holds 2.7 GB while it does, and
writes all of it again when one head is new, which every commit in any workspace makes it. The file reached
its limit of 4,096 heads in the six days since the cache was added, so it stays this size.

The trial keys the same cache by the tree of the results folder, which `git cat-file --batch-check` gives for
all heads in one call of 11 ms, lists a tree once however many heads share it, shares one set among those
heads in memory, and keeps 256 trees. It writes a file of another name, so that a runner still at work on the
earlier code is not handed entries it would read as heads. On the real repository's heads, with a scratch
file for its cache and the real one only read, it returns the same job for the same head, 3,897 of 3,897. In
an export, the 27 tests of `jobs/test_view.py`, which read the cache, damage it and read it again, pass on
it, and `verification/test_pipeline.py` ends as it does without the change. It applies to the events run's
tip `0a1b10fcde5e` as it is:

```diff
--- jobs/pipeline.py
+++ jobs/pipeline.py
@@ -917,16 +917,41 @@
 
 _CHANGE_OF = {}     # a head's commit -> its jj change, for whoever cites where a result is
 
+_RESULT_TREE = {}   # a commit -> the tree of its results folder: neither changes
+
 _SHA40 = re.compile(r"^[0-9a-f]{40}$")
-_RECORDED_CACHE_LIMIT = 4096
+# The file is keyed by the tree of the results folder, which many heads share: keyed by head it held every job id
+# once a head, 934 MB for 4,096 heads of which 157 differed (2026-12-20), read by every view and written again
+# whole at each new head.
+_RECORDED_CACHE_LIMIT = 256
 
 
 def _recorded_cache_path() -> Path | None:
     store = repo_store()
     if store is not None:
-        return store / "recorded-heads-cache.json"
+        return store / "recorded-trees-cache.json"
     state = ROOT / "verification" / ".state"
-    return (state / "recorded-heads-cache.json") if state.is_dir() else None
+    return (state / "recorded-trees-cache.json") if state.is_dir() else None
+
+
+def _result_trees(heads: list[str]) -> None:
+    """Learn the results folder's tree of each of these commits, in one git call. A commit that has no such folder,
+    or that git cannot read just now, is left out: its results are listed as before."""
+    ask = [h for h in dict.fromkeys(heads) if h not in _RESULT_TREE and _SHA40.fullmatch(h)]
+    if not ask:
+        return
+    try:
+        proc = subprocess.run(["git", "cat-file", "--batch-check=%(objecttype) %(objectname)"], cwd=ROOT, text=True,
+                              input="".join(f"{h}:{RESULTS}\n" for h in ask), capture_output=True)
+    except OSError:
+        return
+    lines = proc.stdout.splitlines()
+    if proc.returncode or len(lines) != len(ask):
+        return
+    for head, line in zip(ask, lines):
+        kind, _, tree = line.partition(" ")
+        if kind == "tree" and _SHA40.fullmatch(tree):
+            _RESULT_TREE[head] = tree
 
 
 def _load_recorded_cache(path: Path | None) -> dict[str, list[str]]:
@@ -974,6 +999,10 @@
     cache_path = _recorded_cache_path()
     disk_cache = None
     dirty_cache = False
+    heads = [line.strip().partition(" ")[0] for line in lines]
+    if any(h and h not in _RECORDED for h in heads):
+        _result_trees(heads)
+    by_tree = {}        # the heads of one scan that share a results tree share its set
     for line in lines:
         head, _, change = line.strip().partition(" ")
         if not head or head == JJ_ROOT_COMMIT:
@@ -981,18 +1010,24 @@
         if change:
             _CHANGE_OF[head] = change
         if head not in _RECORDED:
-            if disk_cache is None:
-                disk_cache = _load_recorded_cache(cache_path)
-            if head in disk_cache:
-                _RECORDED[head] = set(disk_cache[head])
+            tree = _RESULT_TREE.get(head)
+            if tree in by_tree:
+                _RECORDED[head] = by_tree[tree]
             else:
-                listed = git("ls-tree", "-r", "--name-only", head, "--", f"{RESULTS}/", check=False)
-                if listed.returncode:
-                    continue  # a transient read failure is not an immutable empty tree
-                _RECORDED[head] = layout.recorded(listed.stdout.splitlines())
-                if _SHA40.fullmatch(head):
-                    disk_cache[head] = sorted(_RECORDED[head])
-                    dirty_cache = True
+                if disk_cache is None:
+                    disk_cache = _load_recorded_cache(cache_path)
+                if tree in disk_cache:
+                    _RECORDED[head] = set(disk_cache[tree])
+                else:
+                    listed = git("ls-tree", "-r", "--name-only", head, "--", f"{RESULTS}/", check=False)
+                    if listed.returncode:
+                        continue  # a transient read failure is not an immutable empty tree
+                    _RECORDED[head] = layout.recorded(listed.stdout.splitlines())
+                    if tree:
+                        disk_cache[tree] = sorted(_RECORDED[head])
+                        dirty_cache = True
+                if tree:
+                    by_tree[tree] = _RECORDED[head]
         for job_id in _RECORDED[head]:
             found.setdefault(job_id, head)
     if dirty_cache and disk_cache is not None:
```

After it lands the 934 MB file is nobody's and can be removed by a person. Until it lands, removing that file
by hand buys a few days: the next view lists the 211 heads again, once, and the file grows back by one list
of 230 kB a new head.

**The rest of a view.** In a profile of one call, after the cache: 645 calls of `findmnt` from
`storage.verify`, each asking the kernel which mount the same folder is on
(`jobs/storage_copy.py:17-33`, 1.2 s); 205 calls of git (0.9 s); and the readiness receipts, read and checked
once a job (`jobs/readiness.py:671-681,948`, 1.5 s). The mount question is a safety check where files are
about to be copied or released, and a view copies nothing: asked once a mount for the length of one view, it
would be one call. `jobs/storage_copy.py` is free today, but the caller that would say "this is a view" is in
`jobs/pipeline.py`, so that waits with the rest.

## Next

1. Review events-run cycle 45 and whatever follows, starting after `1a7db3b4a3be`.
2. What is left of a command's 32 to 43 ms, so that the next pass starts from it: the interpreter's own start,
   6 ms; the standard library every command needs (`argparse` 5, `hashlib` 1.8, `pathlib` 1.2, `json` and `copy`
   0.9 each), about 10; the six embedded modules, about 2 to load their code from the pipe's bytes and 3 to run
   their bodies; the work itself, 3 ms for a listing and 7 to 20 for a question on the largest fixtures. In that
   work the inventory read is now 3.3 ms of `ask pelican/winner`'s 7, of which the row checks in `Ledger._append`
   are 0.9. No single item above 6 ms remains under a Python child process. The step
   after these is a decision for a person: answer help and the listing from the Rust binary, which starts in
   under a millisecond, or keep the child and accept about 30 ms.
3. The three proposals under [the command line](#proposals-not-applied-because-they-change-what-is-printed), in
   the order a person chooses.
4. The read of an inventory, which is now about 60% of a support question at a hundred times today's inventory
   ([above](#a-support-question-reads-each-evidence-row-once)): `Ledger._append` checks each row in a dozen
   conditions and encodes it once. The checks word the read's errors, so a faster form has to keep each message.
5. The inventory from the engine. `History.local` builds in Python, from the exported steps, the graph that
   `local_graph` builds in Rust for `itl impact`, and then hashes its own canonical form of it for a pin: at
   32,000 dense steps that is still some 600 ms beside an export of 640. A form of the export that carries the inventory and its
   pin would leave the client the records a caller asks for. It needs a new saved form, the client's `restore`
   as its reader and ARCHITECTURE.md in the same commit; `engine/cli/src/impact.rs` and `engine/python/itl.py`
   are both free today. Measured since, on a loaded machine: restoring the saved inventory takes what building
   it from the export takes, 170 and 151 ms at 8,000 steps and 817 and 836 at 32,000, because a restore builds
   every row too. The form pays only with a client that keeps the rows as bytes until a caller asks for one,
   which is the larger change of the two.
6. When the events run has ended and its line has landed: E1's two store changes, with the benchmark, as the first
   refactor that may touch `engine/local`; the runner's wait for a job's end in place of its second of sleep
   ([above](#the-runner-looks-once-a-second-and-a-finished-job-waits-for-the-look)), with a test that a run of
   one stub job ends in well under a second; the recorded results keyed by their tree
   ([above](#what-the-job-queues-view-costs)), with a test that two heads of one results tree are one entry,
   and then one `findmnt` a mount for a view; the frames' checksums on several threads in `engine/src/journal.rs`,
   with a person's word on whether a recorder may take more than one core, or eight at a time in lanes, with a
   person's word on the level the binary is built for
   ([above](#sha-256-with-its-rounds-unrolled)); a projection fed as the store verifies, which would take a reading
   command's peak memory from the decoded history to the journal's bytes
   ([above](#the-export-without-a-tree-of-values)); then one writer and one root for every command in `main.rs`;
   and a turn's start to the millisecond in `agent_client.py`, after which the question's growing pause can be
   taken ([above](#a-question-looks-for-its-verdict-once-a-second-and-a-cost-depends-on-it): two patches kept,
   some 10 s of `test_review_phase.py` and 5 of `test_single_run.py`).
7. `test_promotion.py` (28 s for 35 tests) and `test_checkpoint.py` (17 s for 38) now wait for the jj commands
   of the test bodies, 0.1 to 0.2 s each: in the promotion's, 57 `jj commit` (9 s), 263 `jj log` (3 s), 70
   `jj git` (3 s) and 383 `jj config` (2 s). The fixtures hold what every test repeats (`prepared_sandbox()`
   the base, the kept folder the promotion's first two steps). What is left is in the code under test: the
   `jj config` and `jj log` calls a promotion makes more than once for one answer. Measured since: a release
   starts 32 processes, which take 113 of its 191 ms, and the repeated ones (`jj config get` about four times,
   22 ms together, `git config user.email` about three, `jj workspace list` under two, 14 ms) are asked where
   the redactor is built (`sync.py:529`) and by `workspace_roots()`: some 20 ms of a release, inside the code
   that decides what is redacted, and left. `bootstrapped()` in
   `test_checkpoint.py`, called by 30 of its tests, was left: the bootstrap is partly what they examine.

## Reproduce

```sh
# the startup guard, with both timings printed
cd engine && cargo test --locked -p itl --bin itl -- --nocapture catalog
# the tests of what changed
cd engine && cargo test --workspace --locked
cd engine/python && python3 -m unittest -q test_catalog test_questions test_support test_inference
# the export's key order, and the closed pipe as an error value
cd engine && cargo test --locked -p itl --bin itl inference
cd engine && cargo test --locked -p itl --bin itl a_saved_workflow
# what an edge may name: the completions of earlier groups, with the outputs they had then; and a pair of
# prefixes read in one replay against each read alone
cd engine && cargo test --locked -p itl-standard --test observations a_trial
# the client's contract: a branch built again from its projection and its own claims has the branch's pin
cd engine && cargo test --locked -p itl --test adoption guard_competing
# the client's contract: bytes that are not an inventory's canonical form are refused under their own digest
cd engine && cargo test --locked -p itl --test queries
# a support question: one decode for each row, and copies that stay the caller's own
cd engine/python && python3 -m unittest -q test_support.Support.test_nested_conclusions_do_not_share_mutable_objects_with_the_index \
  test_inference.Inference.test_shared_requirements_count_absence_and_update_only_declared_inputs
# the engine's digest against published values, and the resumable digest at every block boundary
cd engine && cargo test --locked -p itl-engine --lib published_digests
cd engine && cargo test --locked -p itl-engine --test event_engine a_growing_series
# a rule's own reader: every kind of record from its encoding, and the journal's check of a reader that is wrong
cd engine && cargo test --locked -p itl-standard --test observations v1_session
cd engine && cargo test --locked -p itl-engine --test event_engine journal_inputs
# the closed pipe: exit 0 and nothing on standard error
cd engine && cargo build --release --locked -p itl && ./target/release/itl inference --json | head -c 1
./target/release/itl demo "$(mktemp -u)" | head -c 1
# the queue tests' world without syncs: the five files built on it
cd llm-dlc/tools && time python3 -m unittest -q test_queue_kinds test_queue_agents test_worker_view \
  test_forked_proving test_round_handoff
# the three files that wait for a stand-in loop through one helper
cd llm-dlc/tools && time python3 -m unittest -q test_single_run test_brief_queue test_review_phase
# the test that compares the commit index with jj for every session of this checkout
cd llm-dlc/tools && time python3 -m unittest -q test_performance.Incremental.test_the_span_covers_what_jj_counts_as_made
# the commit index, and its one costly field alone
python3 -c 'import sys, time; sys.path.insert(0, "llm-dlc/tools"); import sync; t = time.time(); print(len(sync.commit_index()), time.time() - t)'
time jj log --ignore-working-copy --no-graph -r 'description(substring:"LLM-Trace: ") | (mutable() & ::@)' -T 'empty ++ "\n"' | sort | uniq -c
```

The findings were reproduced with `git archive 3e9647ddf95f engine jobs llm-dlc/tools | tar -x` into a scratch
folder (`2a82ddb98aa2` for E15 and E16, `d10c53a2b6c8` for E20), `cargo build --release -p itl` there with a target folder of its own, and a
new `git init` repository with `XDG_STATE_HOME` set to a folder made for the purpose. E23, E24 and E26 used
`git archive 1dff24b7800a engine/python jobs llm-dlc/tools lib/python lib/tools examples/tools`, the fixture of that
tree's `llm-dlc/tools/test_project_plan.py`, and the cycle 5 binary. E27 to E29 used
`git archive 044a1520f029 engine jobs llm-dlc/tools lib/python lib/tools lib/tests examples/tools
verification/layout.py` and a release build of it. E31 used the same paths of `fd4091db165f`, a release build, and
one repository for each row of its table. E34 and E35 used `git archive 4a7dd17608c0 engine jobs llm-dlc/tools
llm-dlc/site/policy.json lib` and a release build: for E34 one repository grown by one `Events.append` of one
event at a time, read at 500, 1,000, 2,000 and 4,000 groups by `read()`, by `pages(at=HEAD)`, by one
`changes(at=HEAD, groups=10**9)` and by `python3 -I llm-dlc/tools/factory_events.py --itl ITL turns --json` with
and without `--at HEAD`; for E35 no journal, the rows of `writer_events.snapshot` on a `Group(None)` as that
tree's `test_factory_events.py` collects them, 1 to 64 scans, best of three calls of `writer_events.progress`.
E37 and E38 used the same paths of `3fe8c6733784` and a release build. For E37: `merge_discovery.py --state DIR
enroll apache/commons-io --start T --replay TAPE`, then `poll 70001 --replay TAPE` 800 times with `ITL_EVENT_CLI`
set, each tape a `github-merge-reads/v1` file of three reads (the repository by name and by number, and an empty
first page of closed pull requests) dated 15 minutes after the one before; for the limit, the same polls made by
`merge_discovery.main` in one process without the variable, and one recorded `poll` at 2,046, 2,047 and 2,048 of
them; for the recovery, `merge_discovery.export` of the first 4,093, 4,094 and 4,095 events and of all of that
journal, with a made-up revision, then `factory_events.py --itl ITL import-discovery DIR --digest D` in a new
repository. For E38: `itl run --label first -- true` and `itl run --file-names --output out.txt -- true` with the
new binary, then `sessions`, `show`, `why`, `log`, `replay` and `events` with the release build of `4a7dd17608c0`.
E39 used a release build of `2b4859732ddf`: an invocation from `itl run --label turn -- true`, and a made-up
stream of `thread.started`, `turn.started`, an `item.started` and an `item.completed` of type `command_execution`
for each call, and `turn.completed`, piped to `itl events import-codex INVOCATION`; for the last table, one such
step and one import of 500 calls for each turn, then the best of three of each command.
E40 and E41 used a release build of `863654a6af25`. For E40: the command of `feature-loop.sh:512-514` with
`sh -c 'echo turn ran; exit 7'` in place of the client, while another process held `flock` on the folder that
`itl path` prints for 1 and for 5 seconds, then with the last two bytes of `tip` removed, then with one `data-`
file renamed after an `Events.emit`. For E41: `itl events` and `itl events --json` from the cycle 12 and the cycle
13 binary on the repository of E39's last row, the largest resident size of each process.
E42 and the cycle 14 checks used a release build and an export of `7140d130bfa6`, and an export of `863654a6af25`
for the earlier tools. For E42: in a fresh repository, `itl run --label turn -- true`, then through `Events.append`
a `ContextSelected` under `agent-client/codex` that cites the invocation, a `JobSubmitted` and its `JobResolved`
under `jobs/direct` that cite the selection, and `python3 -I EXPORT/llm-dlc/tools/factory_events.py --itl ITL VIEW
--json` for `turns`, `legs` and `jobs` from each export; then one more row (`JobResolved` under `jobs/direct` with
no `returned`, or in a second repository `ToolStarted` under `agent-client/codex` with no `attempt`) and the six
commands again. For the views at a revision: three steps, each committed and linked with `itl link --invocation`,
`itl impact --head` after each, one application event, a snapshot, then the five views with `--at` the first head,
live and with `--offline`, and the 26 forms with both builds. For the table: the head and the first `through` of
`itl events changes --groups 1` on the cycle 12 repository, each command five times, the best time and the largest
resident size. For the merge: `git merge-tree --write-tree --name-only` of this run's tip and `7140d130bfa6` with a
scratch `GIT_OBJECT_DIRECTORY` and the repository's objects as an alternate, `git archive` of the merged tree's
`engine`, `cargo build --release --locked -p itl` and `cargo test --workspace --locked` there.
E43 was read at `20ccd315586c` and not run. For the widening of E42: with a build of `7140d130bfa6` (cycle 15
changes no engine file) and exports of both cycles' tools, two `JobSubmitted` with their `JobResolved` under
`jobs/direct` for jobs `one` and `two`, `factory_events.py --itl ITL jobs one --json` and `jobs --json` from each
export, then a `JobCollected` under `collector/two` whose `receiptSha256` is not its key, and the four commands
again.
E44, E45 and the cycle 16 checks used release builds of `7140d130bfa6` and of `4dc1a24a776c`, and an export of the
latter. For E44: in a fresh repository, `itl run --events --label 'Agy turn' -- python3
EXPORT/llm-dlc/tools/agent_client.py run --client agy --session UUID --model gemini-4-carbon --effort high --cwd
REPO 'a question'`, with `AGENT_CLIENT_AGY` naming a script that prints a stream file, `AGENT_CLIENT_STATE` and
`AGY_HOME` in the scratch folder and `AGENT_CLIENT_HOOKS=off`, then `factory_events.py --itl ITL turns SESSION
--json` and `itl show --tools`. The streams: an `init` with a conversation UUID, N pairs of `step_update` rows
(`step_type` `tool`, `tool_name` `run_command`, one `step_index` a pair, `state` `ACTIVE` then `DONE`, each
naming the conversation) and a `result` whose `conversation_id` is another UUID, for N = 60, 70 and 130; then the
two streams of the list, an `init` with no conversation in each. For E45: `itl run --once ID --label 'a turn' --
cat FILE`, then `itl events import-agy ID < FILE` for a stream of each row of the table. For the Codex stream
across builds: eleven lines (a thread and a turn started, a command with its start and finish, a message, a file
change started twice and finished once, a web search finished, an error, the turn completed) declared by one
build and then by the other in one repository, with `itl events --json` and `itl show --tools` from both builds
before and after. For the limit: 2,047 pairs in one stream for each provider, the first import and three
repeats. For the conversation names: the count of entries of `~/.gemini/antigravity-cli/brain` and the count of
those that match the canonical UUID pattern.
E46, E47 and the cycle 17 checks used release builds and exports of `4dc1a24a776c` and `fbc436ec6067`. For E46:
an `Events` whose executable is a script that writes its first two arguments to a file and then runs the binary;
`subscribe("app", "Made", "one", handler)`, with `.then("two", handler)`, `.then("two", …).then("three", …)` or two
`.then` on the first step; `emit_many` of 64 events `app/0` to `app/63`; the count of `events append` lines and
the time of the call, in a fresh repository and in one where 20,000 events were appended first in groups of 4,000.
For E47: under `itl run --events`, a program that takes `Events.launched`, subscribes one handler with a follow-up
and one that raises, and emits three events citing the invocation; `itl show` from both builds, `itl events
reactions` with and without `--json`, with `--from` the session, the invocation and 32 zeros; then, in another
repository, 1,000, 4,000 and 16,000 triggers with a `Requested` and a `Completed` each, appended a thousand at a
time, and the size and best time of three of the listing. For the reader's statuses: a trigger, then for each of
four names a `Requested` under `reaction/NAME` with the trigger as key and input, and under the request's ID as
key a `Completed` citing the trigger, an `Other` citing the request, a `Failed` citing the request, or nothing.
E48, E49 and the cycle 18 checks used release builds and exports of `fbc436ec6067` and `7c955c108dfd`. Each
stream is the output of one recorded step, `itl run --once ID -- cat FILE`, then `itl events import-claude ID
< FILE` (or `import-codex`, `import-agy`). For E48: an init row with a session ID; assistant rows whose content
is one `tool_use` (Bash, Read with Edit in one row, Bash with `run_in_background: true`, Agent with no flag,
an `mcp__` name, an unknown name); user rows with a `tool_result` for each, `is_error` false, true, or left out
for the agent's; a subagent's call and result with `parent_tool_use_id` set; a `result` row; then `itl show ID
--tools` and a search of `itl events --json` for the marked strings. The counts of keys are over the
`tool_use` and `tool_result` blocks of this session's transcript: the tool's name, whether `is_error` and
`run_in_background` are present, and nothing else. For E49: `import-claude` with cycle 18's build, `import-codex`
for the same ID with cycle 17's, then `show ID --tools` and `import-claude` of the same bytes with cycle 18's.
For the earlier streams: the Codex and agy streams of the cycle 16 checks, declared by one build and then the
other in one repository, in both orders. For the IDs: `itl run --once SESSION`, `--session INVOCATION` and
`--once X --session X`. For the sizes: `python3 llm-dlc/tools/event_demo.py --itl BINARY --client codex --keep
DIR` (and `agy`) from the export, and each listing with `--offline` on the copy it keeps, from both builds.
E50 and the cycle 19 checks used release builds and exports of `7c955c108dfd` and `f7124870873f`. The child is
`cat FILE` or `sh -c` around it, under `itl run --tools codex` (or `claude`) and under plain `itl run`. For the
bytes: files of 0, 1, 4,095, 4,096, 4,097, 65,536, 1,048,583 and 34,603,008 random bytes, and 3 MiB into a
reader that sleeps 10 ms for each 64 KiB, comparing what comes out. For E50: `sh -c '(sleep 2; echo late; echo
survived >&2) & cat TURN'`, with the time `itl` exits, the time its stdout closes, and whether `late` and
`survived` appear. For the reader that leaves: `sh -c 'cat BIG; sleep 1; cat BIG'` read for 100 bytes. For the
signals: `sh -c 'cat TURN; exec sleep 20'` and the signal after half a second. For the lock: a process that
holds `flock` on the folder `itl path` prints for four seconds. For the limit: Claude streams of 2,045, 2,046
and 2,047 calls with their results. For the memory: the peak of the largest child of a small launcher. For the
merged engine: the tree of `git merge-tree` for this run's tip and `f7124870873f`, built with `cargo build
--release --locked -p itl`, and each command five times from each binary, twice over.
E51, E52 and the cycle 20 checks used an export of `ea596607df0e` with the records its tools read
(`llm-dlc/loops/rounds`, `verification/projects`, `verification/experiments`, `verification/assembly`, the
results of the two jobs its tests name), made a git repository with one `git fast-import` commit, and cycle 19's
release binary. For the rounds: `python3 -I llm-dlc/tools/factory_events.py --itl BINARY import-round PARENT ROUND`
for the seven rounds, again, then both with `--runs`. For the heads: `Events.pages(groups=1)` and the three views
with `--at` each. For the inventory: `itl snapshot DIR`, then `rounds.py show --history` on the folder it
prints. For the two importers: a second tree with `f7124870873f`'s tools beside cycle 20's over the same
records. For E51: `round_handoff.observe_round(ROOT, DOCUMENT)` with a round's declaration and with its results
receipt, `ITL_EVENT_CLI` unset, set, set with a process holding `flock` on the folder `itl path` prints for six
seconds, and set to a script that sleeps six seconds and exits 1. For E52: `Wave(ROOT, PARENT, "2").observe(Group(None))`
with `Path.read_bytes` patched to add one key to one linked `review.json`.
E53 and the cycle 21 checks used the same tree with `cc74e8b91850`'s `llm-dlc/tools` and cycle 20's beside
them. For the rounds: the seven `import-round`, then `import-java CASE --plan-only --workflow` and `import-java
CASE --workflow` for each membership that has a case, each twice. For the two builds: the same with cycle 20's
tools first and cycle 21's after, and each build's `rounds`, `claims`, `jobs` and `cases` with `--json` before
and after. For the walkthrough: the block of commands as printed, with `XDG_STATE_HOME` set to an empty folder.
For the plan observer: `claim_events.record(ROOT, CASE, PIN, "PlanChecked")` three times from each build, with
`Events.append` counted. For E53: `Events.append([event("round-plans", ANY_KEY, "RoundPlanLinked", DATA,
inputs=[OTHER_MEMBERSHIP, REGISTRATION])])` on a copy of that journal, then the nine views with `--json`.
E54 and the cycle 22 checks used the same tree with `f9add472bb52`'s `llm-dlc/tools` and the tools of cycles
19 and 21 beside them. For every retained review: `import-java FOLDER` for each folder under
`verification/projects` that holds a `review.json`, twice, into one journal by cycle 19's tools and then cycle
22's and into another by cycle 22's alone, then `claims --json` and `jobs --json`, counting the reviewed sides
and pairs of the first whose event is a judgment of some result in the second. For the walkthroughs: the two
blocks of commands as printed, on the demonstration kept with `--keep`. For the reassessment: `git clone
--shared --no-checkout`, a sparse checkout of `llm-dlc/tools`, `llm-dlc/site`, `engine/python`, `jobs`,
`lib/python`, `lib/tools`, `examples/tools`, the Guava 8921 case and its jobs' folders under
`verification/results` and `verification/jobs`, and the two `import-java` of the page. For E54: on a copy of
each journal's state folder, `Events.append([event(ROW_SOURCE, ANY_KEY, ROW_KIND, ROW_DATA, inputs=ROW_INPUTS)])`
for a worker row of that journal, and `event("writer/another-repository", ANY_KEY, "ViewPublished", DATA,
inputs=[])` with the data of a review's view, then the nine views, `jobs JOB` and `claims CLAIM` with `--json`
from each build.
E55 and the cycle 23 checks used the same tree with `0a0f7a871095`'s files. For E55: in a new repository with
a state folder of its own and a stand-in `claude` first on `PATH` (a script that prints an init row with the
session it was given, a tool call, its result and a result row), `ID=$(itl id)`, then `( exec itl run --once ID
--events --tools claude --label "Claude cycle" -- python3 -I llm-dlc/tools/claude_events.py launch 7 cycle
claude -p TEXT --session-id UUID --model m --effort high --permission-mode auto --output-format stream-json
--verbose </dev/null ) | tee TURN | cat >/dev/null`, the first status of the pipeline, and `python3 -I
llm-dlc/tools/claude_events.py confirm itl ID STATUS TURN`; the same while another process held `flock` on the
folder `itl path` prints for one and for five seconds, with a path that names no file in place of `itl`, with
the stand-in exiting 7, reporting another session, printing one line of 3 MiB and 40 lines of 1 MB, and with
`turn` in place of `cycle`; then `factory_events.py turns`. For the cost: the same in the tree whose journal
holds the 12,771 events of cycle 22's check. The size of this run's own turn is `wc` and the longest line of
the stream file the loop keeps for it, with no line printed.
E56 and the cycle 24 checks used an export of `f38257a327ad` and a release build of it. For `why --json`: a
new repository, `itl run --label one -- true`, `itl link SESSION`, `itl run --events --label three -- sh -c
'itl link --invocation $ITL_EVENT_INVOCATION; itl why --json'`, `itl withdraw ASSERTION`, `itl snapshot DIR`,
and `itl why` with `--json` in each state, live, with `--offline` and with `--at`; `Events.contributions` with
the same. For the walk: the block as printed on the demonstration kept with `--keep`. For the observer:
`claim_events.record(ROOT, CASE, PIN, "PlanChecked")` three times under `itl run --events`, from each build,
with the client's calls of the binary counted. For E56: cycle 22's script for E54 with the tools of cycles 23
and 24 on the demonstration's journal. For the retained journals: the seven views with `--json` from the
tools of cycles 22 and 24 on the two journals of cycle 22's check, compared by digest.
The cycle 25 checks used an export of `c6db9146880e` and a release build of it, beside cycle 24's. For the
append: a scratch repository filled through `Events.append_batches` to 34,900 events, then `itl events append`
of one row from each build in turn, and `itl events --json` from three builds. For the damaged files: a copy
of that state folder for each case and build, the damage made with `open` and `flock`, then one append. For the
killed append: `itl events append` started and killed with SIGKILL after 100 to 220 ms until the `tip` file
held a pending batch, then `lookup`, a read, an empty append and an append. For the batches: `append_batches`
with made-up rows of each size, counting the rows and bytes of each call. For the pages:
`discovery_events.snapshot` and `restore` on the export under
`verification/experiments/merged-pr-discovery/databind`, with a client that counts what it sends, and
`discovery_events.status` for each cut; the same with `discovery_events.PAGE = 8`. For the merge: `git
merge-tree --write-tree` with an object folder of its own, `git archive` of the merged tree's `engine`, and
`cargo test --release --locked -p itl-engine --test event_engine`, `-p itl-local` and `cargo build` there.
The cycle 26 checks used an export of `dbc370e453c3` and a release build of it, with cycle 25's tools in a
folder beside its own. For E40 and E55: the lines of `feature-loop.sh:468-545` by hand around the stand-in client
(`itl help`, a file from `mktemp`, `itl run --events-if-available --tools claude -- python3 -I claude_events.py
launch 7 cycle --notify FILE claude -p …`, then `confirm`), with `flock -x` held on the journal's folder for one
and for five seconds, with a path that names no file and with cycle 25's binary; then `itl run` alone with each
of `--events-if-available`, `--events` and neither under the held lock. For the blocked check: `itl run --events
-- python3 llm-dlc/tools/project_plan.py check https://github.com/spring-projects/spring-boot/pull/51173` twice in
a new state folder, `factory_events.py claims offline-smoke` from both versions, and the same after cycle 25's
tools made the first check and `import-java --plan-only` followed.
The cycle 27 checks used an export of `1c56cf67aca8`, cycle 26's binary, and cycle 26's `llm-dlc/tools` with its
`jobs/job_events.py` in a folder beside the export's own. For E52: a copy of the export made a git repository
whose `objects/info/alternates` names the checkout's object folder, `round_events.Wave(ROOT, PARENT,
"2").observe(Group(None))` with `Path.read_bytes` patched to change or lose one file of the first linked case,
counting the git calls, and the same against a copy whose git folder does not hold the commits; then
`factory_events.py import-round PARENT 2` in three new state folders, with the review replaced on disk and with
the alternates file moved away. For E13 and E42: rows built with `itl_events.event` from a real row with one
field removed and appended with `Events.append` to copies of the demonstration's state folder, then `jobs`,
`jobs JOB`, `turns` and `legs` with `--json` from both versions; and `factory_events.main()` in process on
each snapshot's rows with one row damaged, `Events.read` patched to return them. For E57: `factory_events.py
import-capture RESULT --receipt capture.json --store archive/trace-cuts` in the demonstration's kept folder,
on the intact copy and on the copies that hold one such row. For the reports: the nine views, as text and
with `--json`, from both versions on each journal, comparing standard output, standard error and exit code.
The cycle 28 checks used an export of `cd6013584db1` and a release build of it, with cycle 27's tools beside
its own. For the session's reactions: in a new repository and state folder, `itl run --once ID --events --
python3 -c …` with a script that subscribes four handlers and emits two events whose input is
`ITL_EVENT_INVOCATION`; `itl run --session` for a second step; a second session with two steps; `itl pick`
between a step of each; `Events.emit_many` of five events citing the session, the steps and the pick; then
each command from cycle 26's binary and from cycle 28's, comparing output and exit. For the saved heads:
`event_demo.py --client … --keep DIR`, the files under `DIR/heads`, `factory_events.py VIEW --offline COPY --at
HEAD` for the nine views, `test_costs.py history --offline COPY --at HEAD --json`, and
`intake_events.briefs(Events.read(offline=COPY, at=HEAD))` and `writer_events.progress(…, "review-intake")`
in process.
The cycle 29 checks used an export of `8f6c9ed9a7a5`, cycle 28's binary, and cycle 28's `llm-dlc/tools` in a
folder beside the export's own. For E53, E54 and E56: the rows of those findings built with `itl_events.event`
and appended with `Events.append` to copies of the demonstration's state folder and of the state folder that
holds the seven retained rounds, then the nine views with `--json` from both versions. For the damage of one
field: `factory_events.main()` in process on the snapshot's rows with one row damaged and `Events.read`
patched to return them, once for each version, keeping for every damage and view whether the run refused,
named a gap, printed the intact bytes or others, or raised. For E58: one row of each kind in the table, built
from the journal's own row with the field removed, appended to a copy of the state folder, then `legs`,
`briefs`, `turns` and `jobs` with `--json` from both versions, reading the exit code and standard error. For
the strict default: the three readers called with and without `on_gap` on the snapshot's rows with one
judgment's `planSha256` removed. For the rounds command: `round_events.on_record(Events.read(), None,
on_gap=factory_events.report_gap)` in the folder and state of the rounds journal that holds the stray link.
For the estimate: `cost_events.timings(Events(".", ITL), samples, reuse=…)` in a new repository and state
folder, with the client's `_call` wrapped to count each request's command and bytes, on 4,500 and on 30,000
made-up timings, and the reuse call once more under `cProfile`.
The cycle 30 checks used an export of `1d6979e6e0dd` and a release build of it, with cycle 29's tools, client
and job reader beside its own. For E59: a new repository and state folder, a journal written with
`Events.append_batches` (rows of about 600 bytes), then for each binary and each number of loops, `sh -c 'while
:; do itl events --json >/dev/null; done'` started that many times, half a second's wait, and single-event
`Events.append` calls timed one after the other, the loops ended by their process groups; the same with
`python3 -I factory_events.py --itl BIN jobs --json` as the loop's command; and 8, 16 and 32 `itl events
--json` started at once, counting exit codes. For the launch check: `git worktree add` for a second worktree,
`itl run --once ID --events -- python3 child.py MODE ROOT KEY` with a child that calls `Events.launched(ROOT)`
and appends, emits with a subscribed handler or sends nine thousand rows through `append_batches`; `itl events
append --launch` with the pairs named above, a row on standard input; and fifteen appends of each kind from
one child for the timing. For the observers: `factory_launch.observe(factory_launch.destination(ROOT), rows,
invocation=…)` from such a child, reading the journal before and after.
The cycle 31 checks used an export of `640f6385e288` and a release build of it, with cycle 30's tools beside
its own. For the completed attempt: a copy of the Codex demonstration's journal and its capture store, the
rows named in the table appended with `Events.append` (the attempt, binding and result identifiers read from
`factory_events.py turns --json`), and after each `turns --json`, `import-capture RESULT --receipt FILE --store
DIR` and `itl show INVOCATION` under each version, reading the exit code, the lines on standard error and the
number of new observations. For the lookup: a new repository and state folder, `itl run --once ID --output
out.txt -- sh -c 'echo … > out.txt'`, commits made with git of three files, of 300 copies of `out.txt`, of
4,096 and 4,097 files of distinct bytes, of a file of 1 MiB and one a byte over, of 33 MiB in files of 1 MiB,
of 4,000 files of 8 kB, and a merge of two branches, each followed by `itl why COMMIT --changed`, timed with
the shell's `time`, the journal's files hashed before and after.
For the runner's look: two folders made with `git archive HEAD jobs 'verification/*.py' verification/schema
lib/tools llm-dlc/tools engine/python examples/tools | tar -x`, the change above applied to `jobs/pipeline.py` in
one, and in each, for `verification/test_pipeline.py`, `verification/test_capture.py` and every
`jobs/test_*.py`, `python3 -m unittest MODULE` from the file's folder, timed around the process, the first
folder's files before the second's.
The cycle 32 checks used an export of `3b081fc0a62c` and a release build of it, with cycle 31's tools beside
its own. For E59: cycle 30's script with a third binary. For E61: a new repository and state folder, a journal
written with `Events.append_batches` by cycle 32's binary; for each binary and each number of writers, that
many Python processes, each calling `Events.append` with one new event in a loop (and resting, where the
table says so, after each), half a second's wait, then `itl events --json >/dev/null` run and timed twelve or
thirty times, the exit codes and messages counted, and each writer asked at the end how many appends it made.
For E60: `Events(".", ITL, timeout=T).append([one event])` 150 times in the folder and state of a journal of
30,000 events, `T` from `random.uniform(0.005, 0.30)`; after each `TimeoutError` a `lookup` of the event
through a client with no limit, and where that raised, `itl sessions`, one more append, and the lookup again;
then `itl events --json` and a listing of the journal's folder. The stand-in recorders are two shell scripts,
`exec sleep 30`, and the real binary with the same arguments followed by `exec sleep 30`. For E58: cycle 29's
damage script under `llm-dlc/tools` and under the copy of cycle 31's tools.
For the job queue's view: `python3 jobs/pipeline.py view` timed with the shell's `time` and run once under
`cProfile`; the cache file read with `json.loads` in a process of its own, its peak memory from
`resource.getrusage`, its lists counted as tuples in a set; `git cat-file --batch-check` on
`COMMIT:verification/results` for the heads of `jj log -r 'visible_heads() ~ root()'` and for the cache's
keys. For the trial: `jobs/pipeline.py` of an export with the change, loaded as a module with `ROOT` set to
this checkout and `_recorded_cache_path` answering a scratch file, `recorded_on_heads()` called twice with the
in-memory tables cleared between, beside the landed function with its save replaced by nothing, and the two
answers compared as sorted pairs. For the two tests: `brief_queue.refresh_handoffs` and
`project_evidence.write_handoff` wrapped to record what they were given and returned, the tests run with the
real `queue_view` and with one that answers `{}`; then every test of `test_queue_kinds.py`,
`test_queue_agents.py`, `test_round_handoff.py`, `test_worker_view.py` and `test_forked_proving.py` with
`job_setup.pipeline` replaced by a function that records the test that called it and raises.
The cycle 33 checks used an export of `0446ab6e96ab` and a release build of it, with cycle 32's tools and its
`itl_events.py` beside its own. For the frozen rows: a generator that yields one dictionary three times, its
key and a nested value changed between yields, given to `append` and to `emit_many` with a subscribed handler,
under each client; generators of 4,095 and 4,096 small rows and of nine rows of 1 MiB. For the saved journal:
`Events(ROOT, ITL)` with `ROOT` deleted and the process in another repository's folder, each reading call with
`offline=` a kept copy of a demonstration's journal; then an executable copied to `ROOT/bin` and named
`bin/itl-copy`, and by its bare name with `bin` put first in `PATH`.

The cycle 34 checks used an export of `2aed08bb4188` and a release build of it, with cycle 33's binary beside
it. For the agy reader: nine made-up streams with two made-up conversation IDs (a named init, none, one with
no ID; another conversation's tool steps on the turn's step index, its answer text with the ID in the step and
on the line, both; a first step and a result that disagree), each given to `itl run --once ID --tools agy --
cat` and, under a second invocation, to `itl events import-agy ID`, with each binary; then E45's seven shapes
through both imports, one stream imported by one build and again by the other, and the step rows of the six
streams with a named init given to `client_events.Recording.step` on an object made without a journal. For
the report: the views timed (best of five) on that journal grown to 3,000 and 30,000 events with made-up
application rows; `show`, `show --tools`, `sessions` and the event reads for every session and invocation
under both binaries. For the two readers: 600 and 2,500 attempts from two seeds, compared attempt by attempt.

For the tests' SQLite syncs: `test_promotion.py` under `cProfile`; then with every child timed from its start to
the return of its first wait and grouped by command, and `os.fsync` timed, in one process; then four runs of the
file by a runner that replaces `os.fsync`, `sqlite3.connect`, both or neither before it loads the tests, and
the same two ways for fourteen more files. The table's "before" is that runner with neither (the first row:
the file alone before the change), its "with `unsynced`" each file alone after it. `jj commit`, `jj log`,
`jj bookmark set` and `git commit` were timed with their children's CPU in a new repository under the cache
folder, with and without `GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsync GIT_CONFIG_VALUE_0=none`. For
`unseen`: the function in the tree against the other form on 20,000 seeded random sets of legs over paths that
share prefixes with and without a folder between them, git replaced by three functions that answer from a
made-up tree and now and then cannot; three deliberate mistakes in the other form were each noticed.

The cycle 35 checks used an export of `b1c4487bfe03` and a release build of it, with cycle 34's binary and its
`itl_events.py` beside its own. For the snapshot: a new repository with 2,000 appends of one event each; for
each binary a snapshot into a new folder alone, one with `--at` sixty-four zeros, and one beside a thread that
appends one event after another and an `itl run --events -- true` started 0.3 s in; `events --json` of the copy
against `events --json --at HEAD` of the live journal for the head the snapshot printed, and `itl replay COPY`.
For the missing file: the repository of the table, each payload file found by what was added since the step
before, moved to a folder beside the store and back; the changed file is the label's with one bit flipped and
its mode kept. For the reactions: the workflow of the table on a new journal a form, each handler's calls and
the client's appends counted; then 64 pages on a journal first grown by 30,000 made-up events.

The cycle 36 checks used an export of `35c89c250bcd` and a release build of it, with cycle 35's binary and its
`itl_events.py` beside its own. One repository grown by `Events.append` of one event at a time to 500, 1,000,
2,000 and 4,000 groups; at each size one `read()` and `pages(at=HEAD)` under the three pairings of client and
binary, with the processes each starts counted. Then the 66 traversals of the text, live and from a snapshot;
`events changes --stream --groups 1 --after` the hundredth group; a reader that sleeps 0.25 s a page of 400
groups beside a thread that appends one event after another; a traversal closed after two pages, with the
recorder's processes counted before and after; and the newest payload file moved beside the store and back.
`events changes --stream` was given to every binary kept from cycles 9 to 36 for its answer.

The cycle 37 checks used an export of `008f58a94d9f` and a release build of it, with cycle 36's binary, its
`itl_events.py` and its `llm-dlc/tools` beside its own, and cycle 35's binary for the page-by-page client.
For the unfinished appends: `crash_at_tip.c`, built with `gcc -shared -fPIC` and preloaded, ends a process
just after its first rename onto a file named `tip` or just before its second; each case is a new repository
and state folder, the ended write is one `itl events append` of one event or one `itl run -- true`, the
journal folder is saved once and restored for each binary, and the torn cases have five bytes taken off
`events`. For the selection: one repository of 300 appends of one to six made-up events from twelve sources,
ten of the appends replaced by an `itl run -- true`, read under counting stand-ins for the three binaries; then every
kept binary given `events changes --stream --source docs`; then the three timings on the journal of 30,000
events from cycle 34. For the progress reader: the two histories were written by `writer_events.snapshot` and
`flush_scan` from made-up facts (`writer_ledger.fact_document`) and deliveries whose states move at random;
one process with each cycle's tools answered the queries from a snapshot, the earlier one as its two callers
did (`progress(read(focus=cut), cut=cut)` and `progress(read()[:trigger + 1])`).

For the tests' repository: one process built a `Sandbox` the earlier way and two by copying, and asked jj and
git the nineteen questions of each (`sandbox_same.py`), with every 40-digit and 8- to 16-digit hexadecimal
word, every change ID, every time and the fixture's folder replaced before the comparison; every file of each
copy was searched for the prepared folder's name. The table's two columns are one runner (`fixture_pair.py`)
that loads either the tree's `test_checkpoint.py` or the one of the commit before from a folder placed first
on the path, times `Sandbox.setUp`, and runs one test file; the eight files were run turn about, twice. The
shuffled orders flatten the files' tests into one suite and shuffle it with seeds 1 and 2.

For the promotion's kept fixture: the profile wrapped `subprocess.run` and `Promotion.setUp` in one process
running `test_promotion.py` (`promotion_setup_prof.py`); what the two steps leave in the fixture's folder was
listed after a `setUp` alone, and every file of it searched for the folder's name (`promotion_base_probe.py`,
`promotion_base_probe2.py`); `promotion_same.py` made three `Promotion` fixtures in one process and compared
the fourteen answers of the first with those of the two copied ones; `fixture_pair2.py` loads
`test_checkpoint.py` and `test_promotion_records.py` either from the tree or, placed first on the path, from a
folder holding the two as they were at `ec123e4bfe`, times `Promotion.setUp` and runs one test file; and
`shuffled_tests.py` ran the shuffled orders with seeds 1, 2 and 3.

The cycle 38 checks used an export of `0611a7073d17` with cycle 37's `llm-dlc/tools` beside its own and cycle
37's binary. For E35: one repository with 4,096 made-up facts and three settled deliveries each, 32 scans by
`writer_events.snapshot` and `flush_scan` with one fact added between two, a snapshot of it, and
`read_progress` at the heads after 1, 8, 16 and 32 scans with `writer_events.key` counted. For the kept
journals: every folder under this run's cache folder that holds `tip` and `events`, read through
`--offline`; 33 of the 469 are not read by the binary at all (cut short or changed on purpose by their own
checks) and 275 hold no scan. For the changed histories: the writer rows of three snapshots up to their
twelfth scan, each changed once by a seeded generator (`verify38e.py`), written to a file and read by one
process with each cycle's tools; the file was 2.4 GB and is removed, the generator makes it again. For the
tree without the site: a copy of the export's `llm-dlc/tools`, `engine/python` and `jobs` alone.

The cycle 39 checks used an export of `d418db39a686` and a release build of it, with cycle 37's binary for
cycle 38 (which changed no engine file). For the locks: the journal of 30,000 events from cycle 34, threads
that each run one process after another (`events append` of one made-up event; `events changes --groups 1`
with 50 ms between two, or none for the continuous readers), each mix once for the first table and four times
for E62's, with the refusals and the slowest append made totalled; `itl replay` at the end. For `why` and the
reactions: `verify39b.py` with seeds 1 to 4, each in a new repository whose handlers are two Python
subscriptions (one a follow-up of the other), the union built from the new build's `--session` and `--from`
answers and ordered as the unselected list is. For the gone object: a commit linked, then `git reset --hard`,
`git reflog expire --expire=now --all` and `git gc --prune=now`.

The cycle 40 checks used an export of `d7c8844c3a03` and a release build of it, with cycle 39's binary and a
copy of cycle 39's `llm-dlc/tools` beside its own. For the filters: `verify40a.py`, one repository of 140
appends of one to five made-up events, three in four with inputs drawn from the 25 before them or from all;
the text of a filtered trace is expected to be the unfiltered text's rows (a line that starts with an offset
and the indented lines under it) whose IDs match. For the selections: `shadow40/sitecustomize.py`, on
`PYTHONPATH`, wraps `itl_events.Events.read` and the seven projectors when their modules load, compares a
filtered read with a filter of the whole read, and keeps each history a projector is given
(`SHADOW40_CORPUS`); `verify40c.py TOOLS CORPUS OUT whole|selected` replays the kept histories and their
changed forms through one cycle's projectors, and `verify40d.py` compares two of its outputs; `verify40e.py`
gives each claim reference of a linked plan to another event. For the time: `verify40g.py`, each report in a
new process on the journal of cycle 34, with the binary behind a stand-in that notes its arguments. For the
missing payload: `verify40h.py` removes the newest `data-` file of a copy of each demonstration's snapshot,
kept under the same folder name.

The cycle 41 checks used an export of `fb1bc61fd8d8` and a release build of it, beside cycle 40's. For the
lock: `verify41b.py` on the journal of cycle 34 (the hold is the span between the first and the last failed
try of `flock(LOCK_EX | LOCK_NB)` on the journal's folder while one report runs; the mixes are threads that
each run one process after another, readers 50 ms apart or continuous, four runs a row);
`pause_at_data.c`, preloaded, stops a process before its first open of a `data-` file until a file appears,
and `verify41c.py` uses it on a new repository to append, to run `itl run --once`, to move the payload away
and to flip one of its bytes meanwhile; `verify41d.py` reads whole listings beside three importers and
compares each with the last. For the traces: `verify41a.py` with seeds 1 to 4, each in a new repository
whose handlers are two Python subscriptions, the unions built from cycle 40's `--from` answers and ordered
as the whole listing is. For the views: `verify41f.py`, which names what differs in each.

The cycle 42 checks used an export of `2e2907670918` and a release build of it, beside cycle 41's. For the
exit status: `verify42a.py` makes a repository for each of six binaries and gives it the eleven groups,
then the same groups to cycle 42's client and cycle 41's in new interpreters. For the older layouts:
`verify42b.py EXPORT ITL LABS OUT`, run with cycle 41's export and with cycle 42's (each uses its own
tools), writes a journal for every case and rule in a new repository and imports the case again;
`verify42c.py` compares two such runs trial by trial. For E63: `verify42d.py EXPORT ITL LABS PADDING`
(`RULES="R1 R2 R4"` gives both tool versions the same older layout), which times the binary's calls one by
one. For the factory's commands: `verify42e.py`. For the views: `verify41f.py` again, and the nine factory
views under three pairs of tools and binary.

The conductor's pause: `tree_sampler.py COMMAND...` samples the process tree of a test run for its deepest
live process; the two versions of `conductor.py` were timed in turn on the same three test files;
`codex_cost_race.py N`, run in `llm-dlc/tools`, repeats the cost test and prints the cost journal's rows and
the loop's log on a failure, `codex_cost_race2.py` the stand-in thread's stamps beside them, and
`codex_cost_race3.py N [plain]` repeats it with the fixture's own copy of `agent_client.py` keeping its three
starts to the millisecond and a copy of the stand-in stamping the time (nothing in the checkout changes).
Both patches are in `~/.cache/in-the-loop/review-refactor/patches/`.

The cycle 43 checks used an export of `7ad7aa29df1a` and a release build of it, beside cycle 42's.
`verify43a.py OLD NEW LABEL=COPY | LABEL=live=WORK=STATE ...` reads the list, the index, `itl why` for
every commit and the inputs, the inspection and the listing of every event, and prints each check's count;
`verify43b.py OLD NEW COPY SCRATCH` removes one payload at a time from a copy of a saved copy (kept under
its own folder name, owner-only, as real files: a hard-linked copy is refused). The view comparisons name
each demonstration's saved copy itself, `copy/<digest>`, since the folder above it is refused as no
journal by every build: `factory_views.py COPY... -- EXPORT=BINARY ...` counts a view only when it is read.

The cycle 44 checks used an export of `1a7db3b4a3be` and a release build of it, beside cycle 43's.
`verify44a.py OLD NEW LABS` makes the repository, records eight commands with `itl run -- true` and goes
through the link scenarios, printing each expectation with `ok` or `NOT`; `verify44b.py OLD NEW SPEC...`
compares the combined report with `why --json` and with `show STEP --tools --json` for every step.
