> **Retired (2026-12-22, change `workkupu`):** this page names `batch_rollout.py` and `whole-brief.md`, which are no longer in the repository. See [`llm-dlc/retired.md#whole-brief-mode`](../retired.md#whole-brief-mode) for what replaced them and the last commit that has them.

# Whole-brief phase ownership

**Whole-brief execution is available by explicit selection. The default rollout awaits an eligible live commission.** The watcher admits one owner for an entire generation, setup or domain phase. Each position binds its original instructions, pins, assessment and evidence. A later family's preparation can use spare capacity while the earlier family retains the domain turn. [Operator commands](../whole-brief.md)

## What ran

A local run of the normal watcher completed three trials in 13.013 seconds using disposable jj checkouts. Provider controllers and outstanding-job notifications were stand-ins. The watcher read original collected job receipts and verified the resulting publications. Each trial recorded zero per-PR launches, zero actual provider sessions in all three phases, zero new upstream proof jobs and zero historical log bytes adopted. Factory model spend for the rehearsals was $0. External authorship and landing effort are unpriced. Product implementation costs are outside the trial totals. No cost was allocated to individual cases. [Barrier trace](../../verification/experiments/brief-phases/barriers.json)

| Trial | Controller starts, generation / setup / domain | What crossed the boundary |
| --- | --- | --- |
| Fifteen disclosed PRs | 1 / 1 / 1 | Fourteen case sections left setup closed. One outstanding job left domain closed. Once sealed, the domain owner received twelve earlier reviews, two ready comparisons and one withheld position. The owner read position 15 while position 14 waited, then returned to 14 in the same session. Setup and domain each took one continuation. |
| Five later briefs | 4 / 2 / 1 across 25 positions covering 15 distinct PRs | Across the 15-position head and five two-position briefs, one setup owner continued once. The global hold yielded zero starts. Strict setup withheld one position, a separate setup waited on its job, and a question-dependent generator stayed pending. The changed-pin trial rejected the old plan and retained the unchanged sibling's setup seal. After a reorder, the ready brief started domain with zero repeat preparation. |
| Reviewed external instructions | 0 / 0 / 1 with zero continuations | The importer retained both case sections from the operator's brief 07. Six existing setup task receipts qualified. The domain reader reopened the #1847 instruction to examine the token history including an excluded sibling. A clean archive extraction returned exactly the same bytes without chat access. [Portable handoff](../../verification/experiments/brief-phases/external-generation.tar.gz) |

Setup wait and time from preparation to the domain turn were 0.124 s and 0.093 s for the 15 PRs, 0.049 s and 5.0 s for advance preparation, and 0 s and 0.122 s for external generation. These are intervals between local watcher events. Provider wait times and paid savings remain unmeasured. The 26-receipt input view covers the three Jackson comparisons' pin, resolution, task and review jobs. The fifteen-position trial reopened six task receipts across #1847 and #1825. The advance-preparation trial reused #1825's three tasks and later reopened #1847's three after the held transfer. [Rehearsal source](../../verification/experiments/brief-phases/rehearse.py)

The accepted external receipt has seal `134d075068b3b22ab71cb2021d9cdcd7117e6308cb16c8bffd395d252db5889f`. It landed on disposable revision `f472eccb8037b1f38fcd3e41c92b0f2644a05c32`. The submitted operator Markdown has SHA-256 `14c5e3dafa0b0ec865dd5baf74ffce7f4a834a7c0e26db366ac4baa07e16fdbd`. The archive holds the exact bytes and their separate position index. A partial packet, duplicate position and racing internal claim were covered by the focused regressions. The archive SHA-256 is `2a4ba426ace6a9643d204addb06ceb042776f7f7c7c8bc6165ca545c743f4ed2`. [Import and recovery tests](../tools/test_brief_batch.py)

To open the exact instruction from the portable handoff in an empty directory, run these commands from the checkout.

```sh
trace=verification/experiments/brief-phases
restore=$(mktemp -d "${TMPDIR:?}/brief-17-restore-XXXXXX")
tar -xzf "$trace/external-generation.tar.gz" -C "$restore"
directory=$(jq -r '.external.restoreDirectory' "$trace/barriers.json")
python3 llm-dlc/tools/brief_queue.py --root "$restore" batch inspect "$restore/$directory" --position 1
```

## Evidence yield and first blockers

The batch trials added zero fresh proofs, refutations or first JVM measurements across the 15 positions. Twelve prior reports came from brief 04. Eight answered their central question and four retained narrower evidence. Its earlier frozen population yielded useful first evidence on 4/9 behavioral PRs. The published successor reports retain the two conditional fix-side method rules and the three strict parent witnesses reproduced on the original JVM. The trace lists each PR's pins, existing review digest, per-side conclusions, original jobs and original position. The three Jackson reviews retain their original finite JVM evidence. The simulated #1775 permission withhold is confined to the rehearsal. All 15 original review digests matched after recovery. [Twelve-case review index](../../verification/experiments/pr-first-attempt-evidence/reviews.json) · [Brief 04 populations](pr-first-attempt-evidence-brief-results.md) · [Brief 07 results](in-the-loop-continuous-merged-pr-verification-brief-results.md)

| Position | Existing comparison | Published evidence reopened or retained |
| ---: | --- | --- |
| 1 | Spring Framework #37234 | Central observation covered by the bound caller and its control. |
| 2 | Jackson Core #1698 | Finite selector evidence. The central diagnostic-effect question remains open. |
| 3 | Jackson Core #1693 | Finite selector evidence. The stronger owned-source question remains open. |
| 4 | Commons Collections #731 | Finite selector evidence and a strict parent witness reproduced on the JVM. |
| 5 | jsoup #2595 | Bound caller, finite selectors and a strict parent witness reproduced on the JVM. |
| 6 | jsoup #2615 | Bound caller and finite selectors covered the central observation. |
| 7 | Resilience4j #2507 | Finite selectors and a strict parent witness reproduced on the JVM. The packaged fix-side refutation disagreed with the JVM. |
| 8 | Resilience4j #2510 | Bound caller and finite selectors covered the registered orders. |
| 9 | Commons Imaging #551 | Finite selectors. The stronger budget observation remains open. |
| 10 | Commons Lang #1875 | Checked signed-offset rule on the fix and the independently reproduced parent boundary counterexample. |
| 11 | H2 #4572 | Clean persistence readback. Write and force ordering remains open. |
| 12 | Guava #8850 | Checked nested-search rule on the fix. The parent lacks the ranged overload. |
| 13 | Jackson Core #1775 | Seven finite histories on each revision in the original report. The rehearsal recorded missing permission for its packaging input. Its retry condition was a new grant from the source operator. |
| 14 | Jackson Core #1847 | Six finite caller histories on each revision. The operator's instruction explicitly includes the excluded sibling. |
| 15 | Jackson Core #1825 | Seven finite histories on each revision. Two formal sides remain open on the stronger schedule obligation. |

## Isolated runner attempts

Two infrastructure jobs stopped before the first watcher trial. Their source revisions and original failures are retained by the collector.

| Job | Source | First blocker | Collector and result SHA-256 |
| --- | --- | --- | --- |
| `20261212-231629-rehearse-whole-brief-phase-barriers-and-acd81b25559c` | `d09110423f53` | The service could not find `jj` on its PATH. | `f197ecaaa50c`, `33895da056a2483d5a2bd84f9a30dc8c210371987017bedd7c6fc43aab10f7a5` |
| `20261212-234248-qualify-whole-brief-handoffs-with-the-pi-2ddf4a5b1c35` | `ed1b84303270` | The pinned executable under the host home was absent in the runner's isolated filesystem. | `50413892e994`, `9d5f9b958e070f6216fd23bdd3e18ff20f5891dae56f5d16feab0d698c1fa11a` |

A later isolated attempt needs a task readiness receipt that supplies the `jj` executable in the runner and verifies its SHA-256, `0ab65f3c0de21978a18dfd97970cf2ffa9cf8f4de8f7cdf364c0eb6e3b29cdfc`. To read either failure, set `job` and `collector` from its row and run `git show "${collector}:verification/results/2026/12/12/${job}/result.json"`. [Task input verification](../../jobs/README.md#setup-a-running-case-asks-for)

## Live rollout

The live proof-host gate remains open. The live queue showed brief 09 and the 13-PR backlog sweep both queued. Brief 13 expressly waits for 09's bounded evaluation and retains its single-parent contract. Commons Lang #1519 and Reactor Core #4440 already have individual admissions. Kafka's 30-PR study requires isolation. A due ordinary commission with two genuinely runnable PRs, its internal generator, applicable setup, and real job-backed reviews from one interleaved domain session would justify the live attempt. The rollout command checks its provider turns and receipt lineage before enabling the default. [Backlog prerequisite](13-proof-backlog-sweep.md) · [Rollout gate](../tools/batch_rollout.py)

Brief 03's checkpoint recovery submitted zero proof jobs. In 07, #1775 setup used 17 turns across three starts, #1847 setup copied 52 GiB of logs, and #1825 reused earlier readiness. The 05 workers spent $88.36. The three first-round 08-2 cases were exposed. These populations and settings differ from this disclosed replay. Per-case useful yield and paid savings under batching remain unmeasured. The preparation timeline suggests showing the age and size of reused inputs beside the lead time. Both infrastructure stops suggest checking the tool receipt at runner admission, before exporting the source tree. [Commission and workflow baseline](17-one-session-per-brief-phase.md) · [Brief 05 costs](05-first-attempt-evidence-hardening-results.md)

## Run identity

The queue and operator commands landed in `f2502764f2c0`. The evidence-based rollout gate landed in `ed1b84303270`. Affected regressions on the latter ran 2,367 checks across 121 suites with zero skips, run `76c2c6f09d2842f49afb85936b981bae`. The final receipt-chain, owner and capacity changes passed 2,254 checks across 116 affected suites with zero skips, run `766c39325de34ea592d8d32b515927dc`. An independent read of the committed source reviews and the portable archive verified every review digest and the exact restored #1847 instruction.

The watcher admitted `17-one-session-per-brief-phase` on family turn 31. The first controller started from `f2b2281809f6` and the provider refused the configured 6.3 model. The watcher held the queue, restored Astra 6.2 and resumed the same Codex session `d338b519-2940-401f-ae58-7a6af38bc9dc` at max effort on `7f4dfc380940`. Generation and setup were disabled for this product implementation. The live queue had no global hold at resumed kickoff. The local writer reported `uninitialized`, so commits used the configured jj and trace writer. Brief 16 was queued. The versioned brief digest is `1811f42a47d184112b87a69a9eac3de4148b64df1cb288f156af8ccdf29f1877`. [Admission](queue-journal/2026-12-12/20261212T221616.927745Z-0193cfa437d2.json) · [Recorded hold](queue-journal/2026-12-12/20261212T221745.907293Z-64c0aabcb7be.json)
