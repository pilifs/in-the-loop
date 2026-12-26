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

## A gap that blocked every refresh

[esc-40b10433b84e8ec0cb1289cdb5a72bc1](../regressions/esc-40b10433b84e8ec0cb1289cdb5a72bc1.json)

Partial coverage never allowed a refresh. One seat without an owner or one unreadable source stopped the review of all pairs for as long as it lasted. A known roster and a ready interpreter allow a refresh. A target whose evidence cannot be read ends as unavailable. Without a roster the flag stays refused.
The first handoff and `025a6b020bbaa55d3f2c959c05bc1d1166add961` gave the wrong verdicts. `594b305598add8784e8aa90e1880f0625203c6b2` gives the right ones.

Guard is `factory/test_pairs_briefing.py::Briefing.test_a_gap_in_one_place_never_blocks_the_review_of_the_others`.

## Forbidden words

[esc-cc055e06c92d58c3a996f1ec6f43f165](../regressions/esc-cc055e06c92d58c3a996f1ec6f43f165.json)

The first handoff and `025a6b020bbaa55d3f2c959c05bc1d1166add961` refused ordinary sentences
such as “Fixing the paste step.” and accepted the form used for a whole group.
`594b305598add8784e8aa90e1880f0625203c6b2` corrected both and rejected lists of messages.
The [public guide](../../factory/pairs.md) also describes selecting a single message.
The expanded guard still failed on `a2f2dd54f33c9d55a0a2e2af390d5f2d6d1348c3` for that
case. `b8e1684db02180e5457924aafeb8e91f0b241a2a` rejects that form wherever text can appear. A range written as
“Rounds 2 to 3” and a reference to group 16 remain ordinary text.

Guard is `factory/test_pairs_briefing.py::Briefing.test_only_a_copyable_approval_is_refused_and_not_an_ordinary_word`.
