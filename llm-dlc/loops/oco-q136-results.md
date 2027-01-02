# First launch

The [recovery guards](../tools/test_managed_worker.py) use invented prompts and a disposable
store for each client and interruption. They exercise [admission and reconciliation](../../build/orchestration/clients/managed_worker.py)
through the adapter. The earlier [withdrawal tests](../tools/test_offline_transcript.py) cover
an existing session with a previous binding. A first launch has no such binding.

| Point of interruption | Pi permissions / sends | OpenCode permissions / sends | Recovery for both |
|---|---:|---:|---|
| Store moved, both original links intact | 0 / 0 | 0 / 0 | Only the matching preflight clears as unstarted. An explicit fresh launch is possible. |
| Both links gone, before permission | 0 / 0 | 0 / 0 | Pending. No second launch. |
| Prompt at the transport, no receipt | 1 / 1 | 1 / 1 | Pending. No second launch. |
| Exact completion, final acknowledgement lost | 1 / 1 | 1 / 1 | Ready. Only the first reconciliation reports recovery. |

The host writes to a temporary file in place of the child pipe. The fixture inspects the two
links at the permission write. It passes the actual control bytes to the [managed worker](../../build/orchestration/clients/trials/harness_trial.py)
and checks its prepared response against the one given to the host. A send is a call to the
simulated Pi RPC or OpenCode HTTP transport. The fixture supplies terminal evidence for the last
case. No client, service or network is involved. The test skips flush latency and cannot establish
power-loss durability or the behavior of a real client.

## Controls

At `036075e72624`, seven existing quick checks covered the move, ownership, retry,
interrupted undo, stale preflights and later withdrawal separately. All seven still passed
under each of the following changes made one at a time in memory. The new checks passed on
the original code and detected each change for both clients.

- Move removal of both proof links to immediately after permission, or leave both links in place.
  The first change leaves the same final directory as the correct order.
- Treat two absent links as sufficient proof to discard the pending attempt and allow a fresh launch.
- Read the worker control line without requiring permission.
- Accept an unrelated reservation, a different checkpoint, a stale attempt or a different prompt.
  For the last two controls the receipt matches the bytes of the altered private checkpoint.

The bounded experiment used temporary state and the quick selection only. The zero sends known
to the fixture after both links disappear cannot justify a retry from the files on disk.
