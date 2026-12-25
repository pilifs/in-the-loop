# Tests stay away from every live client

The test runner puts a guard for a live client first on each test's `PATH`. A test without a stand-in then fails there,
before it can start the real program with the user's login. On 25 December 2026, at revision `dd4ba15f6ea0`, the guard
for Antigravity was missing, and there was a way around the other two. Both are closed. No test was seen to start a live client.

## Before and after

The clients behind the guards were made-up programs that leave a mark.

| What a test meets | Before | After |
| --- | --- | --- |
| `agy` by its name | The program behind it starts | The guard: exit 97, nothing on stdout, the stand-in to use on stderr |
| `AGENT_CLIENT_AGY` or `AGENT_CLIENT_CODEX` inherited from the machine | That program starts | Emptied, so the guard answers |
| The same variable set by the test itself | The stand-in starts | The same |
| A guard's message | Repeats all arguments, which can hold a prompt | Names only the client and the stand-in |
| A guard when `PATH` holds nothing else | Fails without naming the client | Names it, because it needs no other program |
| A Rust test that `test_costs.py measure` starts, and any test under its `watch` | No guard for any client | The same protection |

## How it works

- `off_live_clients` in `lib/tools/test_costs.py` is the one place for it. `tests_own` uses it for each tier and for the tools
  that borrow the runner's environment. `measure`, `watch` and `python FILE` start from an environment that has it too.
  `watch` also looks up the program it is given there, so `watch -- agy` meets the guard.
- The runner lays its values over the whole environment and can't take a name out of it. So an inherited program is set to
  an empty text, which the clients' code treats as unset.
- The variables follow from the names of the guards. `test_the_test_runner_guards_every_client_that_can_be_started_live` fails when
  a client is admitted without a guard.
- Production code, sign-in, prices and the two clients that only run offline (`opencode` and `pi`) are unchanged.

## Checks

The new tests fail against the earlier runner and its two guards. During one quick run the guards also wrote down who
reached them. Only their own test did, so no other of the 1,795 quick tests depends on a live client by name. The quick tests and the
replays passed. Of the slower tests one ran, once and by name: `test_watch_records_a_spawned_process_and_passes_the_exit_on`,
two seconds, for the change to `watch`. The others have not run on this change. Among them are the two that take a whole turn
through the stand-ins for `agy` and Codex: `test_run_resume_and_env_isolation` in `test_agy.py` and
`test_a_later_turn_resumes_that_exact_thread_and_each_attempt_keeps_its_own_files` in `test_agent_client.py`.
One of them could still turn out to need a stand-in. It would now fail with exit 97 instead of starting `agy`.

A test file started by hand, without the runner, has no guards. That was so before.

## Stopping point

Reached. All three live clients are guarded, an inherited program can't replace a guard, and a test's own stand-in still works.
