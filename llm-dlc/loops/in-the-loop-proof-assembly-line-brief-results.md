# Proof assembly line

## Serial baseline

The starting revision was `3dc5400a0026`. Running the existing `brief_queue.cmd_next` against a private queue with three generation entries and its ordinary generated-brief placement produced the following start ticks. Only the phase work, commit and inbox were fixture operations. Generation took two ticks, setup three, and domain work five.

| Case | Generate | Setup | Proof | Report |
|---|---:|---:|---:|---:|
| A | 0 | 2 | 5 | 10 |
| B | 10 | 12 | 15 | 20 |
| C | 20 | 22 | 25 | 30 |

The three cases took 30 ticks of work and 30 ticks elapsed. One proof slot was idle for 15 ticks. These are logical ticks, with no assigned wall-clock duration.

Two reproducible collisions occurred before rollout. Two calls to ordinary job naming with the same second and title returned the same ID. Submitting row R01 of `jobs/fixtures/batch-49.json`, changing its step, then redelivering the original manifest moved its current job from `f52b983f` to `337890fb` and back to `f52b983f`. Each delivery ran in a temporary repository.
