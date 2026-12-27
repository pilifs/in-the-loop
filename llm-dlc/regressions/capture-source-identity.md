# The old checkpoint test needs its original source

On 27 December 2026, run `9c4a484dce2a464d9e773f4959311807` on develop at
`a82c68999331` stopped when the [old checkpoint test](../tools/test_capture_decisions.py)
expected a historical successor and got none. The retry passed.

With the original test, all 184 observed recreations that reused the inode
passed and all 162 that received a different inode failed. The [capture store](../tools/capture_store.py)
uses the device and inode to identify a source. Replacing a file starts a new
generation even when its bytes match. A correction applies only within one generation.

The selected case failed on `08c095c2f922` in an isolated temporary filesystem.
With the test corrected it passed on the same kind of filesystem. The test moves
the source aside for the missing-file check, creates another file at its path,
checks that the files differ in identity, then restores the original. It checks
the source identity, generation and historical successor after recapture.

An independent control put identical bytes in the replacement. Capturing the
replacement advanced the generation by one and produced no successor. Restoring
the original before capture kept the generation and produced one successor.
