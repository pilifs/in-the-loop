# Rebuild a signed review from the repository

Use Python 3.11 or later, cryptography 40 or later and a trusted checkout with the history of `73efcaff`.
Use fresh paths and keep the output private.

```sh
tool=llm-dlc/tools/loop.py
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/review.XXXXXXXX")
python3 "$tool" review --example --html "$work/tika.html" --save-journal "$work/signed.loop"
```

Open **tika.html**. Attempt 1 changes 45 requests when five suffice.
Both edits reach the five JVM questions on Apache Tika #3543.
The original signed review keeps that scope. The [expanded example](scope.md#sign-a-comparison-covering-the-additional-measurements) also follows the registry and control on the same worker.
**Attempt 2** matches the minimum and shows the fresh worker test on the fix and parent.
Select **Original job** to see why four other budgets change with this one.
The local witness signed both source comparisons. The worker counts are a separately pinned import.
A successful test leaves the historical worker outcomes and published questions open.

The restored journal is the original file, including the first attempt.
Use it to [check the submitted job or reimport the four logs](branch.md#return-a-prepared-test-to-a-signed-review) with the original Git objects,
or to [draft the corresponding patch](scope.md#bring-the-selection-into-the-checkout).
The journal digest is the one in the submitted job's `loopJournals` field.

## Share the history once

A recipient with the same history and dependency data can reuse them for other signed question reviews.
A signed review alone can provide both files. Use the complete journal SHA-256 obtained independently.

```sh
sha=b8048171b0a902c162ee3d07ad2eada91fd11adef9c24b5ab8c44f6badf27f94
python3 "$tool" review "$work/signed.loop" --expect "$sha" --attempt 2 \
  --save-reference "$work/change.ref" --save-basis "$work/jobs.loop" "$work/inputs.loop"
python3 "$tool" reader "$work/reader.pyz"
```

**The history, dependencies and HTML include private data.**
A reference still includes the proposed code, selections and recorded answers.
Check authorization separately for every file. Nothing is sent automatically.
The [included reference](examples/tika-review.ref) contains two generated edits, the version 1 rules, the two checked-in selections and signed calls with numeric and Boolean answers.
The [separate test observation](examples/tika-test.loop) contains projected worker facts and digests. It includes no log contents.

From a directory with a trusted standalone reader and the two permitted inputs, no Git or network is needed.
The first command uses the included example and test. The second accepts a reference from another reviewer.
For that command use the sender's independently pinned journal digest and choose the attempt explicitly.

```sh
python3 -I reader.pyz review --example --basis jobs.loop inputs.loop --html tika.html
python3 -I reader.pyz review change.ref --basis jobs.loop inputs.loop --expect "$sha" \
  --attempt 2 --save-journal checked.loop
```

Use `--branch FILE SHA256` with the second command to include a separately checked observation.
Use `--from-git` in place of `--basis jobs.loop inputs.loop` in a full checkout for references to the December cohort.

## Use the original review page

If you already have the private starting page for an implementation review, the [reference reader](review_reference.py) can use it as both inputs.
Keep the exact page whose digest the witness recorded, even when the implementation checks a different selection returned from that page.

For example, after [choosing row 6](scope.md#try-another-choice-offline) the author can run a local comparison on Linux with Bubblewrap and the signing dependency.

```sh
python3 "$tool" propose --page "$out/review.html" "$page" --scope "$out/six.json" \
  --include-draft --check --out "$out/signed.loop"
```

Keep the journal digest in `sha` and the witness fingerprint in `key` from that run.
The author can check the journal and export the small reference with the first command.
The second is the recipient's offline check with a trusted reader and independent pins.
Use a Python environment with cryptography 40 or later available in isolated mode.

```sh
python3 "$tool" review "$out/signed.loop" --expect "$sha" --expect-witness "$key" \
  --expect-page "$page" --scope "$out/six.json" --attempt 1 --save-reference "$out/six.ref"
python3 -I "$out/reader.pyz" review "$out/six.ref" --basis-page "$out/review.html" \
  --expect-page "$page" --expect "$sha" --expect-witness "$key" --scope "$out/six.json" --attempt 1
```

The reader checks the page digest before decoding the embedded data. The reference must name this page and the same initial scope.
The compiled reader locates the two original objects in the embedded JSON and checks every byte around them against the reference.
The source reader decodes the data and checks that encoding it again gives the same bytes.
These steps recover the transport bytes only.
After reconstructing the exact journal the ordinary signature, registration, full page and decision checks still apply.
Neither the page nor a digest supplied alongside it establishes the witness's identity.
No HTML or candidate code executes during reconstruction.

## What the verifier checks

In a `factory-question-reference/v1` file the first line is a canonical JSON object with `schema` and `registration`.
The registration is the signed first record with exactly `body.event.page.history` and `body.event.page.inputs` removed.
Every later record is unchanged. Each line ends with LF.
The [reader](review_reference.py) checks both input digests from the original scope, reinstates those fields and checks the complete journal digest.
The reference has no signature of its own. The ordinary [journal verification](scope.md#compare-implementations-with-a-local-witness) still checks the signatures, order, starting page, selections, three rounds of calls and entire reports.
A matching digest can reproduce an unsuccessful review too.

The checkout example and `--from-git` use the local source history on the first import, then a separate cache checked by digest.
Nineteen source commits on other lines need not be present in a clone.
The [recorded matches](examples/december-sources.json) bind ten worker version inventories and nine launch rule sets to matching files in the reference ancestry.
These include seven prior setup receipt checks by path, content and passed status.
The reader reopens the corresponding files and keeps the original commit identities.
It relies on the recorded matches for the link to those original commits. It makes no claim about other files on either tree.
For a December reference created with `paths --finite`, the checkout also reconstructs the supplemental publisher registrations from the same revision before restoring the original journal.
The signed selection pins the expanded inputs. A narrower inventory cannot replace them.
Both final projection digests must still match. No alternate source is used by the ordinary Git capture.

With all the original commits, compare against that full capture independently.

```sh
python3 "$tool" paths --rounds --rev 73efcaffb19e9e7c4bdada73914ec6077f4510e9 \
  --save-history "$work/full.loop" --save-evidence "$work/full-inputs.loop"
cmp "$work/jobs.loop" "$work/full.loop"
cmp "$work/inputs.loop" "$work/full-inputs.loop"
```
