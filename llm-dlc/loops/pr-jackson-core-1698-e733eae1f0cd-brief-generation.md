# Generation record — Jackson Core #1698

| Input position | Case | State | Handoff |
|---|---|---|---|
| 1 of 1 | `fasterxml/jackson-core#1698` | written | [Brief](pr-jackson-core-1698-e733eae1f0cd-brief.md) · [Executable plan](../../verification/projects/fasterxml/jackson-core/1698/e7acd64cc99bd346704423dc2bfea1ab0a08ddff-211cf2c5d91abbec38067f37efc1363cd4e88ee3/plan.json) |

## Authoring checks · 2026-12-04

- Read the [input list](../../verification/projects/fasterxml/jackson-core/1698/e7acd64cc99bd346704423dc2bfea1ab0a08ddff-211cf2c5d91abbec38067f37efc1363cd4e88ee3/pr-jackson-core-1698-e733eae1f0cd-urls.md), [comparison](../../verification/projects/fasterxml/jackson-core/1698/e7acd64cc99bd346704423dc2bfea1ab0a08ddff-211cf2c5d91abbec38067f37efc1363cd4e88ee3/comparison.json), [setup request](../../verification/setups/pr-jackson-core-1698-e733eae1f0cd/request.json) and [PR discussion](https://github.com/fasterxml/jackson-core/pull/1698). Supplied its one ordered `{url,before,after}` record to `brief_queue.py classify` and `earlier_work.py`. The generation recovered all seven changed files and the exact [frozen decision](../../verification/projects/fasterxml/jackson-core/1698/e7acd64cc99bd346704423dc2bfea1ab0a08ddff-211cf2c5d91abbec38067f37efc1363cd4e88ee3/routing.json), `cff6a7dcbb6fe704a032c007c4f6259f919e1d6360f0f33dd1fca6f5353b62ab`. Three subjects, no audit requested. The brief proposes a documentation disposition for the release-note row against that predecessor, citing both blobs. Inclusion of the file in packaged artifacts is open. [Generation routing](pr-jackson-core-1698-e733eae1f0cd-brief.routing.json)
- Read the complete landed diff in the local `jackson-core.git` mirror. Commit `211cf2c5d91abbec38067f37efc1363cd4e88ee3` has sole parent `e7acd64cc99bd346704423dc2bfea1ab0a08ddff`, also the recorded target tip. The flat mirror lacked the submitted head object. The [GitHub commit object](https://api.github.com/repos/FasterXML/jackson-core/git/commits/9764d1ed8a38b6ba5188b5b9e84d30dfe75c3ea1) returned that head and its tree `3d0dfd875ee98898f0ac9e7062f1f08c4b5515e5`, identical to the local landed tree. The downloaded response had SHA-256 `3b512b57aeadc3b74166aec29ed06f7e79035571559bcb22c7a43bf690a780ad`.
- Read the two test classes, mode helper, public configuration and parsing contracts, four changed parsers and POM at their pins. The five modes in the bound assertion include DataInput and omit nonblocking. The landed test compares an exact prefix and marker. Source tracing the short labels predicts a duplicated initial letter on the parent DataInput path and exact spelling on the fix. For the two-feed control, the final letter and closing bracket arrive after `NOT_AVAILABLE`. On the scalar control, the DataInput keyword path reads ahead past the fourth letter. On the async spelling check, the two UTF-8 bytes of U+00E9 sign-extend to U+FFC3 and U+FFA9 when cast to Java `char`. An independent Unicode category lookup identified both as letters. These are static observations and derived predictions. No project build, runtime probe or verification job ran.
- Checked references in the PR discussion. The [document-length issue](https://github.com/FasterXML/jackson-core/issues/1570) and [depth issue](https://github.com/FasterXML/jackson-core/issues/1553) address different configuration settings. The old PR title mentions #1687, which is an unrelated [buffer-pool change](https://github.com/FasterXML/jackson-core/pull/1687). The API responses for issue numbers 1570, 1553 and 1687 had SHA-256 `33c78ded669080a7e839ab1f599d0ac81ecf483aea77f6180f2bfd6fa2892cca`, `6e9cc41e5faca6fb5538c0fdcc08d15d5fda7b903176d3cbab35cd4a154b1bc5` and `1439becc6b2614e3844b016f041455ae7a24b105a698e928de63b6f6faf5f00f`, respectively.
- Read the [lookup](pr-jackson-core-1698-e733eae1f0cd-brief.earlier-work.json) and example 365’s adapter and target. Accepted its single proposal EW-1 for the nonblocking feeder and ordered-token oracle. Earlier Maven setup experience bears on obtaining artifacts. No lookup result measures this pair.

## Open questions

The setup request for `pr-1698` has no tasks or receipts. The original JARs, ordered classpaths, deployable observation JVM and availability of the 2.18.11-SNAPSHOT parent await setup. The exact-pin test result for the configured display bound and all seven public-call results remain unmeasured here. In particular, observe the getter on the parser call, valid scalar EOF and async Unicode spelling before assigning those outcomes to either pin.

## Final check

The single input URL has one case in input order. The frozen plan registers Q1–Q7 against the shipped-runtime subject, the observation role and Q3’s independent control. Every row specifies a public readback and a falsifier. Historical results are attributed to upstream, and the bound assertion is distinguished from a passing test result. The brief identifies the earlier record, resolves EW-1 and reproduces the lookup’s results instruction verbatim.

The repository’s registered-plan and handoff readers returned the same seven questions in table order. The comparison, routing digest, claim text, roles, controls, local links (21 occurrences) and verbatim reuse sentence all checked. The changed-test selector found no applicable code tests.

| Four-rule count | Total |
|---|---:|
| Variation rows | 1 |
| Variations that are reversals | 1 |
| Orders left open | 0 |
| Observations needing more than in-memory public calls | 0 |
| Remaining defect rows | 2 |

The brief is complete for 1 pull request.
