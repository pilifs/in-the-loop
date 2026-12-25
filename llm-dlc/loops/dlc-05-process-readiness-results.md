# Process tests wait for a sign, not for a fixed time

On 25 December 2026 all three delays from the task were still there at `5371bed262c7b31c3247464428a5a7c30510ab3c`.

| Test | Before | Now |
| --- | --- | --- |
| `unhang` ends only the hung wait | 0.5 seconds of sleep after its processes had started. The second wait had looked for its target long before | The wait starts once its target can be seen by name. `unhang` runs once both waits have looked and sleep |
| `unhang` ends a wait on a held batch | 0.5 seconds of sleep | The stand-in leaves a file when it has read its batch and starts to wait |
| A stopped turn takes its client with it | An open-ended read of the first line, and 0.2 seconds of sleep before the last look | The first line within 30 seconds, and the last look right after the turn's end |

**The last look of the third test could never fail.** It searched the running commands for the stand-in's state folder, which only
the environment names. I made the client end with the right words and leave its child alive. The old test passed, the new one
fails. It asks for everything that runs in the turn's own session, and first checks that this finds the turn and its client.

A process has no command line for about a millisecond while `exec` replaces it, so `pgrep -f` could miss the target of the
first test. In 457 attempts it never did.

[`child_processes.py`](../../lib/tools/child_processes.py) holds what the tests share. `ends_with` ends a process with
its test, also after a failed setup, and with it whatever it started in a group of its own. `until` waits for a sign of
readiness. It fails at once if the process ends without one, and after 30 seconds at the latest. `running` tells what is left
of a process and its children.

## Checks

[The helper's tests](../../lib/tools/test_child_processes.py) hold a process behind a gate, let one exit without a sign and let
one never get ready. Nothing of them stays behind. Sixteen deliberate faults in the commands, the stand-ins and the helper all
fail a test.

One run of each test on the same machine, for context only:

| Test | Seconds, before → now |
| --- | ---: |
| `unhang`, hung wait | 0.55 → 0.12 |
| `unhang`, held batch | 1.29 → 0.81 |
| Stopped turn | 0.35 → 0.20 |

Only tests, their stand-ins and a guide changed. The commands that `unhang` reads, the pause between its two looks at a batch,
the cost tiers and the earlier assertions are as before. Tests above 0.2 seconds haven't run, except these three.

## Stopping point

The three guesses are gone, every wait in these tests has a limit and a clear failure, and no process outlives its test.
