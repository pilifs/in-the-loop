# OpenCode and Pi offline command results (oco-4)

The worker can finish a turn after a command fails. It still needs the
client's final reply and settlement before another prompt can use the
session. Calls in one model message keep separate results and share the
step's token counts. The [offline profile](../../build/orchestration/clients/README.md)
stays outside queue dispatch.

Pi repeats the conversation on its JSON-mode `agent_end` line.
The [stream reader](../../engine/cli/src/events/stream.rs) accepts up to
8 MiB on that line, including its ending. Other lines keep 2 MiB and the
whole stream keeps 32 MiB. The tests cover both sides of the limit and
the limit itself.

## Combining the two changes

The merge joins the reviewed worker `100ba3add669` and the line at
`60532d27d239`, including SHA's `26a3d5be5da4`. In the
[worker](../../build/orchestration/clients/managed_worker.py), a confirmed result
can still show progress when optional transcript capture has a gap.
Only the results read back from the verified transcript count toward
[linking the tools to the attempt](../../build/orchestration/clients/offline_transcript.py).
A missing or reassigned call cannot establish that link.

Each scripted client ran these three prompts in one temporary session
with an in-memory event recorder. The check matched each finish to its
start and checked the submitted stream against the saved turn.

| Fixed inspections | Results per client in call order | Worker checkpoints submitted per client |
|---|---|---|
| `ok,fail` | Completed, failed | 1 |
| `ok+fail` | Completed, failed | 0 |
| `ok,ok+ok` | Completed, completed, completed | 0 |

The observer requires one running checkpoint per tool. Calls grouped in
one message can share a checkpoint, so those turns supply no job or commit
link. A cancelled command also remains outside this check. The
[checkpoint tests](../tools/test_offline_transcript.py) cover missing
capture, changed delivery, mismatched results and reuse of an older chain.
The [client tests](../tools/test_client_continuity.py) cover calls whose
arguments are still arriving and cancellation before a command starts.

These checks used made-up inputs. Live use and automatic publication
remain off. The earlier [release checks](../../build/orchestration/clients/README.md#checks-with-the-pinned-releases)
on `1bbab8a0442f` document the previous behavior.
