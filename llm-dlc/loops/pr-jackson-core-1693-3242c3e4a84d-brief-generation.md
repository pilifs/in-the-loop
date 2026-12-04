# Jackson Core #1693 — brief generation record

| Input position | Pull request | State | Handoff |
|---|---|---|---|
| 1 of 1 | [fasterxml/jackson-core#1693](https://github.com/fasterxml/jackson-core/pull/1693) | written | [Brief](pr-jackson-core-1693-3242c3e4a84d-brief.md) · [Comparison-local plan](../../verification/projects/fasterxml/jackson-core/1693/0bbc66d7d41a0f92f59316b4367fce3b94dca398-67f2d5fea86c02ef951f1513e29c1c579419de46/plan.json) |

## Authoring checks · 2026-12-04

| Input checked | Outcome |
|---|---|
| Workflow list, comparison record, PR and Git objects | One distinct URL. The mirror confirms the landing `67f2d5fea86c02ef951f1513e29c1c579419de46` has the sole parent `0bbc66d7d41a0f92f59316b4367fce3b94dca398`, also the target tip. The submitted head was absent from the local mirror. Its [immutable GitHub commit record](https://api.github.com/repos/FasterXML/jackson-core/git/commits/499b3a1f2588aaa839d0e4fe82cda308742e0d54) gives the same tree as the landing, `7646d1c7a09ac2cef515a17b8a14d4b1cf226d2e`. Download SHA-256 `ed326bc0ab0691ba090836fd3812384fbd52329b3314a353b551387d33642e46`. |
| Ordered URL/before/after record passed to `brief_queue.py classify` before claim selection | [Generation routing](pr-jackson-core-1693-3242c3e4a84d-brief.routing.json) matches the [frozen routing](../../verification/projects/fasterxml/jackson-core/1693/0bbc66d7d41a0f92f59316b4367fce3b94dca398-67f2d5fea86c02ef951f1513e29c1c579419de46/routing.json). Seven changed paths, three subjects, decision `build-proof`, digest `21750e66702a51415653d5f156f3ea5f6be692d1d2e880ddc9f8650a1b865233`. No audit requested. The release-note correction is a proposal against this predecessor. |
| Same pins and Workflow list passed to `earlier_work.py` | [Lookup](pr-jackson-core-1693-3242c3e4a84d-brief.earlier-work.json) returned one proposal, EW-1. Read example 555’s caller and comparison, #1695’s caller and review, the build profile and the earlier setup outcomes. Q4 adopts 555’s token oracle. The failure rows adapt #1695’s event and identity checks. |
| Seven-path aggregate diff, both JSON guards, both factory bases, decorator contract and both test blobs | The parent already closes managed streams on failures inside the real JSON bootstrapper. The landing also covers decoration and backend dispatch in the base classes. Counted twelve landed tests. The on-read regression substitutes a stream after opening the file. The brief identifies which handle each observation measures. [PR report](https://github.com/FasterXML/jackson-core/pull/1693) · [Original issue](https://github.com/FasterXML/jackson-core/issues/763) |
| Pinned bootstrap read, both cleanup paths, IOContext, recycler pool and Java 21 suppression contract | A shared throwable can interrupt cleanup at different points on the two pins. A wrapper close can fail before reaching its delegate. AssertionError falls outside both RuntimeException guards. These are source predictions. Authoring included no product build, runtime probe or verification job. [Java exception contract](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Throwable.html#addSuppressed(java.lang.Throwable)) |

## Open questions and final check

The current [setup request](../../verification/setups/pr-jackson-core-1693-3242c3e4a84d/request.json) contains zero tasks. The original JARs, classpaths, observation JVM and runtime outcomes await setup and verification. Whether the distribution packages the release note and whether other format providers perform their own cleanup remain open.

The handoff accounts for the sole submitted PR. Its ten plan rows identify both pins, a public observation, an independent basis, a control and a falsifier. Historical outcomes are attributed to upstream or to the earlier project that measured them. The brief links both routing records, addresses EW-1 and carries the lookup’s results instruction verbatim.

| Four-rule check | Count |
|---|---|
| Variation rows | 1, of which 1 is a reversal. Q2 reverses only the order of the File and Path calls. |
| Orders left open | 0. Q1–Q2 check each catch and read in invocation order. Q4 checks token order. Q5 checks close before release and both suppressed identities in order. |
| Observations needing more than a public call with in-memory state | 3 of 10. Q1, Q2 and Q9 need a local regular file to observe Jackson’s actual input handle. The other seven run in process with memory fixtures, including the inherited binary API in Q6. |
| Remaining defect rows | 4. Q7 predicts masking of the primary failure, Q8 a skipped recycler return on the landing, Q9 a still-readable raw handle after wrapper close fails, and Q10 skipped cleanup on an assertion failure. |

The project-plan reader accepted all ten claims. A cross-check matched every Markdown row to its plan entry, all seven inventory paths to the pinned diff, both routing digests, 23 pinned source anchors and 21 local links. The repository’s changed-test selector found zero applicable default-tier tests across the five handoff files.
