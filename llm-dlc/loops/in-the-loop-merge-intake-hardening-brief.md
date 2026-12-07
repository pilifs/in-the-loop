---
queue.kind: product
queue.setup: none
---

# Hardening · Six merges discovered from three repositories

Run this check after its parent capability has landed: [`in-the-loop-continuous-merged-pr-verification`][continuous] (continuous merged-PR verification). Give the collector three repository windows and see whether it discovers, assesses and follows through on every merge. The most informative result is whether the **second PR** can use what the first left behind.

Split by the user (2026-12-07), and named as a hardening brief, from `in-the-loop-storage-and-merge-intake-fast-follow.md`. Its other half, the three storage replays, is `in-the-loop-storage-hardening-brief.md` and runs after the storage brief.

| Run | Entry point | Ownership |
| --- | --- | --- |
| After continuous merged-PR verification | Enroll each repository once in an isolated historical replay. Give the collector the windows below. | Keep normal intake, assessment and Fable case forks with parent affinity. Use the queued Fable high configuration for the parent and the landed effort policy for admitted work. Keep review rounds uncapped. |

The parent brief ran on Fable high, `2dca147d`. Record the actual product revision used for this run. The proof comparisons below have their own upstream pins. [Continuous verification brief][continuous] · [Proof Workflow][workflow]

## Six merges discovered from three repositories

Use read-only upstream access and isolated replay cursors. These are complete historical intervals across **all** base branches, with inclusive starts and exclusive ends. Each linked upstream census returned exactly two merged PRs. Supply the collector only the repository and time interval. Use the expected PRs below to audit its output afterward. This is a disclosed retrospective, repeatable without waiting for six new upstream merges.

| Repository | UTC replay interval | Expected merge order and base |
| --- | --- | --- |
| [FasterXML/jackson-core][jackson-census] | Oct 14, 2026, 02:00:00 → 02:16:00 | #1772 at 02:01:32, then #1769 at 02:15:02 · `3.x` |
| [apache/commons-text][text-census] | Sep 3, 2026, 00:00 → Sep 5, 00:00 | #770 on Sep 3 at 11:22:57, then #768 on Sep 4 at 13:49:28 · `master` |
| [stleary/JSON-java][json-census] | Sep 23, 2026, 00:00 → Oct 1, 00:00 | #1078 on Sep 23 at 17:09:16, then #1083 on Sep 30 at 13:09:18 · `master` |

For each repository, end the first poll just after its first merge. Persist its cursor, restart the collector, then extend through the end of the window with inclusive overlap. Replay the full interval once more. Reconcile identities against an independent upstream inventory using the PR's merge time. Verify that each PR has one durable case and that re-observing it starts zero additional proof jobs. Record retries under the original case. JSON-java #1075 closed without merging inside its window and should generate zero merge cases.

### Expected callers and preservation controls

Each row gives one bounded question the planner should be able to recognize. Check parent and landed bytecode through the smallest applicable public caller. Capture the original JVM observation and attempt the routine formal route on the eligible obligation. Record other changed behavior in the normal coverage report.

| PR | Changed behavior to check | Preservation control |
| --- | --- | --- |
| [Jackson Core #1772](https://github.com/FasterXML/jackson-core/pull/1772) | On a fresh `ByteArrayBuilder`, write a two-byte array with offset 0 and length −1. The parent returns normally. The fix throws `IndexOutOfBoundsException`. Observe the builder's size afterward, expecting zero on both. [Pinned change][d1772] | Write slice `(1,1)` of `[0x11,0x22]`. Read back exactly `[0x22]` on both. |
| [Jackson Core #1769](https://github.com/FasterXML/jackson-core/pull/1769) | On a `MergedStream` with buffered `ABC` and an empty underlying stream, observe the results of `read()`, `skip(-1)`, `read()` in order. Expect `[65,-1,65]` on the parent and `[65,0,66]` on the fix. [Pinned change][d1769] | Substitute `skip(0)` and expect `[65,0,66]` on both. Identify the PR's distinct empty-buffer and bootstrapper work in coverage. |
| [Commons Text #770](https://github.com/apache/commons-text/pull/770) | Use the unlimited `DamerauLevenshteinDistance` on single-character inputs. Equal `é` values must have distance 0. The parent compares boxed references and can return 1. Pin the JDK and check the witness. If boxing hides it, use the public `SimilarityInput` overload with two distinct equal values and label that caller explicitly. [Pinned change][d770] | ASCII `a/a` has distance 0 and `a/b` has distance 1 on both. |
| [Commons Text #768](https://github.com/apache/commons-text/pull/768) | Use the upstream recording `StringMatcher` for `c`. Invoke the `CharSequence` overload on `abcdef` at index 2 in window `[1,5)`. The parent forwards `(5,5)` and returns 0. The fix forwards `(1,5)` and returns 1. [Pinned change][d768] | The direct `char[]` overload sees `(1,5)` and returns 1 on both. |
| [JSON-java #1078](https://github.com/stleary/JSON-java/pull/1078) | Give a `JSONObject` keys `~1` and `/` with distinct values. Query `/~01`. The parent selects the slash key after a second unescape. The fix selects the literal `~1` key. [Pinned change][d1078] | Query `/~1` and expect the slash key on both. |
| [JSON-java #1083](https://github.com/stleary/JSON-java/pull/1083) | Build a `JSONPointer` by appending the single token `/`. Observe `toURIFragment()`. The parent returns `#/%2F` and the fix returns `#/%7E1`. [Pinned change][d1083] | Appending the ordinary token `a` yields `#/a` on both. |

For Jackson and JSON-java, the first landed commit **is** the second PR's first parent. Check whether the second case actually reuses that side's prepared artifact when the build inputs match. For Commons Text, intervening commits give #768 a different parent from #770's fix. Verify that the runner resolves the actual second parent and qualifies any reuse against it. For all three pairs, record which artifact was reused or rebuilt and why. Compare the second preparation's work with the first using the runner's existing cost records.

## Stopping point

Publish one short report.

- **Intake passes at 6/6 merged PRs discovered, pinned, assessed and accounted for**, two per repository, with zero omissions, extra cases or duplicate dispatches after restart. Link each case to its assessment, effort, parent/landed pins, and evidence or first precise blocker.
- **Report formal yield independently.** Aim for a fresh fix-side formal result in each repository. Give the actual counts of PRs with a qualified proof out of six, and of established, refuted, finite-JVM-only and open obligations by revision. Separate newly executed work from reused evidence, and first-pass outcomes from repairs. Keep a missing proof or failed machinery check visible in the final tally.

[continuous]: https://github.com/pilifs/in-the-loop/blob/574ba9cd8bbb89b4d755ab51246877a35a29daeb/llm-dlc/loops/in-the-loop-continuous-merged-pr-verification-brief.md
[workflow]: https://github.com/pilifs/in-the-loop/blob/574ba9cd8bbb89b4d755ab51246877a35a29daeb/llm-dlc/project-proof.md
[jackson-census]: https://github.com/FasterXML/jackson-core/pulls?q=is%3Apr+is%3Amerged+merged%3A2026-10-14T02%3A00%3A00Z..2026-10-14T02%3A15%3A59Z
[text-census]: https://github.com/apache/commons-text/pulls?q=is%3Apr+is%3Amerged+merged%3A2026-09-03..2026-09-04
[json-census]: https://github.com/stleary/JSON-java/pulls?q=is%3Apr+is%3Amerged+merged%3A2026-09-23..2026-09-30
[d1772]: https://github.com/FasterXML/jackson-core/compare/8059e7453b3bb578ac48d3ea7e20d786fce2294e...7dafcba852a8d331cb9dc51dd644a05189fb06da
[d1769]: https://github.com/FasterXML/jackson-core/compare/7dafcba852a8d331cb9dc51dd644a05189fb06da...db41da2847bb84169e9f9f35562ccc8eec4de386
[d770]: https://github.com/apache/commons-text/compare/52c1e545be7c0c0fad766e4133a055706f4a222d...14657580972a27e504d08c1057699aaa31e0e6bc
[d768]: https://github.com/apache/commons-text/compare/a6cbba814422a06a0366468b2346f52aaacf8f3d...81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81
[d1078]: https://github.com/stleary/JSON-java/compare/4f822e02928307e8388699f43c9579a510baea32...b55c69e65034e0531f643ae5670d645b15a1f721
[d1083]: https://github.com/stleary/JSON-java/compare/b55c69e65034e0531f643ae5670d645b15a1f721...18e8ef6e610108be1558bfbfa148744d00d88f25
