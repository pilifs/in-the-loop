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

## Not covered

The audit asks the brief queue, the loops and the running processes. It doesn't ask [`factory pairs`](../../factory/pairs.md),
where each agent of a pair has a workspace of its own. Such a workspace can be offered while its round is open, if everything
in it has landed and no process is in it. Whether an open round should keep a workspace is a decision for the user.

## Checks and stopping point

The implementation is the commits "Keep a workspace whose owner can't be established" (`48ee70039c0a6e6e195b3656ffdcba5651ff8fef`),
"Know every workspace the brief queue will use, and check it once more" (`6d7be6586fe6e424e06b7cf76a065ac8aa045f81`),
"Trust a run or archive record only if it fits its queue entry" (`181c231a2121df7b69f6cd213ab8cfd3414fb945`) and
"Treat unreadable pinned settings as an unknown owner", which brought this version of the page.

[The quick tests](../tools/test_prune_workspaces.py) `QueueOwners` and `OwnersInTheAudit` take under a second. Everything that forgets or
deletes is replaced there, and the tests count its calls. No real workspace was audited, and none was removed.
`python3 lib/tools/test_costs.py run --changed` passed 1,814 quick tests in 189 targets and 192 replays for the whole series, in run
`1730ea46a602413989958afbea657053`. Lint, the guide links and the landing preview passed.

The goal of the brief is met. The 1,513 slower tests that the selection left out haven't been judged on this revision, among them
those of this command with real `jj` repositories. Integration is separate.
