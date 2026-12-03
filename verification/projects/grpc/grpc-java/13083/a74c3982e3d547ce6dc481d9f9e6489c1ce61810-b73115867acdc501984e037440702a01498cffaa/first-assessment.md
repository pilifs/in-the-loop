# First assessment

core: prevent RetriableStream registry leak on cancel race

Parent `a74c3982e3d547ce6dc481d9f9e6489c1ce61810` and landed `b73115867acdc501984e037440702a01498cffaa`.

The source-only classifier recorded the following questions before measurement. [Frozen source and packaging evidence](routing.json)

- What does the change to shipped-runtime mean for callers of the shipped API? Consumer: callers of the shipped API. Method: `original-jvm`.
- Which source contract or test invocation changed? Consumer: upstream test authors. Method: `pinned-source`.

## Guided registration

The listener and registry settle in the registered client lifecycle; the production shutdown claim has a separate evidence requirement.

The named upstream deterministic fixture and its ordinary registration control. Inspect existing two-revision upstream recorder receipts for callback order, membership, number of substreams and terminal close.

Independent control. Previously recorded ordinary registration followed by cancellation.

Falsifier. A mismatching or unrecorded event, or an unavailable independent registry control.

Evidence ceiling. An individual upstream test can establish its assertions. Production channel shutdown and unrestricted schedules stay open.

The caller author had read the evaluator notes and setup decisions. The isolated classifier saw upstream sources and packaging.
