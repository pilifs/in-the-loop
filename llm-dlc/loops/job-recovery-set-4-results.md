# Recovering interrupted jobs

26 December 2026 · set-4 · Reference revision `224688f36c1a`

## Which cases count

The [28 November review](in-the-loop-generic-jobs-pipeline-brief-results.md#the-review-of-2026-11-28-what-three-fresh-readers-found)
identified all five cases during development. The C2 and C4 corrections at `907dc22cc3d1`
preceded integration at `8fccc17a87`. The C3, C7 and C5 corrections at `b211acef85bf`
followed it on the same day. No independent observation of those same failures after
handoff was established. Their correction dates alone cannot establish an escape.

| Case | Evidence and control |
|---|---|
| C2 | The [runner tests](../../verification/test_pipeline.py) retain the signal-order check added on 20 December at `5efa3d78e9`. A failed attempt write now also checks the real claim, resource charge, sampler, error record and capacity for a clean sibling. |
| C4 | The [keeper tests](../../factory/test_dark_jobs.py) connect a dead local claim to one replacement. A live owner, another host, an active runner and a staged receipt each prevent another start. The operational projection at `937877fe67fa` covers its own view. |
| C3 | The same fixture follows two attempts through a lost owner and an interrupted collect. A hook can be requested again. The receipt stays byte-identical and the correct owner still sees one pending collection until exactly those bytes are admitted. |
| C7 | The [workspace test](../../jobs/test_view.py) carries a readable staged result across two lock handovers. The replacement and its predecessor stay closed. The independent sibling gets one attempt. The original checkout collects once and the new runner then sees the recorded result. Passing replacements were addressed separately at `2b7a5d8f18`. |
| C5 | The job-file fixture retains one eligible row beside a non-object and an unavailable revision, each with a distinct reason. When the whole queue cannot be read, the keeper has no count. The wider field-type checks at `17f695e8ab` remain in place. |

The [synthetic keeper replay](../../replays/keeper/made-up-interrupted-collection.json) exercises
`dark_jobs.due`, the independent calculation. The [keeper](../../build/orchestration/queue/queue_keeping.py)
decides what to do. C3 and C4 check those decisions against explicit expectations and the
independent calculation. The [strategy](../regressions/strategies/job-recovery.json) separates
these checks from the filesystem effects. The [stop-reason guard](../regressions/esc-564b3b140dbf4032b4ef85a71d441736.json)
retains its original failure and successful control. The following two observations
pre-date the changes in this round and remain open.

## A reused process number

The first [observation](../regressions/esc-9f726b454c5541f1a2185a20a5ebab44.json) came from review
on the reference revision. A temporary queue held a single made-up job and a local
claim dated before an unrelated process started. Giving that claim the process's
number reproduced the state left by number reuse. No runner owned the claim.

| Owner indicated by the claim | Lifecycle view | Replacement runner |
|---|---|---|
| Exited local process, number unused | Queued | Removed the claim and completed the job |
| Other host, process absent locally | Running | Preserved the claim |
| Old local owner, number now in use by an unrelated process | Running | Preserved the stale claim and skipped the job |

The [view and stale claim cleanup](../../jobs/pipeline.py) both check whether the
process number is in use. Neither check establishes that the original owner is
still alive. The last job can therefore wait for an unrelated process to exit.
This was a simulation of number reuse. Its frequency on a live queue is unknown.
The production behavior remains unchanged.

## An unreadable staging directory

On the same reference revision, a [second observation](../regressions/esc-04167980bf0e4baeba4cc34a0bf9c079.json)
used two temporary workspaces and one shared runner lock. The first workspace held a
passed result awaiting collection. The second took the lock and asked which jobs were
eligible three times, with a fresh runner each time. It executed no steps.

| Access to the first results directory | Pointer after taking the lock | Eligible jobs |
|---|---|---|
| Readable | Kept | None |
| Temporarily denied | Dropped | The job whose result was staged |
| Readable again | Still absent | The same job |

The result remained intact in the first workspace. The [runner](../../jobs/pipeline.py)
gets different answers for a failed listing and an empty one, but both lose the pointer.
The next scan cannot discover the result again from the lock alone. A repair needs
to distinguish an unavailable workspace from a confirmed empty or retired one.
