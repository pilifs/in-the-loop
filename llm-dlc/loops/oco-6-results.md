# Offline role checks for OpenCode and Pi (oco-6)

## Interrupted delivery

At `a5d39b7421d7` the [earlier recovery tests](oco-5-results.md#checks-added-during-review)
called `withdraw` directly. They could pass even if the managed worker
never withdrew an unsent request. The [new unit test](../tools/test_managed_worker.py)
invokes [the managed trial](../../build/orchestration/clients/trials/harness_trial.py) and both client
transports with a temporary binding and no client process.

A bounded experiment changed the condition in memory and reran the test.

| When the worker withdrew its intent | Result |
|---|---|
| Never | Failed. A stop inside the intent write left changed bytes on disk. |
| Always | Failed. An interruption during send omitted the cancellation request. |
| Only before sending | Passed. An unsent request restored the original bytes. A request that might have gone out stayed pending. |

This check covers a later request in an existing session. A first launch
has no earlier binding to restore.

## Replies that OpenCode continues by itself

OpenCode 2.6.7 does not end a turn at an empty reply or at one cut by the
output limit. It adds a message of its own with a fixed text and asks the
model again, at most twice. If a provider error passes, the client starts
the same step over, or a new one if output had already arrived. Then the
failed step stays in the history. The reader refused the added message, so
the session stayed blocked, and it reported the turn with the failed step
as an error.

Simulated conversations now follow the client's source here.

| Version | Conversations | Wrong |
|---|---|---|
| `21dd5d068e91` | 80 | 76 |
| `821bcc8c6522` | 1,740 | 0 |

Eleven counter-checks stay blocked, among them an added message with any
other text. The client also gets five seconds instead of about one to confirm
a stop, and the host waits ten before it ends the sandbox. Without the
confirmation a session stays blocked, so waiting is the cheaper mistake.

## One run with each real client

OpenCode 2.6.7 and Pi 1.11.0 each ran six prompts in one session on
`821bcc8c6522`, with a scripted model, no network and no sign-in.

| Prompt | OpenCode | Pi |
|---|---|---|
| Stopped with two commands running | Cancelled, confirmed in 0.5 s | Cancelled, confirmed in 0.2 s |
| Normal | Settled | Settled |
| Only empty replies | Failed after three replies | Failed after one reply |
| Normal | Settled | Settled |
| Provider error | Failed, HTTP 529 retried, then 400 | Failed at HTTP 529 |
| Normal | Settled | Settled |

ITL recorded 23 new events per client and none on a repeated import. The
outcomes, command results and token counts agree with the clients' own
records in the reports for [OpenCode](../../verification/experiments/harness-continuity/opencode-worker-821bcc8c6522.json)
and [Pi](../../verification/experiments/harness-continuity/pi-worker-821bcc8c6522.json).
Neither release trial showed a retry that succeeds or a reply cut by the
output limit. Both rest on the client's source and the simulation.

## Queue roles with the scripted clients

At `a5d39b7421d7` neither client could show a closing answer to
[`turn_end`](../../build/orchestration/runs/session_costs.py) after a successful
inspection. The stream opened a tool call and omitted its result. The worker
now closes each call by ID before the answer, without copying command output.
The transcript also lacked a count for handover. A turn total would include
earlier calls and could trigger an unnecessary compaction.

The [role exercise](../../build/orchestration/clients/README.md#exercise-the-four-queue-roles-offline)
passed in both directions. All eight cases stopped during a command, stayed
at the same queue step and answered after an explicit continuation on the
same thread. Both entries ended held. The numbers below are tokens in the
last call of each role.

| Client | Setup | Domain, second cycle | Persistent review | Final |
|---|---|---|---|---|
| OpenCode | 2,106 after an empty reply | 2,104 | 2,106 after a cut reply | 2,104 |
| Pi | 2,104 | 2,104 | 2,104 | 2,104 |

Each domain recovered from a transient provider error in cycle one. Pi
retained the failed call. OpenCode retried the same step before output,
so only its replacement counted. The exercise checked the recorded steps
and compared each attempt's usage, tool result and exported checkpoint
against private replay. The 2,000-token threshold triggered a compaction
in each domain and previous review. The next prompt saw the summary.

### When a turn stops

The [failure tests](../tools/test_offline_transcript.py) check the client
readers and the closing result. The exercise injects a timeout in each
previous review and a stop in every role. The last column follows the
[feature loop](../tools/feature-loop.sh) for a cycle without a commit.
No terminal error completes the phase.

| Cause | OpenCode | Pi | Next action |
|---|---|---|---|
| Sign-in required | `error_authentication` | `error_authentication` | Stop for a person to restore access. |
| Quota exhausted | `error_quota` | `error_quota` | Stop and wait for capacity. |
| Provider still failing | `error_provider` | `error_provider` | Stop for inspection after the client's own retries end. |
| Cut or empty answer | `error_no_result` after up to two follow-ups | `error_no_result` on the first one | Stop and inspect the response limit or provider. |
| Timeout | `error_timeout` | `error_timeout` | Check the worker's last checkpoint before continuing. |
| Operator stop | `error_cancelled` | `error_cancelled` | Wait for an explicit decision to continue. |

For each confirmed end the next prompt used the same session. Missing proof
leaves it blocked. A failed turn gives no usable context count. Immediately
after a confirmed compaction the size is also unknown, but the compaction
marker prevents another one. The [role controls](../tools/test_harness_roles.py)
reject unknown handover size without that marker, changed checkpoints,
stale review ranges and a second final start.

### Where the evidence stops

The exercise uses a fixed inspection and a disposable workspace. Controller
starts, revision ranges and the actions between roles are simulated. No real
setup, job, commit, landing, subscription or live dispatch was exercised.
The release checks also leave `workspace-write`, worker `reconcile` and a
stop during compaction open. No run-loop pause or change to queue settings
is needed.
