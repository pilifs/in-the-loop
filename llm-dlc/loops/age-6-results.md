# Showing writer evidence and checking Java claims

The starting line was `b96bcfff88146786f22e83e735900668b96b68b7`. All comparisons used invented inputs in isolation.

## Terminal observations

The earlier rule hid an accepted revision if the base check failed or there was no current handoff for review. With a new worker in the same round, the board showed only the new work. A closed worker with only the reviewer left already kept its landing visible, covered by `Notices.test_close_in_either_order_and_keep_the_remaining_owner`.

[Terminal updates](../../factory/pairs.md#check-the-current-work-update) now keep the writer’s independent location and the warning about the missing base or incomplete report. A new worker’s update can name the earlier worker and revision separately. The earlier receipt never counts as inclusion of the new work. An actual mismatch of revisions, missing writer evidence and resumed work still withhold the claim. The [tests](../../factory/test_pair_updates.py) exercise both locations and supersession.

## Missing pinned JDK

[The test](../../lib/tests/appendable_and_linebreaks.rs) makes three checker calls unconditionally and seven more only with the pinned JDK. In a temporary folder I compiled just the selection logic and the conditional, with a marker in place of those seven calls. A fake default Java reporting another version and an empty home produced exit 0 with no marker or diagnostic. Both a matching default version and an SDKMAN fixture reached the marker. The full test did not run.

The same isolated branch now fails with the exact required version and locations. With the existing `JVMCONTRACT_SKIP_MISSING_TOOLS=1` opt-out it reports the omission on standard error. Both positive controls still reached the marker. The integrated run needs Temurin 21.0.13+9 as the default Java or under `$HOME/.sdkman/candidates/java/21.0.13.0+9-tem` to exercise all ten calls.
