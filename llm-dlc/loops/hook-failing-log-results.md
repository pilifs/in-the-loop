# The hook of a plain commit ends normally if its log fails

Round ink-14, 27 December 2026. It repairs [esc-c23493c23473482880a848931c73d4e0](../regressions/esc-c23493c23473482880a848931c73d4e0.json).

An error after a plain commit goes to the private hook log. If that log couldn't be written either, the hook ended with an uncaught
exception after its answer and printed the detail of the failed write. The commit itself was made either way.

Now both log calls of the hook go through one that never fails. A failing log is tried once and changes neither the answer nor the end,
also if another operation has the repository and the hook only wants to note that. Nobody is told that the log failed.

## How it was checked

- A new test covers a Claude Code and an Antigravity call, an error after the commit with and without a notice for the agent, and a held
  repository. Each runs with a log that works, one that can't be written and one that can't encode its text. The exact answer has to be
  the same, with nothing on the error output and one call of the log. On `804ed2845e2e` all twelve cases with a failing log end with the
  error of the log, and the six others pass.
- Deliberate faults in the new code are all noticed.

## Found, not repaired

The hook at the end of a turn, `factory/older/sync_commands/hook.py`, has the same unprotected call. With stand-ins it ended with an
uncaught exception for both kinds of call. [esc-c06a82bd2c5243ae917e65d669193ef2](../regressions/esc-c06a82bd2c5243ae917e65d669193ef2.json)
