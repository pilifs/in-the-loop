# mat-9 · A private rehearsal of briefing reads

MAT and ma-r. Base `df46263ebcd5c481d676e9f3b56e90cef1313173`.
[Commands and input formats](../../factory/pair-briefing.md) · [Frozen contract](../../factory/contracts/pairs_briefing_v1/README.md).

## Scope

All measurements used invented histories, temporary state, a disposable Unix socket for
the existing board and no browser or live source. A rehearsal has its own instance
of the operational database and the same exclusive writer. Only the new commands
open that instance. The real follower, both contract bundles, listener and declaration
were unchanged. The briefing does not consume the real journal, writer, jobs, signed lists,
groups, watcher or metrics. Their observations were separate synthetic batches. It cannot
issue a request or call an interpreter.

## Existing board

One synthetic journal held 7,138 events in 96 two-seat rounds. The board covered 12 open
rounds and eight recent closures. Compare the same journal and physical fixture under both
revisions. Each line below covers three successive publications, 100 fresh Unix connections
per publication including a listener restart. Latency runs from connect through EOF,
excluding test validation. The p95 is the nearest rank.

| Condition | Successes | Median ms | p95 ms | Max ms |
|---|---:|---:|---:|---:|
| Base | 300/300 | 3.081 | 4.135 | 5.735 |
| Reader at `25414ca8fb9f`, not invoked | 300/300 | 3.101 | 3.882 | 7.348 |
| Same reader with 62 briefing reads and 13 ingests | 300/300 | 3.105 | 4.240 | 6.189 |

The first baseline startup refused access before authorization and returned unavailable
before publication. All measured answers matched the existing CLI and both journal and
writer pins. Within a publication their bytes were identical. Across versions only the
version and its observation and expiry times changed. Each measured body was 17,582 bytes.

### Alternating load

To reduce the effect of host load, compare adjacent blocks on one publication. A separate
resident process alternated between idle and exercising a two-subject briefing. Six pairs
ran idle first and six active first. Each block used 100 serial connections. Eight warmups
were excluded per trial. The same board remained authorized throughout.

| Reader | Briefing | Successes | Median ms | p95 ms |
|---|---|---:|---:|---:|
| `25414ca8fb9f` | Idle | 1,200/1,200 | 3.168 | 4.483 |
| `25414ca8fb9f` | 93 reads, 24 ingests | 1,200/1,200 | 3.137 | 4.378 |
| `2727a66aae38` | Idle | 1,200/1,200 | 3.230 | 4.815 |
| `2727a66aae38` | 99 reads, 24 ingests | 1,200/1,200 | 3.219 | 4.699 |

The latter trial took 9.37 seconds. Every measured response including headers was
identical within each trial. The extra digit of versions 10 and 11 made their bodies
17,583 bytes. In the latter run the active median was higher in seven of twelve pairs
and p95 higher in six. Median paired differences were +0.011 ms and +0.004 ms respectively.
These measurements show no consistent slowdown or loss of availability in this workload.
They cannot establish a bound on other machines or future live configurations.

## Reader checks

The documented command sequence ran under a fresh temporary home. The first observation
had a current pair and an unreviewed general subject. One more journal report left the
general row alone and hid the pair's current summary. Both wire documents passed the
unchanged checker. No operational database was created at the normal state location.

On `2727a66aae385067bc0e4fb7c8a1384638f3787e`, a deterministic exercise with seed 113
varied reports, reviews, heartbeats and edges across three pairs plus general. It checked
180 publications and compared the incremental state with replay from zero every tenth
step. All 18 replays agreed. It checked which reachable subjects had to lose their
current claim and which unaffected subjects had to keep precisely the same bytes.

A separate trial linked 64 pairs in a chain, with 64 notes and a general row. The
compact JSON took 51,074 bytes. An occurrence at the first subject invalidated all
64 pairs and their notes. Commit including projection took 111 ms, full rebuild 109 ms.
Fifteen verified in-process reads had median 50 ms and maximum 61 ms. A missing first
assignment left all 128 dependent rows unknown and no descriptive or current claims.
These are individual synthetic measurements, including validation with the v1 checker.

## Corrections before handoff

The first storage draft allowed a later job to obscure a different missing reference.
Another test stopped the writer before COMMIT and lost the original input. The current
reader checks each source reference independently. An exact retry preserves its input
time, and an explicit rebuild can abandon an uncommitted entry after verifying the prior
cut. A database-only rollback still refuses the store. Restoring the witness as well is
outside the fixture's trust boundary.

Later controls distinguished a renewal from a new occurrence, freed a retired reference,
preserved owner warnings through later reports, and let a side note age independently.
Only explicitly descriptive earlier context with an eligible review and unchanged owner
can remain. No case used real permissions. The separate source and reader tests are
listed in the [test strategy](../regressions/strategies/pair-briefing-read.json).

## Review by ma-r

### Interrupted entry

The reviewer killed the writer at each of 431 lines while it withdrew a text, then followed
the printed advice. The withdrawn text never came back. At eleven places behind the commit
the advice at `07a2ab8f3092` did not reopen the register. It said to repeat the input, which
answered `conflict`, and the status then gave the same advice again. The answer now names
`ingest` first. With that order all 431 places reopened.

### Random histories

On `2727a66aae38`, 27,000 random steps over 450 histories (seeds 9 to 11) gave documents that the
pinned checker accepted. A separate recount found no text, current or earlier, over a missing,
expired or unknown source, a changed owner or a later occurrence. The register and the contract
agreed on 24,000 invented texts and names.

### Planted faults

Of 55 protections taken out one at a time the first series noticed 35. With eight more tests
it notices 52. The other three have a second check that still holds the claim back.

### Today's board, measured again

A follower ran for 60 seconds per line, with an invented report every second, on 12,000 and on
108,000 facts. The old code (`df46263ebcd5`) and the new code (`07a2ab8f3092`) took turns. Busy
means a briefing of 64 linked pairs under constant writing and reading in the same home. Damaged
means that all five files of a briefing were overwritten with 20 MB of zeros each.

| Facts | Condition | Answers 200 | Median ms | p95 ms | Max ms | New board every | Host load |
|---|---|---:|---:|---:|---:|---:|---:|
| 12,000 | Old | 1,141/1,141 | 4.4 and 4.2 | 5.9 and 5.9 | 42.9 | 15.0 s | 7 and 8 |
| 12,000 | New, unused | 1,117/1,117 | 5.0 and 4.6 | 7.4 and 6.1 | 20.0 | 15.0 s | 10 and 5 |
| 12,000 | New, busy | 1,116/1,116 | 4.1 and 4.6 | 5.7 and 6.6 | 40.2 | 15.0 s | 8 and 9 |
| 12,000 | New, damaged | 539/539 | 4.6 | 6.7 | 9.7 | 15.0 s | 8 |
| 108,000 | Old | 1,088/1,088 | 4.6 and 4.4 | 6.2 and 6.1 | 12.1 | 15.0 and 15.2 s | 6 and 4 |
| 108,000 | New, unused | 1,027/1,027 | 4.6 and 5.0 | 6.5 and 7.1 | 10.2 | 15.1 and 14.7 s | 6 and 7 |
| 108,000 | New, busy | 1,008/1,008 | 4.4 and 5.6 | 6.2 and 8.6 | 38.7 | 15.0 s | 5 and 16 |
| 108,000 | New, damaged | 461/461 | 5.7 | 7.8 | 40.1 | 15.0 s | 15 |

Memory and the size of the store stayed equal. The two slowest lines fell into a time when the
host itself was twice as busy. The follower runs the same files before and after this change.
