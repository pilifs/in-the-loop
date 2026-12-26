# mat-7 · Continue full readings through appends

MAT and ma-r. Only invented data in isolated stores. The commands, permit and board format are unchanged.

## A report every second

The [full-read guard](../regressions/esc-6fda19d16b7d46c79d1c02404924b977.json) on
`35a039f0d1513e6d26db46ced324c98cc89ee30c` resumed at zero and saved the first three events again
after an append. On `316764268816c63ec941799df9f1d9eec24b8009` the same attempt started at 3,
saved through 5 and went on from there. The last attempt started at event 9 even though
only eight pair events had been saved. It published the new blocked handoff. The check
for a restored journal, a missing or changed anchor, damaged bytes or another reader remains.

In the [long history trial](pairs-provider-mat-q41-results.md#a-journal-that-keeps-growing)
progress depended on when a report arrived. This time the fixture began with 102,510 events
in 1,440 rounds, 12 still open. Each trial rebuilt the disposable store and kept the journal
growing. The follower used its normal ten-second limit. A report arrived every second for
up to 25 seconds, with two start times to exercise the gap between attempts.

| Reader | First report | Starting events | Saved event counts before publication | First board |
|---|---:|---:|---|---:|
| Base | 1 s | 102,510 | 69,226 | 9.44 s |
| Base | 0.55 s | 102,519 | 53,395 → 59,327 → 42,036 → 88,986 | None by 25 s |
| Revised | 0.55 s | 102,544 | 58,847 | 10.22 s |
| Revised | 1 s | 102,554 | 46,493 → 102,564 | 14.13 s |

In the second trial the second and third attempts both started at zero. Both revised
trials resumed every saved position. The first complete boards matched the CLI, the
journal pins at 102,553 and 102,567 and the expected seat states. In each case one more
report arrived after the selected position. All 116 and 159 earlier requests respectively
returned 503. The trials measure lost progress under different timing and load. They do
not establish a general speedup.

With the witness repair included on `e1c4b24e78b9cb6163c5a1a0dd3ddb72aa5504b5`, a final
0.55-second start on 102,568 events kept 29,178, 59,831 and 87,511 events. No partial
position had board fragments or a published version. The first 238 replies returned 503.
After 22.805 seconds version 1 matched the command and the journal at event 102,590,
including 22 reports. A 23rd had arrived after the selected position. Peak memory including
the harness was 381 MiB. The writer left one witness and no staging file.

## Interrupted witness

The [regression](../regressions/esc-49d1b8e54f1044bf81d1cc9809e574c0.json) covers an abrupt
stop before replacing `pairs-published`. The test left the staged bytes in place and
checked the directory after another publication. On `316764268816c63ec941799df9f1d9eec24b8009`
the file survived that publication. In a separate disposable process experiment,
three SIGKILLs immediately before rename left one, two and three files respectively.
All three remained after publishing version 2.

On `e1c4b24e78b9cb6163c5a1a0dd3ddb72aa5504b5` the same stops each left just one file. The next successful publication
left none. The old witness bytes survived each stop. Only the exclusive store writer
uses the reserved name. Generic temporary files from earlier versions
cannot be safely attributed and are left alone.

That revision checked mode, links and contents of the leftover before it discarded it. In
review a leftover with mode 644, as after a plain copy, or with 64 zero bytes, as a power
cut can leave, refused every later publication, and the page stayed unavailable. The
writer now discards whatever lies at the reserved name without reading it. The guard covers
both cases, partial retirement, links and an unrelated file, which stays untouched.
