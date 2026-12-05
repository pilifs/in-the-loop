# Jackson Core #1825 — brief generation

| Input position | Pull request | State | Deliverable |
|---|---|---|---|
| 1 | [fasterxml/jackson-core#1825](https://github.com/fasterxml/jackson-core/pull/1825) | written | [Brief](pr-jackson-core-1825-c5af6af50249-brief.md), Q1–Q9 · [assessment plan](../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-1/plan.json) |

**Authoring checks.** Read the listed comparison and the two trees in the local Jackson mirror. Git identifies `a32eb36d3241d012afadad84e6dc083d2a92549f` as the only parent of `c89e614a44f956ca870b391eadf5072185860074`. The GitHub PR, commit list and changed-file list identify a two-commit submission at `36e48464c7467ec12f67c2cc5a62e663b9b11f30` against the recorded target tip `a32eb36d3241d012afadad84e6dc083d2a92549f`. The mirror lacks the submitted head. Against the landed difference, all four submitted paths, modification statuses and resulting blob IDs match. The aggregate classification over the ordered pins reproduces the frozen decision `956d6d794c7684c9b2460e05f0e5527b551b95e78b6349eedf32bd8f8a7e06e4`. No audit was requested. The brief records a release-note documentation correction proposal, its source basis and its predecessor. Packaging remains open. [Comparison](../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-1/comparison.json) · [Frozen routing](pr-jackson-core-1825-c5af6af50249-brief.routing.json)

Read both lifecycle implementations, the complete diff, the pool contract, tests, POM, changelog convention, PR discussion and issue. The parent separates check/store and read/clear. The fix uses CAS, exchange and a volatile read. Moving null validation ahead of the occupied-slot check predicts a different exception class. Both sides retain the existing owner. The issue and PR report bad counters of 3 and 8 before the change, then 43 passing tests after it. These are upstream reports. Authoring performed source checks only. [Issue #1824](https://github.com/FasterXML/jackson-core/issues/1824) · [Landed diff](https://github.com/fasterxml/jackson-core/compare/a32eb36d3241d012afadad84e6dc083d2a92549f...c89e614a44f956ca870b391eadf5072185860074)

The lookup found one proposal, EW-1. Read the #1695 writer’s ordered recorder and #1693 pool’s identity/throw callback. The brief uses both in one fixture with an exact recycler and two named pools. The lookup contains no earlier #1825 replay. Checked the setup request (pins present, tasks empty), the registered plan, the shared checker’s revision and SHA-256, and the JDK rule for the direct cast at the exchange. Enumerating distinct prefixes gives 11 per actor and 726 bounded input combinations per side. [Earlier work](pr-jackson-core-1825-c5af6af50249-brief.earlier-work.json) · [Assessment hint](../../verification/experiments/concurrency-proof-library/round-1/jackson.md)

**Open questions.** Does linked-null exception precedence matter to callers? Setup still owes the pinned artifacts, JDK and ordered classpaths. The exact classfile descriptors and dispatch, independent parent replay, complete SC cover, two-actor induction and Java memory-model qualification await verification. Callback completion and eventual scheduling are outside the safety claim.

**Final check.** One distinct PR in input order, one case, nine claim rows. Each names a caller-visible refuter. The historical outcomes have sources, the brief and plan agree, the local links resolve, and the required reuse sentence appears verbatim. The repository’s changed-test selector chose four Python test files. All 149 tests passed.

| Four-rule check | Count |
|---|---|
| Variation rows | 1 (Q2), **1 reversal**. Only actor priority changes. |
| Orders left open | 1. The public contract gives overlapping calls no relative priority. Every selected schedule retains its actual event order. |
| Observations needing more than public calls | 5. Q1, Q2 and Q5 need a pause inside the shipped method, Q8 needs SC coverage and Q9 needs induction and memory-model qualification. The four other rows use ordinary public calls. |
| Remaining defect rows | 1 (Q7), a compatibility prediction on invalid input. |
