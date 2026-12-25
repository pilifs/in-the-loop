# Memory limit for agents' own Python scripts: corrections and measurement

Round ink-9, 25 December 2026. INK built, in-r reviewed. The limit itself is from round ink-8
([VF-152](../../verification/findings.md#vf-152-an-agents-own-script-without-a-memory-limit-took-down-its-whole-window-and-other-sessions-work)).
The user switched the limit on for INK, a Claude agent, on 25 December before 22:47 UTC.
This page says nothing about other agents: INK looked only at itself.

## One hour of a real agent

INK measured its own scripts from 22:47 to 23:47 UTC while it ran quick tests, checks and small read-only scripts.

| | |
| --- | --- |
| Python programs seen to start | 50 |
| got the limit | 50 |
| ran without it | 0 of those seen |
| stopped at the limit | 0 |
| time between two looks | 21 ms as a rule, 222 ms once |

The memory of these 50, each with all that it started:

| | up to 64 MiB | up to 256 MiB | up to 1 GiB | up to 4 GiB | largest |
| --- | ---: | ---: | ---: | ---: | ---: |
| exact peak, with the files that were read | 44 | 1 | 4 | 1 | 1.3 GiB |
| own memory, the most that was seen (33 of 50) | 27 | 3 | 3 | 0 | 971 MiB |

- systemd notes no peak up to 64 MiB, so the 44 are the ones without a note. The other 17 of the second row ended before a look.
- The first script after the switch ran in a scope of its own with 16 GiB, no swap, and score 500 in the kill order.
- A quick test run (174 files, 1,570 tests) passed under the limit in 8.8 s. There is no run without the limit to compare it with.

**What this shows:** the limit reaches the ordinary scripts of one Claude agent, and 16 GiB is far above what they used.
**What it doesn't show:** other agents and clients, heavier work such as checker builds, and a real script that is stopped at
its limit. An hour with 50 starts is a small sample.

## Corrected texts

- VF-134 and VF-113 were done and still read as open. Both are closed. VF-134 no longer lists the seven publishing
  commands and links the seven reviews.
- VF-158 describes `again.py` as it is since `fcdb6d608a00`. It stays open until the 30 answers have been checked again.
- One hash in VF-154 and two in [the session metrics page](dlc-03-session-metrics-results.md) named commits that the line
  replaced. What the texts say about them holds for the new commits too, compared by content.

## The measurement

`python3 -m factory.services.python_limit_measure MINUTES`, run by the agent itself in the background. It answers two
questions: how much memory a script really uses, and how many starts miss the limit.

| Source | What it gives | What it misses |
| --- | --- | --- |
| The limit's own record | each script that asked, and whether it got the limit | a script that never asked |
| A look into the agent's window every 20 ms | Python programs that never asked, and why | a program that ends between two looks |
| systemd's record when a scope ends | the exact peak, also of a script that was killed | peaks up to 64 MiB. It counts files that were read |
| The script's own memory, every 0.2 s | what the kernel can't drop, without those files | a short peak between two looks |

It looks only at the window of the agent that started it. On Codex's shared service it refuses, because it would have to read
other agents' programs to tell them apart. So it works for Claude now, and not for the shared Codex service. Before each look
it checks that the agent still has the same conversation and that the limit is still on. If not, or if another agent runs in
the window, it stops and reads nothing more. It refuses an agent without a tmux window of its own. It asks systemd's journal for its own scopes only.

The report keeps three things apart: peaks that systemd recorded, scripts without a recorded peak (systemd notes none up to
64 MiB), and scripts of which systemd's journal has nothing. The last ones are unknown, also whether they were stopped.

## Tried with made-up scripts

`python3 -B -m factory.services.rehearse_python_limit --measure`, 10 s, with a home folder and a tmux server of its own:

| Script | Expected | Measured |
| --- | --- | --- |
| one that only waits | under 64 MiB | under 64 MiB |
| one with 90 MiB | 90 MiB | 90 MiB |
| one that starts two with 50 MiB each | a little over 100 MiB together | 107 to 109 MiB |
| one that reads a file of 150 MiB | 150 MiB with the file, little without | 152 MiB with, under 1 MiB without |
| 48 MiB under a limit of 32 MiB | stopped | stopped, counted |
| one that starts another with `-S` | one start, and both share the limit | the same |
| `-E` with a variable that `-E` ignores | asked | the same |
| `-I`, and `-S` behind another option | never asked, that reason | the same |
| a virtual environment, no user folder, no mark | never asked, each with its reason | the same |
| systemd can't be reached | asked in vain | the same. What it started isn't counted again |
| the hook fails without a word | never asked, nobody knows why | the same |
| a tool server of Claude | left alone on purpose | the same |
| two scripts of another agent, one in this window | not counted | not counted |
| the agent gets another conversation, or the limit is switched off | stops, reads nothing more | the same |
| the limit is switched off for another agent | goes on | the same |

The first version looked for the scopes in the wrong folder, so it never saw a script's own memory and said that all were
too short to look at. This rehearsal showed it. in-r found that a start with `-E` counted twice, that a missing record was
shown as 64 MiB, that a new conversation in the window was still read, and that it went on after the limit was switched off.
All four are fixed.

The measurement took 2.3 % of one processor, with 40 other programs in the window and 2,000 lines in the record.

## What it can't say

- A Python program that ends within about 20 ms and never asks can be missing. in-r started 12 programs with `-S` that did
  nothing, and 3 were seen. So the share in the report is the share of the programs seen, and the real one can be higher.
  The report says how long the longest gap was.
- The script's own memory is the most that was seen. A short peak between two looks can be missing.
- Programs that aren't Python don't count, though they have no limit either.
- A start in the record that wasn't seen in the window means that the look was too slow. The report names the number.

## Next

The user decides whether the limit is switched on for another agent. A Claude agent can then measure itself in the same way.
For agents on the shared Codex service only the user's report (`python3 factory memory-limit`) says whether it works.
