# First live bicycle run

On 18 December 2026, 1,000 agents produced *Pip and the Runaway Kite* in **309.62 seconds** on one host.
The exhibition used 24 overlapping low-effort CLI calls at most.
All 1,000 returned distinct answers accepted on the first attempt.
The authorship line for the selected draft had 127 seats. Seven other complete drafts were considered.
These are counts of recorded handoffs. They do not tell us how many ideas survive in the text.

[How to run the press](../README.md#produce-a-book) · [Compare saved runs](../README.md#compare-the-runs)

## Six finished books in six attempts

| Production | Seats | Successful calls | Wall seconds | Peak calls | Sampled peak MiB | Mean CPU cores |
|---|---:|---:|---:|---:|---:|---:|
| Claude smoke test | 10 | 10 | 51.44 | 4 | 609 | 0.11 |
| Codex smoke test | 10 | 10 | 57.49 | 4 | 658 | 0.14 |
| Mixed smoke test | 10 | 10 | 66.98 | 4 | 627 | 0.10 |
| Mixed exhibition | 1,000 | 1,000 | 309.62 | 24 | 6,202 | 1.85 |
| Solo | 1 | 2 | 45.24 | 1 | 189 | 0.05 |
| Portfolio | 3 | 3 | 45.11 | 2 | 330 | 0.06 |

The smoke tests used four slots and a 14-call ceiling. For the exhibition and controls the allowance was 1,100 calls and 900 seconds.
The solo author and portfolio spent only a small fraction of it. These runs establish feasibility. They cannot isolate model quality, speedup or returns to spending.
Grouping changed after the smoke tests to give each supervisor consecutive specialties.
Before the two controls the production code moved its client error list into a shared constant.
The panel flags the changed code pins. All six runs used the same renderer and Pilot 0.1 database.
The source kit, answer bytes, judging records and books remain private on the production host.

## Where the exhibition spent its time

| Phase | Calls | Span in seconds | Mean active calls |
|---|---:|---:|---:|
| Propose ideas | 950 | 248.74 | 23.59 |
| Review | 40 | 11.33 | 18.81 |
| Draft contenders | 8 | 23.63 | 5.70 |
| Choose and revise | 2 | 25.24 | 1.00 |

The production averaged 193.78 successful calls per minute including local assembly and replay.
It used 573 CPU seconds within an eight-core quota and a 12 GiB memory cap.
The 608 samples found at least 75.1 GiB available on the host. The largest sampled process tree occurred during review.
Summed RSS includes shared pages and can miss brief peaks. Provider infrastructure is outside these measurements.

Worker calls occupied 98% of their slots.
For a throughput experiment, repeat at 24 and 32 slots with the same workload, compare per-model latency and stop increasing concurrency if throughput flattens, retries grow or memory approaches the cap.
Luna’s median worker latency was 10.69 seconds and Haiku’s was 4.40 seconds.
The near-serial last two decisions cost 25 seconds. More slots cannot shorten those calls.

The recorded client versions were Claude Code 2.1.348, Codex 0.179.0 and Antigravity 1.6.0.
Claude reported a total of $0.51036 across 480 calls.
The remaining 520 calls have token counts and no reported dollar cost.
The complete cost is unknown.

## Blind agent choices

Independent Terra calls judged anonymous text and scene directions, balanced twice for order per matchup.
All 32 assignments completed, including 8 separate predictions of a second reading.
The table counts choices for the swarm first. No judge selected neither.

| Opponent | Complete book | Original cover | Runner-up cover |
|---|---:|---:|---:|
| Solo | 2–2 | 4–0 | 4–0 |
| Portfolio | 0–4 | 4–0 | 4–0 |

The portfolio swept its full-book comparison despite losing the cover trials.
Four choices per trial from a single model are useful for checking the workflow. They measure no caregiver preference or sales.

## Replay

For the exhibition, itl reopened cover selection and book assembly and retained all twelve interior spreads.
The alternate PDF matched a cold local render byte for byte, with zero model calls.
The full path including writing sources took 55.7 ms, assembly from retained SVGs took 53.7 ms, and checking the selection took a separate 13.1 ms.
This single measurement gives no speed advantage after including the check.

| Private record | SHA-256 |
|---|---|
| Submission manifest | `8fde6105443df103b83d62168dfba698fe1d6b5f7fd90279285b0e34dd5863c1` |
| Original PDF | `7725ebc276d68434abfc7a856ba5147b803183fa5dde11bbc8a664c61f89b8a7` |
| Alternate PDF | `144a67d0365ea4e1490ecc2ce9eb866a1f121a9a8df3c19e8c40dd310ed9e36f` |
| Selection receipt | `5a17a1b25f872437ee43906898d3d0c68c4ec7e2e928e500f9162ded113b2c81` |
