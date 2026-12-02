# Promoting an already verified commit

**Design proposal for review · December 2, 2026.** Based on [develop at `6ddcb7a5`](https://github.com/pilifs/in-the-loop/tree/6ddcb7a510261184243bace75b567e5be1af757f) and [main at `692c455f`](https://github.com/pilifs/in-the-loop/tree/692c455f0cc6c5dabec046f22a2bac463ecef28d).

**Recommendation.** Keep the human decision to release. Move evidence preparation to the time a producer seals a log, finishes a job, or checkpoints a commit. When someone selects an eligible `develop` commit, `main` should fast-forward to that **exact commit**. A small, independently discoverable release receipt should identify the evidence, test result, and publication decisions that authorized the move. New work on `develop` can continue throughout.

I would ship the first hardening changes under today’s release contract. I would adopt the new meaning of `main` after a shadow run shows that it accounts for everything the current gate checks. The existing private archive, public trace URLs, jj workflow and default test runner are sufficient to start.

## Why the current release gets stuck

| Observed on the reviewed branches | Consequence |
| --- | --- |
| `develop` was 816 commits ahead of `main`. The previous release covered 612 commits, 320 jobs and 877 public trace snapshots. Its inventory also explicitly recorded missing inputs. [Branch comparison][compare] · [Last release receipt][old-release] | These are real obligations, but most became knowable when their producers finished. Waiting until release concentrates every unresolved transfer and policy question on one operator. |
| A December 1 dry run reported three missing traces. All three had hash-valid copies. One manifest and its bytes were in different workspaces. Another recorded defect lost the second digest when a folded commit named two snapshots from one session. [Dry-run finding][finding] · [Folded-commit fix][fold] | A missing workspace path, a missing manifest binding and a genuinely lost object require different repairs. The release currently asks the frozen tree and surviving workspaces to supply all three answers. |
| Promotion freezes a range, builds a generated commit on top, checks the rendered files, qualifies the tree, pushes `main`, then reconciles that generated commit back to `develop`. The final Git scan is already incremental. [Build and checks][build] · [Final scan][final-scan] · [Return merge][forward] | Even a fully tested source tree can acquire a new commit, a new merge and new synchronization work solely through publication. A faster scanner alone cannot remove that loop. |
| The allowlist has 918 approved entries, 837 classified as `long-token`. The checkpoint cache incorporates the set of approved and reviewed finding IDs. The redactor already reuses complete, verified transcript prefixes. [Approval ledger][allow] · [Checkpoint cache][ck-cache] · [Incremental redactor][redactor] | This makes recurring decisions worth addressing. Decision counts alone cannot establish the historical false-positive rate. A new approval for one value should cause affected publication decisions to be reevaluated without making every unrelated scan cold. |
| Public uploads default to four concurrent log workers. Private uploads default to eight workers per upload pass. Promotion can call the private uploader directly and reset retry times across the journal. [Public uploader][public-transfer] · [Private uploader][private-transfer] · [Promotion settle loop][orig] | There is throttling inside individual callers. Several callers can exceed what the host or destination handles comfortably. A connection reset alone cannot tell us whether the host, network, origin or CDN caused it. |

## Make evidence ready before a release

The two durable paths meet at release. The trace and artifact writer can make progress even when nobody is promoting.

```mermaid
flowchart TD
    A["Seal a log or job output"] --> B["Private custody receipt"]
    A --> C["Redaction and publication decision"]
    D["Checkpoint a develop commit"] --> E["Bind expected evidence"]
    B --> G["Qualify the selected commit"]
    C --> G
    E --> G
    T["Covering test receipt"] --> G
    G --> M["Fast-forward main and attach receipt"]
```

| Event | Record and action | What can proceed |
| --- | --- | --- |
| A producer opens or finishes work | Register the expected job or stream. Seal complete records into the host-wide private spool. At job close, persist the declared outputs, occurrence IDs and any explicit missing-input dispositions with the handoff. | Domain work continues once its local custody requirement is met. The uploader can run while the job or session remains active. |
| A commit reaches checkpoint | Scan all newly reachable commit messages and Git content before pushing to remote `develop`, including a previously seen blob introduced under a stricter path. Bind the actual commit and all trace trailers to exact sealed prefixes. Enqueue private delivery, redaction and eligible publication work. | A clean checkpoint can advance under today’s pending-trace policy. A secret in the Git objects or message blocks the push itself. |
| An object, rule or decision arrives | Verify custody by digest, evaluate the publication policy for those bytes, and append the outcome. Wake only dependent work. A public upload receives its own verification from the served URL. | The watcher can show which commit is ready, which finding needs a decision, or which transfer is backing off. No workspace move is required. |
| A release is requested | Freeze old `main` **P**, selected `develop` commit **D**, and the expected obligations of every newly reachable commit across all merge parents. Resolve outstanding receipts, check the policy and qualifying tests, then advance the ref. | Later commits and later prefixes of the same session belong to a future release. Rendered overviews can be refreshed independently. |

A streaming session is a sequence of immutable prefixes. An unfinished JSONL record stays private until the scanner has enough context. A truncated or replaced file starts a new generation. At a commit boundary, retain the complete sanitized snapshot its trailer names. Coalesce intermediate progress and reuse sealed segments, so that appending one turn does not require another public upload of every previous turn. The private archive already supports occurrences, content-addressed objects and prefix capture. [Archive contract][archive-contract]

### What a commit points to

| Identity | Proposed use |
| --- | --- |
| Existing `LLM-Trace: <session> sha256:<digest>` | Preserve this trailer and its current URL. The digest identifies the **uncompressed redacted JSONL**. Retain every pair, including two for one session. Its historical meaning is that a session was active around a commit. Authorship would need separate evidence. [Trailer and URL contract][trailer] |
| Private occurrence ID plus content digest | An occurrence records which job, attempt, session or capture produced an artifact. Equal bytes can belong to distinct occurrences. Keep the access class and representation explicit. A restricted original and its redacted derivative have separate custody and exposure decisions. |
| Repository plus full Git commit ID | Index the exact commit to its trace and job occurrences **after** the commit exists. A jj change ID helps follow revisions of a change. A tree ID answers test-coverage questions. Neither substitutes for the commit binding. |
| Release receipt | Identify the repository, P, D, tree, inventory digest, applicable policy version, test receipt or authorized exception, and release decision. Keep private details in the archive. Use a small redacted public record for lookup from Git. Scan its contents and the tag message before either becomes publicly reachable. |

Write facts once and derive the session manifest, release status and README tables from them. Useful direct lookups are `commit → expected occurrences`, `(session, full digest) → snapshot`, and `occurrence → custody receipts`. A durable copy of the facts must survive the originating host. Local SQLite indexes can be rebuilt. Use scoped indexes and direct occurrence reads on the routine path, reserving remote listing for recovery and audit. The existing reader already supports direct receipt lookup. [Archive reader][reader]

I would introduce a **versioned release inventory**, the smallest necessary schema change. Use full algorithm-qualified digests, explicit record kinds, expected counts and a field distinguishing recorded absence from verified bytes. Today’s sealed inventory includes abbreviated trace hashes. Keep old receipts readable exactly as written. Resolve old prefixes only through a unique full trailer match and surface ambiguity. Legacy trailers that never named a snapshot remain identifiable as such. Publish corrections, withdrawals and new commit bindings as later records. [Current inventory construction][inventory]

### Redaction with less operator work

1. **Separate detection from permission.** Cache findings by exact input or output digest, scanner and transform version, protected literal-set version, and exposure scope. Retain provenance without putting raw matches or secret-derived low-entropy identifiers into public metadata. Evaluate the current authorized decision and any revocation at publication time. Keep a protected, versioned set of trust inputs and a receipts writer whose credentials are unavailable to the code being checked. An unchanged digest can reuse detection results. A policy or literal-set change invalidates the affected results. If the affected scope is unknown, rescan the entire exposure class. [Existing redaction cache][redactor]
2. **Handle recurring false positives where the value originates.** For example, a 64-hex value in a typed digest field can be validated against the exact artifact it identifies. That exception can apply to the verified field and producing format. A look-alike pasted into a command or free text still follows the normal rules. Preserve existing hard blocks and advisory warnings. Route novel decisions to the current human or explicitly authorized delegate, with one masked example, its scope and the number of affected records. [Decision authority][delegation]
3. **Make exposure an explicit action.** Scan and transfer private originals promptly. Use staging that the public Worker cannot read. An authorized public snapshot may be delivered as soon as its publication policy permits. If publication needs release approval, the release action can authorize the already-prepared bytes. Default to private staging when that choice is unspecified. A prior CDN hit proves availability only. Check current eligibility before each publication or reuse, and fence outstanding work when an item is withdrawn.
4. **Give withheld traces a truthful status.** An authorized private-only or withdrawn disposition can satisfy the applicable trace policy once the required original is recoverable. An unresolved required finding stays pending. For an actual exposure, prioritize withdrawal, purge and verification at the serving boundary, restrict the original, and handle credential revocation with the issuer or owner where applicable. Publish a corrected derivative at its new digest. Historical Git remediation remains an incident decision for sensitive bytes that actually entered Git. [Existing withdrawal path][withdraw] · [GitHub’s guidance][github-secrets]

### One transfer budget for traces and other artifacts

Use one host-level transfer scheduler backed by the existing journal. A promotion can give its outstanding receipt IDs priority and wait for them. It should never reset unrelated backoff or start an extra upload pool. Use one admission budget per host and destination/account with separate access credentials and queues for public derivatives, ordinary private artifacts and restricted originals. Charge origin reads, public CDN checks, retries and multipart parts as well as writes. Give custody and small receipts a fair share when large artifacts arrive.

Start with a configurable, conservative budget **of four total in-flight network requests and at most two simultaneous writes per host** as a pilot. These are starting settings for this host. Measure request starts, bytes in flight, queue age, verification lag and status by endpoint before tuning. Reuse connections, bound queued bytes, and apply exponential backoff with jitter and a retry ceiling per attempt. Honor provider retry delays. Lease only as work starts and require the lease generation to match before acknowledging it. Multiple hosts will need a divided or coordinated destination budget. [Current private leases and retries][lease]

Distinguish confirmed absence, valid content, retryable transport failure, authorization failure and digest mismatch. After a reset with an uncertain PUT outcome, check the origin with the expected digest before retrying. Use create-if-absent writes, verify the decoded bytes and, for a public derivative, verify the existing CDN URL separately. Competing workers that find the expected bytes can finish idempotently. Quarantine different bytes under the same key. R2 documents atomic conditional writes and strong origin read-after-write consistency. CDN availability is a separate observation. [R2 consistency][r2] · [R2 limits][r2-limits]

Keep the original until a verified remote receipt exists. Under disk pressure, reclaim only redundant local bytes after the retention window, checks for shared references and in-flight reads, and a verified restore. If unverified originals approach the reserve, expose the blocked producers and pause capture-producing admissions before space is exhausted. Track oldest local-only artifact, verified remote bytes, reclaimable bytes and last successful restore. This gives future artifact types the same custody contract without giving them a public route. [Current archive safeguards][archive-code]

## Release and recovery contract

**Readiness needs a denominator.** Derive the expected set from the frozen Git range, job registrations, producer close records and every full trailer. Reconcile that set against the receipts the archive actually holds. Report an unreadable local journal as unavailable and try remote receipts for the declared IDs. Only an explicit, complete inventory can establish zero obligations. A producer that crashed without closing remains open. Carry forward explicitly recorded legacy gaps and the existing authorized dispositions. A newly required object with no receipt blocks the affected release cut. Older cuts whose own obligations are complete can still be offered explicitly. [Current originals lookup][orig]

**Advancing the branch should be short.** Retain the existing default-test gate, including its existing tree-coverage test and visibly recorded exceptional skip. Precompute or reuse a qualifying result when possible. The release writer verifies the exact P/D pair, D’s reachability from remote `develop`, ancestry from P, the closed inventory and current policy. It then uses an expected-old, fast-forward update. Protect the release-writer identity and policy input independently of the candidate. A submitted source change must not be able to mint its own green receipt. [Current test gate][test-gate]

**Make the receipt discoverable from a clone.** My preference is a protected, immutable annotated tag such as `promotion/<full-D>`, pointing directly at D and naming the durable receipt digest and public lookup. Prepare the receipt first. Negotiate an atomic update of the tag and `main` and verify it in the release pilot. If unsupported, retain the old reader/writer until the alternative two-step recovery contract has been exercised. Read remote state after a lost response. If the expected update already landed, reconstruct the acknowledgment. If a competing release won, retain the prepared facts and compute the remaining range against the observed base. Consumers that currently read the newest receipt from the `main` tree need a dual reader for the historical path and the new tag before cutover. An out-of-date README is a rendering job. It does not invalidate an already verified release. Expose the tree or release watermark on each rendered view.

## Delivery order and acceptance

| Increment | What to ship | What would convince me |
| --- | --- | --- |
| **1 · Harden the current commands** | Have `adopt-logs` and landing return a checked result for every required full digest. Resolve from verified local custody, durable storage, then other workspaces as recovery. Validate an existing destination. Report missing binding separately from missing bytes. Propagate adoption and regeneration failures. Page all outgoing commit messages and trailers beyond the current 5,000-entry slice. Repair the push-success/local-ack crash window. Route promotion’s private transfers through the shared budget. [Landing][landing] · [Adoption][adopt] · [Checkpoint enumeration][enumeration] · [Push acknowledgment][push-ack] | Reproduce the three-reference dry run and the folded-commit case from a fresh workspace. Delete the producer’s **test** workspace after capture. Corrupt a destination fixture. Stop the process immediately after the remote update succeeds. Each case either recovers with the same identity or reports the exact missing item and owner. No second push or manual file copy. |
| **2 · Build the release inventory alongside today’s receipt** | Dual-write immutable binding, custody and disposition records for new work. Produce the new release report in shadow mode for the already-landed 612-commit promotion and one live cut. Backfill only the unpromoted range needed for cutover. Mark any historical inference explicitly. | Compare per-commit, per-job and per-trace membership and dispositions. Account for every difference including legacy missing inputs. A later append by the same session leaves the frozen set unchanged. Change a rule with uploads queued, withdraw a published fixture, and inject a reset after the origin stores a PUT. No stale authorization, repeated successful write, or silently missing member. |
| **3 · Switch the promotion writer** | Fast-forward `main` to the selected qualified `develop` SHA and publish the release tag. Keep legacy readers and the old promotion command available for future cuts during rollout. Continue rendering the existing human-facing pages from the recorded facts. | From a clean checkout with trusted receipts present, promote a warmed cut with **zero workspace adoptions, manifest rewrites, historical log-body uploads or rescans, and return merges**. A newer `develop` commit and a competing main promotion cannot overwrite either line. A proposed rollback of the new writer uses ordinary forward history. |

For the pilot, report p50/p95 **seal-to-verified-custody**, **seal-to-redaction-decision** and **eligible-cut-to-main** separately from time waiting for a new test result or a human decision. Also report operator interventions per release, pending bytes by age, retries by cause and peak concurrent requests. An initial service target worth testing is at least 95% of small, policy-eligible snapshots reaching a decision within one minute of sealing on a healthy host. Compare warmed promotions with the current path at the same input and compute budget.

**Decision requested.** I recommend approving increment 1 now and shadowing the inventory before changing branch semantics. The consequential choice is whether `main` should identify the tested product commit while a protected release tag carries the publication record. Saying yes removes the generated return merge permanently and keeps a direct Git route from every release to its evidence.

## Decisions for this run (the user, 2026-12-02)

1. **All three increments.** Build increment 3 as well. The release tag is an alpha release tag for now, and its name and message say so. Build and test the new writer against a stand-in remote (a local bare repository) and stand-in storage. Never move the real `main`, push a tag or promote. Those stay the user's, and the user reviews the work afterwards.
2. **`main` becomes the selected `develop` commit.** Adopt it now: `main` fast-forwards to the exact qualified commit, and the release tag carries the record. There is no generated commit on top and no return merge. Update `llm-dlc/specification.md` (Promotions), `ARCHITECTURE.md`, `CLAUDE.md` and the operating notes in the same commits as the code. Keep the old command and readers working until the user has made the first promotion with the new writer.
3. **Redaction: the cache, not the policy.** Build the detection cache keyed by digest (item 1 of *Redaction with less operator work*), which changes no decision. Items 2 to 4 would change what is published without a person deciding: write them up as a finding with evidence, and don't build them.
4. **The shared transfer budget.** Build one scheduler for the host, for public and private uploads, at the pilot settings (four requests in flight, two writes), and take the measurements before tuning. Promotion uses it and never starts its own pool.
5. **No agent runs it.** The scheduler is code: a host service or the runner's loop, the run's choice, with its reasons. Cases that need judgment show in `pipeline.py status` and reach the watcher. Shape that surface so a dedicated custody agent could take it over later. The run's report says whether one is warranted, based on the pilot's intervention counts.

[finding]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/verification/findings.md#L2053
[build]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/promote.py#L598
[final-scan]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/promote.py#L740
[forward]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/promote.py#L793
[allow]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/allowlist.json
[ck-cache]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/checkpoint.py#L156
[redactor]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/redactor.py#L352
[public-transfer]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/sync.py#L1933
[private-transfer]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/artifacts.py#L1057
[orig]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/promote.py#L237
[archive-contract]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/specification.md#L283
[trailer]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/specification.md#L54
[reader]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/artifacts.py#L1320
[inventory]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/promote.py#L142
[delegation]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/delegation.py#L32
[withdraw]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/sync.py#L2219
[lease]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/artifacts.py#L939
[archive-code]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/artifacts.py#L570
[test-gate]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/promote.py#L765
[landing]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/landing.py#L283
[adopt]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/sync.py#L4582
[enumeration]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/checkpoint.py#L315
[push-ack]: https://github.com/pilifs/in-the-loop/blob/6ddcb7a510261184243bace75b567e5be1af757f/llm-dlc/tools/promote.py#L543
[compare]: https://github.com/pilifs/in-the-loop/compare/692c455f0cc6c5dabec046f22a2bac463ecef28d...6ddcb7a510261184243bace75b567e5be1af757f
[old-release]: https://github.com/pilifs/in-the-loop/blob/692c455f0cc6c5dabec046f22a2bac463ecef28d/llm-dlc/artifacts/2026/11/27/promotion-20261127T164334Z-cad5e5ac5380.json
[fold]: https://github.com/pilifs/in-the-loop/commit/a30a1cba87f5188dcaca27be58d3a4e926c421f9
[r2]: https://developers.cloudflare.com/r2/reference/consistency/
[r2-limits]: https://developers.cloudflare.com/r2/platform/limits/
[github-secrets]: https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository
