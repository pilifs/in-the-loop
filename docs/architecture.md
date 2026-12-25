# Design principles

## Replay can explain a decision without making it again

A partition has one ordered history. The [engine](../engine/src/lib.rs) applies the same rule to live
inputs and recorded inputs. A rule describes work as data. If replay could dispatch it, inspecting yesterday’s
decision could run a second job today. A comparison can tell us how the request would differ given the
same observations. It cannot tell us what a worker would have returned to that new request.

The [factory](../llm-dlc/specification.md#local-commit-writer) supplies its own policy about who can authorize
a change and which effects may follow a recorded decision. An acknowledgement can be lost after the sink
accepted the work. Reconcile the recorded attempt with the sink before retrying. Otherwise a restart
could spend the same authorization twice.

## Check authority where the action takes effect

An observation can explain why work is due. A [proposal](../llm-dlc/specification.md#local-commit-writer)
can describe exactly what to change. Neither grants permission to change it.
The owner of the affected state must check the selected inputs and current authority together.
A worker can lose ownership while computing an answer. Accepting that late answer without
checking its generation can overwrite a successor’s decision even when both results are valid.

## Identify the evidence before interpreting it

A path can change contents. Identical bytes can appear in several attempts.
Pin the inputs and the occurrence that connects them to an outcome.
Order matters when two classpath entries supply the same class, or when a worker sees only a prefix of a journal.
A missing link in the [run history](../loops/README.md#review-a-run) leaves attribution open.
It cannot establish that no work happened.

[Commit reports](../engine/cli/README.md#pin-and-replay-a-commit-report) pin each journal independently.
A shared request can arrive before the tool start that explains it. Substituting the latest contents of one
source during replay could turn a pending observation into a confirmed call, or revive a withdrawn assertion.
Check the recorded boundaries and current withdrawals before reproducing an answer.

A [trimmed proof export](../jobs/storage.md#moving-trimmed-folders) records where its files belonged.
A copy changes directory identities. Only a verified volume switch can bind that original record to
the new directory. Trusting a path alone could restore files into a different attempt.
The note names the exact source even across a replacement of unpublished history. Published history and
verified daily backups provide off-machine recovery. An operator can separately accept
[recovery on the proof volume](../jobs/storage.md#recover-an-unlanded-source-locally) for unpublished work.
That copy must restore the exact source in isolation before trimming. It omits ancestor history and stays
outside all transfer paths. Otherwise private history could travel with a job, or a missing local object
could go unnoticed until restore. Losing the volume can lose both the export and its local recovery copy.

## A result answers the question that was checked

State the claim, domain, observations and independent controls before judging an answer.
A passing process can run no tests. A checker can establish a property of the wrong harness.
[Qualification](../examples/tools/targets/qualification.py) connects the evidence back to the registered question.
Keep the bounds, assumptions and unresolved cases with the verdict. A single JVM history can disprove
a universal claim. A successful history alone establishes only that observation.

## Custody and disclosure are separate decisions

Retain the [original evidence](../llm-dlc/specification.md#original-outputs) so a result can be audited.
Permission to keep it or inspect a derived fact says nothing about who may read the original.
A public view has its own selection and disclosure rules. In the
[protected rehearsal](../llm-dlc/publication-guard.md), private work can continue while public delivery
is paused. Falling back to the private line would expose precisely the records the selection withheld.

An [unpublished replacement](../llm-dlc/specification.md#isolate-a-kept-collection-before-a-checkpoint)
keeps the original receipts locally and records which revisions took their place. A clean merge
tree can still expose a private parent. Check ancestry at admission and keep the barrier in force
across restarts, including for tools too old to recognize the replacement.
