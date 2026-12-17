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
The [signing API](bundle.py) replays the complete receipt before creating private openings, including for an in-memory report from a script.
The owner checks a returned child on its complete numbered history before translating exceptions back to private identities.
A numeric zero in a Boolean field, a changed representation of a step time or a different parent invalidates that comparison.
The output under `peer/` contains a signed data file and an offline Python reader.
The reader is built from an explicit set of source files in this checkout.
Use a trusted build of the reader, or verify its digest independently before running it.
Keep the original and `openings.private` with the publisher.

**All files remain private by default.** No command transmits data or grants publication rights.
Numbered jobs still reveal purpose, status, the exact timing inputs and observations, any progress samples, the existence of a matching notification and promotion coverage.
Anyone with the source revision can reconstruct every numbered identity in job order. Timings may also identify jobs.
Treat the choice of audience as a disclosure decision.

## Review only the crossing jobs

A reviewer can check selected decisions without receiving the whole numbered history.
The publisher opts in at import time. The same ephemeral key signs the ordinary v1 package and a separate small index.
Earlier packages remain usable in full. An index created after the key disappears cannot carry that signature.

Start from the [1.51× example](README.md#compare-many-time-policies) with `factory.loop` and `choice.json` under `$out`.
Use separate private paths. This example shows what the owner and recipient run locally.

```sh
tool=llm-dlc/tools/loop.py
python3 "$tool" pack "$out/factory.loop" "$out/choice.json" "$out/numbered.loop" \
  --private "$out/openings" --index "$out/index" > "$out/signer"
pin=$(awk '/fingerprint/{print $NF}' "$out/signer")
python3 "$tool" select "$out/index" --package "$out/numbered.loop" --publisher "$pin" \
  --match crossing --out "$out/crossings"
python3 "$tool" reader "$out/reader.pyz"
```

The owner has replayed the entire package and checked the signed index against every row.
For the recipient, only `crossings`, a trusted reader and the independently obtained fingerprint are necessary.
Set `pin` from that independent channel. The reviewer supplies the query again.
A valid answer to a narrower request cannot stand in for all crossings.

```sh
python3 "$out/reader.pyz" select "$out/crossings" --publisher "$pin" --match crossing \
  --protect "$out/exceptions.json" --json
```

The five rows reproduce their decisions, including the open worker outcomes.
The reader checks the proof for those positions, ensures no hidden subtree reports another crossing and separates selected counts from publisher totals.
A baseline violation anywhere in the signed totals triggers an alert and exit 1, even when its row is withheld.
For a separate private opening, the owner can use `disclose` as above with the numbered package, original and openings.
The recipient adds `--open PATH` to the same query. The opening must identify a selected job. Only `--json` prints its contents.

The optional `--protect` returns an **unsigned** proposal to keep the original rule on every changed, assessed job in the selection.
It prints the SHA-256 of the returned file, including its final newline. Give that pin to the owner separately.
Another reader with the selection can reproduce the exact proposal using just the pin.
Set `proposal` to the independently received digest.

```sh
python3 "$out/reader.pyz" select "$out/crossings" --publisher "$pin" --match crossing \
  --expect-patch "$proposal"
python3 "$tool" diff "$out/numbered.loop" --publisher "$pin" --patch "$out/exceptions.json" \
  --expect-patch "$proposal" --check --save "$out/revised.json"
python3 "$tool" verify "$out/numbered.loop" "$out/revised.json" --publisher "$pin" \
  --against-git --restore "$out/restored.json"
```

**Disclosure limits.** A selection is private. It reveals the revision, policy including numbered exceptions, totals, source gaps, positions, selected timing inputs and notification counts.
Each omitted subtree reveals its combined labels, sometimes for a single neighbour.
The recipient verifies membership and coverage **under the publisher's labels**.
Replaying hidden rows, checking omitted classifications or establishing the original report digest requires the full package.
The index cannot establish that every real attempt was imported or that an outside worker acted.

### Check the exact edited decisions

Two proposals can remove the same number of crossings while protecting different jobs.
The `factory-time-exceptions/v2` proposal carries the original signed `index`, the sorted `keepJobs` including inherited exceptions, and a `preview` of all ten totals plus the new `root`.
Each job decision here depends only on that job, its notification and the policy.
Adding a named exception leaves every other decision unchanged.
The reader [revises the tree](../../../engine/README.md#revise-a-disclosed-projection) at those exact positions using complete replayed rows, including the delivery decisions.
An exception can expose missing warning evidence and leave an outcome unknown.

The owner supplies the numbered package and `--publisher`.
The reader verifies both signatures, the parent report and the entire parent index.
It permits additions only for changed jobs and checks the proposed totals and root against a complete replay.
The publisher signed the parent alone. The exception file contains no row bodies or openings.
Its root covers the ordered decisions. The ordinary saved receipt separately commits to the whole report, including the fork summary.
Older v1 browser and selection proposals remain readable with their original count checks.
Use `--expect-patch` to detect a substituted file, including a replacement with an older format.

For repeated edits on one verified selection, keep the view in memory.
This example uses the five crossings above. Omitting the argument to `protect` includes every disclosed change.

```python
from loop_review import bundle, encode, selection

view = selection.Disclosure(bundle.read(crossings_path), publisher_fingerprint)
one = view.protect(["job-000221"])
two = view.protect(["job-000221", "job-000222"])
assert one["preview"]["crossings"] == 4 and two["preview"]["crossings"] == 3
patch_bytes = encode(two) + b"\n"
```

### Open just the first crossing

A teammate can check where to begin without receiving later rows.
The owner uses the same signed index and numbered package as above.

```sh
python3 "$tool" select "$out/index" --package "$out/numbered.loop" --publisher "$pin" \
  --first --match crossing --out "$out/first"
```

The recipient checks this one file with a trusted reader and the independently obtained publisher fingerprint.

```sh
python3 "$out/reader.pyz" select "$out/first" --publisher "$pin" \
  --first --match crossing --protect "$out/one-exception.json" --json
```

At 1.51× the first of five crossings is job 221 in job ID order.
The proof authenticates that position and excludes a matching label on every earlier subtree.
Job 222 also crossed. Its valid opening fails the first-match check.
The returned exception protects only job 221. The owner can use the same `diff --patch` procedure to check the four remaining crossings.

Repeat `--match` to choose the first position carrying **any** requested label.
For instance, `--first --match open` finds job 149, the first changed worker request.
A first-match query cannot include `--job`. When there is no match, the signed root alone covers the negative answer.
The packet uses the ordinary selection format. A recipient asking for all matches still rejects a partial response.

In the JSON result, `firstFor` records the requested labels. `completeFor` still requires all occurrences of a label to be visible.
This check relies on the publisher's labels for hidden jobs. It does not establish wall-clock order or a new worker outcome.

### Combine disclosures without the package

A reviewer already has some of the jobs. A teammate sends a second selection under the **same signed index**.
Use the independently obtained publisher fingerprint to check both packets.
The original publisher can reproduce this example from the 1.51× package.

```sh
python3 "$tool" select "$out/index" --package "$out/numbered.loop" --publisher "$pin" \
  --job job-000100 --job job-000221 --job job-000222 --job job-000224 --out "$out/a"
python3 "$tool" select "$out/index" --package "$out/numbered.loop" --publisher "$pin" \
  --job job-000224 --job job-000227 --job job-001665 --job job-004030 --out "$out/b"
```

With just the two packets, a trusted reader and the fingerprint, extract all crossings.
Then keep only the earliest crossing in a smaller packet.

```sh
python3 "$out/reader.pyz" select "$out/a" --combine "$out/b" --publisher "$pin" \
  --match crossing --out "$out/joint" --protect "$out/changes.json"
python3 "$out/reader.pyz" select "$out/joint" --publisher "$pin" \
  --first --match crossing --out "$out/earliest"
```

The first command checks every path, including paths outside the requested result.
It replays each distinct job once to prepare the combined view.
It then rechecks the extracted packet before writing it.
Job 224 appears once. Jobs 100 and 4030 return to hidden ranges.
The five selected rows and the narrower one-row packet match direct extraction from the full package byte for byte.
Neither output carries private openings. The original index, including its totals, stays signed by the publisher.

Repeat `--combine` to add further packets. Use `--out` alone to narrow a single packet.
With neither option, verification still requires the exact requested subset.
A conflicting overlap, changed signature or missing required match fails before output.
For instance, asking for the first crossing with only packet B identifies jobs 221 through 222 as a missing range.
An independently supplied opening can be checked only for a job in the result.

A hidden range with a given label accounts for at least one occurrence and at most the length of the range.
The reader checks those bounds for the hidden portion of each signed total.
A more detailed disclosure can contradict a total that looked plausible with fewer paths.
Only full replay can check every original classification.

### Find the first crossing after two proposals

Two reviewers want to protect jobs 221 and 222 respectively. Both also want to protect 224.
Start from the five crossings above. Create a packet for each reviewer and a third one for job 227.

```sh
python3 "$tool" select "$out/crossings" --publisher "$pin" --job job-000221 --job job-000224 \
  --out "$out/left" --protect "$out/left.patch"
python3 "$tool" select "$out/crossings" --publisher "$pin" --job job-000222 --job job-000224 \
  --out "$out/right" --protect "$out/right.patch"
python3 "$tool" select "$out/crossings" --publisher "$pin" --job job-000227 --out "$out/next"
```

Use the separately received proposal digests as `left` and `right`. The same job can appear in both proposals.
Every proposal must independently reproduce against the **same signed parent**, including its inherited exceptions, exact root and totals.
The reader replays each distinct replacement once for that calculation. These job-specific exceptions commute because changing one cannot affect another row.
The reader never combines the authors' counts by addition.

```sh
python3 "$out/reader.pyz" select "$out/left" --combine "$out/right" --publisher "$pin" \
  --after "$out/left.patch" "$left" --after "$out/right.patch" "$right" \
  --protect "$out/three.patch" --out "$out/three"
python3 "$out/reader.pyz" select "$out/three" --combine "$out/next" --publisher "$pin" \
  --after "$out/left.patch" "$left" --after "$out/right.patch" "$right" \
  --match crossing --first --out "$out/four"
```

With no label query, `--after` asks for exactly the edited jobs. The first command returns their combined proposal.
The second finds job 227, the first of two remaining crossings in job ID order.
Without the third packet the reader stops at the missing range 225 through 256.
The four-row packet still carries the original signed index. A peer can repeat the query with the two input patches or with the combined patch and its separate digest `three`.

```sh
python3 "$out/reader.pyz" select "$out/four" --publisher "$pin" --after "$out/three.patch" "$three" \
  --match crossing --first --protect "$out/four.patch" --json
```

The top-level rows describe the original selection. The `after` object lists the input pins, combined proposal digest, predicted totals and root, replacement rows and matching job IDs.
An edit can itself become a match, for example when restoring a budget exposes a missing warning.
`--protect` and `--expect-patch` apply to **all changed original decisions in the resulting packet**. Here they include 227 as well.
The owner uses `diff --patch` with the matching digest and full package as above before relying on the proposal.
Neither the publisher signature nor a digest on an unsigned proposal establishes who proposed it.

The script equivalent is `packet, result = view.after([(raw, sha256)], ["crossing"], first=True)` with the exact proposal bytes, including the final newline.
Repeat with `selection.verify(packet, pin, ["crossing"], first=True, after=[(raw, sha256)])`.
Omit `first` to require every matching job. A label query after edits cannot include `--job`.

### Index and selection format

Both documents use the existing canonical JSON encoding and final LF.
The detached `factory-review-index/v1` body commits to the v1 manifest, projected history, original history and report digests, revision, policy, source gaps, totals, reader digests, public key and [Merkle root](../../../engine/README.md#check-a-selection-against-a-growing-journal).
The signature covers the body exactly as for a package.
The root is `[count, [mask, digestHex]]`. The application digest is SHA-256 over the encoded **complete numbered report row**, including the input commitment and any delivery comparison.
Label bits 0 through 8 correspond in order to `intended`, `unexpected`, `unknown`, `violation`, `open`, `crossing`, `passed-crossing`, `inbox-change` and `inbox-open`.

A `factory-review-selection/v1` document holds the signed index, an ordered `inputs` list of pairs (numbered fact, inbox counts or null) and a `hidden` list of mask and digest pairs.
The reader derives zero-based positions from the one-based job aliases and reconstructs every disclosed row with the pinned rules.
Repeat `--match` or `--job` to request the union. Neither additional rows nor omissions are accepted.
A query matching nothing can be checked with a single opaque root.
[The adapter](selection.py) calls the Rust index or the [independent source reader](merkle.py). Compare the paths on an existing import with

```sh
ITL_ENGINE=rust python3 engine/review_benchmark.py --selection "$out/numbered.loop" "$out/index" "$pin"
ITL_ENGINE=python python3 engine/review_benchmark.py --selection "$out/numbered.loop" "$out/index" "$pin"
```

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
