# Showing writer evidence and checking Java claims

The starting line was `b96bcfff88146786f22e83e735900668b96b68b7`. All comparisons used invented inputs in isolation.

## Terminal observations

The earlier rule hid an accepted revision if the base check failed or there was no current handoff for review. With a new worker in the same round, the board showed only the new work. A closed worker with only the reviewer left already kept its landing visible, covered by `Notices.test_close_in_either_order_and_keep_the_remaining_owner`.

[Terminal updates](../../factory/pairs.md#check-the-current-work-update) now keep the writer’s independent location and the warning about the missing base or incomplete report. A new worker’s update can name the earlier worker and revision separately. The earlier receipt never counts as inclusion of the new work. An actual mismatch of revisions, missing writer evidence and resumed work still withhold the claim. The [tests](../../factory/test_pair_updates.py) exercise both locations and supersession.
