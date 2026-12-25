# SHA 7 · Memory use when checking a journal

25 December 2026 · SHA and sh-r · C196 · base `72537b8d337a`

The [copy check](../../engine/local/src/upkeep.rs) used by the daily backup peaked at
**53 MiB instead of 215 MiB** on a packed synthetic journal of 300,000 events.
The new checker finished within a 128 MiB limit. The command, storage format and
success counts are unchanged. The user decides when to install a new `itl`.

## Packed copies

| Events | Uncompressed event bytes | Groups | Distinct payloads | Peak RSS before / after (KiB) | Elapsed before / after (s) |
|---:|---:|---:|---:|---:|---:|
| 30,000 | 9,402,682 | 59 | 235 | 60,280 / 18,752 | 0.91 / 0.96 |
| 150,000 | 47,036,757 | 293 | 1,172 | 145,840 / 45,764 | 5.38 / 5.00 |
| 300,000 | 94,071,735 | 586 | 2,344 | 219,752 / 54,324 | 8.32 / 9.51 |

Each column uses a fresh process running `itl history check DIRECTORY` against the
same files for that size. The additional live check of the synthetic 300,000-event
fixture, including a separate comparison of derived rows, went from 219,040 to
105,528 KiB and from 18.15 to 17.86 s. One packed-payload reader used 42,184 KiB
and took 11.84 s on the large copy. Two readers recovered much of that time.

Both binaries were development builds with debug information disabled.
Each measurement used a 55 s timeout, no swap and a memory limit of 896 MiB
for the baseline or 128 MiB for the new check. Peak RSS comes from Linux
`wait4` on the checker. Timings are individual observations on a shared machine.

Each fixture began in a temporary home with one synthetic Git observation.
All further records were application extensions with distinct IDs citing that
observation, in groups of up to 512 records. Every 128 event positions shared
one distinct 32 KiB payload. The baseline binary upgraded each fixture and
packed it with `--free` before measurement. All three had one pack.
These deliberately repetitive bytes compress well. They provide no estimate
of disk growth or a failure date for any actual backup.

## What the check retains

The [group reader](../../engine/local/src/upkeep/verify.rs) uses the journal's frame
verification and the standard observation rule. A rejected first delivery still
reserves its ID. Only an applied record can cause an accepted private attachment.
The reader drops each group, verifies the exact pinned head and byte boundary,
then releases the cause state before opening payloads. Memory still depends on
distinct IDs, facts needed by later records, payload digests and the largest group.

## Damage checks

The old and new binaries agreed on exit status, stdout and stderr in 21 cases.
Three intact controls passed. Eighteen damaged copies failed.

- A 5,000-event first-format copy lost a middle group, swapped groups, gained a
  trailing group, changed a frame body, lost its final bytes, had a different tip,
  lost a payload or had a changed payload.
- An upgraded copy with loose payloads lost a payload, had a changed payload or
  lost both confirmed-end slots.
- A 30,000-event packed copy had a damaged pack header, block or table, a missing
  pack, a damaged event or payload tail, or two damaged end slots.

[Observation tests](../../engine/local/src/lookup/tests.rs) also compare payload
selection with the full index. [Repair tests](../../engine/local/src/ends/tests.rs)
check the last stored copy of a digest, and [pack tests](../../engine/local/src/pack/tests.rs)
require the full pack check even when the journal can be read.
