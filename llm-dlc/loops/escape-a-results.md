# Escape A · What remains after handoff

Starting line `224688f36c1a`. The [read-only view](../regressions/README.md#reconcile-at-handoff)
in `25fd3134a1ca` separates the test, its recorded demonstration, its execution and any
outstanding operational check. It uses the existing six-field report. The handoff reads
changed record IDs directly from the diff even if a note says there were no escapes.

## What landed

The [review chronology](itl-test-strategy-3-results.md#review-at-handoff) dates the handoff
of `bd31aa2dbf29` at 22:17:49 UTC on 25 December. Four failures were confirmed at 22:18:39.
The submitted revision is the first documented failing head for these four records.
Two earlier comments remain in the review. Each named guard failed on the submitted code
and passed on the correction. The four fixes are visible in the diff to its child `5b8648b53aef`.

The first-parent line at `7a96ed529d65` did not contain `bd31aa2dbf29`. The 22:51:07 merge
`79e1e17e22ac` brought in the correction with the faulty head as its ancestor. The faulty
version had not landed at detection. The corrected merge supplies no integrated faulty revision.

| Record | Distinct check in the correction | Quick receipt at `25fd3134a1ca` |
|---|---|---|
| [Rust source](../regressions/esc-2369c343bcf84921a16a46c36e3ac221.json) | Find each real attribute before the declaration even when its text occurs in a string. Reject a changed ID. | Left out |
| [Metadata](../regressions/esc-2900aca33e374ebea38717eab081288b.json) | Diagnose a null reason before stripping it. Accept a complete demonstration. | Matched |
| [Retry](../regressions/esc-298578a76ffb41e1a799a7988159e74d.json) | Check the retry outcome. Two failures cannot count as recovery. | Matched |
| [Profile](../regressions/esc-e5304c40406e4de3a1921b693261706b.json) | Check the actual profile. A tool run covers a pending proof and excludes ordinary proofs. | Matched |

Run `d6e1c630d0e54ca9a7e5e17a27b12ce9` passed 1,814 quick tests and 210 saved cases.
Each status above comes from a separate guard query. AXE will check the Rust source test
when an authorized run includes it. No slower test or new job was started.

## The first shared failure

AXE owns [one follow-up](../regressions/esc-7cceeef719564c5ea95658e00ab147fd.json).
The quick check on `cfb8c9d3baa9` encountered six missing markers. The reader had arrived
with the earlier guard work. The repair `56c7d3c49315` added one marker in the power-cut
tests, four in the dispatch tests and one in the capture tests. [Another report](dlc-26-37-results.md)
describes the same interruption. A second copy of a repair needs no second defect ID.

## Later observations

After `21dd5d068e91`, `248865874476` added six more missing markers. After `abc61ca0d22f`,
`918728a6740b` added one in the Pairs store tests. These local repairs left the same integration
gap open. No evidence shows an intervening fix of the combined check.

## Disposable combination

An isolated Git fixture used seven invented records across four files. One parent accepted the
records using the capture reader at `7a96ed529d65`. The parent with the newer validator had
no records and also passed. Git merged them without a textual conflict. On the merged files
`guard_links.validate` saw a change only to the reader and reported four inconsistent files.
With six markers it resolved six links and reported one file. With all seven it passed.
The fixture tested current links with no parent-history lookup. The [unit control](../../lib/tools/test_escapes.py)
also removes one marker and restores it with a second guard unchanged.

The isolated check took 0.377 s under `lib/tools/experiment.py` with 60 seconds, 1 GiB and
no swap. The seven cases model the first six and the last one. No live records, writer
requests or queue entries were inputs.

## Proposal for the writer owner

In [`land_candidate`](../../factory/landing/writer_workspace.py), the dry-run branch calls
`_rehearse` after the candidate has been formed. At that point the immutable candidate tree
and the paths from `old` are known. Before returning a planned preview, read that exact tree
into a disposable directory and run the trusted guard reader's `guard_links.validate` there
with those paths. Supply a read-only view of both parents for replacement checks. Without
parent history report that part as unknown. Never import or run the candidate's test code.
Discard the advisory on a stale preview. Return affected IDs and selectors for one owner to
reconcile. This proposal adds no admission veto and this round changes no writer code.

## Landing preview

On 26 December the approved follow-up added the [advisory](../specification.md#local-commit-writer) to the planned
preview. On `a9502fa5cfe7`, [the disposable tests](../tools/test_guard_preview.py) failed
because the reply had no `guardAdvice` (run `2eb235e2d82e4791bba6f606489461e9`).
The corrected preview reports seven missing markers, then one, then none as the markers
are restored. It also identifies a guard removed only relative to the second parent. Reopening
an owned gap clears the replacement warning. The preview stays planned in every case.
The fixture includes code that would leave a file if it ran. The file stays absent.

At `9a5dea028fe7`, the guard query for run `769b0330013041358abd6c38ef2fde1f` confirmed
both the combined-tree fixture and the underlying reader control. A stale preview discarded
the first result and an unavailable reader left the second preview planned. On a separate
synthetic tree with 3,271 files and 35 linked guards, one run took 1.53 seconds and identified
the single missing marker. The larger fixture used repeated filler blobs. No real landing
or production preview was part of the check.

## Preview review

The reviewer reported two independent faults in submitted revision `e0a2f5cd9f15` before
landing. It was outside the line at `35a039f0d151`. The two new controls failed on the
submitted implementation in run `d4a14c58544c4493ac9065a2c6151350` and passed after the
repairs in `215e9d5697c541e295fbfd884063da63`. Both checks used disposable fixtures.
Run `2e67b3d1426647ae8f72f67d7afbc929` on `e1675d0f340b` confirmed both exact guards
and the original combined-tree check. The preview remains advisory.

### Packed objects

The [packed-object control](../regressions/esc-5196154dd89346429300f361a72c796f.json)
scaled the Git child's address space to 96 MiB. The same tree was clean as loose objects
but became unknown after packing more than 104 MiB. Bounding the mapping window to 16 MiB,
the pack cache to 64 MiB and the delta cache to 32 MiB restored the identical clean answer.
The reader keeps its 512 MiB limit and appends the settings only inside the isolated process.

### Disk scratch

The [temporary directory control](../regressions/esc-b767c1ac7cb84d20b450e7cd94de767c.json)
substituted a disk folder for the system default. The old preview used that default both
when the shell supplied no temporary directory and when it supplied `/tmp`. The corrected
preview uses the writer's cache in both cases, honors an explicit disk directory and removes
the projection even when the reader fails to start.

## This round's handoff

The reviewer found three independent faults after the 01:38 UTC handoff of
`6f2020275dee` on 26 December. The submitted revision was outside the writer line at
`aebdf3fccce1` when they were reported. All three observations were recorded before
correction. The isolated controls below ran under the experiment limits. Run
`8d14672e03294f848c68cae4aabf5af2` on `aeb63ff2f62f` passed 1,813 quick tests and
211 saved cases. Each of these three records matched an exact guard in that receipt.

### Later correction

The [landing-date check](../regressions/esc-d5d46656954e4cd2b60c61a3ca3f258d.json)
accepted the correction, a merge containing it and a first failure equal to the correction.
A temporary Git history contained the original fault and two separate merges, one of
the fault and one of its correction. The submitted reader answered yes for all three bad
inputs and for the actual faulty landing. The revised reader leaves the three bad inputs
unknown and retains yes for the control. An unavailable ancestry check also leaves it unknown.

### Empty fragment

The [reference check](../regressions/esc-5abb12dee55e42beb32f153f2d68ac4b.json) accepted
`proof.md#` as a whole page. On the submitted code this cleared proof and confirmation
and supported a landing claim. The corrected reader keeps both obligations and leaves the
landing unknown. A reference to the page alone or to a current heading still works.

### Missing link

The [missing-link case](../regressions/esc-2c60a0a8b44a48a3b9e51688cbf40633.json)
retains a demonstration after the corresponding source link disappears.
`replay.py run escape-review --code 6f2020275dee` omitted the selector and its proof
obligation in `made-up/missing-link`. The corrected rule keeps both. The first guard in
`made-up/partial` still has both facts and remains clear on both revisions.
