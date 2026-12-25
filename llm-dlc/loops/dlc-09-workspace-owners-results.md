# Workspaces with an unknown owner

[`prune_workspaces.py`](../../factory/landing/prune_workspaces.py) lists workspaces that can be deleted and prints the command
for a person to run. At `5371bed262c7b31c3247464428a5a7c30510ab3c` it gave the same answer, no owner, for a queue without
entries and for a damaged one. It now tells the two apart and keeps every workspace that a damaged record may belong to.

## Before and after

All inputs are made up. "Offered" means named in the printed command and counted as reclaimable.

| The brief queue | Before | After |
| --- | --- | --- |
| No file, or no entries | offered | offered |
| Cut off, no JSON object, or an entry that is only text | offered | all kept |
| Behind a link that leads nowhere, or unreadable | offered | all kept |
| An unknown version | offered, apart from known owners | all kept |
| `entries` is a number, or an entry's `runs` or `settings` is a list | the audit crashed | all kept |
| A live entry whose run record is damaged, missing or names no readable workspace | offered | all kept |
| A finished, removed or archived entry whose run has no record any more | offered | offered |

A damaged record doesn't say which workspace it was about, so it holds back all of them. Owners that can still be read are named.
The reason is at most three problems long and quotes nothing from a damaged file. Text, JSON, byte counts and both printed
commands use the same answer.

A run enters the queue only once it has a record, so a live entry without one has lost it. None is missing or damaged in
today's queue, where the old and the new code find the same owners.

## After the person's confirmation

Before, only the processes using a workspace were checked again. Now the unfinished loop, the queue and the processes are checked
again twice for each workspace: before its recording is saved, and right before it is forgotten and removed. In the tests an owner
or a damaged queue appears while the person decides, and while the recording is saved. The old code went on to delete the workspace in
all four cases. The new code never does, and still deletes the other one if the queue is sound.

**What remains.** No lock is held. An owner that turns up between the last check and the removal isn't seen.

## Not covered

The audit asks the brief queue, the loops and the running processes. It doesn't ask [`factory pairs`](../../factory/pairs.md),
where each agent of a pair has a workspace of its own. Such a workspace can be offered while its round is open, if everything
in it has landed and no process is in it. Whether an open round should keep a workspace is a decision for the user.

## Checks and stopping point

[The quick tests](../tools/test_prune_workspaces.py) `QueueOwners` and `OwnersInTheAudit` take 0.04 s. Everything that forgets or
deletes is replaced there, and the tests count its calls. No real workspace was audited, and none was removed.

The goal of the brief is met. The slower tests that use real `jj` repositories haven't been judged on this revision.
