# One synchronous cancellation on the Transfer-20 first parents

The parent connected after `cancel()` returned. It never emitted the expected upstream disconnect in this history. The two subsequent subscriptions returned and were disposed without another upstream callback. This refutes the parent prediction. The fix avoided that initial connection, then connected and disconnected once per ordinary cycle. With early cancellation omitted, both sides balanced both cycles. The [event log](runs/20261213-144200-backlog-13-retained-4440-21241692/observations.json) covers a single actor through the last disposal.

The [P18 attribution](../../../../../../../experiments/java-pr-proof-transfer-20/directed-patch-attribution.json) supplies the submitted head omitted from the original comparison metadata. The measured pair is unchanged. [Aggregate patch intake](../../../unresolved/review.md) remains unresolved. No concurrent schedule, stress run or transition correspondence was measured.

## Archive check

Both JDK 25.0.5+8-LTS paths use the resolution JAR first, followed by reactive-streams and jspecify. For each [retained JAR](retained.json), every ZIP entry name and SHA-256 matches the [repeat inventory](handoff.json) except `META-INF/MANIFEST.MF`. The [two digest pairs](runs/20261213-144200-backlog-13-retained-4440-21241692/fresh-builds.json) can be reproduced by changing only the 13 occurrences of the UTC build minute in each resolution manifest. Keep the original CRLF continuation breaks, including those within a date.

| Side | Resolution minute | Replacement yielding the repeat digest |
| --- | --- | --- |
| Parent | 202612050009 | 202612050012 |
| Fix | 202612050008 | 202612050011 |

Both replacement times fall inside the repeat build. The launcher checked the loaded `FluxRefCount` and `FluxPublish` against the pinned classes in each history. The resulting comparison concerns these providers and the [exact caller](public/caller/PublicCaller.java).
