# Review a policy with a teammate

**Which passing jobs would newly need a watcher’s attention?**
Try an earlier duration warning for test jobs.
The first proposal changes 24 recorded warnings, including 23 outside that scope.
A reviewer can narrow it to one and return a 429-byte proposal without seeing any job names.

[What happened in the factory](../../loops/getintheloop-north-star-results.md#one-new-inbox-flag) · [Time policy and capture](README.md)

## Prepare the review

Use a full local checkout and Python 3.11 or later with `cryptography` 40 or later.
The example uses the same pinned input as the time comparisons.
The optional `--promotion` check requires the local annotated tag and its ancestry.
Leave that option out to work without promotion evidence.

```sh
tool=llm-dlc/tools/loop.py
examples=llm-dlc/tools/loop_review/examples
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/notification.XXXXXXXX")
mkdir "$out/peer"
python3 "$tool" capture "$out/original.loop" --rev 73efcaffb19e9e7c4bdada73914ec6077f4510e9
python3 "$tool" pack "$out/original.loop" "$examples/test-warnings.json" "$out/peer/test.loop" \
  --private "$out/openings.private" --promotion 76d884bd406166511ed44d3416df8898fc43b37b
python3 "$tool" reader "$out/peer/reader.pyz"
```

Every output needs a fresh path.
The publisher rebuilds the Git history, checks the source receipt and compares the original decisions with their numbered equivalents.
The output under `peer/` contains a signed data file and an offline Python reader.
The reader is built from an explicit set of source files in this checkout.
Use a trusted build of the reader, or verify its digest independently before running it.
Keep the original and `openings.private` with the publisher.

**All files remain private by default.** No command transmits data or grants publication rights.
Numbered jobs still reveal purpose, status, the exact timing inputs and observations, any progress samples, the existence of a matching notification and promotion coverage.
Anyone with the source revision can reconstruct every numbered identity in job order. Timings may also identify jobs.
Treat the choice of audience as a disclosure decision.

## Check notification coverage

Ask for a private account of which current attempts and notification files the importer could pair.
Use new paths for both outputs.

```sh
python3 "$tool" capture "$out/times.loop" --rev 73efcaffb19e9e7c4bdada73914ec6077f4510e9 \
  --inbox-audit "$out/coverage.json"
```

The [importer](inbox_capture.py) checks the current sealed attempt and the collector copy while the reconciled job is in memory.
The [inventory check](../../../engine/src/bindings.rs) requires a unique destination, the correct job and a match to the exact expected bytes including the final newline.
The JSON binds the revision and both input digests. Its digest covers the canonical JSON without the final newline.
`pack` and `verify --against-git` print the same coverage count and digest on stderr.
The audit is separate from the signed review. Keep it private because it identifies jobs and paths.

* `summary.byJob` covers every job. `Unscoped` means there is no assembly recipient. `NoCurrentAttempt` counts scoped jobs without a usable attempt ID.
  `Unbound` means a current attempt lacks sufficient verified evidence to predict the file. `Missing` means the expected bytes are known and the file is absent.
  `absent` lists every current attempt whose destination was absent, including unbound attempts.
* `summary.files` counts every path listed under notifications. `rejected` identifies each file left out of the review.
  A conflicting digest, wrong job, ambiguous destination or unreadable record cannot supply a flag decision.
  `EarlierAttemptClaim` names a superseded attempt at the claimed producer's path. Its contents have not been verified as a current notification.
* The two counts answer different questions. A missing file can predate notification capture.
  Even an exact match cannot establish who read a notification or acted on it.

## Try a fork offline

From an authorized copy of `peer/`, set `pin` to the fingerprint printed by the publisher, obtained separately.
Without `--publisher "$pin"`, the reader checks internal consistency and labels the signing key as unpinned.

```sh
python3 reader.pyz verify test.loop --publisher "$pin" --html review.html
```

Open the generated HTML locally.
**Inbox changes** selects job 003296, a passing test with a 1.50× ratio and no competing alerts.
**Keep original for this job** removes the attention change.
Reset, then **Limit changes to test jobs** to keep that one change and remove all 23 surprises.
**Save proposal** downloads the exceptions, the exact parent binding and the preview counts.
Use the downloaded path for `patch` below.

```sh
python3 reader.pyz diff test.loop --publisher "$pin" --patch "$patch" --check --save narrowed.json
python3 reader.pyz verify test.loop narrowed.json --publisher "$pin" --html narrowed.html
```

The reader recomputes the proposal from the policy and refuses a different parent or preview.
The browser selects between two precomputed decisions per job.
This works because each job’s admission is fixed and exceptions only restore the original rule.
For a different threshold use `diff test.loop --warning 1.4` or another policy edit.
Use `--from-review narrowed.json` for a further fork.
For an ordinary unnumbered HTML report supply its history and `--from-review` receipt with `--patch`.
A proposal from such a report can include real job IDs.

## Open one record and return the change to the author

The publisher can prepare an opening after a reviewer identifies a consequential job.
An opening includes the original projected record, source locators, available queue lineage and the linked notification digests.
A second opening can identify the queue-to-promotion example, job 003337.
An HTML report embeds **every** supplied opening, regardless of the active filter.

```sh
python3 "$tool" disclose "$out/peer/test.loop" "$out/original.loop" --private "$out/openings.private" \
  --job job-003296 --out "$out/pulsar.json"
python3 "$tool" verify "$out/peer/test.loop" --open "$out/pulsar.json" --job job-003296
```

After a reviewer returns `narrowed.json`, the author can use the package to look up the original names and rerun both policies.
The following assumes the returned file is under `$out/peer/`.

```sh
python3 "$tool" verify "$out/peer/test.loop" "$out/peer/narrowed.json" --publisher "$pin" \
  --open "$out/pulsar.json" --against-git --restore "$out/original-narrowed.json"
python3 "$tool" verify "$out/original.loop" "$out/original-narrowed.json" --check
cmp "$examples/test-only.json" "$out/original-narrowed.json"
```

The restored receipt describes the original time decisions.
Keep the signed package and the numbered receipt for watcher and promotion evidence.
The review leaves budgets, dispatch and publication unchanged.

## What is bound

The [package](bundle.py) is a single canonical JSON document followed by LF.
Each digest below is lowercase SHA-256 over the bytes of [the canonical encoder](__init__.py), without the LF, unless raw bytes are specified.
Encoding uses sorted keys, ASCII escaping, finite numbers and compact separators.

* The manifest `body` binds the schema `factory-review-package/v1`, one raw Ed25519 public key in hexadecimal, the original receipt digest and the reproduced numbered receipt. The detached hexadecimal `signature` covers the encoded body. The fingerprint hashes the raw public key bytes. A new signing key is generated in memory for each import. No signing key survives the command.
* The numbered receipt binds the [engine](engine.py), time rules, history digest, proposals and report digest. The report includes the watcher decision and the code digests used to compare it. A local fork has its own report digest. The signature covers the initial review only.
* The signed history covers all positions in source job ID order. Its [projection](projection.py) creates one alias per job starting at `job-000001`, including gaps and invalid rows. Each commitment hashes the encoded array `["factory-review-opening/v1", originalSha256, index, nonce, fact, notification]`. The index starts at one. Each nonce is 32 fresh random bytes encoded as lowercase hex. The notification is the projected delivery evidence or JSON null. This commitment replaces the context digest for numbered request comparisons.
* An opening supplies that index, nonce, fact and notification and names the signed manifest by digest. The reader checks the commitment and reprojects the record. Repeated, misplaced and cross-package openings fail. `--against-git` additionally compares every projected input, the original history and receipt, delivered evidence, requested promotion and every opening against local Git. Unopened commitments remain opaque.
* [Capture](inbox_capture.py) links only the selected, sealed assembly attempt, matching collector copy and exact notification to its owner. The [v1 delivery comparison](delivery.py) stays pinned by its original source digest. The [same watcher rule](../inbox_policy.py) sees the recorded status, count of other alerts, proposed duration warning and conflicts. A changed worker request leaves the new flag open. The existence of a notification establishes neither consumption nor an agent’s response.
* [Promotion](published.py) checks an annotated tag and its receipt, tree and ancestry, then compares the raw source digests in the two imports. The index must also match, so a later edit to an unrelated row in a day index can suppress a match. Queue evidence additionally requires identical history through launch. The local tag cannot attest to the current remote.

A key pinned independently can identify the signer of this import.
The signing process does not witness execution, authenticate a model or establish that the publisher included every attempt.
The HTML is a convenience view. Verify the package with trusted code before relying on its claims.
