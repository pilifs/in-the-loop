# Proof Workflow review

Audit the default bulk scorer’s cursor across adjacent and skipped document windows

[Previous assessment](../routing-1/review.md)

**Primary intent — the property holds on the parent and on the merge.** Only the default bulk scorer over a four-document bit-set iterator was audited. Other scorer implementations, two-phase and competitive iterators, larger ID spaces and internal work between observations remain open.

| Subject | Registered method |
|---|---|
| documentation | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `a20960887bdb`.** The original JVM observation was `{"return": "histories=2560", "files": {"windows.txt": "f1e601ae80560b26dd3ae2a546778754c0b792c7d9902bfafa43cc7dd49e7b61"}}`.

**Landed revision `99cbcf1294cd`.** The original JVM observation was `{"return": "histories=2560", "files": {"windows.txt": "f1e601ae80560b26dd3ae2a546778754c0b792c7d9902bfafa43cc7dd49e7b61"}}`.

[Landed comparison](https://github.com/apache/lucene/compare/a20960887bdb3fd760e04e7d60da5ce18251ae9a...99cbcf1294cda8651e4eb3ebf611a3a9bdaa0eb6) · [Submitted PR](https://github.com/apache/lucene/pull/16982) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · adjacent

The second call resumes at the first call’s cursor. Each call emits its accepted candidates in order and leaves the original iterator at its first remaining candidate or END. The supplier is called once.

Every subset of IDs 0–3 crossed with every accepted-doc mask and all 10 pairs of adjacent nonempty half-open windows in [0,4]. One receiver per history.

The numerical oracle enumerates candidates from the input bits and takes the intersection with each window and acceptance mask. Its next candidate depends only on the unfiltered set and the upper boundary.

Falsifier — A different collected list, restart, extra scorer request, changed cursor or continuation in any of the 2,560 row readbacks.

Independent control — control

- **parent** · finite original JVM · matched. {"return": "histories=2560", "files": {"windows.txt": "f1e601ae80560b26dd3ae2a546778754c0b792c7d9902bfafa43cc7dd49e7b61"}} [Evidence](runs/20261203-021609-pr-lucene-16982-da3f-review-eec2b6a6/observations.json)
- **fix** · finite original JVM · matched. {"return": "histories=2560", "files": {"windows.txt": "f1e601ae80560b26dd3ae2a546778754c0b792c7d9902bfafa43cc7dd49e7b61"}} [Evidence](runs/20261203-021609-pr-lucene-16982-da3f-review-eec2b6a6/observations.json)

### Variation · gap

The next call starts at the saved cursor and skips the gap. It collects exactly its accepted candidates and returns the next candidate after its window, or END.

The same 16 candidate sets and 16 acceptance masks crossed with all five pairs of nonempty disjoint windows with a positive gap inside [0,4].

The separate set oracle excludes the gap from both intervals. It computes the next position from the original candidate set.

Falsifier — Any gap candidate collected, lost match, different cursor or repeated supplier request in the 1,280 row readbacks.

Independent control — control

- **parent** · finite original JVM · matched. {"return": "histories=1280", "files": {"windows.txt": "a179da0391603ae795aba76053b4d529de53058810a4c8d4df67229807371924"}} [Evidence](runs/20261203-021609-pr-lucene-16982-da3f-review-eec2b6a6/observations.json)
- **fix** · finite original JVM · matched. {"return": "histories=1280", "files": {"windows.txt": "a179da0391603ae795aba76053b4d529de53058810a4c8d4df67229807371924"}} [Evidence](runs/20261203-021609-pr-lucene-16982-da3f-review-eec2b6a6/observations.json)

### Variation · sparse

The cursor rests at 2 after collecting 0. The second call starts at 2, collects 3 and exhausts the iterator.

Candidates 0, 2 and 3 with only 0 and 3 accepted. Score [0,1) followed by [1,4) on the same receiver.

Candidate 2 is the first future candidate even though its acceptance bit is clear. The collector and retained iterator provide separate observable values.

Falsifier — The first call advances to 3, the second emits 2, the retained cursor differs from the returned position, or the supplier constructs a second scorer.

Independent control — control

- **parent** · finite original JVM · matched. {"return": "-1:[0]:2:2|2:[3]:END:END|gets=1"} [Evidence](runs/20261203-021609-pr-lucene-16982-da3f-review-eec2b6a6/observations.json)
- **fix** · finite original JVM · matched. {"return": "-1:[0]:2:2|2:[3]:END:END|gets=1"} [Evidence](runs/20261203-021609-pr-lucene-16982-da3f-review-eec2b6a6/observations.json)

### Control · control

The direct iterator and the single unfiltered call both deliver [1, 3]. The bulk cursor finishes at END after one scorer request.

A fresh iterator over IDs 1 and 3, and a separate bulk scorer over the same set. One whole window with null acceptDocs.

Plain public iteration reads the two input bits without any bulk scoring or window transitions.

Falsifier — A different list on either path, a finite terminal cursor, or an additional scorer request.

Independent control — control

- **parent** · finite original JVM · matched. {"return": "direct=[1, 3]|bulk=-1:[1, 3]:END:END|gets=1"} [Evidence](runs/20261203-021609-pr-lucene-16982-da3f-review-eec2b6a6/observations.json)
- **fix** · finite original JVM · matched. {"return": "direct=[1, 3]|bulk=-1:[1, 3]:END:END|gets=1"} [Evidence](runs/20261203-021609-pr-lucene-16982-da3f-review-eec2b6a6/observations.json)

## Preservation and coverage

Registered controls include control.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 15.1 minutes after submission.

[`20261203-021609-pr-lucene-16982-da3f-review-eec2b6a6` job specification](../../../../../../../jobs/2026/12/03/20261203-021609-pr-lucene-16982-da3f-review-eec2b6a6.json)

[Execution record and original classpath](runs/20261203-021609-pr-lucene-16982-da3f-review-eec2b6a6/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
