# Witness a runner exchange

The publisher signed the historical import.
A reviewer wants to know which runner answered a later proposal and whether anyone left an attempt out.
A second, local process can sign the proposed order before launching the first candidate and record each exchange as it happens.
A teammate can verify that record without running either candidate.
[Results on the Pulsar test](../../loops/getintheloop-north-star-results.md#two-implementations-and-a-local-witness)

## Register the proposed edits

Use the [1.50 warning review](implementation.md#find-the-first-difference) with its `package`, publisher fingerprint `pin`, `tool` and output folder `out`.
Keep all files private.
The witness requires a Linux checkout with Bubblewrap, system Python 3.11 or later and cryptography 40 or later.
Build both candidates from **reviewed local code** and keep the baseline reader separate.

```sh
python3 -I "$out/baseline.pyz" verify "$package" "$out/warn.json" --publisher "$pin" \
  --challenge "$out/challenge.json"
python3 "$tool" reader "$out/inclusive-candidate.pyz" --runner-time "$out/inclusive.py"
python3 "$tool" reader "$out/strict-candidate.pyz" --runner-time "$out/warn.py"
```

Record the two build digests as `inclusive` and `strict` independently of the executable files.
A candidate receives just the questions.
The challenge also identifies the precise reviewed report and import manifest by digest.
For an unnumbered review, use the private history and receipt without `--publisher`.

```sh
python3 "$tool" witness "$out/challenge.json" \
  --candidate "$out/inclusive-candidate.pyz" "$inclusive" \
  --candidate "$out/strict-candidate.pyz" "$strict" \
  --out "$out/exchanges.jsonl"
```

The witness prints a fresh key fingerprint before starting the first attempt.
Record it separately as `issuer`.
No executable path, job name or script appears in the journal.
Questions, answer values, timings and digests can still identify work.
The five-second limit and six-attempt cap bound the local exercise.
Use only trusted programs.
The process isolation here has no independent attestation or separate machine.

## Verify the exchange

The first command checks **every** registered attempt and returns 1 for the inclusive comparison.
Open the page and switch between the two attempts.
The second command checks the strict proposal alone and still displays both results.
A missing completion invalidates either success claim.
In a JSON summary, `matched` reports whether the selected comparisons passed.
Acceptance (`ok`) also requires the registration to be complete.
The witness distinguishes an absent answer file from an invalid one, including a file over 1 MiB.

```sh
python3 -I "$out/baseline.pyz" verify "$package" "$out/warn.json" --publisher "$pin" \
  --witness "$out/exchanges.jsonl" --expect-witness "$issuer" --html "$out/exchanges.html"
python3 -I "$out/baseline.pyz" verify "$package" "$out/warn.json" --publisher "$pin" \
  --witness "$out/exchanges.jsonl" --expect-witness "$issuer" --attempt 2 --expect-program "$strict"
```

The baseline reader checks the challenge, every signature, the registered range, each response shape, the reported source digests and every returned answer against the reviewed rule.
It reads no executable from the journal.
For a separate reproduction with a trusted build of the strict reader, repeat the second command with that reader in place of the baseline and add `--check-runner`.
This requires byte-identical canonical answers including the two module digests.
The program pin still names the executable that the witness observed.

A signed start records the intention to launch.
An unconfirmed attempt might have run even when no completion survived.
The reader never retries it.
A complete record can include failed attempts.
Selecting a successful one leaves those failures visible.
Neither the key nor the registration guarantees that other registrations were disclosed.
Trusting the key requires an independent reason to trust whoever controls it.
This is a local process observation with no model provider attribution, independent clock or assertion that this code was deployed.

## Older exchanges

An earlier reader combined numerically equal inputs before building the challenge.
That could leave only a generated integer zero even when a recorded duration ratio was a floating-point zero.
The current reader asks about both. It also uses the reported budget type when looking up a step decision.

Earlier signatures and answer pins still identify exactly what was asked.
The verifier reconstructs the old question list only for an exact digest match.
It never infers the missing answer from a numerically equal argument.
Open **Missing inputs** to see each affected job and the first unavailable rule.
An unanswered step also leaves the later warning and inbox comparison open.
A separately established difference on another step remains a difference.

Use `--check` with `verify --answers` or `verify --witness` to fail on an omitted input type,
including a missing generated control, within the checked attempts.
Without that option the reader can verify the original exchange and report the remaining gaps.
Adding `--check-runner` reproduces exactly the questions in that exchange.
To cover omissions, issue a fresh challenge against the same proposal.
[Results on two registrations](../../loops/getintheloop-north-star-results.md#when-the-question-omitted-an-input-type)

## Receipt format

* A `factory-runner-challenge/v1` binds the [normalized questions](implementation.md#keep-the-baseline-reader-separate), reviewed report SHA-256 and signed manifest SHA-256 or null. The [canonical encoding](sharing.md#what-is-bound) applies throughout.
* [The witness](exchange.py) reads each pinned ZIP once, checks the digests of its unique `runner_time.py` and `timeout_policy.py` entries and holds those exact program bytes for launch. A fresh Ed25519 key remains only in the parent process. The fingerprint hashes the raw public key.
* Each line contains a canonical JSON object with `body` and a hex Ed25519 signature over that body. The body holds the schema `factory-runner-witness/v1`, raw public key in hex, zero-based sequence, previous signed record SHA-256 or null, local Unix time in nanoseconds and event. The record digest excludes the LF. Registration binds the full challenge digest and all programs and module digests in order.
* Each one-based attempt has a signed start identifying the program and one terminal event. The writer syncs the directory after creating the file and syncs each record before proceeding.
  It appends the exact body bytes signed. An uncertain write or sync stops further appends.
  A readable last record after such a failure still requires verification. A start alone cannot establish that a process ran. A fresh process runs `/usr/bin/python3 -I -S /candidate.pyz answer /questions.json --out /out/answers.json` with a private network namespace, read-only inputs, system files under `/usr` and an empty output directory. The history and signing key stay outside.
* A completion covers elapsed nanoseconds, exit code when available, status and the canonical typed answer or null. Only a zero exit with a complete matching answer file of at most 1 MiB yields `returned`. The other states are `timeout`, `failed`, `missing` and `invalid`. Diagnostics and invalid bytes stay out of the exchange. A returned answer can disagree with the review.
* [Verification](witness.py) distinguishes missing whole records at the end from a malformed final line, a sequence gap or an invalid signature. A valid prefix leaves work open and returns 1. A missing or damaged registration cannot establish the range. The journal digest in the JSON report covers all file bytes including line endings.

## Verify a signed journal in a script

Use `witness.open_frames(raw, fingerprint, schema)` for a complete byte buffer.
The reader freezes a mutable input once. Extending the buffer afterward cannot extend the verified prefix.
For an ongoing stream use `witness.open_lines(lines, fingerprint, schema)` with the LF removed from each record.
Consume the iterator to the end. The returned position covers only the last successfully verified record.
The protocol for the registered schema determines whether those events form a complete exchange.

The [native reader](../../../engine/README.md#borrow-exact-fields-from-canonical-records) checks the envelope and returns the offsets of the original signed body.
A trusted turn projector can consume an entire canonical signal array separately. The signature still covers every byte of the original body.
The script checks the key, schema and signature before it supplies the event to the application.
The source-only reader checks the same format by re-encoding.
Both readers and the writer reject more than 128 nested objects and arrays, counting the record and its body.
Duplicate keys are invalid. Canonical comparisons distinguish booleans, strings, integers, floats and the sign of zero.
The v1 worker timeout rule still converts effective limits to binary64 when identifying a request.

For a source comparison, `proposal.verify(raw, expected=journal_sha, fingerprint=key, selected=1, keep_bytes=True)` retains the exact JSON bytes used for the selected report digest.
The reader returns `None` for `report_bytes` if the selected attempt has no confirmed report.
A confirmed report can describe a failed check, or a later attempt can still be open. Check `summary["ok"]` before treating the review as a pass.
