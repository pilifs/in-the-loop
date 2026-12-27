# A check never blames sound records for wrong lookup files

Round ink-13, 27 December 2026. It repairs a defect found in [the round before](history-check-warning-results.md#found-not-repaired),
[esc-88ea0e86d0174e28a1a0aac997984c0d](../regressions/esc-88ea0e86d0174e28a1a0aac997984c0d.json).

## What went wrong

`itl history check` reads all records of a history and compares the files for faster lookups with them. Those files name places in the
history. If they are whole but belong to something else, such a place lies in the middle of a group or after the end. Reading there fails
just like a damaged history. The check then read all records again, found them sound, and still passed the first error on: “damaged
journal: invalid frame length”, exit 2.

Two ways lead there. Lookup files of another history are the one that was recorded. The other is likelier: somebody puts an earlier copy
of a history back, and the newer lookup files stay beside it.

## What changed

`audit()` in [`past.rs`](../../engine/local/src/past.rs) now says that the lookup files are wrong if the second full read finds all records
sound. The check succeeds with its warning and sets the files aside, also with `--all`. The same goes for a lookup file that can't be read.

Nothing else is taken for wrong lookup files:

- **Damaged records** fail as before, with the same words and exit codes, also if the lookup files are wrong too.
- **A lookup folder that isn't private, or a link in its place,** still ends the check. Nothing is removed from it, since it may be
  somebody else's.
- **The shared work journal** uses the same audit. If its lookup files know more entries than the journal has, `itl work audit` still says
  that something is missing. Whole files of another journal now count as “damaged rows” there and no longer as a damaged journal. A lookup
  file that can't be read ends that command with 2 where it was 7.

The format of the history is the same.

## How it was checked

- Three new tests fail on `d495c31a181d`: one of the check in both formats, one of the work journal, and one of the program for a single
  history and for all of them.
- The old and the new program ran on equal copies of five made-up histories, one of them compressed. The answers differ in the five cases
  with sound records and foreign or newer lookup files. In the seven others they are the same. No file of a history changed but those
  for lookups.
- Nine deliberate faults are all noticed.

## What a check still can't tell

If an earlier copy was put back, the check says that the records it finds are sound. It doesn't say that there once were more, although the
lookup files knew. That is by design: a history may go back to an earlier copy. The [daily backup](../../factory/services/backup.py)
compares each history with its last good copy.
