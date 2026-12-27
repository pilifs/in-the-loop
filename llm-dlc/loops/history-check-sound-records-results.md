# A check tells sound records from wrong lookup files

Round ink-13, 27 December 2026. It repairs a defect that [the round before](history-check-warning-results.md#found-not-repaired) had
recorded, and a second one that in-r found in the review.

## What went wrong

`itl history check` reads all records and compares the files for faster lookups with them. Two answers were wrong:

- **Sound records were called damaged.** Lookup files name places in the history. If they belong to another history, reading there fails
  as if the history was damaged. The check read all records again, found them sound, and still passed on the first error: “damaged
  journal: invalid frame length”, exit 2. The same happens if somebody puts an earlier copy of a history back and the newer lookup files
  stay beside it, or if a lookup file can't be read. [esc-88ea0e86d0174e28a1a0aac997984c0d](../regressions/esc-88ea0e86d0174e28a1a0aac997984c0d.json)
- **A damaged lookup table went unnoticed.** In the second format, the check itself made all lookups again as soon as it met the damage,
  compared the new ones with themselves and said that everything is there and unchanged. [esc-3bf18b0c90e34b2d99e3c2af45f4a7f6](../regressions/esc-3bf18b0c90e34b2d99e3c2af45f4a7f6.json)

## What changed

If the full read finds all records sound, any error on the way counts as wrong lookup files, and so do lookups that had to be made again.
The check then succeeds with its warning and sets the files aside, also with `--all`.

Damaged records fail with the same words and exit codes as before, whichever lookup files lie beside them. If the lookup folder isn't
private or is a link, the check still ends with that error and removes nothing, since the files may be somebody else's. The format of the
history and the shared work journal are as they were.

## How it was checked

- On `d495c31a181d` the new test of the check fails in both formats for newer files, files of another history and an unreadable one, and
  in the second format for a damaged table. The new test of the program fails there too, with `--all` and for one history.
- The old and the new program ran on equal copies of made-up histories in 13 cases. Only the six with sound records and wrong lookup files
  differ.
- Deliberate faults in the new code are all noticed.

An earlier copy that was put back counts as sound. The check doesn't say that there once were more records, although the lookup files knew.
