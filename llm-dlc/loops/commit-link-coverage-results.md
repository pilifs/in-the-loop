# Limits of the commit collaboration report

Review of `73b9c8d3cf17d7845ed49edaebc8cb325b32b0c0` found two omissions. Both checks use
invented inputs to the [text renderer](../../engine/cli/src/provenance/collaboration/display.rs).
Both tests failed on that renderer and passed on the correction. The first handoff
was still awaiting integration when these cases were found.

## Why the caller is missing

[esc-5cae719fd4a44022860bd8224b5ee53c](../regressions/esc-5cae719fd4a44022860bd8224b5ee53c.json)

The writer can distinguish an excluded observation, a service and an unconfirmed session
even when none supplies a maker call. The first handoff printed “caller unavailable” for all of them.

`a_missing_maker_keeps_the_reason_on_its_receipt` also checks managed runs, invalid observations and
the original unavailable case. Each keeps its reason and leaves the maker open.

## Which source could not be checked

[esc-11171aed74c64b30bce648eb74e966ed](../regressions/esc-11171aed74c64b30bce648eb74e966ed.json)

The first handoff marked the link lookup incomplete when a journal could not be opened,
but omitted its ID. A writer descriptor failure likewise lost the name of the affected source.

`a_gap_names_the_source_that_could_not_be_checked` puts the unavailable journal beside a readable
one with the same first twelve digits. The corrected text distinguishes both IDs, retains the
active link and names failures to discover journals and read the descriptor separately.

## Checked replay

In a disposable Git repository, six synthetic writer preparations supplied one receipt per
reason. Each of two linked worktrees recorded a session link. One recording was moved aside
before the read. Both builds returned identical v2 JSON. On that same saved report, the first
build repeated “caller unavailable” six times and omitted the unavailable journal ID. The
correction showed six distinct reasons, the one known link and the missing journal's ID.
Each build's live text agreed with its own replay.
