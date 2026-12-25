# Offline role checks for OpenCode and Pi (oco-6)

## Interrupted delivery

At `a5d39b7421d7` the [earlier recovery tests](oco-5-results.md#checks-added-during-review)
called `withdraw` directly. They could pass even if the managed worker
never withdrew an unsent request. The [new unit test](../tools/test_managed_worker.py)
invokes [the managed trial](../../factory/harness_trial.py) and both client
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
No run has shown a retry that succeeds or a reply cut by the output limit.
Both rest on the client's source and the simulation.
