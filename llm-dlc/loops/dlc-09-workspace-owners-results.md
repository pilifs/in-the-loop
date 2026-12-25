# Workspaces with an unknown owner

[`prune_workspaces.py`](../../factory/landing/prune_workspaces.py) lists workspaces that can be deleted and prints the command
for a person to run. At `5371bed262c7b31c3247464428a5a7c30510ab3c` it gave the same answer, no owner, for a queue without
entries and for a damaged one. It now tells the two apart and keeps every workspace that a damaged record may belong to.

## Before and after

The inputs in this table are made up. "Offered" means named in the printed command and counted as reclaimable.

| The brief queue | Before | After |
| --- | --- | --- |
| No file, or no entries | offered | offered |
| Cut off, no JSON object, or an entry that is only text | offered | all kept |
| Behind a link that leads nowhere, or unreadable | offered | all kept |
| An unknown version | offered, apart from known owners | all kept |
| `entries` is a number, or an entry's `runs` or `settings` is a list | the audit crashed | all kept |
| An entry without a name or a known state, or with settings or an archive record that can't be read | offered | all kept |
| A live entry whose run record is damaged, missing, without a workspace, or of another run, phase or generation | offered | all kept |
| A waiting entry that gets its workspace from its admission, the queue's defaults or the built-in setting | that one offered | that one kept |
| A finished, removed or archived entry whose run has no record any more | offered | offered |

A damaged record doesn't say which workspace it was about, so it holds back all of them. Owners that can still be read are named.
The reason is at most three problems long and quotes nothing from a damaged file. Text, JSON, byte counts and both printed
commands use the same answer.

The last row but one names an owner that the audit didn't know before. A brief that names no workspace will run in the shared one, so that one
is kept while such a brief waits or runs. A test compares this with the queue's own reader for every order of the settings.

A run enters the queue only once it has a record, so a live entry without one has lost it.

One comparison used real records, read only: on 25 December 2026 the old and the new code found the same six owners in this
machine's queue, and none of its run records was missing or damaged.

## After the person's confirmation

Before, only the processes using a workspace were checked again. Now the processes, the unfinished loop and, last, the queue are
checked again for each workspace: before its recording is saved, before `jj` forgets it, and before its folder is removed. In the
tests an owner or a damaged queue appears while the person decides, while the recording is saved, and while `jj` forgets the
workspace. The new code never removes the folder then, and still deletes the other workspace if the queue is sound. In the last
case it says that `jj` has forgotten the workspace and that the folder is still there.

**What remains.** No lock is held. An owner that turns up between the last check and the removal isn't seen.

## The workspaces of pairs

At first the audit didn't ask [`factory pairs`](../../factory/pairs.md), where each agent of a pair has a workspace of its own. It
could offer one while its round was open. On 25 December 2026 the user decided that an open round keeps it. The commits from "Let
an open pairs round keep both workspaces" on do that. They came after those named below.

- A round is open while at least one of its agents hasn't closed it. That long it keeps the workspaces of all its agents, by name
  and by folder.
- A repository without a shared journal, or one that no pair has used, has no such owner.
- If the journal or an assignment can't be read, or somebody joins at each of three attempts to read them, the owner is unknown and
  every workspace is kept. Who is active is read at one moment, together with whether anybody has joined since the list.

`PairOwners` and `OwnersInTheAudit` show this in quick tests on a stand-in journal. `PairOwnersInTheRealJournal` lets two made-up agents
join and close in a journal of their own. It is one of the slower tests, and passed on both versions of the change. The quick run for
them is in [the results of the next change](dlc-07-tool-time-results.md#checks-and-stopping-point). No real journal was read.

Between two rounds a workspace has no owner there. The names of the queue are compared with the workspace's name only. If `jj` has
forgotten a workspace whose folder isn't called after it, the queue's claim isn't recognized.

## Checks and stopping point

The implementation is the series that starts with "Keep a workspace whose owner can't be established"
(`48ee70039c0a6e6e195b3656ffdcba5651ff8fef`) and ends with the commit that brought this version of the page. The later commits
answer the review.

[The quick tests](../tools/test_prune_workspaces.py) `QueueOwners` and `OwnersInTheAudit` take under a second. Everything that forgets or
deletes is replaced there, and the tests count its calls. No real workspace was audited, and none was removed.
`python3 lib/tools/test_costs.py run --changed` passed 1,810 quick tests in 189 targets and 192 replays for the whole series, in run
`fec2ec0c457849d684c11899a67762ad`. Lint, the guide links and the landing preview passed.

The goal of the brief is met. The 1,517 slower tests that the selection left out haven't been judged on this revision, among them
those of this command with real `jj` repositories. Integration is separate.
