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
model again, at most twice. A passing provider error leaves the failed step
in the history and a new one follows. The reader took each of these for the
end of the turn or refused the added message, so the session stayed blocked.

Simulated conversations now follow the client's source here.

| Version | Conversations | Wrong |
|---|---|---|
| `21dd5d068e91` | 80 | 76 |
| This change | 1,300 | 0 |

Eleven counter-checks stay blocked, among them an added message with any
other text. The client also gets five seconds instead of about one to confirm
a stop, and the host waits ten before it ends the sandbox. Without the
confirmation a session stays blocked, so waiting is the cheaper mistake.
