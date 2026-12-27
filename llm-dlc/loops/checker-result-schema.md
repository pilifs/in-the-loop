# Saving the checker's search records

## First refusal

The VF-055 recheck on `93f934a892f7a7c933c1d4b31ab5bb720fed867f` reached
the checker on 27 December 2026. In 287 both tasks ended without a verdict
at the deadline. Receipt validation rejected `attempt` on the runs of
`fixed-guard` and `vulnerable-guard`. In 338 the checker refuted
`bytes-parent`. Validation expected a number for the Boolean
`search.native.needsJvm`. Neither refusal changed what the checker answered.

Both fields came with `0abbbd90b87e352e515c20fec44fc0a1a86a8a65`.
The example reader carried them into the result while the flat schema
still described the earlier runs and numeric statistics. Two earlier changes
had also escaped that format check. `979cac743e` added `calls_as_written`
and `f0a459968e` added the two native pass fields.

## What the example keeps

[The reader](../../examples/tools/checker_output.py) maps the fields of
`equivalence::Search` to camel case for regression proofs and for each
property. [The flat schema](../../examples/schema/result.schema.json)
checks this same record in both places.

| Record | What the earlier format missed |
| --- | --- |
| Search | The reader dropped `staging`, `confirmation` and whole-check `phases`. |
| Run | The schema lacked `attempt`, `nativePass` and the purpose `startup witness`. |
| Native statistics | The number rule rejected `needsJvm`, `callsAsWritten` and `pass`. It admitted any misspelt count. The reader dropped `cycles`, `relations`, `largeArrays` and `exhaustedUnwinding`. |
| Gap | Serde writes `InvokeDynamic` as `invoke-dynamic`. The format also keeps the earlier spelling `invokedynamic`. |

The two pass fields share a definition. The 30 integer counts and seven
times now have names and types. The finite query variants and limits already
fit. The reader still saves `loops` as `loopsCoveredByInvariants` and
`assumed` as `modelsAssume`. The checker skips the assumption ID map, the
gap's internal JBMC flag and the contract index.

The comparison also covered the nested run profiles, formula, endings,
gap contracts, statement, advice, replay, witnesses and helper decisions.
No further named result field was missing there. The example represents a
selection of the outcome. For instance the template goes in a file, a helper
becomes a decision and a note, and a witness has typed inputs and calls.
The raw envelope, work paths, setup evidence, cache decisions and nested
pair are outside the search record. The existing specification and witness
value formats keep their own rules.

## Checks against the first failure

The two [saved cases](../../replays/searches) use the first attempt of
287's fixed guard and the JVM flag of 338's parent with synthetic searches.
The reduction preserves each trigger without copying the refused outcomes
or depending on the original jobs' timings. Each checks the projected record and its
validity. `python3 lib/tools/replay.py run searches --code 93f934a892f7`
rejects both, using the reader and schema from that revision. The same
command without `--code` accepts both.

In memory, the old schema rejected six attempts of the fixed guard and five
of the vulnerable guard, plus one Boolean in 338. The new reader and schema
accepted those three properties and all five other 338 properties. All eight
also passed a format 2 round trip in existing same-task envelopes used as
fixtures. No receipt was saved and no proof was repeated. The two timeouts
remain unresolved.

[The field check](../../examples/tools/test_search.py) compares named Rust
fields, types and nullability with the closed objects, including flattened
run profiles. It checks the enum variants and the literals used for run
purposes and loop policies. With the
old schema it reports missing search fields. Adding a single optional count
in memory to each of Search, Run, Profile, Stats and Pass separately failed
the check five times. Changing the type of `needs_jvm`, removing the
nullable stage, adding a gap variant or changing a run purpose or loop
policy also failed it. The evidence test failed with the old reader
because it lost the check phases, confirmation and native lists. The repaired
reader keeps them. Unknown fields and wrongly typed neighbors still fail,
including a number for a flag and a Boolean for a count.

This check reads declarations. It cannot establish how a custom serializer
behaves or enumerate every value a string can take. The cases exercise the
reader and validator without depending on a current checker binary. The
1,449 committed example results at `5d9aefbfafe7` (112 in format 1 and
1,337 in format 2) still pass without rewriting any of them.
