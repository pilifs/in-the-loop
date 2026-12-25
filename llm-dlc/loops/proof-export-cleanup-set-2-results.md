# Proof export cleanup on the current line

25 December 2026 · Round set-2

Both cleanup revisions needed the same place in the [architecture guide](../../docs/architecture.md#identify-the-evidence-before-interpreting-it)
as the new evidence rules. The merged guide keeps the rules for Git observations, worker streams and
recoverable exports together. The line used for both merges was `60532d27d239`, including `26a3d5be5da4`.

| Order | Reviewed input | Result |
|---|---|---|
| 1 | `2100c82645a9` | `b120ba4476b9` brings in [automatic cleanup](../../jobs/storage.md#automatic-cleanup) and the checks for published or backed-up sources. |
| 2 | `f34f00a08cdd` | The merge containing this page adds [local recovery](../../jobs/storage.md#recover-an-unlanded-source-locally) on top of the first merge. |

The first merge preserved the reviewed changes in 35 paths. The second preserved all 14 changes
relative to the first. These comparisons exclude generated session files, the script inventory and
this page. The regenerated inventory matched all 440 tracked scripts. Quick checks against the
line for the first merge passed 1,668 tests and 200 replays. The integrated slow run remains open.

Keep the two landings in order during a run-loop pause. Both leave cleanup switched off.
Enabling cleanup is a separate operator decision. The local option can recover an exact export
without its original repository. Losing the proof volume can lose the local bundle and export together.
