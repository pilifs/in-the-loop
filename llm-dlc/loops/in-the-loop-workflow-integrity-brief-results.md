# Close the workflow gaps found on 2026-12-02: results

The brief is [`in-the-loop-workflow-integrity-brief.md`](in-the-loop-workflow-integrity-brief.md). One agent worked on it on 2026-12-03 in the workspace `in-the-loop-foundation-domain-streams`, from `develop` at `df33a1af`, in five commits: `otvzxyzq`, `uoyuymsz`, `lnuqzosl`, `rmoylptm` and the one that holds this page. Nothing was pushed, checkpointed or promoted, and no real log was uploaded.

## Stopping point

The work is done when all of this holds, and each line can be checked from this page:

- every item of the brief's four sections is handled by the tools or refused with a reason, and has a test that fails on the code before (the tables below name them);
- the six replays of the brief's *Acceptance* ran on this machine and gave what the brief asks (*The replays*);
- VF-101 says item by item what is fixed and what is left, and `ARCHITECTURE.md`, `llm-dlc/specification.md` and `llm-dlc/operating-notes.md` say the same as the code.

**It is reached**, with one step that is the user's by the brief's own words: the withdrawal of the made-up archive records (*For the user*). The agent's session is refused that command, which is the other half of the same replay.

Not part of this work, and so no reason to continue it: VF-097's items (the script inventory among them, which is why `jobs/test_script_inventory.py` fails on this line as it did before it), VF-100's three policy changes, VF-101 items 11(a), 11(b), 11(d) and 11(e), and what VF-101 now records as a limit of the design under items 5, 6, 8, 9 and 10. What the run found beyond the brief and fixed is listed under *Found on the way*; what it found and left is under *Left*.

## What was built

### 1. Commit-to-session binding (`otvzxyzq`)

| Gap | Now | Test |
|---|---|---|
| A commit from a second workspace carried no trace line of its session | `sync.py commit` syncs the running session from wherever its transcript is on the machine, writes that session's manifest alone and renders no other. The command and the commit hook record which session made which change, and `check` warns of a change on record as a session's that carries no line of it | `test_performance.py`, class `RunningSession`; `test_workspaces.py`, the warning for a recorded commit without its line |
| One session's manifest written from two workspaces conflicted at every landing | `sync.py regenerate` merges it as a union (`trace_publication.union`): the later snapshot, both lines' commits, every log still referred to. Only a real disagreement about one log is left in conflict | `test_workspaces.py`, class `ManifestUnion`, and the union at a real jj merge |
| A log missing locally was an error until someone ran `adopt-logs` | `check`, and the check after a commit, ask the private archive by the digest, then the other workspaces, then the store, before calling a log missing | `test_workspaces.py`, the check that takes a sealed log from the archive |
| A policy bump rewrote every manifest in the next feature commit | A manifest keeps the version its current log was made under while that log is unchanged | `test_performance.py`, class `PolicyVersion` |

### 2. What a checkpoint does not see (`lnuqzosl`)

| VF-101 | Now | Test |
|---|---|---|
| 11(c) | A checkpoint applies the redaction decisions of the commit it pushes, and so does `review --checkpoint` | `test_checkpoint.py` |
| 8 | Zip, xz, zstd and bzip2 are opened (nested, within 512 MiB) and UTF-16 and UTF-32 text is read. What cannot be opened is refused, and no acceptance clears it. A replace ref or a graft stops a checkpoint before anything is read. `stored_digest`, `_from_workspace` and `judge_sealed` work a log out a piece at a time | `test_checkpoint.py`, class `Containers`; `test_workspaces.py`, the streamed digests |
| 10 | A log withdrawn from publication is closed to readers for good, and one a later check's rules refuse is closed until they pass it again. `log_from_archive` hands out no closed log | `test_artifacts.py`, class `Withdrawals`; `test_workspaces.py` |
| 6 | The wrangler fallback asks the bucket first and never writes over an object. The test that relied on the replacement models the bucket and the CDN apart | `test_performance.py`, *the fallback put never writes over an object* |
| 9 | Each row of the detection store carries an HMAC under the key in the state folder, and a row whose check fails is content never scanned. The check cache knows a file by its change time too, so bytes rewritten in place are read again | `test_detections.py` (three tests); `test_performance.py`, *bytes rewritten in place…* |

### 3. Archive and uploader hygiene (`lnuqzosl`)

| Gap | Now | Test |
|---|---|---|
| Records nobody can withdraw | `artifacts.py withdraw [ID ...] [--session --run --job --source --kind --digest --attempt] --reason TEXT` marks occurrences as withdrawn: out of the upload queue, out of `list`, refused by `fetch`, here at once and elsewhere once the mark is published. Nothing is deleted. It is refused from an agent's session, where `--dry-run` shows what it would take | `test_artifacts.py`, class `Withdrawals` |
| A hand-run test could seal into the real archive | Under a test harness (a `test_*.py` file, `python -m unittest`, pytest, and what they start) capture does nothing unless the test named an archive of its own, and no slot of the host's transfer budget is taken unless it named a budget | `test_artifacts.py`, class `Harness`: a made-up test file run three ways seals nothing where the same code as a tool does |
| The uploader ran whichever checkout started it | It is started as the default checkout's code under the host's environment, records its code's digest in `uploader.json`, is a case in `transfers.py attention` while it runs other code, and hands over to the landed code between two passes | `test_artifacts.py`, class `Harness` |
| VF-101 items 4 and 5 (second half) | The canary's probes and `tool_time.py --fetch` are admitted by the transfer budget and measured. The uploader keeps nothing of its starter's environment | `test_artifacts.py`; `test_tool_time.py` |

### 4. Loop and queue behaviour (`rmoylptm`)

| Gap | Now | Test |
|---|---|---|
| A client error after a finished turn stopped the loop | When the cycle committed and the last thing in the turn is the agent's closing message, `feature-loop.sh` records the client's error and puts the cycle to the watcher as any other | `test_single_run.py`, *a client error after the turn's closing message…*, with two new modes of the Codex stand-in |
| No stopping point | The watcher's question carries the stopping point the brief or its results page states under a `Stopping point` heading (the results page first) and the briefs queued behind the run. The run skill says to judge against both | `test_single_run.py`, *a stopping point is read from the results page then the brief…* |
| Briefs that commission themselves | `brief_queue.py add` warns of a brief whose text tells its reader to queue or start it, and the queue page says so | `test_brief_queue.py`, class `TextsAndKinds` |
| A reused request's job id carries the old date | The id stays. `pipeline.py view` gives `submittedAt` beside it, `status` adds the submission to a line whose id is of another day, and `report` says it for every job | `jobs/test_view.py`, class `AJobsSubmissionTime` |
| Prompt texts took four steps | `brief_queue.py set NAME first=... continue=...` (and `setupFirst`, `setupContinue`) keeps the texts with the entry, each checked when set. `prompt=X` refuses a template that is not there. With nothing named a brief gets the texts of its kind: `aspirational` for one that proves pull requests, `aspirational-product` for a product brief. An entry that names its texts keeps them | `test_brief_queue.py`, class `TextsAndKinds` |

### Found on the way

- **The check after a commit ran out of memory** (`uoyuymsz`). It was killed in the run's 20 GB after the first commit: `check_trailers` held every traced commit's manifest twice, and read all 3,818 again after any change to the tools. It now reads one file at a time and keeps what was read by the checkout, not by the tools' digest: 22 s and 779 MiB with nothing kept, where it had passed 14 GB.
- **A landing read `jj resolve --list` wrongly** for any path over 35 characters, which every trace file's is, and failed with "unrecognized jj conflict listing" before anything was regenerated (`test_landing.py`, class `ConflictListing`). Found by the second replay.
- **A session's first commit on two lines left its summary and metrics in conflict** though the manifest had been united: each line writes the two for a session that has none. `sync.py regenerate` now renders them again from the merged manifest and its current log, taking the log itself when it is not stored here, and keeps the conflict, naming the log, when the log has no verified copy (`test_workspaces.py`, *a session both lines rendered…*). Found by the second replay.
- **An upload pass ended on the first error the system raised**, such as a store folder that cannot be written: only the store's own errors were caught. Such an error now fails the one record, which backs off as any other (`test_artifacts.py`, *a store that fails as the system does…*). Found by the fifth replay.

## The replays

All six ran on this machine on 2026-12-03, in a throwaway repository under `~/.cache/in-the-loop/workflow-integrity/replay/` that holds this workspace's tools and no trace history, with stand-ins for the remote (a bare clone), the private archive, its store, the state folder and the queue's inbox. The session in them is the run's own, with its real transcript, which lives in another workspace's project folder: the case of the first gap.

1. **A commit from a second workspace.** `sync.py commit` in a workspace added beside the throwaway checkout:

   ```
   LLM-Trace: THIS-SESSION sha256:9f12fc745babcbbb…
   session folders the commit touched (count, session):
         3 THIS-SESSION
   1 session(s): 0 error(s), 2 warning(s) for a person to judge, 1 note(s) needing no action
   ```

2. **A landing from that workspace.** The default checkout commits for the same session meanwhile, so the two hold two snapshots of it, and the line is landed with `landing.land`:

   ```
   the session's current log, default checkout and second workspace: ['bf3e99232d1f', '9f12fc745bab'] (two snapshots of one session)
   logs stored in the default checkout before the landing: 9
   landing: {"landed": "merged: the line had moved since the workspace was made", "logs": {"counts": {"present": 10, … "missing": 0, …}, "problems": [], "complete": true}}
   conflicts after the landing: 0
   the merged manifest: commits 3 logs 10
   1 session(s): 0 error(s), 2 warning(s) for a person to judge, 1 note(s) needing no action
   ```

   The tenth log is the second workspace's, taken by the landing's own `regenerate`. No `adopt-logs` was run by hand. This replay failed twice before it passed, for the two reasons under *Found on the way*.

3. **A checkpoint and a packed credential.** A zip whose deflated member holds a GitHub token built at run time from pieces, checkpointed with `--dry-run` against the stand-in remote:

   ```
   the zip shows the value as stored: False
   not checkpointed: 1 problem(s) in what the push would expose (4 commit(s), 16 new blob(s)); nothing left this machine
   ERROR lib/bundle.zip: holds github-token ×1 (blob 52c1327e8055)
   ```

4. **The withdraw command.** On the real archive, as far as an agent may go: `artifacts.py withdraw --session s1 --reason … --dry-run` lists the two made-up trace logs of session `s1` (`20261202T132326Z-0714767cb9ea8590`, `20261202T132630Z-787298c9d7f04e85`), and the same command without `--dry-run` is refused from the run's session with exit 2. That the command removes them when a person runs it is shown on a stand-in archive by `test_artifacts.py` (class `Withdrawals`) and is the user's step on the real one.

5. **A stale uploader.** `upload --drain --stay` started from this workspace's code against a stand-in archive, store and budget, with a made-up default checkout whose copy of the code then changes, as a landing changes it:

   ```
   uploader cases before the landing: 0
   uploader: the uploader that stays on this spool, since 2026-12-03T04:44:58Z: it runs code f37db483571a from …/in-the-loop-foundation-domain-streams/llm-dlc/tools/artifacts.py, and the default checkout's is e5ba5da3e…
   2026-12-03T04:45:18Z handing over to …/replay-uploader/default/llm-dlc/tools/artifacts.py (code e5ba5da3eadf; this was f37db483571a)
   the uploader's record afterwards: code e5ba5da3eadf
   remote_verified         1 occurrence(s)
   ```

6. **Texts inline and by kind.** A made-up product brief and a made-up list of pull requests, added to a stand-in queue:

   ```
   made-up-product -> {'kind': 'product', 'prompt': 'aspirational-product'}
   made-up-prs -> {'kind': 'pull-requests', 'prompt': 'aspirational'}
   set, inline texts: exit 0
   brief_queue.py: continue: the text does not name the brief ({brief} stands for its path): after a compaction the agent would not be told what to work on
   brief_queue.py: no prompt template llm-dlc/loops/domain-prompt-no-such-template.md: …
   made-up-product product {'first': 'Implement {brief}, and say what you left out.', 'continue': 'Continue with {brief}.'}
   ```

The scripts are `replay-setup.sh`, `replay-steps.sh` and `replay-uploader.sh` under `~/.cache/in-the-loop/workflow-integrity/` on the machine that ran them, with their logs. They are not in the repository: a script there needs a row in the script inventory, which is the next brief's.

## For the user

- **Withdraw the made-up records.** In your own terminal: `python3 llm-dlc/tools/artifacts.py withdraw --session s1 --reason "made-up records a hand-run test sealed on 2026-12-02"`. Run it with `--dry-run` first: it lists what it would take. The 24 made-up `release-facts` records of the same test are the occurrences whose logical name is `facts/publications/2026-12-02T1355…Z.json` or `…T1356…Z.json` (`artifacts.py list --kind release-facts`); name them by id, since the nine `facts/bindings/<commit>.json` records of that kind are real and must stay.
- **VF-101 item 10's leftover.** A mark closes a log to every read through the tools, and the bytes stay in the bucket. Whether a person's delete, or a lifecycle rule on withdrawn keys, is wanted is yours to decide.
- **Two warnings `check` carries**, neither from this work's code: the allow-list proposal `ebd90916` waits for `sync.py allow approve`, and log `b100c2c73742` of the run's own session has a `long-token ×7` finding to review.

## Left

- `jobs/test_script_inventory.py` fails on this line as on the line before it: four scripts another line added under `verification/` have no row in the inventory. It is VF-097 item 8, which the brief leaves to the next one, and it will fail a default run before a promotion until then.
- VF-101 items 11(a), 11(b), 11(d) and 11(e), by the brief.
- The limits VF-101 records under the items fixed here: wrangler has no put that only creates (item 6), the detection store's HMAC stops an accident and a tool without the key, not a process of the same user that reads the key (item 9), and a withdrawn log's bytes stay in the bucket (item 10).
- An intent that keeps failing is still no case of its own in `transfers.py attention` (VF-101 item 3, as the promotion-design run left it).

## Reproduce

The tests, each alone (a test file run by hand keeps out of the machine's archive by itself):

```
python3 -m unittest discover -s llm-dlc/tools -p 'test_workspaces.py'
python3 -m unittest discover -s llm-dlc/tools -p 'test_checkpoint.py'
python3 -m unittest discover -s llm-dlc/tools -p 'test_artifacts.py'
python3 -m unittest discover -s llm-dlc/tools -p 'test_brief_queue.py'
python3 -m unittest discover -s llm-dlc/tools -p 'test_landing.py'
python3 lib/tools/test_costs.py run --changed --from df33a1af
```

The last line runs every test the five commits' changes choose.
