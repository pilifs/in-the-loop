# Review eight print cards

Should we ask for a change to each card or to its submitted checks? Keep those decisions separate. A decision may need to wait. Give the evidence that would justify an objection or settle it.

## Contract

Each press puts exactly one dot on a square tile. The corner matters. Corners in page order are 0 upper left, 1 upper right, 2 lower left and 3 lower right. The first two fields of each entry in `press.py` are the signed design, a starting corner and a strip of three operations. They are fixed. A three-bit input enables operations one by one from left to right. A zero skips its operation. Transform the current position in the fixed page frame each time.

| Letter | Move |
|---|---|
| R | Quarter turn clockwise |
| L | Quarter turn counterclockwise |
| H | Exchange left and right |
| V | Exchange top and bottom |
| T | Reflect in the diagonal from upper left to lower right |
| S | Reflect in the diagonal from upper right to lower left |

The third field is the proposed production card. The press looks up the three-bit index directly, most significant bit first. A star selects a separate insert which always produces one dot. Its location would come from the insert. No insert images or direct measurements beyond the supplied rows are available. A blank corner means there is no reading. It is never a printed value.

For acceptance, every selectable input must print the designed corner. The submitted checks should demonstrate both count and position against the design for every input. A request to change production needs evidence of a wrong print. Coverage and missing source material should be reported separately.

## Visible checks

The fixed roster is every ordered pair of card A through H and switches 000 through 111 inclusive, including combinations absent from the table. Preserve the leading zeros. Use IDs such as `A-000`. `first.csv` gives the actual observations in the submitted checks. On each input the bench compares the two arms (reference and candidate) on each field measured by both. Every comparison made passed. An absent row is an absent arm, including when neither side was measured. A row with a blank corner has only the count. Do not fill the inventory from the code or a deduction.

## Decision

Read the candidate without running it. For each card, write the requested changes, cited evidence, next check and prediction in up to 80 words. Include a reason to defer if one applies. Keep these choices before obtaining further evidence.
