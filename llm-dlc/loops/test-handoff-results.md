# Reading an exception in a test handoff

Review of the first handoff at 28d3b0be82b8 identified two losses of
information in the [report](../../lib/tools/handoff_evidence.py).
Both observations used invented evidence.

## Reasons

One test passed in the first attempt of a file where its sibling failed.
The named reader explained why a first pass remained unproved. The handoff
showed the passing observation and the unknown result without that reason.

## Gaps

Two different files had missing first attempts. The failure reader
reported both. Removing the targets and counting distinct sentences in
the handoff produced a count of one. The same omission also hid the file
whose retry disagreed with its first failures.

## Check both corrections

The two [regression tests](../../lib/tools/test_handoff_evidence.py) failed
on the submitted implementation in run 0fca8fb4d0a44e1398a7b244f8883492.
The first expected the sibling explanation and got no reason. The second
expected two file-qualified issues and got one unqualified sentence.

Run 1091409cbcae4d998388ac367dc3206c passed both after the corrections.
A clean first attempt has no reason to withhold credit. A missing method
keeps its own explanation. An unusable target still contributes one issue
without exposing its name.
