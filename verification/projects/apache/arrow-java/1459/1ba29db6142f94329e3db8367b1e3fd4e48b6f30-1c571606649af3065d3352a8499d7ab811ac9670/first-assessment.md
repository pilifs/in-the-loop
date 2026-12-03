# First assessment

GH-1458: [JDBC] Close parameter VectorSchemaRoot if setRowCount or setParameters fails

Parent `1ba29db6142f94329e3db8367b1e3fd4e48b6f30` and landed `1c571606649af3065d3352a8499d7ab811ac9670`.

The source-only classifier recorded the following questions before measurement. [Frozen source and packaging evidence](routing.json)

- What does the change to shipped-runtime mean for callers of the shipped API? Consumer: callers of the shipped API. Method: `original-jvm`.
- Which source contract or test invocation changed? Consumer: upstream test authors. Method: `pinned-source`.

## Guided registration

The original binder returns allocator ownership after failed handoff; a successful handoff retains readable values until close.

Recorded individual failed handoffs and a successful control in an isolated child allocator. Read the recorded upstream binder tests at each pin and the named allocator/statement observations they assert.

Independent control. A populated successful statement can read the values before release, with baseline accounting after explicit close.

Falsifier. Wrong exception, no pre-teardown accounting, wrong values or missing positive control.

Evidence ceiling. Only independently recorded ownership facts. Wider memory safety remains open.

The caller author had read the evaluator notes and setup decisions. The isolated classifier saw upstream sources and packaging.
