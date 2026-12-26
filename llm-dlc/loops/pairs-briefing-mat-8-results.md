# Pairs briefing · contract review

The same four tests ran with the offline checker, schema and examples from each revision.
At handoff `07c9c760f90e398961a89d5e9c1293650869ede8` the first three accepted the changed input and the last raised a type error.
All four passed on `b9c607a6b65a698a08f644d5dc91d8980e92414f`. Everything was synthetic.

## A partial view without a gap

[esc-208a27bee6844cdc8e09517d8848d2ca](../regressions/esc-208a27bee6844cdc8e09517d8848d2ca.json)

A populated partial document with no headline and only current rows passed without identifying any missing evidence. A populated partial view must identify an unknown row. A missing roster still allows empty arrays under partial coverage.

Guard is `factory/test_pairs_briefing.py::Briefing.test_a_partial_briefing_must_explain_the_missing_evidence`.

## A reason after the evidence clock

[esc-16fa24637aab4e378760a512f0acec7e](../regressions/esc-16fa24637aab4e378760a512f0acec7e.json)

A report dated one millisecond after the row’s last evidence passed validation. A report later than the evidence clock is rejected. A report at the evidence time is accepted. Age can advance without source evidence.

Guard is `factory/test_pairs_briefing.py::Briefing.test_a_report_cannot_be_newer_than_its_evidence_clock`.

## Repeated reasons

[esc-b7b06dae5de049e284bb61edf0ee946b](../regressions/esc-b7b06dae5de049e284bb61edf0ee946b.json)

Two reports with the same kind, subject and seat but different times counted as two reasons. Repeated reports could exhaust the display limit. A repeated reason with a different timestamp is still a duplicate. Changing the kind to writer keeps two distinct reasons.

Guard is `factory/test_pairs_briefing.py::Briefing.test_a_repeated_report_keeps_one_reason_with_the_latest_time`.

## An array member in a vector

[esc-332e94e3147b4549a522ee93bbfac043](../regressions/esc-332e94e3147b4549a522ee93bbfac043.json)

A mutation ending in an array index raised TypeError before checking the proposed body. A replacement at the first selected target is evaluated as a negative example. The original selected target stays unchanged in the accepted corpus.

Guard is `factory/test_pairs_briefing.py::Briefing.test_a_vector_can_replace_a_single_array_member`.
