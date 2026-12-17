# Send an edit and the evidence for it

One private file can carry the proposed Python source, its declaration of intent, a signed import with numbered jobs and a second signature chain covering local process responses.
A teammate can verify it without a checkout or permission to run the edit.
[Three drafts of one warning change](../../loops/getintheloop-north-star-results.md#three-drafts-in-one-review)

## Record

Use a trusted Linux checkout with Python 3.11 or later, cryptography 40 or later and Bubblewrap.
Run only trusted local source.
The file includes **both source files verbatim**, including comments.
Review them before sharing.
Job names are withheld, though timings and order can identify work.
Keep the openings folder private and separate.

With the unedited checkout this tests preservation.
The first run reads the [reference history](impact.md) from local Git.

```sh
tool=llm-dlc/tools/loop.py
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/proposal.XXXXXXXX")
python3 "$tool" propose --private "$out/original" --out "$out/edit.loop" --check
```

For a proposed change to test warnings, try two local edits against that same import.
Set `publisher` to the fingerprint from the first command.
A new import has a new identity.
Use the numbered receipt for that import, or supply a matching [signed package and review](sharing.md) from an earlier comparison.

```sh
import="$out/original/import.loop"
python3 "$tool" diff "$import" --publisher "$publisher" --warning 1.25 --allow test \
  --keep build --keep legacy --keep maintenance --keep resolve --keep verify --save "$out/intent.json"
sed 's/return rules.warn(ratio)$/return rules.warn(ratio, threshold=1.25 if purpose == "test" else 2)/' \
  jobs/runner_time.py > "$out/strict.py"
sed 's/return rules.job_limit(estimate, resources, ceiling)$/return rules.job_limit(estimate, resources, ceiling, multiplier=1)/' \
  "$out/strict.py" > "$out/accidental.py"
python3 "$tool" propose "$import" --publisher "$publisher" --intent "$out/intent.json" \
  --candidate "$out/accidental.py" jobs/timeout_policy.py \
  --candidate "$out/strict.py" jobs/timeout_policy.py --out "$out/test.loop"
```

Alternatively, start a new import with `--private NEW_DIR --intent ORIGINAL_RECEIPT`.
The writer reproduces the original receipt and translates the policy and its parent to numbered jobs.
Without an intent, the expectation is preservation, even when the imported history came with another proposal.
A proposal with no `--candidate` uses the checkout's two files.
Every process must return and every limit must respect its ceiling.
Add `--check` to require every edit to match its declared intent and the generated controls as well.
A mismatch leaves the evidence available.

## Read

Give the recipient the review file and, separately, its SHA-256 from a trusted source.
They can use their own checkout or [build a trusted reader](README.md#share-and-verify).
The reader needs Python and cryptography.
It works without Git, network access, worker tools or Bubblewrap.

```sh
python3 -I reader.pyz review test.loop --expect "$sha" --html all.html
python3 -I reader.pyz review test.loop --expect "$sha" --attempt 2 --html correction.html
```

The first command exits 1 because the first draft also changes worker budgets.
The second checks the correction and exits 0.
Each page includes **both** comparisons.
Choose an attempt to switch between the corresponding source diff, calls, open outcomes and job evidence.
The original scope of the command's verdict stays visible.
The reader verifies every returned report, even when checking just one.
An incomplete registration cannot pass either check.

Before appending a start, completion or report, the [local writer](exchange.py) stages the signed record with the [exchange rule](../../../engine/README.md#follow-signed-exchanges).
A refused transition writes no bytes. A new request becomes available only after sync, and the same applies to clearing it.
An interrupted write or failed sync stops further appends even if the file appears complete.
Treat the last record as uncertain until its durability is established. A visible start alone cannot justify retrying the process.

`--expect-witness KEY` can replace or accompany the file pin.
It lets a reader examine a signed prefix when recording stopped.
`--publisher KEY` also requires an independently supplied import key.
A file pin alone says which bytes to expect.
The two keys are then marked unpinned.
Use `--open FILE` to verify a separate [opening](sharing.md#open-one-record-and-return-the-change-to-the-author) against the same signed import.
The original import and its private openings are `import.loop` and `openings.json` in the private folder.

Only `--check-runner` also asks **the trusted reader's own** runner functions to reproduce the selected answers, including both source digests.
Use a separate trusted build with those exact sources.
Never run a program from an incoming review.
The import publisher vouches for the historical import.
The witness reports the local exchanges, with no assurance of independent execution, deployment or disclosure of other registrations.

## Compare signed implementations

Where did two implementations first disagree, and which worker request changed in replay?
Use `--compare FILE SHA256 ATTEMPT` on an explicitly selected attempt. The second file can be a fresh journal with a different key and a different candidate order.
The two attempts can also be in the same journal.

Try the [repair example](examples/repair/correction.loop). The first draft returned 60 seconds for an input that the third draft gave 14,396 seconds.
That call came from the later audit. The single worker request in the original comparison stayed the same.

```sh
tool=llm-dlc/tools/loop.py
file=llm-dlc/tools/loop_review/examples/repair/correction.loop
pin=a10bb30a49835d8ee68bf84369ab46167419baa17610f73d05d3333eaf785697
python3 "$tool" review "$file" --expect "$pin" --attempt 1 --compare "$file" "$pin" 3
```

For a larger example, compare two separate signed implementations from the same private page.
Use a checkout with the [December inputs](reference.md) or add `--basis HISTORY DEPENDENCIES` to use local files offline.
The built-in Tika example selects attempt 2 and checks its separate worker observation.
The Hop reference restores against that same original page. Only the two source reviews enter the comparison.

```sh
hop=llm-dlc/tools/loop_review/examples/hop-review.ref
hop_pin=45fd5604a1f4fea7d8d1c87871bbe0e5f4ecd01905aea0c44f8ddc8fceab7ef4
python3 "$tool" review --example tika --compare "$hop" "$hop_pin" 1
```

The first affected question is Hop's `legacy`. Its test worker went from 5,280 to 2,640 seconds.
Look at positions 295 and 297 in the two budget batches. The same input occurs at different positions because each selection generated its own controls.
The comparison identifies six different worker requests and seven changes to question support.

**Use trusted pins for both complete journals.** A [detached reference](reference.md) uses the digest of the restored journal.
Keep the output private. It includes job names on a private page.
A page must match byte for byte, including its initial selection. Two returned selections may differ and each must reproduce.
Add `--scope FILE` to require that exact selection on both sides.
An ordinary signed import or a repair needs the same registration apart from the list of candidates.
A combined review with separate intentions per program has no shared declaration here.

Add `--json` for `factory-review-comparison/v1`.

* `before` and `after` identify the witness, journal, selection, attempt, program and signed rounds. Attempt numbers start at one. Input, job and question positions start at zero.
* Each entry of `rounds` covers the sorted union of the two batches, including controls. Compare the canonical input bytes. `representation` counts distinct answers with the same effective seconds. For example, 300 and 300.0 may generate different follow-up calls. A missing start gives a null comparison for that round. Common calls without two answers stay unresolved.
* `jobs` compares complete worker request digests, individual warning decisions and inbox flags. A shared call result can be available to one job and withheld from another. `beforeOnly` and `afterOnly` mean the observation was available on only one side. Two missing observations count as unresolved.
* `questions` gives changes of support on linked questions and counts unlinked ones separately. Follow the first changed question's route to its worker. Its `request.call` gives the input, answer and position in each authenticated round. The first job in history order may be unrelated to that question.
* `ok` requires both registrations to close, both selected reports to verify and the second attempt to meet its own declaration and controls. The earlier implementation can be a counterexample. Conflicting reports for the same program and selection fail. Each side retains its own acceptance status.

A nonpassing comparison exits 1. Without both signed reports the reader withholds worker and question comparisons.
A bad pin, signature, context or report anywhere in either journal prevents output.
The second file and its reconstructed journal each have a 64 MiB limit.
These observations establish neither independent execution nor the result of any changed worker request.
To detect conflicting copies of one registration, [reconcile the signed envelopes](#reconcile-copies-from-different-readers) instead.

### Check another implementation on a warm reader

With [`review --forks`](forks.md) and an explicit attempt, send a signed reference as text inside one JSON line.
The reader opens no path from a request. The response has `kind` set to `reviewComparison`.
Inspect each response's `comparison.ok`. The process exit status describes the starting review.

```sh
python3 - "$hop" "$hop_pin" <<'PY' | python3 "$tool" review --example tika --forks
import json, sys
from pathlib import Path
print(json.dumps(dict(review=dict(reference=Path(sys.argv[1]).read_text(), sha256=sys.argv[2], attempt=1))))
PY
```

In a Python script with `PYTHONPATH=llm-dlc/tools`, call `check = proposal.comparisons(journal_bytes, journal_sha256, attempt)` from `loop_review.proposal`.
Then call `check(peer_bytes, peer_sha256, peer_attempt)` with a complete journal or detached reference.
Supply `audit=True` to compare the result with a separate full replay of the second journal.
For a shared page the [incremental reader](../../../engine/README.md#compare-independent-call-histories) performs this check every 32 comparisons.

## Follow a review as records arrive

`review --follow` consumes signed JSON lines from standard input.
It can follow a source, repair, combined or question review.
Use a trusted copy of the witness fingerprint even when you already know the final file digest.
Keep the input and progress private. Never execute received source.

Try the three-attempt [repair example](repair.md) from the repository root.
The first command ends while the last candidate still owes its report.
It returns 1. The second rechecks the saved prefix and consumes only the last line from the pipe.

```sh
tool=llm-dlc/tools/loop.py
journal=llm-dlc/tools/loop_review/examples/repair/correction.loop
issuer=6f2b3cb76b7a964fc752daa19e6e1d73d5779b24004e4786028eee927d7be710
final=a10bb30a49835d8ee68bf84369ab46167419baa17610f73d05d3333eaf785697
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/progress.XXXXXXXX")
head -n 21 "$journal" > "$out/before"
python3 "$tool" review --follow --expect-witness "$issuer" --attempt 3 < "$out/before" > "$out/progress"
prior=$(python3 -c 'import json,sys; print(json.loads(list(sys.stdin)[-1])["transcriptSha256"])' < "$out/progress")
tail -n 1 "$journal" | python3 "$tool" review --follow --resume "$out/before" "$prior" \
  --expect-witness "$issuer" --attempt 3 --expect "$final"
```

A script can keep the pipe open, write a whole signed record including its LF and read one flushed JSON line in return.
The reader keeps the checked registration and current comparison in memory while waiting.
Each `factory-review-progress/v1` update includes the following fields.

* `records`, `bytes` and `transcriptSha256` cover the prefix through this record, including all line endings. Retain the digest independently of the input file.
* `attempts` shows each program digest, latest round and available counts. No source, job rows, arguments or answer values appear in the progress feed.
* `next` names the expected start, answer, report or end of input. An answer can be missing even when the request was signed.
* While an answer is outstanding, `pendingRequest` names the exact signed start. Its `recordSha256` covers the entire canonical record without the final LF. Together with the zero-based `sequence` and effect `ordinal` it identifies this request even if two attempts ask identical questions. The registration occupies sequence zero. Each start currently issues one request at ordinal zero.
* `pendingRequest.questionsSha256` identifies the questions. A signed start leaves execution uncertain. Never retry a request on the strength of a missing completion.
* `final: false` means provisional. Even after the last report the reader still needs EOF and must check any supplied `--expect` digest. A malformed record, trailing bytes or a pin mismatch stops the stream without a final result.
* At EOF one additional line has `final: true`. Only that line has `ok`, `matched` and `complete`. A valid but incomplete prefix reports the outstanding obligation and exits 1. Selecting one attempt cannot hide omissions from a later attempt.

Use `--resume FILE SHA256` after losing the reader. A new process authenticates and replays the prior file once.
It emits one update at the supplied pin before accepting the first new record.
An outstanding request keeps its original identity across the cut. A verified answer or recorded failure clears it.
Supply only successor records on stdin. Duplicates, wrong parents and missing records break the chain.
The stream accepts at most 64 MiB per line. Use ordinary file review for larger registrations, HTML, private attachments or forks.
A trusted digest identifies one disclosed history. This local protocol cannot establish that no other history exists.

## Reopen the review at a signed request

Add `--save-series FILE` to `review --follow` in a [compiled checkout](../../../engine/README.md#use-the-engine-from-python).
The Rust writer records each signed line as an extension of the preceding version.
The final progress record returns `seriesSha256` after writing the file.
A well-formed incomplete prefix can be saved. A bad signature, malformed record or wrong final pin prevents that write.
A previous file is never overwritten. The series is a private transfer, with no automatic publication or changes to archive retention.

Try this from the repository root. In the repair example, record 20 starts the third attempt's last round.
The two remaining records answer the request and confirm the report.
The following commands capture all 22 versions, then restart a trusted standalone reader at version 20.
Use an isolated Python installation with cryptography 40 or later.

```sh
tool=llm-dlc/tools/loop.py
journal=llm-dlc/tools/loop_review/examples/repair/correction.loop
issuer=6f2b3cb76b7a964fc752daa19e6e1d73d5779b24004e4786028eee927d7be710
final=a10bb30a49835d8ee68bf84369ab46167419baa17610f73d05d3333eaf785697
prefix=b2177f2c7a817ed9a2967fedb7a065cccf7b75583b0e79799d7a16657d3ea1c5
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/series.XXXXXXXX")
ITL_ENGINE=rust python3 "$tool" review --follow --expect-witness "$issuer" --attempt 3 \
  --save-series "$out/cuts" --expect "$final" < "$journal" > "$out/progress"
transport=$(python3 -c 'import json,sys; print(json.loads(list(sys.stdin)[-1])["seriesSha256"])' < "$out/progress")
python3 "$tool" reader "$out/reader.pyz"
tail -n 2 "$journal" | python3 -I "$out/reader.pyz" review --follow --attempt 3 \
  --resume "$out/cuts" "$prefix" --series 20 "$transport" --expect "$final" --expect-witness "$issuer"
```

The first update after restart names the same pending request as update 20.
Later versions in the file cannot answer it. The reader requires the signed successor lines on the pipe.
With empty standard input the same command without `--expect "$final"` reports an incomplete registration and exits 1.
With `--resume`, a new `--save-series` includes the replayed prefix too.

To review a complete member directly, supply its position, the pin of the whole series and the independent original journal pin.
Ordinary registration, signature, program, report and selection checks still apply.

```sh
python3 -I "$out/reader.pyz" review "$out/cuts" --series 22 "$transport" \
  --expect "$final" --expect-witness "$issuer" --attempt 3 --save-journal "$out/copy"
cmp "$journal" "$out/copy"
```

### Reconcile copies from different readers

Two readers may have stopped at different points. Check that both saw the same signed records up to the shorter copy.
The [replay planner](../../../engine/README.md#check-overlapping-journals) only skips a replay after authenticating the shorter file's bytes at a verified record boundary.
It retains every distinct continuation of the same registration, even two reports with identical content and different witness clocks.

Using the files above, try both forms. The first checks all 22 members in a single replay.
The second gives the reader three files in no particular order. One ends at an outstanding request and the other two are identical.

```sh
python3 -I "$out/reader.pyz" review --reconcile-series "$out/cuts" "$transport" \
  --expect-witness "$issuer" --attempt 3 --expect "$final" > "$out/all.json"
head -n 20 "$journal" > "$out/paused"
python3 -I "$out/reader.pyz" review --reconcile "$out/copy" "$out/paused" "$journal" \
  --expect-witness "$issuer" --attempt 3 --expect "$final" > "$out/three.json"
python3 -I - "$out/all.json" "$out/three.json" <<'PY'
import json, sys
from pathlib import Path
for path in sys.argv[1:]:
    result = json.loads(Path(path).read_bytes())
    print(len(result["members"]), "files,", len(result["tips"]), "distinct ends")
    assert result["ok"] and not result["forks"]
    print(result["positions"][19]["pendingRequest"])
PY
```

Supply the witness fingerprint independently. As in ordinary review, you can also pin a publisher or a question page and selection.
Use `--expect` to require one particular journal among the maximal copies. A past prefix alone cannot satisfy that pin.
In a script call `proposal.reconcile(copies, issuer, selected=3, expected=final)` with original byte strings, or pass the series bytes and `transport=transport` instead.

Read the private `factory-review-copies/v1` result as follows.

* `members` lists the complete file digests in input order. Each `positions` entry describes one distinct verified prefix and identifies a one-based `member` containing it.
  Follow `parent` by `transcriptSha256` to retrace the path. The prefix includes line endings. The individual signed `recordSha256` excludes the LF.
* At the first entry of `forks`, find the last common position by `after`. Its `next` and possible `pendingRequest` describe the obligation before the split.
  Look up the immediate `successors` in `positions`. The event digest covers the canonical event alone. Even when `sameEvent` is true, different signed envelopes are a fork.
* `tips` gives every maximal copy's final attempt counts and separate `matched` and `complete` results. A recorded timeout can be complete.
  Only `ok` establishes one consistent, complete history matching the requested scope. No ordering, length, signature count or successful result breaks a tie.

An inconsistent, incomplete or unmatched set prints the comparison and exits 1.
A bad signature, invalid report, different registration, failed pin or limit violation produces no comparison.
The reader checks up to 65,536 copies of at most 64 MiB each, 1 GiB total expanded and 32 maximal histories. It keeps loose inputs in memory.
A series must itself fit in 64 MiB. A comparison covers only the supplied files.
It cannot establish independent execution or rule out omitted attempts or histories.

### Transfer another file to the same reader

Use `series --add` for whole files, including different branches, older captures, references or reports.
The writer finds identical blocks even when the surrounding bytes change.
Use `--after BASE SHA256` to write only the suffix. Here the recipient already has the cuts.

```sh
later=llm-dlc/tools/loop_review/examples/repair/complete.loop
ITL_ENGINE=rust python3 "$tool" series "$out/tail" --after "$out/cuts" "$transport" --add "$later" > "$out/added"
joined=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["sha256"])' < "$out/added")
(set -C; cat "$out/cuts" "$out/tail" > "$out/joined")
python3 -I "$out/reader.pyz" series "$out/joined" --expect "$joined" --audit
python3 -I "$out/reader.pyz" series "$out/joined" --expect "$joined" \
  --get 23 e354ec4d29a5bb28e1c5ddb88584306b300bb3e6684ad987dfefe09a711eea68 --out "$out/complete"
cmp "$later" "$out/complete"
```

* Keep the original pins separately. The examples take the outer pins from a local writer. For a transfer, obtain the expected pins through a trusted channel.
* The writer reports the joined `sha256` and `bytes`, the preceding member count `after`, `baseSha256` (null for a new series), `addedSha256`, `addedBytes` and the new `members`.
  Each member is a triple of full file SHA-256, original size and exclusive end offset in the joined series. Positions start at 1.
  For a framed history, the file digest includes the framing. The inner history pin used by `replay` covers only its payload.
* `series FILE --expect PIN` checks transport integrity and framing and lists the claimed members.
  `--audit` verifies all member digests, up to 1 GiB of expanded data.
  `--get NUMBER SHA256 --out NEW_FILE` checks one member and writes its exact bytes without interpreting them.
  Checking one member leaves all other member claims unaudited. The [wire format](../../../engine/README.md#itlser01-format) permits 256 MiB per member.
  The script limits each input file, selected member and joined series to 64 MiB.
* Verify permissions for **every file** before creating a series. Anyone with the series can read its other versions too.
  No filename, execution request, evidence classification, signature or relationship between files is inferred by the transport.

## Return to the checkout

An author can turn a selected attempt into a patch for inspection.
The patch includes the rule and the matching [receipt regression](impact.md#keep-a-review-as-a-regression-test).
The command never applies it.
From the local checkout that produced the two drafts above, use the recorded file digest and your trusted copy of the second draft.

```sh
python3 "$tool" draft-patch "$out/test.loop" --expect "$sha" --attempt 2 \
  --runner-time "$out/strict.py" --out "$out/test.patch"
git apply --check "$out/test.patch"
```

For an edit made with [the built-in generator](implementation.md), omit `--runner-time`.
The command generates the local rule from the verified policy.
For a hand-written edit, supply the exact trusted local source via `--runner-time` or `--timeout-policy` as appropriate.
Only a byte match to the selected program permits execution.
The patch writer never extracts executable code from the received file.

For a single review the [writer](review_patch.py) requires the original purpose rule and regression, and either supported timeout policy baseline in the checkout.
For two reviews it can [start from either generated parent](combine.md#apply-the-second-change).
It verifies the complete signed registration and requires a matching selected attempt.
It checks the numbered import against the full reference history and inbox, including both local cache pins.
If the import names a promotion it also recomputes the matches from the local tag and Git trees.
The writer restores the declaration to original job IDs and reruns all three rounds in isolation.
The typed answers must match exactly before the case selector reopens the local receipts.
The patch header identifies the review, selected attempt, numbered report, original report and new case by digest.
An older review may have used the original timeout module.
In a checkout with the checked journal, the writer reproduces that exact review first.
It then repeats the three rounds with the generated edit and local checked journal against the selected receipts.
Every question and typed answer must match, allowing only the known source identity change.
The patch retains the checked journal and names the additional local program separately.
A custom edit to the older timeout policy needs a new review on the checked version.
`--check-runner` still requires an exact source match to the witness.
Keep it private because it can contain original job identities.

A successful patch establishes agreement on the supported observations and controls.
The original worker outcomes remain open wherever the edit changed a request.
The ordinary runner test checks the new expectation once the rule and case are applied together.
[Results for two different changes](../../loops/getintheloop-north-star-results.md#bringing-a-correction-back-to-the-factory)

## Receipt

* Each canonical JSON line is a [witness frame](witness.md#receipt-format) with schema `factory-source-review/v1`.
  The registration binds the complete numbered import, the intent receipt or null and one to six pairs of UTF-8 sources with their program digests in order.
* The [reader](proposal.py) reconstructs each executable **as data**.
  The uncompressed Python ZIP contains the fixed [answer adapter](answer_v1.py) as `__main__.py`, then `runner_time.py` and `timeout_policy.py`.
  No names come from the source.
  The diff uses the original purpose-aware runner and [time rules](time_v1.py) as its reference.
* The [writer](proposal_writer.py) signs and syncs a start with attempt number, program digest, round and question digest before every process.
  A separate response binds its status, elapsed time, exit code and typed answers when available.
  The [source comparison](impact.md#what-the-reader-checks) asks about step limits using **this attempt's** budgets.
  It withholds dependent warnings after a changed request.
  The same comparison rebuilds all three requests offline.
* A successful exchange ends with a signed attempt number and digest of the recomputed impact report.
  A failed process ends just that attempt.
  A missing response leaves its start unconfirmed.
  A missing start or report leaves the remaining work open.
  No effect is dispatched on replay.
