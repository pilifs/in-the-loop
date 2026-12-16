# Try another question on a verified history

The Tika detector and four parser questions share one test budget.
Use the [signed Tika review](reference.md) to see the conflict, try the smallest expansion, then propose a different change for Apache Hop.
The original review, its implementation attempts and its separate worker result stay intact.

## Ask for a fork

Use Python 3.11 or newer with cryptography 40 or newer and a trusted checkout with the December history.
Use fresh private paths. No command sends data to a service or starts a worker.

```sh
tool=llm-dlc/tools/loop.py
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/forks.XXXXXXXX")
umask 077
python3 "$tool" review --example --forks --save-page "$out/start.html" \
  --save-basis "$out/history.loop" "$out/inputs.loop" > "$out/replies.jsonl" <<'REQUESTS'
{"reopen":["apache/tika#3543@-:detector"],"minimize":"questions","suggest":true}
{"target":[460,461,462,463,464],"minimize":"questions","audit":true}
{"reopen":["apache/pulsar#25988@writer03-eviction-receipt"],"minimize":"questions","suggest":true}
{"reopen":["apache/hop#9538"],"minimize":"questions","audit":true}
REQUESTS
```

The first response describes the verified parent. Each subsequent line is a separate proposal.

1. **Detector alone.** The requested scope misses the detector. The suggestion adds indices 461 through 464.
2. **All five.** The explicit second request takes that suggestion. Its scope digest matches the selection behind the signed Tika implementation. The proposal needs five changed requests.
3. **Pulsar.** No expansion under this policy reaches the eight eviction questions. Inspect `suggestion.firstUnreachable.inputs`. The build is protected by purpose. The test specifies its own 4,800-second limit.
4. **Hop.** One changed request reaches two questions. It keeps the other linked questions available. The new worker outcome is open.

## Carry a proposal into the next review

Extract the fourth response's scope without losing the distinction between integer and floating-point calls.
Check the parent and the full report before generating a new implementation.

```sh
python3 - "$out" <<'PY'
import hashlib, json, sys
from pathlib import Path

out = Path(sys.argv[1])
parent, detector, tika, pulsar, hop = map(json.loads, (out / "replies.jsonl").read_bytes().splitlines())
assert parent["complete"] and parent["matched"] and hop["parentSha256"] == parent["parentSha256"]
assert not detector["exact"] and detector["suggestion"]["scopeSha256"] == tika["scopeSha256"]
assert len(pulsar["suggestion"]["unreachable"]) == 8
assert hop["exact"] and hop["fullReportSha256"] == "2c54379701c1d591fd4205b9eeb98433171d44b72d281a68894df40d45b59ffb"
scope = json.dumps(hop["scope"], sort_keys=True, separators=(",", ":")).encode()
assert hashlib.sha256(scope).hexdigest() == hop["scopeSha256"]
with (out / "hop.json").open("xb") as stream:
    stream.write(scope + b"\n")
PY
pin=e9089f1bfaf74a9f7b733e16851c936c8babcbe8ebb173f4688da9dcf17cd0af
python3 "$tool" paths "$out/history.loop" --rounds --evidence "$out/inputs.loop" "$pin" \
  --scope "$out/hop.json" --check --html "$out/hop.html" \
  --expect 2c54379701c1d591fd4205b9eeb98433171d44b72d281a68894df40d45b59ffb
```

On a trusted Linux checkout with Bubblewrap, [generate a new implementation](scope.md#compare-implementations-with-a-local-witness).
The reader has regenerated the original private page and checked its digest against the signed registration.
The new witness will register a new candidate and request all three rounds of answers.

```sh
page=c7360bc06e5c0e0c224abf64c1a3ceae12273a69d20bbcdc47f45debcfc1edaa
python3 "$tool" propose --page "$out/start.html" "$page" --scope "$out/hop.json" \
  --include-draft --check --out "$out/hop.loop"
```

Or check the [recorded Hop attempt](examples/hop-review.ref) against the same two inputs without executing a candidate.
Use the restored journal and its digest to [draft a patch](scope.md#bring-the-selection-into-the-checkout).

```sh
sha=45fd5604a1f4fea7d8d1c87871bbe0e5f4ecd01905aea0c44f8ddc8fceab7ef4
python3 "$tool" review llm-dlc/tools/loop_review/examples/hop-review.ref \
  --basis "$out/history.loop" "$out/inputs.loop" --expect "$sha" --scope "$out/hop.json" \
  --expect-witness 4e2dc47f1b282744bfe9e35a2d9e62fab60aaab23328e3cf04aee2261a404ac9 \
  --save-journal "$out/recorded.loop" --html "$out/implementation.html"
```

## Drive the reader from an agent

Keep `review --forks` open on a [signed question journal or reference](reference.md).
With the standalone reader use `python3 -I reader.pyz review --example --basis history.loop inputs.loop --forks`.
Wait for `kind=ready`. Write one JSON object per line to standard input and read one flushed line in reply. Close the input to finish.

* `{"list":true}` returns all linked questions with stable indices for this history, cases, verdicts and their original evidence states.
* Send either `reopen` with a nonempty list of [selectors](scope.md#what-the-selection-means) or `target` with distinct ascending indices. Use `[]` for no questions. The parent fixes the time proposal, phase fork and history.
* Without `minimize`, retain the largest compatible set of estimate groups. With `"minimize":"questions"`, change the fewest requests and protect exposed passes and their inputs. With `"minimize":"stalls"`, also require the failed jobs with a full stall window in the original proposal.
* Add `"suggest":true` to either minimum search. If the requested target cannot be isolated, the [search](scope_minimum.py) first minimizes the number of additional linked questions, then the number of changed jobs, then the number and order of estimate guards. Shared questions count once. The chosen union is checked by forward replay. A suggestion has no effect until requested separately. When expansion cannot help, the reader returns unreachable targets, missing failure windows and conflicts with protected inputs.
* Each `factory-question-fork/v1` response has a sequence and the parent journal digest. A `proposal` carries the new scope, its digest, worker differences, uncertainty counts and a draft digest. `exact` describes this proposal. `refused` describes a bad request or an exhausted search. The process exit status covers the parent review and any attached test. Check the response for every fork separately.
* A proposal carries no witnessed answers or new test results. The reader recomputes all supported budgets, runs the time engine on retained changes and propagates them through the full graph. The index of consumers and the original observations stay fixed. Opposite signed zeros at the baseline require the ordinary comparison.
* At startup, every 32 proposals and on `"audit":true`, the [reader](scope_forks.py) compares the selection, generated draft digest and complete selected consequences with ordinary replay, excluding the time receipt. Any disagreement stops the stream. `choiceSha256` binds the selected consequences with a null receipt. Only a full comparison of a requested target returns `fullReportSha256`, which covers all alternatives with their receipts and can be verified with `paths --expect`.

[Measured coverage and latency](../../loops/getintheloop-north-star-results.md#asking-for-the-smallest-expansion)
