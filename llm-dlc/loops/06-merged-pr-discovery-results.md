# Discover and reconcile merged pull requests

The read-only collector reconciled every November merge in Jackson Core and Jackson Databind against two independent inventories. The common coverage frontier is **2026-12-10T09:01:50Z**. The production interface and its resolver are pinned at `8293048c68d3abd5f09cbc938f8dbd29c20f5915`. Core stays paused for Brief 07 and Databind stays in shadow. The collector created zero dispatch deliveries, agent starts and proof jobs. [Operator commands](../merge-discovery.md) · [Machine-readable evaluation](../../verification/experiments/merged-pr-discovery/results.json)

| Enrollment | November identities | Pinned | December catch-up | Study review imports | November roster digest |
| --- | ---: | ---: | ---: | ---: | --- |
| [Jackson Core](../../verification/experiments/merged-pr-discovery/core/roster.md) · 3037907 | 33 | 33 | 14 merges, 14 pinned | 5 | `a1767974569bf23462e9970ecac3dbcef83b51c8d2c5ea59a3504198ccbbc2e5` |
| [Jackson Databind](../../verification/experiments/merged-pr-discovery/databind/roster.md) · 3038937 | 66 | 63 | 28 merges, 26 pinned | 5 | `0db488da596195fafec727b0abbc36fad3d14e464a4953e532040d28242dc863` |

The exports contain 142 independent PR records. The two measured intervals account for 141, and an older Databind merge was edited during catch-up. Each row has the logical merge identity, branch, original and current locator, observed head and landing, merge time, discovery time, source digests, and either the resolver’s immutable pair or its first blocker. A changed observation names its predecessor. The files under each export’s `merges/` directory include the catch-up records. [Core catch-up](../../verification/experiments/merged-pr-discovery/core-catchup.md) · [Databind catch-up](../../verification/experiments/merged-pr-discovery/databind-catchup.md). [Core JSON](../../verification/experiments/merged-pr-discovery/core/roster.json) · [Databind JSON](../../verification/experiments/merged-pr-discovery/databind/roster.json)

## Population and source evidence

Eligibility uses merge time in the half-open UTC interval from November 1 through December 1. All base branches, authors and change types were eligible. The retained December 4 study and a new paginated search each matched the collector on every November PR number and merge timestamp, with **zero missing and zero extra** in both repositories. The study covers 18 repositories. Core’s September, October and November counts were 33, 37 and 33. Databind’s were 52, 35 and 66. [Selection study](in-the-loop-repository-selection-2026-12-04.json) · [Captured provider observations](../../verification/experiments/merged-pr-discovery/sources)

Core’s branch counts were 17 on `3.x`, five on `2.x`, five on `2.21`, four on `3.1`, one on `3.3` and one on `2.18`. The population includes the study’s two bot-authored Core PRs #1806 and #1823 and Databind #6367. Core #1846 and its #1847 backport have different merge identities and pairs. Databind #6183 merged on September 3 and was updated December 3. Its receipt survived the poll and stayed outside both measured intervals. [Core source observations](../../verification/experiments/merged-pr-discovery/sources/core-poll.json) · [Older updated merge](../../verification/experiments/merged-pr-discovery/databind/merges/6183.json)

Core’s first live pass observed #1839 dated November 29 after #1831 dated November 26. The pass stopped before saving a cursor. The collector now finishes the linked listing when it observes an inversion and checks the whole following pass for order. The successful Core capture read 10 pages. Databind read 2 pages through the inclusive update boundary. The initial passes made 89 and 197 provider reads respectively, including rereads and aggregate comparisons. The tapes retain read times, endpoints, original response hashes and the fields required by the resolver. [First stop](../../verification/experiments/merged-pr-discovery/first-read.json) · [Original page](../../verification/experiments/merged-pr-discovery/sources/core-order-observed.json)

## Prior work and pin blockers

The selection study’s December 4 snapshot had five exact Core pairs, #1818, #1821, #1838, #1839 and #1846, and five Databind pairs, #6427, #6453, #6454, #6462 and #6479. The audit reopened each review and its registration at the recorded Git revision and rechecked both pins against the new observation. All ten matched. Core #1825 has seven separately dated later assessment records on its exact pair. Its later work is kept outside the five study imports. [Core catalog](../../verification/experiments/merged-pr-discovery/core/catalog.json) · [Databind catalog](../../verification/experiments/merged-pr-discovery/databind/catalog.json)

Of the other 28 Core comparisons, ten have additional public review or exposure references, #1775, #1779, #1807, #1810, #1816, #1823, #1825, #1826, #1829 and #1847. For the remaining 18, cold status is unestablished. The scan covered public campaign and commissioning briefs, shared fixtures, setup requests, example metadata and prompts at the recorded cutoff. Each reference binds its path and content hash. The census labels every November row as known metadata. Brief 09 owns unseen selection and the future evaluation window. [Exposure scan](../../verification/experiments/merged-pr-discovery/catalog.py)

Five Databind pins remain open. November #6368, #6473 and #6480, and catch-up #6526 and #6550, each failed the existing resolver’s complete-patch check. Neither candidate first-parent range reproduced the submitted file aggregate. Each receipt retains the observed head and landing and the actual file/compare reads. A corrected provider aggregate or independently verifiable predecessor whose complete range matches would justify another pin attempt. Re-reading the identical evidence earns the same blocker. [#6368](../../verification/experiments/merged-pr-discovery/databind/merges/6368.json) · [#6473](../../verification/experiments/merged-pr-discovery/databind/merges/6473.json) · [#6480](../../verification/experiments/merged-pr-discovery/databind/merges/6480.json) · [#6526](../../verification/experiments/merged-pr-discovery/databind/merges/6526.json) · [#6550](../../verification/experiments/merged-pr-discovery/databind/merges/6550.json)

## Restart, coverage and operator controls

The audit reconstructed each complete enrollment journal from its captured provider responses and recorded operator actions. It interrupted the real poll and the independent December reconciliation immediately before and after the cursor transaction, reopened the private ledger each time, and redelivered the same inputs. The resulting journals, per-PR receipts and rosters agreed byte for byte. A changed pin invalidated the old interval until another census matched. The former observation and a mismatching prior review remained visible. Equal update timestamps across pages, an unmerged closure, a rename, two backports, a late identity with an equal-total mismatch, a truncated page and provider backoff all exercised the supported paths. The private ledger issued zero delivery leases or proof commands. [Fault receipts](../../verification/experiments/merged-pr-discovery/controls.json) · [Offline audit](../../verification/experiments/merged-pr-discovery/audit.py)

U57 used the same reconciliation command and the same November 1 00:00–00:01 UTC window. An independent successful GitHub search returned zero, and the frontier advanced to 00:01. Two private controls returned zero rows with a failed source or an expected population of one. Both retained the 00:00 frontier and named the failed search. All three pin rates are unavailable because the denominator is zero. [Original empty search](../../verification/experiments/merged-pr-discovery/sources/core-empty.json) · [Three U57 receipts](../../verification/experiments/merged-pr-discovery/results.json)

Core’s pause and Databind’s pause and resume each link to their preceding poll and reconciliation. Each subsequent independent read names the applicable operator action. Databind’s effective disposition stayed shadow after resume. A separate reservation control preserved its rows when admission resumed. Discovery and read-only export require no budget, runner, active proof family or paid worker. [Core journal](../../verification/experiments/merged-pr-discovery/core/journal.json) · [Databind journal](../../verification/experiments/merged-pr-discovery/databind/journal.json)

## Brief 07 handoff

| Enrollment | Update watermark | Last complete merge-time frontier | Snapshot digest |
| --- | --- | --- | --- |
| [core](../../verification/experiments/merged-pr-discovery/core/manifest.json) | 2026-12-10T09:01:50Z | 2026-12-10T09:01:50Z | `882cfa5444807a139bf729c578f8fa8e5857c7b72d6dd882211603d6ff9dbdd1` |
| [databind](../../verification/experiments/merged-pr-discovery/databind/manifest.json) | 2026-12-10T09:03:26Z | 2026-12-10T09:01:50Z | `d465b43f957420b0be9715fcf3e1b1f862c96b35cf2e9cc8d19d02a1475477cf` |

From the repository root the following commands restore the frozen inputs to a fresh operator-owned state directory. Use the resulting state for subsequent polls and reconciliations.

```sh
state="${XDG_STATE_HOME:-$HOME/.local/state}/in-the-loop/jackson-discovery"
tool=llm-dlc/tools/merge_discovery.py
pilot=verification/experiments/merged-pr-discovery
python3 "$tool" --state "$state" restore "$pilot/core" --digest 882cfa5444807a139bf729c578f8fa8e5857c7b72d6dd882211603d6ff9dbdd1
python3 "$tool" --state "$state" restore "$pilot/databind" --digest d465b43f957420b0be9715fcf3e1b1f862c96b35cf2e9cc8d19d02a1475477cf
python3 "$tool" --state "$state" poll-due
```

Schedule that last command at one-minute intervals to honor each enrollment’s 900-second cadence. An ordinary `poll REPO_ID` reads from that repository’s saved update watermark with 300 seconds of inclusive overlap. Run `reconcile REPO_ID --start 2026-12-10T09:01:50Z --end END` after the updated poll to close the next merge interval. Keep the merge identity, enrollment receipt, observation receipt and exact pair together when 07 admits eligible work. The common activation leaves prospective selection to 09. [Operator interface](../merge-discovery.md) · [Brief 07](in-the-loop-continuous-merged-pr-verification-brief.md)

A separate freshly restored state continued against GitHub. Core scanned inclusively from 2026-12-10T08:56:50Z and independently confirmed 0 merges through 2026-12-10T09:28:04Z. Databind scanned inclusively from 2026-12-10T08:58:26Z and independently confirmed 0 merges through 2026-12-10T09:28:22Z. The frozen handoff retains its original digest. [Continuation receipts](../../verification/experiments/merged-pr-discovery/results.json)

## Repository selection decisions

| December 4 planning question | Pilot disposition |
| --- | --- |
| Start and seed window | Answered. The bounded seed is November 1–December 1 UTC, followed by December catch-up to the recorded activation. Full-history execution was declined for this pilot. |
| Active target branches | Answered. Both enrollments collect every base branch. Core’s six branch counts matched the study. |
| Completion for non-runtime and unsupported cases | The merge remains counted with its pair or pin blocker. Brief 07 owns subject classification and assessment closure. |
| Bursts, spending and backfill | The private cursor and cadence continue through a paused or exhausted execution route. Paid scheduling, capacity and allowance allocations are deferred to 07. |
| Family ownership and shared adapters | The pilot uses private observation state and the ordinary commit writer for exported files. The existing family and manual-submission writer retain admission authority. Further repository rollout is deferred. |

## Verification

The frozen collector passed all 1,567 affected tests in 82 suites with zero skips (run `b0114968c9964ef5b814dee3d47019dd`). An earlier run executed 1,866 tests successfully while the implementation was changing, and its recorder marked it incomplete. The later run tested stable inputs. The offline commissioning audit checks the recorded GitHub reads, the frozen selection study, original Git review bytes, the consumer manifests and the replayed journals.

## Stopping point

Reached. November reconciles 99/99 identities and merge times, December catch-up reconciles 42/42, and both cohorts preserve every open pin. The durable receipt, independent-coverage, U57, portable restore, replay and operator controls passed. Run `python3 verification/experiments/merged-pr-discovery/audit.py` from the repository root to reproduce the evidence offline. No proof jobs or paid agent starts were required.
