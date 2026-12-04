# Proof Workflow review

Apache Avro single-object messages, including concatenated messages and an aliased reader schema, decode on landed with opt-in; parent lacks the option.

**Primary intent — open on both revisions.** Producer evidence alone leaves original decoder behavior open.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | controlled-schedule |
| repository-test | pinned-source |
| unresolved | unknown |

[Pinned source and consumers](routing.json)

**Parent `bf62063ba958`.** Open. No original Jackson decoder archive is ready.

**Landed revision `fc173b576832`.** Open. No original Jackson decoder archive is ready.

[Landed comparison](https://github.com/fasterxml/jackson-dataformats-binary/compare/bf62063ba958ab87da720d80b207988b9d054572...fc173b57683278d55aadaef7a1e8b8e0ebdf9abc) · [Submitted PR](https://github.com/fasterxml/jackson-dataformats-binary/pull/905) · [Registered plan](plan.json)

## Caller claims

### Intent · wire

Landed opt-in decodes independent SOE single, concatenated and writer-fingerprint alias cases.

One named schema, two small records, one reader alias and unframed integer -98. Record decoder and input form.

Generate a benign writer record and parsing fingerprint independently with Apache Avro, then observe each original Jackson decoder with default and opt-in settings.

Falsifier — Wrong fingerprint, values or record count, or original runtime missing. Feature availability is separate from behavior.

Independent control — default

- **parent** · open · open. No original Jackson decoder archive is ready.
- **fix** · open · open. No original Jackson decoder archive is ready.

### Control · default

Both default decoders read the unframed integer -98.

One named schema, two small records, one reader alias and unframed integer -98. Record decoder and input form.

Generate a benign writer record and parsing fingerprint independently with Apache Avro, then observe each original Jackson decoder with default and opt-in settings.

Falsifier — Wrong fingerprint, values or record count, or original runtime missing. Feature availability is separate from behavior.

Independent control — default

- **parent** · open · open. Original Jackson runtime unavailable on both pins.
- **fix** · open · open. Original Jackson runtime unavailable on both pins.

### Variation · producer

Apache Avro creates two records and independently resolves the writer fingerprint and reader alias.

One named schema, two small records, one reader alias and unframed integer -98. Record decoder and input form.

Generate a benign writer record and parsing fingerprint independently with Apache Avro, then observe each original Jackson decoder with default and opt-in settings.

Falsifier — Wrong fingerprint, values or record count, or original runtime missing. Feature availability is separate from behavior.

Independent control — default

- **parent** · open · open. Read the independent-avro-writer receipt separately.
- **fix** · open · open. Read the independent-avro-writer receipt separately.

## Preservation and coverage

Registered controls include default.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

0 job attempt(s). 0 maintainer question(s).

## Setup limitation

No original Jackson decoder archive is ready.

- [Original two-revision setup record](../../../../../setups/guided-java-pr-calibration-10/setup-record.json)
- [landed-tests jackson-dataformats-binary-905](../../../../../results/2026/12/03/20261203-173555-resolve-224fd81ec6d0-jackson-dataformats/outputs/verification/readiness/receipts/224fd81ec6d05af94ac18995ebb16788245d6f06ff27fe5fee3f92ed2a5b485a.json)
- [exact-sources jackson-dataformats-binary-905](../../../../../results/2026/12/03/20261203-190532-resolve-b628117db151-jackson-dataformats/outputs/verification/readiness/receipts/b628117db151f63414d7e8e721924df6ad09b9063727ca6bc64cdef41ac115ed.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
