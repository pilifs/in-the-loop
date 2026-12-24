# Proof 01 · Prove the arithmetic behind an optimization

**Whole days between two offset dates are now decided for every two dates Java has.** ThreeTen-Extra corrected `OffsetDate.until`. The checker proves the corrected version for any two of the 730 billion dates of `LocalDate` with any two offsets to the second, and finds a pair on which the old version is wrong. Each side takes 7 to 10 s in a local probe, and both had been open after 1,200 s. [The official run is queued](../../verification/batches/proof-01-calendar.json).

Over all seven merges, 110 of the 116 registered rows are settled by collected jobs, against 43 at the start of this brief. With the runs that are queued it is 113. The other three [have their first barrier below](#what-stays-open).

The limits: the proof is about the bytecode of the landing and of JDK 21.0.13, without the text of a date or a clock. The rule behind it needs a `long` parameter for the day.

To inspect the evidence, run `python3 verification/experiments/proof-01-arithmetic/results.py`. It lists every row with its first and its newest answer, read from the collected jobs. Add a case, or `--open` for the open rows.

| What stands out | Before | Now | What it means |
|---|---|---|---|
| [Printed numbers of Jackson](#a2--a-faster-division-by-1000) | Open | Proved in 2 to 3 s | The helper's multiplication and shift is the division by 1,000 for every nonnegative int. A multiplier or a shift off by one is refuted. |
| [`Long` fields of `BitField`](#a1--unsigned-fields-in-signed-holders) | 1 of 21 rows | 21 of 21, each in 0.5 s at most | The corrected `getValue` is right for every holder and every shift. The parent fails first at −1. |
| [Any two offset dates](#a5--whole-units-in-either-direction) | Open | Proved in 7 s, in a local probe | The corrected `until` counts whole days right for every two dates and every two offsets to the second. The parent is refuted. |
| [An Avro duration](#a4--three-unsigned-words-with-independent-units) | Open | Proved in 0.03 s | Three arbitrary unsigned words survive reading and writing. Swapped words and a signed read are refuted. |
| [A NaN of any encoding](#a6--a-nan-search-without-committing-to-a-payload) | Open for a difference that is NaN | 16 of 16 | The checker answers only where every encoding the JVM may choose gives the same result. Two claims that depend on the encoding stay open, as they should. |
| [Two versions of `pow`](#a7--confine-the-change-to-the-minimum-representable-power) | Out of time | Proved in 53 s | The change is confined to (−2, 63), for every base and every nonnegative exponent. |

## What changed in the checker, and which merges it served

Each change is a shared step. None names a library, and none adds an assumption: every proof below is strict, with no gap assumed and no contract.

| Change | Served | Where it refuses |
|---|---|---|
| **Integer methods of the JDK** are either a circuit or run from the JDK image, and the gap scan, the checker and the interpreter read one table. `c0f060839dcc` | A1 for `numberOfTrailingZeros`. A2, whose class initializer calls `String.valueOf(int)`. A3, whose claims count trailing zeros. | A method neither in the table nor plain integer code stays a named gap. |
| **A multiplication and a shift is a division** where the path proves the factor in range. The rule computes that range from the multiplier and the shift. `c0f060839dcc` | A2 | One past the range, a multiplier or shift off by one, a factor that may be negative. |
| **Words are sums** of other words, so digits taken apart and weighed together are the number again. `4bdd80293c42` | A2, for all long claims. A4, where the address of a byte less the size of the array header is its index. | A sum that can wrap is not carried over to a long. |
| **A table read back.** A word that depends on a table's index alone is evaluated at every index. `4bdd80293c42` | A2, for the digit triplets | A wrong table cell, more than 1,024 cells. |
| **A NaN has every encoding the JVM may choose**, and an answer has to hold for all of them. `d64adebd3ee0` | A6 | A claim that observes the encoding. |
| **Two versions compared** report their witness for both, and it is run on both JARs. `d64adebd3ee0` | A7 | |
| **`java.time` runs from the image**, with one symbolic offset for seconds that are no constant. `f88a8906bd91` | A5 | `now()`, the text of such an offset, offsets on JDK 25. |
| **Byte buffers over an array** read and write words in either order. `c74220af2abc` | A4 | Bulk copies of a view, a claim on the machine's own byte order. |
| **Overflow from the leading bits** of the factors, and circuits no wider than their operands. `2a47645bfade` | A7. The narrow divider also cut the measured claims of A2 and A5 to between a tenth and a half of their time. | A product of three free words can still stay open. |
| **A sum divided by a constant** gives its parts back without a divider: `(d * u + s) / d` is `u` and what is left of `s`. `e9965a1e54fc` | A5, whose dates divide such sums six times each | A sum that may wrap, or one with no multiple of the divisor. A negative sum is rounded the way the JVM does. |
| **Few inputs are tried, not searched.** Where a guard leaves at most 4,096 inputs, every circuit is evaluated at all of them, 64 at a time. `0ef083c7dc64` | A3 for its 1,024 pairs, then A5 unchanged for its 425 pairs. Both are local probes, [queued](../../verification/batches/proof-01-inputs.json). | More inputs, a parameter the guard does not compare with constants. The solver answers as before. |
| **A day is whole cycles and a position in one.** The calendar repeats every 146,097 days. The cycles cancel as sums, and what is left is tried at every position. `f40a7c32079a` | A5, for every two dates. The rules it rests on also cut Avro's conversion of any `long` of milliseconds to an `Instant` and back from 37 s to 0.4 s. All of these are local probes, [A5 is queued](../../verification/batches/proof-01-calendar.json). | An `int` parameter, a day that is itself computed from seconds, more than 1,048,576 positions, a formula that is wrong at one position. |

The step that made A2 possible was tried next on A4, unchanged, and settled the address arithmetic there. The overflow rule was built for A7 and then also proved the last two circuits equal to the JDK's bytecode, which the test had to leave out before. Trying every input was built for A3, where 1,024 inputs had become large merged choices, and then cut the date grids of A5 from about 13 s to half a second.

**Rules that were too broad, and what caught them.** A first model of zone offsets took a constant offset beside a symbolic one for a different object, and the interpreter refuted the resulting counterexample. A first overflow rule judged int products apart from the long product the program computes itself, and two easy claims became hard. A check for overflow by `c / a != b` alone looks complete and misses −1 times the least int. The checker finds that pair in 0.02 s. The identity `(s * 1000 + ms) / 1000 == s` looks safe for seconds and milliseconds. It fails for second −1 with 1 millisecond, because the JVM rounds toward zero, and for second 9,223,372,036,854,775 from 808 milliseconds on, where the sum wraps. Both are found in 0.03 s, and up to one second less it is proved. The rule for calendars had a gap of its own: where paths meet, it could leave out a condition because others implied it that followed from nothing else. Reading the merge again for a deliberately broken version showed it. It is fixed, with a test that fails without the fix.

## What it costs

Both checkers had the same inputs, bounds, 120 s a row and the same job limits. The baseline's early stops cost nothing, so the rows it did search are the fair comparison.

<!-- costs:A2.exact/fix,A2.short-range/fix,A2.no-advantage/fix,A2.3/fix,A3.1/fix,A3.6/parent,A5.5/fix,A6.1/fix,A7.6/pair -->

| Row | Checker | Answer | Elapsed | CPU | Peak memory | Solver calls | Clauses | Circuits built |
|---|---|---|---|---|---|---|---|---|
| A2.exact fix | baseline | open | 120.04 s | 119.89 s | 75 MB | 4 | 16,655 | 1 of 1 |
| A2.exact fix | newest | proved | 0.03 s | 0.03 s | 30 MB | 1 | 1 | 0 of 1 |
| A2.short-range fix | baseline | proved | 0.84 s | 0.82 s | 30 MB | 5 | 17,114 | 1 of 1 |
| A2.short-range fix | newest | proved | 0.03 s | 0.03 s | 30 MB | 3 | 58 | 0 of 1 |
| A2.no-advantage fix | baseline | open | 120.07 s | 119.54 s | 62 MB | 4 | 16,917 | 1 of 1 |
| A2.no-advantage fix | newest | proved | 0.03 s | 0.02 s | 30 MB | 1 | 1 | 0 of 1 |
| A2.3 fix | baseline | open | 0.03 s | 0.02 s | 30 MB | 7 | 559 | 0 of 0 |
| A2.3 fix | newest | proved | 2.57 s | 2.56 s | 74 MB | 2,291 | 161,457 | 12 of 12 |
| A3.1 fix | baseline | open | 120.17 s | 120.04 s | 322 MB | 1,718 | 802,212 | 4 of 4 |
| A3.1 fix | newest | open | 120.29 s | 118.21 s | 257 MB | 1,644 | 683,526 | 4 of 4 |
| A3.6 parent | baseline | open | 120.37 s | 120.23 s | 513 MB | 2,451 | 1,892,662 | 52 of 78 |
| A3.6 parent | newest | open | 120.42 s | 117.85 s | 348 MB | 2,188 | 1,682,696 | 46 of 69 |
| A5.5 fix | baseline | open | 0.04 s | 0.03 s | 29 MB | 6 | 631 | 0 of 0 |
| A5.5 fix | newest | proved | 13.65 s | 13.64 s | 193 MB | 250 | 568,701 | 34 of 59 |
| A6.1 fix | baseline | proved | 9.31 s | 9.22 s | 104 MB | 4,475 | 205,297 | 0 of 0 |
| A6.1 fix | newest | proved | 10.92 s | 10.28 s | 101 MB | 4,475 | 205,297 | 0 of 0 |
| A7.6 pair | baseline | open | 121.03 s | 115.70 s | 151 MB | 14 | 281,963 | 0 of 0 |
| A7.6 pair | newest | proved | 53.01 s | 53.37 s | 546 MB | 857 | 2,384,437 | 41 of 62 |

29 rows that the baseline decided were asked again, 0 came out differently. They took 25.1 s before and 32.3 s now. Slower by half or more: A6.floats fix 3.78 to 5.91 s.

<!-- end -->

`A2.no-advantage` was registered as the hard case where the reciprocal rule does not help: the multiplier is split in two halves. The word sums now settle it, so it no longer is one. The identity `(a + b) * (a - b) == a * a - b * b` over ints is open on both checkers in a local probe and will be registered in its place.

## A1 · Unsigned fields in signed holders

[Commons Lang #1749](https://github.com/apache/commons-lang/pull/1749) · `1a7ffb62400e` → `98dc24990bf9`

**Settled.** `getValue` of the landing is the field as an unsigned value for every int holder, every long holder and every mask of one bit. The parent agrees with it on the low bits and shifts the sign in at the top. The bit count the class rests on is proved against its definition, and refuted at zero and at the least long for two near misses. On the JVM, 15,116 of 40,000 sampled int fields differ on the parent and none on the landing.

<!-- results:A1 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A1.1 | parent | the holder 0xFF123456 | refute | open 0.04 s, 35 MB | refuted 0.09 s, 37 MB | integers |
| A1.1 | fix | the holder 0xFF123456 | establish | open 0.04 s, 36 MB | proved 0.07 s, 36 MB | integers |
| A1.1-parent-value | parent | the holder 0xFF123456 | establish | open 0.04 s, 36 MB | proved 0.06 s, 36 MB | integers |
| A1.1-parent-value | fix | the holder 0xFF123456 | refute | open 0.04 s, 35 MB | refuted 0.08 s, 37 MB | integers |
| A1.2 | parent | the holder 0x7F123456 | establish | open 0.03 s, 36 MB | proved 0.09 s, 36 MB | integers |
| A1.2 | fix | the holder 0x7F123456 | establish | open 0.04 s, 36 MB | proved 0.09 s, 36 MB | integers |
| A1.3 | parent | every int holder | refute | open 0.03 s, 36 MB | refuted 0.12 s, 38 MB | integers |
| A1.3 | fix | every int holder | establish | open 0.04 s, 36 MB | proved 0.07 s, 36 MB | integers |
| A1.4 | parent | every int holder and every low 24 bits | establish | open 0.03 s, 36 MB | proved 0.07 s, 36 MB | integers |
| A1.4 | fix | every int holder and every low 24 bits | establish | open 0.04 s, 36 MB | proved 0.09 s, 36 MB | integers |
| A1.5 | parent | every long holder | refute | open 0.04 s, 36 MB | refuted 0.10 s, 37 MB | integers |
| A1.5 | fix | every long holder | establish | open 0.04 s, 36 MB | proved 0.07 s, 36 MB | integers |
| A1.6 | parent | every long holder and every mask of one bit, so an arbitrary shift count | refute | open 0.04 s, 36 MB | refuted 0.09 s, 37 MB | integers |
| A1.6 | fix | every long holder and every mask of one bit, so an arbitrary shift count | establish | open 0.04 s, 36 MB | proved 0.14 s, 36 MB | integers |
| A1.long-definition | fix | every long | establish | open 0.04 s, 36 MB | proved 0.09 s, 36 MB | integers |
| A1.long-count | fix | every long | establish | open 0.04 s, 36 MB | proved 0.10 s, 37 MB | integers |
| A1.int-definition | fix | every int | establish | open 0.04 s, 35 MB | proved 0.09 s, 36 MB | integers |
| A1.int-count | fix | every int | establish | open 0.04 s, 35 MB | proved 0.06 s, 37 MB | integers |
| A1.n-arithmetic-shift | fix | every int holder | refute | refuted 0.04 s, 37 MB | refuted 0.07 s, 37 MB | integers |
| A1.n-zero | fix | every long, wrong at 0 alone | refute | open 0.04 s, 35 MB | refuted 0.11 s, 37 MB | integers |
| A1.n-sign | fix | every long, wrong at the minimum alone | refute | open 0.03 s, 36 MB | refuted 0.50 s, 37 MB | integers |

<!-- end -->

## A2 · A faster division by 1,000

[Jackson Core #1203](https://github.com/FasterXML/jackson-core/pull/1203) · `f46b4d5bedf5` → `b2e382a73b48`

**Settled.** `divBy1000` is the quotient for every nonnegative int, and its two callers print every int as digits that weigh to it. The helper is wrong for negative ints (−1 gives 67,108,863), and the callers never pass one: they turn the sign first and send the least int another way, which A2.5 checks. A2.6 and A2.7 compare the returned offset and the exceptions of the two versions, not the contents of the buffer. The contents are A2.3 and A2.4. On the JVM, 360,000 sampled calls on each side match `Integer.toString`.

<!-- results:A2 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A2.1 | fix | every nonnegative int | establish | open 0.03 s, 30 MB | proved 0.03 s, 30 MB | sums |
| A2.2 | fix | every int, outside the guard of the helper | refute | open 0.03 s, 30 MB | refuted 0.09 s, 30 MB | sums |
| A2.2-value | fix | the int -1 | establish | open 0.03 s, 30 MB | proved 0.05 s, 30 MB | sums |
| A2.3 | parent | every int, offsets 0 to 5, a byte buffer of 16 | establish | open 0.02 s, 30 MB | proved 2.76 s, 71 MB | sums |
| A2.3 | fix | every int, offsets 0 to 5, a byte buffer of 16 | establish | open 0.03 s, 30 MB | proved 2.57 s, 74 MB | sums |
| A2.4 | parent | every int, offsets 0 to 5, a char buffer of 16 | establish | open 0.02 s, 30 MB | proved 2.82 s, 72 MB | sums |
| A2.4 | fix | every int, offsets 0 to 5, a char buffer of 16 | establish | open 0.02 s, 30 MB | proved 2.09 s, 69 MB | sums |
| A2.5-bytes | parent | the minimum int, offsets 0 to 5, bytes | establish | open 0.03 s, 30 MB | proved 0.09 s, 30 MB | sums |
| A2.5-bytes | fix | the minimum int, offsets 0 to 5, bytes | establish | open 0.03 s, 30 MB | proved 0.09 s, 30 MB | sums |
| A2.5-chars | parent | the minimum int, offsets 0 to 5, chars | establish | open 0.02 s, 30 MB | proved 0.08 s, 30 MB | sums |
| A2.5-chars | fix | the minimum int, offsets 0 to 5, chars | establish | open 0.03 s, 30 MB | proved 0.06 s, 30 MB | sums |
| A2.6 | pair | every int, offsets 0 to 5, any contents of a byte buffer of 16 | equivalent | open 0.63 s, 83 MB | proved 1.66 s, 82 MB | sums |
| A2.7 | pair | every int, offsets 0 to 5, any contents of a char buffer of 16 | equivalent | open 0.65 s, 84 MB | proved 1.29 s, 86 MB | sums |
| A2.exact | fix | every nonnegative int | establish | open 120.04 s, 75 MB | proved 0.03 s, 30 MB | sums |
| A2.short-range | fix | the whole range of the 32-bit form | establish | proved 0.84 s, 30 MB | proved 0.03 s, 30 MB | sums |
| A2.n-short-range | fix | one int past that range | refute | refuted 0.22 s, 30 MB | refuted 0.19 s, 30 MB | sums |
| A2.n-shift-small | fix | the shift less one | refute | refuted 0.05 s, 30 MB | refuted 0.04 s, 30 MB | sums |
| A2.n-shift-large | fix | the shift plus one | refute | refuted 0.06 s, 30 MB | refuted 0.04 s, 30 MB | sums |
| A2.n-multiplier | fix | the multiplier less one | refute | refuted 0.06 s, 30 MB | refuted 0.05 s, 30 MB | sums |
| A2.n-tail | parent | the cell after the text | refute | open 0.03 s, 30 MB | refuted 0.15 s, 37 MB | sums |
| A2.n-tail | fix | the cell after the text | refute | open 0.03 s, 30 MB | refuted 0.21 s, 39 MB | sums |
| A2.no-advantage | fix | every nonnegative int, with the multiplier split in two | establish | open 120.07 s, 62 MB | proved 0.03 s, 30 MB | sums |

<!-- end -->

## A3 · Reduce the quotient before narrowing

[Commons Lang #1865](https://github.com/apache/commons-lang/pull/1865) · `ef7586831c78` → `355f246760ca`

**Partly settled.** The parent is refuted on the grid, at the two least divisors and for a free numerator over the least int. The landing is proved for those two divisors, for zero dividends and divisors, and for a quotient no int pair can hold. Open are its 1,024 pairs as one claim and the claims with a free numerator. The JVM ran all 1,024 pairs on both sides: 54 differ from exact arithmetic on the parent and none on the landing.

<!-- results:A3 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A3.1 | parent | all 1,024 pairs of the 32 registered fractions | refute | refuted 0.25 s, 37 MB | refuted 0.43 s, 37 MB | integers |
| A3.1 | fix | all 1,024 pairs of the 32 registered fractions | establish | open 120.17 s, 322 MB | open 120.29 s, 257 MB | integers |
| A3.2 | parent | 32 dividends, divisors MIN/2 and -1073741824/1 | refute | refuted 0.14 s, 37 MB | refuted 0.15 s, 37 MB | integers |
| A3.2 | fix | 32 dividends, divisors MIN/2 and -1073741824/1 | establish | proved 0.11 s, 30 MB | proved 0.17 s, 30 MB | integers |
| A3.3 | parent | 0 / (MIN/1) | refute | refuted 0.14 s, 36 MB | refuted 0.15 s, 37 MB | integers |
| A3.3 | fix | 0 / (MIN/1) | establish | proved 0.05 s, 30 MB | proved 0.06 s, 30 MB | integers |
| A3.4 | parent | 1 / (MIN/1), which no int pair represents | establish | proved 0.04 s, 30 MB | proved 0.05 s, 30 MB | integers |
| A3.4 | fix | 1 / (MIN/1), which no int pair represents | establish | proved 0.04 s, 30 MB | proved 0.04 s, 30 MB | integers |
| A3.5 | parent | every zero divisor of the grid | establish | proved 0.29 s, 30 MB | proved 0.28 s, 30 MB | integers |
| A3.5 | fix | every zero divisor of the grid | establish | proved 0.30 s, 30 MB | proved 0.28 s, 30 MB | integers |
| A3.6 | parent | every int numerator, 48 choices of the other three terms with \|b*c\| at most 6 | establish | open 120.37 s, 513 MB | open 120.42 s, 348 MB | integers |
| A3.6 | fix | every int numerator, 48 choices of the other three terms with \|b*c\| at most 6 | establish | open 120.09 s, 104 MB | open 120.08 s, 102 MB | integers |
| A3.7 | parent | every int numerator over 1, divided by MIN/1 | refute | refuted 0.14 s, 37 MB | refuted 0.17 s, 37 MB | integers |
| A3.7 | fix | every int numerator over 1, divided by MIN/1 | establish | open 0.03 s, 30 MB | open 120.16 s, 209 MB | integers |
| A3.n-returns | parent | a checker that always returns a value | refute | refuted 0.15 s, 36 MB | refuted 0.17 s, 37 MB | integers |
| A3.n-returns | fix | a checker that always returns a value | refute | refuted 0.19 s, 37 MB | refuted 0.17 s, 37 MB | integers |

<!-- end -->

## A4 · Three unsigned words with independent units

[Avro #2520](https://github.com/apache/avro/pull/2520) · `119c3fc99203` → `abe6d421e82f`

**Settled.** Every three words together are read and written unchanged, each in its own field, on a machine of either byte order. The parent has no such class, so only the twelve physical bytes are asked of both sides. That is a missing API and no behavior.

<!-- results:A4 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A4.physical | parent | every three words, physical bytes | establish | proved 0.03 s, 35 MB | proved 0.03 s, 35 MB | words |
| A4.physical | fix | every three words, physical bytes | establish | proved 0.04 s, 35 MB | proved 0.03 s, 34 MB | words |
| A4.1-months | fix | every months word, two sentinels | establish | open 0.04 s, 36 MB | proved 0.03 s, 37 MB | words |
| A4.1-days | fix | every days word, two sentinels | establish | open 0.03 s, 36 MB | proved 0.03 s, 38 MB | words |
| A4.1-millis | fix | every milliseconds word, two sentinels | establish | open 0.04 s, 36 MB | proved 0.03 s, 37 MB | words |
| A4.1-point | fix | milliseconds 0xffffffff | establish | open 0.03 s, 36 MB | proved 0.03 s, 37 MB | words |
| A4.2 | fix | every three words together | establish | open 0.03 s, 36 MB | proved 0.03 s, 36 MB | words |
| A4.3 | fix | every three words, written | establish | open 0.03 s, 36 MB | proved 0.04 s, 37 MB | words |
| A4.n-swapped | fix | months and days exchanged | refute | open 0.03 s, 36 MB | refuted 0.18 s, 91 MB | words |
| A4.n-signed | fix | a word read with its sign | refute | open 0.03 s, 36 MB | refuted 0.17 s, 91 MB | words |

<!-- end -->

## A5 · Whole units in either direction

[ThreeTen-Extra #433](https://github.com/ThreeTen/threeten-extra/pull/433) · `9b5e316f5fad` → `cad4ef4bdf20`

**Settled, the last row by a local probe.** The landing counts whole days and weeks toward zero on the registered grid, in both directions and at the first and last date. Whole days are right for every two dates of `LocalDate` and every two offsets to the second. The checker establishes that in 7 s and refutes the parent in 10 s, at epoch days 173,097,212,007 and −153,194,494,823 with offsets of 1,024 and 64,448 seconds. The parent rounds down, which is proved on the grid too, and fails at the extremes with a `DateTimeException`. The table shows the last collected jobs, in which this row was still open. In 100,000 random pairs on the JVM, 28,487 differ on the parent and none on the landing.

<!-- results:A5 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A5.1 | parent | epoch day 10957, deltas -8 to 8, five offsets on each date, DAYS | refute | open 0.03 s, 29 MB | refuted 2.43 s, 108 MB | dates |
| A5.1 | fix | epoch day 10957, deltas -8 to 8, five offsets on each date, DAYS | establish | open 0.03 s, 29 MB | proved 59.08 s, 286 MB | dates |
| A5.2 | parent | the same 425 pairs, WEEKS | refute | open 0.03 s, 29 MB | refuted 4.87 s, 110 MB | dates |
| A5.2 | fix | the same 425 pairs, WEEKS | establish | open 0.04 s, 29 MB | proved 72.28 s, 309 MB | dates |
| A5.3 | parent | OffsetDate.MIN and MAX, both directions, DAYS and WEEKS | refute | open 0.04 s, 29 MB | refuted 0.15 s, 37 MB | dates |
| A5.3 | fix | OffsetDate.MIN and MAX, both directions, DAYS and WEEKS | establish | open 0.04 s, 29 MB | proved 0.07 s, 29 MB | dates |
| A5.4 | parent | the same 425 pairs, both units, both directions | refute | open 0.04 s, 29 MB | refuted 2.30 s, 73 MB | dates |
| A5.4 | fix | the same 425 pairs, both units, both directions | establish | open 0.05 s, 29 MB | proved 65.32 s, 270 MB | dates |
| A5.5 | parent | deltas -8 to 8, every offset to the second | refute | open 0.03 s, 29 MB | refuted 3.16 s, 107 MB | dates |
| A5.5 | fix | deltas -8 to 8, every offset to the second | establish | open 0.04 s, 29 MB | proved 13.65 s, 193 MB | dates |
| A5.6 | parent | every two dates LocalDate has and every two offsets | refute | open 0.03 s, 29 MB | open 120.08 s, 146 MB | dates |
| A5.6 | fix | every two dates LocalDate has and every two offsets | establish | open 0.05 s, 29 MB | open 120.14 s, 165 MB | dates |
| A5.n-floor | parent | rounding down, which is what the parent does | establish | open 0.03 s, 29 MB | proved 22.90 s, 146 MB | dates |
| A5.n-floor | fix | rounding down, which is what the parent does | refute | open 0.03 s, 29 MB | refuted 20.96 s, 201 MB | dates |

<!-- end -->

## A6 · A NaN search without committing to a payload

[Commons Lang #1718](https://github.com/apache/commons-lang/pull/1718) · `034fea0a8d8b` → `3e50a7f9cf10`

**Settled.** `lastIndexOf` of the landing finds the last NaN for arrays up to length six, from every start, for every element that is no signaling NaN. The search subtracts, and the JVM does not say which NaN a difference is. The checker lets it be any and answers where all agree. `A6.open-kept` and `A6.open-canonical` read the encoding itself and have to stay open.

<!-- results:A6 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A6.1 | parent | lengths 0 to 6, every start, every word but a signaling NaN, zero tolerance | refute | open 0.05 s, 37 MB | refuted 2.97 s, 120 MB | encodings |
| A6.1 | fix | lengths 0 to 6, every start, every word but a signaling NaN, zero tolerance | establish | proved 9.31 s, 104 MB | proved 10.92 s, 101 MB | encodings |
| A6.exact | parent | S09 exact doubles | refute | refuted 0.15 s, 42 MB | refuted 0.21 s, 41 MB | encodings |
| A6.exact | fix | S09 exact doubles | establish | proved 8.30 s, 100 MB | proved 12.18 s, 104 MB | encodings |
| A6.floats | parent | S09 exact floats | refute | refuted 0.15 s, 40 MB | refuted 0.20 s, 40 MB | encodings |
| A6.floats | fix | S09 exact floats | establish | proved 3.78 s, 70 MB | proved 5.91 s, 70 MB | encodings |
| A6.control | parent | an ordinary value between NaNs | establish | proved 0.04 s, 37 MB | proved 0.06 s, 37 MB | encodings |
| A6.control | fix | an ordinary value between NaNs | establish | proved 0.06 s, 37 MB | proved 0.06 s, 37 MB | encodings |
| A6.n-first | parent | the first NaN, not the last | refute | refuted 0.06 s, 38 MB | refuted 0.07 s, 38 MB | encodings |
| A6.n-first | fix | the first NaN, not the last | refute | refuted 0.08 s, 38 MB | refuted 0.07 s, 39 MB | encodings |
| A6.unordered | fix | every quiet NaN less zero against every element that is no signaling NaN, whatever the encoding | establish | open 0.04 s, 35 MB | proved 0.07 s, 37 MB | encodings |
| A6.addition | fix | the same with a sum | establish | open 0.05 s, 36 MB | proved 0.07 s, 36 MB | encodings |
| A6.classified | fix | every quiet NaN, canonical raw classification | establish | open 0.03 s, 35 MB | proved 0.13 s, 36 MB | encodings |
| A6.n-finite | fix | false whatever the encoding | refute | open 0.04 s, 35 MB | refuted 0.07 s, 37 MB | encodings |
| A6.open-kept | fix | observes the encoding of the difference | undecided | open 0.05 s, 35 MB | open 0.05 s, 36 MB | encodings |
| A6.open-canonical | fix | observes the encoding of the difference | undecided | open 0.04 s, 35 MB | open 0.05 s, 35 MB | encodings |

<!-- end -->

## A7 · Confine the change to the minimum representable power

[Commons Numbers #223](https://github.com/apache/commons-numbers/pull/223) · `e7c172d2f4c7` → `8cfc04e8719d`

**Settled.** The landing returns the least long for (−2, 63), where the parent throws. For every other base and every nonnegative exponent the two versions agree, in value and in exception, and so do the int overloads but for (−2, 31). The claims that leave out no input are refuted at exactly these two pairs. Special bases, negative exponents and exponents past 63 are proved on each side alone.

**The direct-JAR regression (G01).** The checker on the baseline already compared the two JARs. The failure was in this experiment: its first replay program ran `pow(long, int)` for a witness of `pow(int, int)` and could not confirm it. A [linked registration](../../verification/experiments/proof-01-arithmetic/registration.overloads.json) replays the overload that was asked. The first one is unchanged.

<!-- results:A7 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A7.1 | parent | (-2, 63) returns the minimum | refute | refuted 0.05 s, 30 MB | refuted 0.05 s, 30 MB | baseline |
| A7.1 | fix | (-2, 63) returns the minimum | establish | proved 0.03 s, 30 MB | proved 0.03 s, 30 MB | baseline |
| A7.1-throws | parent | (-2, 63) throws ArithmeticException | establish | proved 0.03 s, 30 MB | proved 0.03 s, 30 MB | baseline |
| A7.1-throws | fix | (-2, 63) throws ArithmeticException | refute | refuted 0.06 s, 30 MB | refuted 0.06 s, 30 MB | baseline |
| A7.2 | parent | (2, 63), (-2, 64) and (-2, 62) | establish | proved 0.03 s, 30 MB | proved 0.03 s, 30 MB | baseline |
| A7.2 | fix | (2, 63), (-2, 64) and (-2, 62) | establish | proved 0.04 s, 30 MB | proved 0.04 s, 30 MB | baseline |
| A7.3 | parent | bases -1, 0 and 1 at every nonnegative exponent | establish | proved 0.05 s, 30 MB | proved 0.05 s, 30 MB | baseline |
| A7.3 | fix | bases -1, 0 and 1 at every nonnegative exponent | establish | proved 0.04 s, 30 MB | proved 0.04 s, 30 MB | baseline |
| A7.4 | parent | every base at every negative exponent | establish | proved 0.05 s, 30 MB | proved 0.05 s, 30 MB | baseline |
| A7.4 | fix | every base at every negative exponent | establish | proved 0.05 s, 30 MB | proved 0.05 s, 30 MB | baseline |
| A7.5 | parent | every other base past exponent 63 | establish | proved 0.04 s, 30 MB | proved 0.04 s, 30 MB | baseline |
| A7.5 | fix | every other base past exponent 63 | establish | proved 0.04 s, 30 MB | proved 0.04 s, 30 MB | baseline |
| A7.6 | pair | every base and every nonnegative exponent but (-2, 63) | equivalent | open 121.03 s, 151 MB | proved 53.01 s, 546 MB | powers |
| A7.n-everywhere | pair | the same with (-2, 63), the only input that may differ | different | open 121.85 s, 155 MB | refuted 32.82 s, 549 MB | powers |
| A7.int | pair | the int overload but (-2, 31) | equivalent | not asked | proved 5.66 s, 146 MB | powers |
| A7.int-everywhere | pair | the int overload with (-2, 31) | different | not asked | refuted 2.71 s, 149 MB | powers |
| A7.jar | pair | the G01 route, the JARs given as they are | different | not asked | refuted 0.56 s, 87 MB | powers |

<!-- end -->

## What stays open

| Row | First barrier |
|---|---|
| A3.1, landing | Settled in a local probe in 2 to 5 s, queued. The loop for the greatest common divisor splits on every step. Past 512 paths the checker merged paths of plain constants into large choices, and the solver searched through those. |
| A3.6 on both sides, A3.7, landing | The same loop with a free 32-bit numerator. Its steps depend on every bit of it. |
| A5.6 on both sides | Settled in a local probe, queued. `LocalDate.ofEpochDay(d).toEpochDay()` is `d`, which the solver does not see for any date. The calendar's cycle shows it in half a second. |

## Kinds of evidence

- **Symbolic proof under bounds:** every row marked proved, except the ones whose domain is a single input. Bounds: loops 32 times (A3: 128), arrays up to 16.
- **Exhaustive on a finite domain:** the 1,024 pairs of A3 and the 850 calls of A5, run on the JVM on both sides.
- **Sampled on the JVM:** 40,000 to 360,000 calls a table in A1, A2, A3, A5 and A7, against `BigInteger`, `Integer.toString` or a longer calculation. They compare both revisions and carry no verdict.
- **Refuted and run again:** every row marked refuted. The witness failed again on the original classes of its side.
- **No verdict:** an open row, a missing API and a claim that must stay open.

## What the runs found in our own tools

- The interpreter gave a wrong value for 29 of the 208 integer methods of the JDK it knew. A test now compares all of them with the JVM. Fixed in `c0f060839dcc`.
- A comparison of two versions used a parameter's name from the claim in the generated code, which did not compile. Fixed in the same commit.
- The checker's circuits are now proved equal to the JDK's bytecode for every integer method it computes, `multiplyExact` of longs included.
- Not changed: comparisons of two versions do not look at the contents of an array argument. The contract tester never tries the constants a contract mentions.

## Next

The most valuable next experiment is the calendar's cycle on another merge's project. Avro turns an `int` or a `long` into a date and back with the same JDK code. A first probe finds three barriers there. The day may be an `int`, it may be computed from milliseconds, and `ZoneRules.of` is a JDK method that the checker does not know. Without them every timestamp would be one claim, which is what most code with dates needs.
