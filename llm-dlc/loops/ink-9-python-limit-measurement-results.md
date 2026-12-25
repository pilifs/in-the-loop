# Memory limit for agents' own Python scripts: corrections and measurement

Round ink-9, 25 December 2026. INK built, in-r reviewed. The limit itself is from round ink-8
([VF-152](../../verification/findings.md#vf-152-an-agents-own-script-without-a-memory-limit-took-down-its-whole-window-and-other-sessions-work)).
**Nothing here has been measured on a real agent yet.** The limit is off until the user switches it on.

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

It looks only at the window of the agent that started it. On a service with several conversations it refuses, because it
would have to read other agents' programs to tell them apart. So it works for Claude now, and not for the shared Codex service.
It asks systemd's journal for its own scopes only.

## Tried with made-up scripts

`python3 -B -m factory.services.rehearse_python_limit --measure`, 10 s, with a home folder and a tmux server of its own:

| Script | Expected | Measured |
| --- | --- | --- |
| one that only waits | under 64 MiB | under 64 MiB |
| one with 90 MiB | 90 MiB | 90 MiB |
| one that starts two with 50 MiB each | a little over 100 MiB together | 107 to 109 MiB |
| one that reads a file of 150 MiB | 150 MiB with the file, little without | 152 MiB with, under 1 MiB without |
| 48 MiB under a limit of 32 MiB | stopped | stopped, counted |
| `-I`, and `-S` behind another option | never asked, that reason | the same |
| a virtual environment, no user folder, no mark | never asked, each with its reason | the same |
| systemd can't be reached | asked in vain | the same. What it started isn't counted again |
| the hook fails without a word | never asked, nobody knows why | the same |
| a tool server of Claude | left alone on purpose | the same |
| two scripts of another agent, one in this window | not counted | not counted |

The first version looked for the scopes in the wrong folder, so it never saw a script's own memory and said that all were
too short to look at. This rehearsal showed it.

The measurement took 2.3 % of one processor, with 40 other programs in the window and 2,000 lines in the record.

## What it can't say

- A Python program that lives less than 20 ms and never asks can be missing. The report says how long the longest gap was.
- Programs that aren't Python don't count, though they have no limit either.
- A start in the record that wasn't seen in the window means that the look was too slow. The report names the number.

## Next

The user can switch the limit on for INK (`python3 -m factory.services.python_limit on INK`). INK then measures its own
scripts, and the numbers go here.
