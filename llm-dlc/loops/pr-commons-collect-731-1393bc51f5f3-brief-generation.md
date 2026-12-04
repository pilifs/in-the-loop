# Commons Collections #731 brief generation

| Input position | Case | State |
|---|---|---|
| 1 of 1 | `apache/commons-collections#731` | written · [Brief](pr-commons-collect-731-1393bc51f5f3-brief.md) · [Seven registered claims](../../verification/projects/apache/commons-collections/731/b76ec29cbf3b5659de244fe643b4875726a8fa49-b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb/plan.json) |

## Authoring checks · 2026-12-04

- Read the [URL list](../../verification/projects/apache/commons-collections/731/b76ec29cbf3b5659de244fe643b4875726a8fa49-b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb/pr-commons-collect-731-1393bc51f5f3-urls.md), [comparison record](../../verification/projects/apache/commons-collections/731/b76ec29cbf3b5659de244fe643b4875726a8fa49-b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb/comparison.json) and [PR](https://github.com/apache/commons-collections/pull/731). GitHub reports two submitted commits. The pinned comparison is one commit ahead, with the recorded before SHA as its sole parent. Compared the complete per-file PR and landing patches with `project_pr.file_changes`. Both patches match, including the value-hook change requested during review.
- Gave the same one-element ordered pins array to `brief_queue.py classify` and `earlier_work.py`. The [generation routing](pr-commons-collect-731-1393bc51f5f3-brief.routing.json) reproduces both frozen subjects and digest `5fae046eb1b83524218c521ece7e19f0833233c36a9c46bf0d6a4712116a197d`. The [lookup](pr-commons-collect-731-1393bc51f5f3-brief.earlier-work.json) found 15 evidence paths and zero fixture proposals. Its local mirror lacked both revision objects. The GitHub tree inventory supplies the complete difference.
- Read the mirrored landed implementation and parent test blobs. Applied the pinned implementation patch in reverse and the test patch forward to recover the opposite sides. All four resulting Git blob IDs match the routing inventory. The parent passes the transformer field to the iterable, while the landing passes the value hook. The original test class declares the Q7 control, and the landing adds both named Q6 methods with Jupiter annotations.
- Read the landed factory, list-view contract, decorator delegation and iterator insertion loop. For Q5 the outer scalar call reaches the inner `put`. The bulk call adds through `inner.get("k")`, which hands back the base’s live collection. This supports a prediction about composition. The key-plus-iterable overload documents adding every value without specifying how nested decorators forward the insertion.
- The root POM matches blob `a4e083138b1b14d1dab732f4cc1f4654dc7b0202` at both pins. It sets Java 8 source and target, binds the Maven `test-jar` goal and declares Jupiter test dependencies. The [setup request](../../verification/setups/pr-commons-collect-731-1393bc51f5f3/request.json) lists the parent and fix with no prepared tasks. These checks used source and record reads only.

## Open questions

The original main and attached JARs, their digests and classpaths, the JDK build, and all seven paired observations remain for setup and verification. Q5’s scalar comparison gives the operational meaning of composing the two decorators. Whether the project intends that equivalence for bulk insertion remains open.

## Final check

The single input has one case in input order. Each claim has a revision-specific prediction, an observable falsifier, a subject, role prerequisites and an independent control history. The earlier-work paths and the lookup’s exact results instruction are in the case. There are no fixture proposals to resolve. The plan and handoff readers recovered Q1–Q7 in brief order. All 19 local links in the brief and this record resolve. The changed-test selector found no applicable tests for the five files.

| Rule | Count |
|---|---:|
| Variation rows | 1 (Q2) |
| Variations that reverse order | 1 (Q2 reverses only Q1’s input list) |
| Orders left open | 0 |
| Observations needing more than a public call on the shipped map API | 2 (Q6 and Q7 need the packaged test JAR and an in-process consumer) |
| Remaining defect rows | 1 (Q5, nested value transformation) |
