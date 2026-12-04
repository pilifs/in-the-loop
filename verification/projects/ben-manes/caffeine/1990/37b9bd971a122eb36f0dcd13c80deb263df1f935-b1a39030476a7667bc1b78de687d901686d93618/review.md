# Proof Workflow review

Printing a simulator report to the console should flush the completed report and leave the process output stream usable.

**Primary intent — open on both revisions.**

**Parent `37b9bd971a12`.** Open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.

**Landed revision `b1a39030476a`.** Open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.

[Landed comparison](https://github.com/ben-manes/caffeine/compare/37b9bd971a122eb36f0dcd13c80deb263df1f935...b1a39030476a7667bc1b78de687d901686d93618) · [Submitted PR](https://github.com/ben-manes/caffeine/pull/1990) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/java-pr-fast-follow/setup-record.json)

## Caller claims

### Intent · q1

Before, expect report bytes only, one close and an error on the later write. After, expect the identical report, an additional platform line separator, then [done], zero closes and a clear error flag.

Print the report, then write the marker.

The process supplies the console and retains the right to append bytes after the report.

Falsifier — The landed reporter swallows the marker, changes its position or closes the stream.

Independent control — q3

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.

### Variation · q2

Both sinks contain [done] followed by the report. Before, the reporter then closes the stream once. After, it adds a line separator and stays open.

Reverse only the order of the report and marker writes, retaining the same marker flush.

The marker precedes any possible close in this ordering.

Falsifier — A missing or displaced leading marker, or a landed close.

Independent control — q3

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.

### Control · q3

Both produce the same headers and test row, in the same column order. Compare those records independently of the final separator.

Capture the first report with the same fixture and no later writer.

Changing stream ownership should preserve the visible report columns and data.

Falsifier — Different rendered data, missing headers or a truncated first report.

Independent control — Independent expected readback: Changing stream ownership should preserve the visible report columns and data.

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.

### Challenge · q4

Before, expect just the first report. After, expect two adjacent complete copies in call order and no close.

Call print(List.of(stats)) twice on the same reporter, emitting no marker between calls.

Each report should equal the single-report control.

Falsifier — Only the first copy is visible after the fix, or the second differs from the first.

Independent control — q3

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.

### Formal obligation · general

Printing a simulator report to the console should flush the completed report and leave the process output stream usable.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR names the later simulator timing line as lost output. Its second submitted commit explicitly adds println before flush, which accounts for the extra separator. TextReporterTest records stream closure. The first report can render successfully on both revisions, so it alone cannot establish continued ownership.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. The public-input obligation remains open.
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. The public-input obligation remains open.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

0 job attempt(s). 0 maintainer question(s).

## Setup limitation

Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.

- [Input lock](../../../../../setups/java-pr-fast-follow/input-lock.json)
- [Setup decisions and withheld inputs](../../../../../setups/java-pr-fast-follow/setup-record.json)

[Job states, qualified conclusions and reproduction details](review.json)
