# First assessment

Fix #343: Support Avro "single-object encoding" decoding with `AvroReadFeature.READ_SINGLE_OBJECT_ENCODING`

Parent `bf62063ba958ab87da720d80b207988b9d054572` and landed `fc173b57683278d55aadaef7a1e8b8e0ebdf9abc`.

The source-only classifier recorded the following questions before measurement. [Frozen source and packaging evidence](routing.json)

- Which source contract or test invocation changed? Consumer: API readers. Method: `pinned-source`.
- What does the change to shipped-runtime mean for callers of the shipped API? Consumer: callers of the shipped API. Method: `controlled-schedule`.
- Which source contract or test invocation changed? Consumer: upstream test authors. Method: `pinned-source`.
- What does the change to unresolved mean for unknown? Consumer: unknown. Method: `unknown`.

## Guided registration

Apache Avro single-object messages, including concatenated messages and an aliased reader schema, decode on landed with opt-in; parent lacks the option.

One named schema, two small records, one reader alias and unframed integer -98. Record decoder and input form. Generate a benign writer record and parsing fingerprint independently with Apache Avro, then observe each original Jackson decoder with default and opt-in settings.

Independent control. Apache Avro independently reads its output and both Jackson defaults must accept the unframed negative integer.

Falsifier. Wrong fingerprint, values or record count, or original runtime missing. Feature availability is separate from behavior.

Evidence ceiling. Producer evidence alone leaves original decoder behavior open.

The caller author had read the evaluator notes and setup decisions. The isolated classifier saw upstream sources and packaging.
