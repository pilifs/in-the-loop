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
