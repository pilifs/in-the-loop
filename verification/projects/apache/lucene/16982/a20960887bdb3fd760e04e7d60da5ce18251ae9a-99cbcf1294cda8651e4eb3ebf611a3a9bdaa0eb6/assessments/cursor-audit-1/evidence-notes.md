# Lucene #16982 cursor audit

On parent `a20960887bdb` and landed `99cbcf1294cd`, Lucene’s default bulk scorer resumed from its saved candidate across all 3,840 registered two-window histories on each revision. The patch changed five lines of Javadoc. The original source review recorded zero changed executable methods and admitted zero proof jobs. [Source disposition](../routing-1/review.md) · [Pinned Java blobs](routing.json)

| Caller history | Histories per revision | Readback |
|---|---:|---|
| Adjacent windows | 2,560 | The cursor before the second call equals the cursor after the first. Each window collects exactly its accepted candidates. |
| Windows separated by a gap | 1,280 | The second call skips candidates in the gap and preserves the order of the remaining hits. |
| Sparse example from the adjacent set | 1 shown separately | The first call collects 0 and stops at 2. The second begins at 2, filters it out, collects 3 and reaches the end. |
| Independent control | 1 | Direct iteration and one unfiltered window each yield documents 1 and 3. |

The two exhaustive sets cross every candidate mask and every acceptance mask on document IDs 0–3 with every corresponding pair of nonempty windows. For each call the observer records the supplied iterator before scoring, collected document IDs in order, the scorer’s return and the iterator afterward. Each receiver requests exactly one scorer. The Python oracle derives the expected file digests from integer sets. [Independent oracle](oracle.py) · [Original JVM observations](runs/20261203-021609-pr-lucene-16982-da3f-review-eec2b6a6/observations.json)

The public contract allows a lower bound on the next match. The exact continuations above apply to `ScorerSupplier.bulkScorer()` over `ConstantScoreScorer` and `BitSetIterator` in `COMPLETE` mode. The job used the prepared parent and landed core JARs on Temurin 25.0.5+8-LTS. Other scorers, two-phase and competitive iteration, larger document spaces and internal work between observations remain open. [Runtime and provider identities](runs/20261203-021609-pr-lucene-16982-da3f-review-eec2b6a6/runtime.json) · [Registered bounds](plan.json)
