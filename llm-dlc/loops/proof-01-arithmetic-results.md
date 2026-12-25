# Proof 01 · Prove the arithmetic behind an optimization

**Every claim about the seven corrected versions now comes out as registered, in official runs.** The last one was about a fraction. Commons Lang corrected `Fraction.divideBy`, and the checker proves the corrected version for every `int` numerator divided by the least `int`, in 1.5 s. Every earlier checker left it open after 120 s. A JVM has also tried all 4,294,967,296 numerators. The corrected version is right for each, and the old one is wrong for half of them.

That is 138 of the 139 registered rows, against 43 on the first checker. **The last row is proved now too**, in a local run of 59 s. Its official run is still to come. It says that the old `divideBy` is right as well, for every `int` numerator over 48 small choices of the other terms. The old version finds the common divisor by subtracting and halving, which the checker now [does at once](#what-changed-in-the-checker-and-which-merges-it-served). The same step, unchanged, decides four new questions about Commons Numbers. [Three others of them stay open](#common-divisors-beside-a-small-number).

**Six rules of the checker were wrong, and are corrected.** Four came with this work and could prove a false claim. Three of these are about a sum near the end of the `int` or `long` range. The fourth took what one path knows of a division for true on every path. Two are older than this work. A `boolean[]` made by a method was taken for a `byte[]`, and the interpreter that confirms counterexamples read a `HashSet` in the order of insertion. [A comparison with a JVM on random programs](#six-wrong-rules-and-how-they-were-found) led to four of them, and reading the code found the other two. No registered answer had used any of them. **Elsewhere, ask again any proof that clones, casts, tests or copies a `boolean[]` that a method made, and any refutation that rests on the order of a set and that no JVM repeated.**

The widest claims are about dates. ThreeTen-Extra corrected `OffsetDate.until`. The checker proves the corrected version for any two of the 730 billion dates of `LocalDate` with any two offsets to the second, in 11 to 19 s, and finds a pair on which the old version is wrong. Avro's conversions of numbers to dates and timestamps and back are right for every `int` and every `long`, in 0.4 to 21 s.

The limits: the proofs are about the bytecode of each merge and of JDK 21.0.13, without the text of a date or a clock. A claim that ties two dates together by more than their distance, such as the months between them, can stay open.

To inspect the evidence, run `python3 verification/experiments/proof-01-arithmetic/results.py`. It lists every row with its first and its newest answer, read from the collected jobs. Add a case, or `--open` for the open rows.

| What stands out | Before | Now | What it means |
|---|---|---|---|
| [Printed numbers of Jackson](#a2--a-faster-division-by-1000) | Open | Proved in 2 to 3 s | The helper's multiplication and shift is the division by 1,000 for every nonnegative int. A multiplier or a shift off by one is refuted. |
| [`Long` fields of `BitField`](#a1--unsigned-fields-in-signed-holders) | 1 of 21 rows | 21 of 21, each in 0.5 s at most | The corrected `getValue` is right for every holder and every shift. The parent fails first at −1. |
| [Any two offset dates](#a5--whole-units-in-either-direction) | Open | Proved in 11 to 19 s | The corrected `until` counts whole days right for every two dates and every two offsets to the second. The parent is refuted. Weeks are decided too. |
| [Avro's dates and timestamps](#dates-and-timestamps-for-every-value) | Open | Proved in 0.4 to 21 s | Every number of days, milliseconds or microseconds comes back, and becomes the date and the time that an independent count gives. |
| [A grid of 1,024 divisions](#a3--reduce-the-quotient-before-narrowing) | Open | Proved in 2 s | The corrected `Fraction.divideBy` agrees with exact arithmetic on all pairs of the 32 registered fractions. |
| [Any numerator](#a3--reduce-the-quotient-before-narrowing) | Open | Proved in 8 s, and in 1.5 s over the least `int` | The corrected `Fraction.divideBy` reduces every `int` over a small denominator, or gives the overflow that is due. |
| [Any numerator, old version](#a3--reduce-the-quotient-before-narrowing) | Open | Proved in 59 s, locally | The old `Fraction.divideBy` is right too over 48 small choices of the other terms. Its loops that subtract and halve are done at once. |
| [An Avro duration](#a4--three-unsigned-words-with-independent-units) | Open | Proved in 0.03 s | Three arbitrary unsigned words survive reading and writing. Swapped words and a signed read are refuted. |
| [A NaN of any encoding](#a6--a-nan-search-without-committing-to-a-payload) | Open for a difference that is NaN | 16 of 16 | The checker answers only where every encoding the JVM may choose gives the same result. Two claims that depend on the encoding stay open, as they should. |
| [Two versions of `pow`](#a7--confine-the-change-to-the-minimum-representable-power) | Out of time | Proved in 1 to 2 minutes | The change is confined to (−2, 63), for every base and every nonnegative exponent. |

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
| **Few inputs are tried, not searched.** Where a guard leaves at most 4,096 inputs, every circuit is evaluated at all of them, 64 at a time. `0ef083c7dc64` | A3 for its 1,024 pairs, then A5 unchanged for its 425 pairs, from about a minute to half a second at most. | More inputs, a parameter the guard does not compare with constants. The solver answers as before. |
| **A day is whole cycles and a position in one.** The calendar repeats every 146,097 days. The cycles cancel as sums, and what is left is tried at every position. `f40a7c32079a` | A5, for every two dates. | More than 1,048,576 positions, a formula that is wrong at one position. |
| **An input in its own units.** Where the day is computed from seconds or milliseconds, in any time zone, the input is written as days, seconds and what is left. An `int` is written as the `long` it widens to. Weeks follow from days that the code has counted already. `ea71bf131bc2` | A4, for all of Avro's date and timestamp conversions. A5, for weeks between every two dates. | An input with fewer than 4,096 days, what depends on the positions of two dates at once. |
| **One division for a word, its multiples and its size.** `5 * n / 6` and `Math.abs(n) / 6` follow from `n / 6`. A divisor that can have up to 16 values is divided by one at a time. Which box holds a number splits no path. `69e06426fefe` | A3, for any numerator. Its 1,024 pairs, decided before, now take the solver 14 conflicts in place of 579,170. | The least `int`, which has no size of its own and is divided as it stands. |
| **A common divisor without its loop.** Remainders end at the largest number that divides both. Where one number is known, that is one of its divisors, and a division by each tells which. The loop is recognised by what one step does. `69b437cf7d9d` | A3, for any numerator over the least `int`, whose 32 divisors are powers of two. No other of the seven merges takes remainders in a loop. | A number that may be negative, because the remainders of −2 and 6 end at −2. Two free numbers. More than 64 divisors. |
| **A common divisor by halving, without its loop.** The odd part of the difference of two odd numbers takes the place of the larger one until both are equal. The checker runs one round on numbers that can be anything, and the solver has to show that it is this step for all of them. A loop that takes the twos out of a number goes the same way. | A3, for the old version. Then, unchanged, the common divisor of A7's project, which is written in another way. | A round that does anything else, even at a single number. Two numbers of different signs. Two free numbers. |
| **A few choices, one by one.** Where an input has a few values and all of them together have no answer in a third of the time, each is asked by itself, with constants in its place. A last run is about every other input. | A3, for the 48 choices of the old version. All together it is still open after 120 s. | More than 64 choices, or no number beside them that can be anything. |
| **What a division leaves is small**, also where a longer sum has it as `n - n / d * d`. An equality with a number out of range is settled without the solver. `e8ec2a525695` | A4, whose widest timestamps take 44% of the conflicts they took. [Little elsewhere](#what-the-last-change-is-worth). | A multiple of the quotient that is not the divisor. The sum may still wrap. |
| **Some inputs are drawn.** Of inputs that are too many to list, 1,024 are drawn from the ranges that the guard leaves. One that satisfies a question answers it with yes. `e8ec2a525695` | 70 rows of six cases, for some calls of the solver each. [It saves most on wrong claims](#what-the-last-change-is-worth). | That none of them satisfies it. The solver is asked then. |
| **Functions of floats run from the JDK image**, as those of integers do: `Double.compare`, `Math.round`, `Math.ulp`, 59 public methods on JDK 25. The interpreter runs the same bytecode, and a test holds both to the JVM's bits. `93af511393b4` | None of the seven merges calls one. Of 207 random claims about floats the checker decides 190 in place of 135. | A method that HotSpot may replace by its own instructions and whose result may then differ in the last bit, such as `Math.exp`. |
| **`Arrays.equals` and `Arrays.hashCode`** of every primitive type are circuits, proved to be the loops that their Javadoc describes. `93af511393b4` | None of the seven. Commons Codec, LZ4 and Guava cases of earlier work stopped at these calls. | Arrays of objects run from the image, as before. |
| **A box of any number is one step.** The numbers that a JVM keeps have one box each and any other gets a new one, without a path for each. An `Integer` compared with `==` is refuted at 128. `044fe57ba75d` `6d5c253a92fc` | None of the seven. It carries the box rule of A3 over to `Long`, `Short`, `Byte` and `Character`, to method references and to two versions. Claims about any two `long` keys of a map, open after 20 s before, take 0.4 s at most. | A claim that only a larger `Integer` cache breaks. A method reference that hands such a box to a method of the JDK. |
| **Two versions with every call as written.** A call that both versions share is one function of its inputs, whose value is free. Where a counterexample rests on a value that no run gives, the pair is checked once more without that shortcut. `6d5c253a92fc` | None of the seven, whose two versions share no such call. Nine pairs that stayed open are decided: five random ones and four that the tests had as open. | A pair that is too large as it is written. |

The step that made A2 possible was tried next on A4, unchanged, and settled the address arithmetic there. The overflow rule was built for A7 and then also proved the last two circuits equal to the JDK's bytecode, which the test had to leave out before. Trying every input was built for A3, where 1,024 inputs had become large merged choices, and then cut the date grids of A5. The rule for calendars was built for A5 and tried next on Avro's conversions, where it failed at first: the day was an `int` there, or came out of milliseconds. That is what the rule for units adds.

**Rules that were too broad, and what caught them.** A first model of zone offsets took a constant offset beside a symbolic one for a different object, and the interpreter refuted the resulting counterexample. A first overflow rule judged int products apart from the long product the program computes itself, and two easy claims became hard. A check for overflow by `c / a != b` alone looks complete and misses −1 times the least int. The checker finds that pair in 0.02 s. The identity `(s * 1000 + ms) / 1000 == s` looks safe for seconds and milliseconds. It fails for second −1 with 1 millisecond, because the JVM rounds toward zero, and for second 9,223,372,036,854,775 from 808 milliseconds on, where the sum wraps. Both are found in 0.03 s, and up to one second less it is proved. The rule for calendars had a gap of its own: where paths meet, it could leave out a condition because others implied it that followed from nothing else. Reading the merge again for a deliberately broken version showed it. It is fixed, with a test that fails without the fix. A first rule for signs took every negated sum for the sum it negates, and two rows of Jackson that had taken a second stayed open after 60 s: `-n - 1000000000` then had two quotients that nothing tied together. The rule now takes a number's absolute value alone. There, too, it has one exception: a third of `Math.abs(n)` looks like it is never negative, and the checker refutes that at the least `int` in 0.01 s.

### Six wrong rules, and how they were found

[Random methods beside a JVM](../../lib/README.md#compare-random-arithmetic) show what written tests miss. The JVM tries every pair of inputs of a small method, so it is known which claims about it are true, and the checker is asked for true and false ones.

| Wrong rule | What it said | Found by | In checkers |
|---|---|---|---|
| **A sum that wraps once more.** The path had shown that `b - 400` does not wrap. The rule for sums then divided `b + 145697`, the same number up to a whole divisor, which does. | `Math.floorDiv(b - 400, 146097)` is never 63,131,837,319,416. It is, for every `long` within 12 of the largest. | 600 random methods | from `e9965a1e54fc` to `cc6ee80e0d9e` |
| **A word counted twice.** In `x - c + d`, where `c` is `x` or nothing and `d` is `c` or nothing, `c` was taken into two pairs, and only one can have it. | A range that leaves out the real value. No claim is known. | Reading the rule | from `ea71bf131bc2` to `e8ec2a525695` |
| **A constant that leaves no room.** Whether a sum can wrap was asked of its large words alone. In `a + 2147483647` with a small `a` there is none, and the constant fills the range by itself. | `Math.floorDiv(a + 2147483647, 15)` is never −143,163,865. It is, for `a` from 25,674 to 25,688. | The 12,000 random methods of the official jobs, one of them | from `e9965a1e54fc` to `f2a3b5ae63de` |
| **A `boolean[]` is a `byte[]`.** The two share their instructions for cells, and the decoder gave the arrays one class too. | `flags.clone()` throws, and so does growing a `boolean[]` with `System.arraycopy`. The interpreter that confirms a counterexample made the same mistake, so false alarms were confirmed as well. | Random methods over arrays, while their equality was added | from before this work to `4eb86b6eeee1` |
| **What one path knows, noted for all.** Where a path knows that `b` is less than 7, `7 * a + b` divided by 7 is `a`. The rule for sizes then noted `a` as the quotient of `Math.abs(7 * a + b)` for every path. | With `a = 0`, `Math.abs(7 * a + b) / 7` is never 3. It is, for `b` from 21 to 27. | Reading what the checker notes for later paths. Random methods that divide the same numbers in several branches then showed it too. | from `69e06426fefe` to `e591f9b60b1f` |
| **A set in the order of insertion.** The interpreter had a `HashSet`, a `TreeSet` and a `TreeMap` of its own, which never asked for a hash. | `f(0)` is 6,821 for a method that adds up what a `HashSet` holds. The JVM gives 6,761, so this was a false alarm. True counterexamples were dropped for the same reason. | Random methods over collections | from before this work to `45427a4afc68` |

The unit tests of these rules try every byte, and the tests had caught more than 100 deliberate faults. For the first three, what was missing was a number at the end of the range that only the path, or only a constant, puts there. The tests now have both. A new profile puts constants there beside small numbers, and shows the third mistake in 3 of 600 methods.

The last one was in none of 62,800 random methods. Each of these divides a number once, or on one path. A new profile divides the same numbers in several branches. There the old checker gave [14 answers that are wrong or that no run confirms](../../verification/experiments/proof-01-arithmetic/wrong-answers/final-paths.json) to 3,582 claims, two of them proofs of false claims. The corrected one gives none. **So random methods find only what their profile can show, and reading the rules stays necessary.**

**A wrong step now stops a debug build.** It evaluates what each rule gives on a path at the inputs that were drawn for the claim, and everything that it notes for later paths at all of them. The first value that a JVM would not compute stops it, also where the answer is right. With the old mistake put back, it also stops in two claims whose answers were right. 131 registered rows and 7,400 random methods pass with these checks on, and so do the tests of the checker, which always have them.

**What rested on them.** Proofs on this page came from checkers with these rules, so they were held back until it was known what had used them. Builds that note each wrong step ran the registered rows:

| Wrong step | Rows run on a build that notes it | Result |
|---|---|---|
| A sum that wraps once more | 136 of 139. The other three have no answer. | No row reaches it. |
| A word counted twice | 131 of 139, with the code of the official run. Seven others have no input in cycles, and only those note such choices. One has no answer. | No row reaches it. |
| A constant that leaves no room | All 139, with the code of the official run, and 131 with today's | No row reaches it. |
| A `boolean[]` | 131 of 139. The other eight are arithmetic without arrays. | The rows of Commons Lang make one, the empty constant of `ArrayUtils`. No claim reads it. |
| What one path knows, noted for all | 131 of 139. The other eight stay open or are about two versions. | No row meets the note of a division. The rows about any two dates and Avro's local microseconds meet a second note of the same kind that was never seen to be wrong. It is withheld now as well, and they come out the same. |
| A set in the order of insertion | None needed. It decides only which counterexamples are confirmed. | A JVM repeated every refutation on this page. |

The corrected checker gives the same answers.

**The official comparison.** Eighteen jobs asked 199,830 claims about 62,800 random methods: in 14 profiles, as pairs of two versions, and with loops cut off after two rounds. 188,696 were decided, none of them wrongly. In three claims the checker had a true counterexample that the interpreter did not confirm, and two of the jobs are recorded as failed for that. `text.replace("2", ":")` gives back the same `String` where there is nothing to replace, and the interpreter made a new one, which `==` tells apart. It now agrees with a JVM on 33 such calls with 18 texts each. The checker of these jobs still had the last wrong rule above. The corrected one is asked again, with the new profiles.

Six earlier jobs had asked 43,170 claims about 12,000 methods. 38,704 were decided, one of them wrong. That is the third rule above.

**Two false twins of a calendar.** The reference for Avro's dates counts days from March and divides the day of an era by 1,460. With 1,461 it is wrong on the leap days alone, 49 of the 73,051 days around 1970. The checker refutes it in about a second. Dividing milliseconds by 86,400,000 gives the day, except before 1970, where the division cuts off. That is refuted in about two seconds.

### What the last change is worth

Knowing the size of what a division leaves, and drawing some inputs, saves work and decides hardly anything new. Three builds got the same 1,718 random claims back to back, with 10 s for each:

| | Before | With the sizes | And with the drawn inputs |
|---|---|---|---|
| Claims decided | 1,704 | 1,705 | 1,705 |
| Conflicts in the solver | 4,052,518 | 3,656,714 | 3,152,645 |
| Calls of the solver | 25,745 | 25,602 | 19,475 |
| Time for the 959 true claims | 236 s | 225 s | 221 s |
| Time for the 759 false claims | 136 s | 130 s | 97 s |

On 131 of the registered rows it saves 5% of the conflicts. A4.9 needs 29,273 in place of 66,931. The proofs about any two dates need a fifth more, 63,007 in place of 52,293.

## What it costs

Both checkers had the same inputs, bounds, 120 s a row and the same job limits. The baseline's early stops cost nothing, so the rows it did search are the fair comparison. The newest run shared a busier machine than the ones before. 123 of 135 rows made the same search as in an earlier run, conflict for conflict, and took up to twice the time.

<!-- costs:A2.exact/fix,A2.short-range/fix,A2.no-advantage/fix,A2.3/fix,A3.1/fix,A3.6/parent,A5.1/fix,A5.6/fix,A6.1/fix,A7.6/pair -->

| Row | Checker | Answer | Elapsed | CPU | Peak memory | Solver calls | Clauses | Circuits built |
|---|---|---|---|---|---|---|---|---|
| A2.exact fix | baseline | open | 120.04 s | 119.89 s | 75 MB | 4 | 16,655 | 1 of 1 |
| A2.exact fix | newest | proved | 0.05 s | 0.03 s | 30 MB | 1 | 1 | 0 of 1 |
| A2.short-range fix | baseline | proved | 0.84 s | 0.82 s | 30 MB | 5 | 17,114 | 1 of 1 |
| A2.short-range fix | newest | proved | 0.14 s | 0.04 s | 30 MB | 3 | 58 | 0 of 1 |
| A2.no-advantage fix | baseline | open | 120.07 s | 119.54 s | 62 MB | 4 | 16,917 | 1 of 1 |
| A2.no-advantage fix | newest | proved | 0.04 s | 0.04 s | 30 MB | 1 | 1 | 0 of 1 |
| A2.3 fix | baseline | open | 0.03 s | 0.02 s | 30 MB | 7 | 559 | 0 of 0 |
| A2.3 fix | newest | proved | 3.05 s | 1.92 s | 48 MB | 1,634 | 63,163 | 12 of 12 |
| A3.1 fix | baseline | open | 120.17 s | 120.04 s | 322 MB | 1,718 | 802,212 | 4 of 4 |
| A3.1 fix | newest | proved | 2.12 s | 1.87 s | 31 MB | 8 | 355 | 0 of 0 |
| A3.6 parent | baseline | open | 120.37 s | 120.23 s | 513 MB | 2,451 | 1,892,662 | 52 of 78 |
| A3.6 parent | newest | open | 120.30 s | 98.22 s | 245 MB | 3,607 | 905,475 | 59 of 119 |
| A5.1 fix | baseline | open | 0.03 s | 0.03 s | 29 MB | 30 | 1,123 | 0 of 0 |
| A5.1 fix | newest | proved | 1.10 s | 0.84 s | 39 MB | 92 | 5,008 | 0 of 84 |
| A5.6 fix | baseline | open | 0.05 s | 0.04 s | 29 MB | 8 | 2,127 | 0 of 0 |
| A5.6 fix | newest | proved | 19.26 s | 15.66 s | 88 MB | 70 | 190,189 | 31 of 42 |
| A6.1 fix | baseline | proved | 9.31 s | 9.22 s | 104 MB | 4,475 | 205,297 | 0 of 0 |
| A6.1 fix | newest | proved | 10.98 s | 10.26 s | 91 MB | 3,632 | 198,996 | 0 of 0 |
| A7.6 pair | baseline | open | 121.03 s | 115.70 s | 151 MB | 14 | 281,963 | 0 of 0 |
| A7.6 pair | newest | proved | 109.20 s | 101.04 s | 666 MB | 621 | 2,383,794 | 41 of 62 |

41 rows that the baseline decided were asked again, 0 came out differently. They took 25.7 s before and 34.7 s now. Slower by half or more: A2.n-short-range fix 0.22 to 0.73 s, A2.n-multiplier fix 0.06 to 0.33 s, A6.exact parent 0.15 to 1.20 s, A6.floats fix 3.78 to 5.81 s.

<!-- end -->

`A2.no-advantage` was registered as the hard case where the reciprocal rule does not help: the multiplier is split in two halves. The word sums now settle it, so it no longer is one. Two others are registered in its place, and both are open on this checker after 120 s, and on the first one after 60 s in a local probe. `A2.no-advantage-2` is `(a + b) * (a - b) == a * a - b * b` for every two ints. `A5.no-advantage` adds the months between two dates to the earlier one, for every two dates. It depends on both days of the cycle at once, and trying all pairs of these is out of reach.

## A1 · Unsigned fields in signed holders

[Commons Lang #1749](https://github.com/apache/commons-lang/pull/1749) · `1a7ffb62400e` → `98dc24990bf9`

**Settled.** `getValue` of the landing is the field as an unsigned value for every int holder, every long holder and every mask of one bit. The parent agrees with it on the low bits and shifts the sign in at the top. The bit count the class rests on is proved against its definition, and refuted at zero and at the least long for two near misses. On the JVM, 15,116 of 40,000 sampled int fields differ on the parent and none on the landing.

<!-- results:A1 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A1.1 | parent | the holder 0xFF123456 | refute | open 0.04 s, 35 MB | refuted 0.09 s, 38 MB | corrected |
| A1.1 | fix | the holder 0xFF123456 | establish | open 0.04 s, 36 MB | proved 0.06 s, 36 MB | corrected |
| A1.1-parent-value | parent | the holder 0xFF123456 | establish | open 0.04 s, 36 MB | proved 0.06 s, 36 MB | corrected |
| A1.1-parent-value | fix | the holder 0xFF123456 | refute | open 0.04 s, 35 MB | refuted 0.08 s, 38 MB | corrected |
| A1.2 | parent | the holder 0x7F123456 | establish | open 0.03 s, 36 MB | proved 0.18 s, 36 MB | corrected |
| A1.2 | fix | the holder 0x7F123456 | establish | open 0.04 s, 36 MB | proved 0.06 s, 36 MB | corrected |
| A1.3 | parent | every int holder | refute | open 0.03 s, 36 MB | refuted 0.06 s, 38 MB | corrected |
| A1.3 | fix | every int holder | establish | open 0.04 s, 36 MB | proved 0.07 s, 36 MB | corrected |
| A1.4 | parent | every int holder and every low 24 bits | establish | open 0.03 s, 36 MB | proved 0.07 s, 36 MB | corrected |
| A1.4 | fix | every int holder and every low 24 bits | establish | open 0.04 s, 36 MB | proved 0.07 s, 36 MB | corrected |
| A1.5 | parent | every long holder | refute | open 0.04 s, 36 MB | refuted 0.06 s, 38 MB | corrected |
| A1.5 | fix | every long holder | establish | open 0.04 s, 36 MB | proved 0.06 s, 36 MB | corrected |
| A1.6 | parent | every long holder and every mask of one bit, so an arbitrary shift count | refute | open 0.04 s, 36 MB | refuted 0.08 s, 38 MB | corrected |
| A1.6 | fix | every long holder and every mask of one bit, so an arbitrary shift count | establish | open 0.04 s, 36 MB | proved 0.12 s, 37 MB | corrected |
| A1.long-definition | fix | every long | establish | open 0.04 s, 36 MB | proved 0.09 s, 37 MB | corrected |
| A1.long-count | fix | every long | establish | open 0.04 s, 36 MB | proved 0.09 s, 37 MB | corrected |
| A1.int-definition | fix | every int | establish | open 0.04 s, 35 MB | proved 0.07 s, 36 MB | corrected |
| A1.int-count | fix | every int | establish | open 0.04 s, 35 MB | proved 0.07 s, 37 MB | corrected |
| A1.n-arithmetic-shift | fix | every int holder | refute | refuted 0.04 s, 37 MB | refuted 0.07 s, 37 MB | corrected |
| A1.n-zero | fix | every long, wrong at 0 alone | refute | open 0.04 s, 35 MB | refuted 0.24 s, 37 MB | corrected |
| A1.n-sign | fix | every long, wrong at the minimum alone | refute | open 0.03 s, 36 MB | refuted 0.35 s, 37 MB | corrected |

<!-- end -->

## A2 · A faster division by 1,000

[Jackson Core #1203](https://github.com/FasterXML/jackson-core/pull/1203) · `f46b4d5bedf5` → `b2e382a73b48`

**Settled.** `divBy1000` is the quotient for every nonnegative int, and its two callers print every int as digits that weigh to it. The helper is wrong for negative ints (−1 gives 67,108,863), and the callers never pass one: they turn the sign first and send the least int another way, which A2.5 checks. A2.6 and A2.7 compare the returned offset and the exceptions of the two versions, not the contents of the buffer. The contents are A2.3 and A2.4. On the JVM, 360,000 sampled calls on each side match `Integer.toString`.

<!-- results:A2 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A2.1 | fix | every nonnegative int | establish | open 0.03 s, 30 MB | proved 0.07 s, 30 MB | corrected |
| A2.2 | fix | every int, outside the guard of the helper | refute | open 0.03 s, 30 MB | refuted 0.27 s, 30 MB | corrected |
| A2.2-value | fix | the int -1 | establish | open 0.03 s, 30 MB | proved 0.06 s, 30 MB | corrected |
| A2.3 | parent | every int, offsets 0 to 5, a byte buffer of 16 | establish | open 0.02 s, 30 MB | proved 2.03 s, 48 MB | corrected |
| A2.3 | fix | every int, offsets 0 to 5, a byte buffer of 16 | establish | open 0.03 s, 30 MB | proved 3.05 s, 48 MB | corrected |
| A2.4 | parent | every int, offsets 0 to 5, a char buffer of 16 | establish | open 0.02 s, 30 MB | proved 2.77 s, 50 MB | corrected |
| A2.4 | fix | every int, offsets 0 to 5, a char buffer of 16 | establish | open 0.02 s, 30 MB | proved 1.90 s, 49 MB | corrected |
| A2.5-bytes | parent | the minimum int, offsets 0 to 5, bytes | establish | open 0.03 s, 30 MB | proved 0.11 s, 30 MB | corrected |
| A2.5-bytes | fix | the minimum int, offsets 0 to 5, bytes | establish | open 0.03 s, 30 MB | proved 0.18 s, 30 MB | corrected |
| A2.5-chars | parent | the minimum int, offsets 0 to 5, chars | establish | open 0.02 s, 30 MB | proved 0.17 s, 30 MB | corrected |
| A2.5-chars | fix | the minimum int, offsets 0 to 5, chars | establish | open 0.03 s, 30 MB | proved 0.11 s, 30 MB | corrected |
| A2.6 | pair | every int, offsets 0 to 5, any contents of a byte buffer of 16 | equivalent | open 0.63 s, 83 MB | proved 3.08 s, 89 MB | corrected |
| A2.7 | pair | every int, offsets 0 to 5, any contents of a char buffer of 16 | equivalent | open 0.65 s, 84 MB | proved 2.65 s, 84 MB | corrected |
| A2.exact | fix | every nonnegative int | establish | open 120.04 s, 75 MB | proved 0.05 s, 30 MB | corrected |
| A2.short-range | fix | the whole range of the 32-bit form | establish | proved 0.84 s, 30 MB | proved 0.14 s, 30 MB | corrected |
| A2.n-short-range | fix | one int past that range | refute | refuted 0.22 s, 30 MB | refuted 0.73 s, 30 MB | corrected |
| A2.n-shift-small | fix | the shift less one | refute | refuted 0.05 s, 30 MB | refuted 0.08 s, 30 MB | corrected |
| A2.n-shift-large | fix | the shift plus one | refute | refuted 0.06 s, 30 MB | refuted 0.08 s, 30 MB | corrected |
| A2.n-multiplier | fix | the multiplier less one | refute | refuted 0.06 s, 30 MB | refuted 0.33 s, 30 MB | corrected |
| A2.n-tail | parent | the cell after the text | refute | open 0.03 s, 30 MB | refuted 0.09 s, 30 MB | corrected |
| A2.n-tail | fix | the cell after the text | refute | open 0.03 s, 30 MB | refuted 0.14 s, 30 MB | corrected |
| A2.no-advantage | fix | every nonnegative int, with the multiplier split in two | establish | open 120.07 s, 62 MB | proved 0.04 s, 30 MB | corrected |
| A2.no-advantage-2 | fix | every two ints | undecided | not asked | open 120.05 s, 73 MB | corrected |

<!-- end -->

## A3 · Reduce the quotient before narrowing

[Commons Lang #1865](https://github.com/apache/commons-lang/pull/1865) · `ef7586831c78` → `355f246760ca`

**Settled but for one old version.** On all 1,024 pairs of the 32 registered fractions, the landing gives the exact quotient or the overflow that is due, and the parent is refuted. The landing is also proved for the two least divisors, for zero dividends and divisors, and for a quotient no int pair can hold. The JVM ran all 1,024 pairs on both sides: 54 differ from exact arithmetic on the parent and none on the landing.

With any `int` as the numerator there are two claims. Over 48 small choices of the other terms (A3.6), the landing is proved in 8 s. Divided by the least `int` (A3.7), it is proved in 1.5 s.

These claims have finitely many inputs, so a JVM tried two of them for all 4,294,967,296 numerators, [as registered beforehand](../../verification/experiments/proof-01-arithmetic/registration.every.json). That is evidence of another kind and settles no row.

| For every `int` n | Wrong on the parent | Wrong on the landing |
|---|---|---|
| n divided by −2,147,483,648 | 2,147,483,648 | 0 |
| n/3 divided by −2/2,147,483,647, which needs the most reducing of the 48 choices | 0 | 0 |

<!-- results:A3 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A3.1 | parent | all 1,024 pairs of the 32 registered fractions | refute | refuted 0.25 s, 37 MB | refuted 0.21 s, 37 MB | corrected |
| A3.1 | fix | all 1,024 pairs of the 32 registered fractions | establish | open 120.17 s, 322 MB | proved 2.12 s, 31 MB | corrected |
| A3.2 | parent | 32 dividends, divisors MIN/2 and -1073741824/1 | refute | refuted 0.14 s, 37 MB | refuted 0.13 s, 37 MB | corrected |
| A3.2 | fix | 32 dividends, divisors MIN/2 and -1073741824/1 | establish | proved 0.11 s, 30 MB | proved 0.11 s, 31 MB | corrected |
| A3.3 | parent | 0 / (MIN/1) | refute | refuted 0.14 s, 36 MB | refuted 0.15 s, 37 MB | corrected |
| A3.3 | fix | 0 / (MIN/1) | establish | proved 0.05 s, 30 MB | proved 0.05 s, 31 MB | corrected |
| A3.4 | parent | 1 / (MIN/1), which no int pair represents | establish | proved 0.04 s, 30 MB | proved 0.04 s, 31 MB | corrected |
| A3.4 | fix | 1 / (MIN/1), which no int pair represents | establish | proved 0.04 s, 30 MB | proved 0.04 s, 31 MB | corrected |
| A3.5 | parent | every zero divisor of the grid | establish | proved 0.29 s, 30 MB | proved 0.16 s, 31 MB | corrected |
| A3.5 | fix | every zero divisor of the grid | establish | proved 0.30 s, 30 MB | proved 0.18 s, 31 MB | corrected |
| A3.6 | parent | every int numerator, 48 choices of the other three terms with \|b*c\| at most 6 | establish | open 120.37 s, 513 MB | open 120.30 s, 245 MB | corrected |
| A3.6 | fix | every int numerator, 48 choices of the other three terms with \|b*c\| at most 6 | establish | open 120.09 s, 104 MB | proved 7.50 s, 73 MB | corrected |
| A3.7 | parent | every int numerator over 1, divided by MIN/1 | refute | refuted 0.14 s, 37 MB | refuted 0.22 s, 37 MB | corrected |
| A3.7 | fix | every int numerator over 1, divided by MIN/1 | establish | open 0.03 s, 30 MB | proved 1.48 s, 40 MB | corrected |
| A3.n-returns | parent | a checker that always returns a value | refute | refuted 0.15 s, 36 MB | refuted 0.14 s, 37 MB | corrected |
| A3.n-returns | fix | a checker that always returns a value | refute | refuted 0.19 s, 37 MB | refuted 0.20 s, 37 MB | corrected |

<!-- end -->

## A4 · Three unsigned words with independent units

[Avro #2520](https://github.com/apache/avro/pull/2520) · `119c3fc99203` → `abe6d421e82f`

**Settled.** Every three words together are read and written unchanged, each in its own field, on a machine of either byte order. The parent has no such class, so only the twelve physical bytes are asked of both sides. That is a missing API and no behavior.

### Dates and timestamps for every value

These rows were [registered later](../../verification/experiments/proof-01-arithmetic/registration.calendar.json), after local probes had answered them. They ask whether the rule for calendars carries over to a project it was not made for. The pull request does not touch this code, and both of its versions have it.

- **Out and back.** Every `int` of days, and every `long` of milliseconds or microseconds, comes back from the date, the instant or the local time it is turned into. The slowest of these takes 21 s.
- **Against an independent count.** The date has the year, month and day that counting from March in eras of 400 years gives, for every `int`, in 0.4 s. The local time has that date and the hour, minute, second and nanosecond left of the day, for every `long`, in 4 s.
- **Before.** The first checker stops at the first call of `java.time`. The checker of the last commit, which runs those classes and knows whole days only, left eight of the nine questions open after 60 s.

On the JVM, 3 million sampled values agree on both versions.

<!-- results:A4 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A4.physical | parent | every three words, physical bytes | establish | proved 0.03 s, 35 MB | proved 0.07 s, 35 MB | corrected |
| A4.physical | fix | every three words, physical bytes | establish | proved 0.04 s, 35 MB | proved 0.06 s, 35 MB | corrected |
| A4.1-months | fix | every months word, two sentinels | establish | open 0.04 s, 36 MB | proved 0.05 s, 37 MB | corrected |
| A4.1-days | fix | every days word, two sentinels | establish | open 0.03 s, 36 MB | proved 0.07 s, 37 MB | corrected |
| A4.1-millis | fix | every milliseconds word, two sentinels | establish | open 0.04 s, 36 MB | proved 0.04 s, 38 MB | corrected |
| A4.1-point | fix | milliseconds 0xffffffff | establish | open 0.03 s, 36 MB | proved 0.06 s, 38 MB | corrected |
| A4.2 | fix | every three words together | establish | open 0.03 s, 36 MB | proved 0.08 s, 37 MB | corrected |
| A4.3 | fix | every three words, written | establish | open 0.03 s, 36 MB | proved 0.07 s, 37 MB | corrected |
| A4.n-swapped | fix | months and days exchanged | refute | open 0.03 s, 36 MB | refuted 0.39 s, 90 MB | corrected |
| A4.n-signed | fix | a word read with its sign | refute | open 0.03 s, 36 MB | refuted 0.42 s, 90 MB | corrected |
| A4.4 | parent | every int as a day, and back | establish | not asked | proved 0.58 s, 51 MB | corrected |
| A4.4 | fix | every int as a day, and back | establish | not asked | proved 0.91 s, 52 MB | corrected |
| A4.5 | parent | every int as a day, against the count from March | establish | not asked | proved 0.37 s, 44 MB | corrected |
| A4.5 | fix | every int as a day, against the count from March | establish | not asked | proved 0.37 s, 44 MB | corrected |
| A4.6 | parent | every long of milliseconds, and back | establish | not asked | proved 1.32 s, 137 MB | corrected |
| A4.6 | fix | every long of milliseconds, and back | establish | not asked | proved 1.87 s, 136 MB | corrected |
| A4.7 | parent | every long of microseconds, and back | establish | not asked | proved 1.18 s, 135 MB | corrected |
| A4.7 | fix | every long of microseconds, and back | establish | not asked | proved 1.12 s, 135 MB | corrected |
| A4.8 | parent | every long of local milliseconds, and back | establish | not asked | proved 14.91 s, 275 MB | corrected |
| A4.8 | fix | every long of local milliseconds, and back | establish | not asked | proved 14.17 s, 274 MB | corrected |
| A4.9 | parent | every long of local microseconds, and back | establish | not asked | proved 21.38 s, 283 MB | corrected |
| A4.9 | fix | every long of local microseconds, and back | establish | not asked | proved 20.84 s, 289 MB | corrected |
| A4.10 | parent | every long of local milliseconds: date, hour, minute, second and nanosecond | establish | not asked | proved 3.47 s, 153 MB | corrected |
| A4.10 | fix | every long of local milliseconds: date, hour, minute, second and nanosecond | establish | not asked | proved 3.93 s, 156 MB | corrected |
| A4.n-slip | parent | the same count with 1,461 in place of 1,460 | refute | not asked | refuted 1.29 s, 50 MB | corrected |
| A4.n-slip | fix | the same count with 1,461 in place of 1,460 | refute | not asked | refuted 1.23 s, 50 MB | corrected |
| A4.n-cut | parent | the day by a division, which cuts off before 1970 | refute | not asked | refuted 2.43 s, 153 MB | corrected |
| A4.n-cut | fix | the day by a division, which cuts off before 1970 | refute | not asked | refuted 2.50 s, 152 MB | corrected |

<!-- end -->

## A5 · Whole units in either direction

[ThreeTen-Extra #433](https://github.com/ThreeTen/threeten-extra/pull/433) · `9b5e316f5fad` → `cad4ef4bdf20`

**Settled.** The landing counts whole days and weeks toward zero on the registered grid, in both directions and at the first and last date. Whole days are right for every two dates of `LocalDate` and every two offsets to the second. The parent rounds down, which is proved on the grid too, and fails at the extremes with a `DateTimeException`. In 100,000 random pairs on the JVM, 28,487 differ on the parent and none on the landing.

Whole weeks between every two dates were asked later. They are proved on the landing in 17 s, and the parent is refuted in 28 s. Rounding down in place of toward zero is refuted on the landing.

<!-- results:A5 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A5.1 | parent | epoch day 10957, deltas -8 to 8, five offsets on each date, DAYS | refute | open 0.03 s, 29 MB | refuted 1.13 s, 50 MB | corrected |
| A5.1 | fix | epoch day 10957, deltas -8 to 8, five offsets on each date, DAYS | establish | open 0.03 s, 29 MB | proved 1.10 s, 39 MB | corrected |
| A5.2 | parent | the same 425 pairs, WEEKS | refute | open 0.03 s, 29 MB | refuted 0.92 s, 46 MB | corrected |
| A5.2 | fix | the same 425 pairs, WEEKS | establish | open 0.04 s, 29 MB | proved 0.89 s, 39 MB | corrected |
| A5.3 | parent | OffsetDate.MIN and MAX, both directions, DAYS and WEEKS | refute | open 0.04 s, 29 MB | refuted 0.25 s, 37 MB | corrected |
| A5.3 | fix | OffsetDate.MIN and MAX, both directions, DAYS and WEEKS | establish | open 0.04 s, 29 MB | proved 0.08 s, 29 MB | corrected |
| A5.4 | parent | the same 425 pairs, both units, both directions | refute | open 0.04 s, 29 MB | refuted 0.37 s, 36 MB | corrected |
| A5.4 | fix | the same 425 pairs, both units, both directions | establish | open 0.05 s, 29 MB | proved 1.27 s, 39 MB | corrected |
| A5.5 | parent | deltas -8 to 8, every offset to the second | refute | open 0.03 s, 29 MB | refuted 3.73 s, 64 MB | corrected |
| A5.5 | fix | deltas -8 to 8, every offset to the second | establish | open 0.04 s, 29 MB | proved 13.83 s, 105 MB | corrected |
| A5.6 | parent | every two dates LocalDate has and every two offsets | refute | open 0.03 s, 29 MB | refuted 27.32 s, 100 MB | corrected |
| A5.6 | fix | every two dates LocalDate has and every two offsets | establish | open 0.05 s, 29 MB | proved 19.26 s, 88 MB | corrected |
| A5.n-floor | parent | rounding down, which is what the parent does | establish | open 0.03 s, 29 MB | proved 0.57 s, 33 MB | corrected |
| A5.n-floor | fix | rounding down, which is what the parent does | refute | open 0.03 s, 29 MB | refuted 2.51 s, 84 MB | corrected |
| A5.7 | parent | every two dates LocalDate has and every two offsets, WEEKS | refute | not asked | refuted 27.50 s, 106 MB | corrected |
| A5.7 | fix | every two dates LocalDate has and every two offsets, WEEKS | establish | not asked | proved 17.01 s, 87 MB | corrected |
| A5.n-down | fix | the same, DAYS rounded down | refute | not asked | refuted 19.08 s, 88 MB | corrected |
| A5.no-advantage | fix | every two dates in order, and the MONTHS between them added to the first | undecided | not asked | open 121.05 s, 116 MB | corrected |

<!-- end -->

## A6 · A NaN search without committing to a payload

[Commons Lang #1718](https://github.com/apache/commons-lang/pull/1718) · `034fea0a8d8b` → `3e50a7f9cf10`

**Settled.** `lastIndexOf` of the landing finds the last NaN for arrays up to length six, from every start, for every element that is no signaling NaN. The search subtracts, and the JVM does not say which NaN a difference is. The checker lets it be any and answers where all agree. `A6.open-kept` and `A6.open-canonical` read the encoding itself and have to stay open.

<!-- results:A6 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A6.1 | parent | lengths 0 to 6, every start, every word but a signaling NaN, zero tolerance | refute | open 0.05 s, 37 MB | refuted 2.09 s, 101 MB | corrected |
| A6.1 | fix | lengths 0 to 6, every start, every word but a signaling NaN, zero tolerance | establish | proved 9.31 s, 104 MB | proved 10.98 s, 91 MB | corrected |
| A6.exact | parent | S09 exact doubles | refute | refuted 0.15 s, 42 MB | refuted 1.20 s, 42 MB | corrected |
| A6.exact | fix | S09 exact doubles | establish | proved 8.30 s, 100 MB | proved 12.26 s, 91 MB | corrected |
| A6.floats | parent | S09 exact floats | refute | refuted 0.15 s, 40 MB | refuted 0.26 s, 40 MB | corrected |
| A6.floats | fix | S09 exact floats | establish | proved 3.78 s, 70 MB | proved 5.81 s, 72 MB | corrected |
| A6.control | parent | an ordinary value between NaNs | establish | proved 0.04 s, 37 MB | proved 0.10 s, 37 MB | corrected |
| A6.control | fix | an ordinary value between NaNs | establish | proved 0.06 s, 37 MB | proved 0.12 s, 37 MB | corrected |
| A6.n-first | parent | the first NaN, not the last | refute | refuted 0.06 s, 38 MB | refuted 0.09 s, 38 MB | corrected |
| A6.n-first | fix | the first NaN, not the last | refute | refuted 0.08 s, 38 MB | refuted 0.10 s, 39 MB | corrected |
| A6.unordered | fix | every quiet NaN less zero against every element that is no signaling NaN, whatever the encoding | establish | open 0.04 s, 35 MB | proved 0.09 s, 37 MB | corrected |
| A6.addition | fix | the same with a sum | establish | open 0.05 s, 36 MB | proved 0.07 s, 37 MB | corrected |
| A6.classified | fix | every quiet NaN, canonical raw classification | establish | open 0.03 s, 35 MB | proved 0.06 s, 35 MB | corrected |
| A6.n-finite | fix | false whatever the encoding | refute | open 0.04 s, 35 MB | refuted 0.10 s, 37 MB | corrected |
| A6.open-kept | fix | observes the encoding of the difference | undecided | open 0.05 s, 35 MB | open 0.04 s, 35 MB | corrected |
| A6.open-canonical | fix | observes the encoding of the difference | undecided | open 0.04 s, 35 MB | open 0.06 s, 35 MB | corrected |

<!-- end -->

## A7 · Confine the change to the minimum representable power

[Commons Numbers #223](https://github.com/apache/commons-numbers/pull/223) · `e7c172d2f4c7` → `8cfc04e8719d`

**Settled.** The landing returns the least long for (−2, 63), where the parent throws. For every other base and every nonnegative exponent the two versions agree, in value and in exception, and so do the int overloads but for (−2, 31). The claims that leave out no input are refuted at exactly these two pairs. Special bases, negative exponents and exponents past 63 are proved on each side alone.

### Common divisors beside a small number

These questions were [registered](../../verification/experiments/proof-01-arithmetic/registration.divisors.json) before any checker was asked. They try the rule for halving loops on a method that it was not made for, `ArithmeticUtils.gcd` and `lcm`. The pull request does not touch them, and both versions have them. They keep their numbers negative and have one branch in a round. On the JVM, 35 million sampled calls agree with the claims on either version. These are the first answers, from a local run with 60 s a row. Both sides came out alike.

| ID | Domain | Registered | First answer |
|---|---|---|---|
| A7.8 | every `int` beside a number from −7 to 7 that is not zero | establish | proved 1 s |
| A7.12 | every `int` over 1 to 12, in lowest terms | establish | proved 24 s |
| A7.13 | `n` and `n + d` beside `d`, for every `int` but the 12 greatest | establish | proved 28 s |
| A7.n-wraps | the same for every `int`, where `n + d` can wrap | refute | refuted 2 s, at 2,147,483,637 and 12 |
| A7.9 | every `long` beside 1 to 16 | establish | open |
| A7.10 | every `int` beside the least `int` | establish | open |
| A7.11 | the least common multiple of every `int` and 1 to 12, or its overflow | establish | open |
| A7.no-advantage | every two `int`s | undecided | not asked yet |

The rule carries over. [What stops the three others](#what-stays-open) is not the loop.

**The direct-JAR regression (G01).** The checker on the baseline already compared the two JARs. The failure was in this experiment: its first replay program ran `pow(long, int)` for a witness of `pow(int, int)` and could not confirm it. A [linked registration](../../verification/experiments/proof-01-arithmetic/registration.overloads.json) replays the overload that was asked. The first one is unchanged.

<!-- results:A7 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A7.1 | parent | (-2, 63) returns the minimum | refute | refuted 0.05 s, 30 MB | refuted 0.05 s, 30 MB | corrected |
| A7.1 | fix | (-2, 63) returns the minimum | establish | proved 0.03 s, 30 MB | proved 0.04 s, 30 MB | corrected |
| A7.1-throws | parent | (-2, 63) throws ArithmeticException | establish | proved 0.03 s, 30 MB | proved 0.05 s, 30 MB | corrected |
| A7.1-throws | fix | (-2, 63) throws ArithmeticException | refute | refuted 0.06 s, 30 MB | refuted 0.07 s, 30 MB | corrected |
| A7.2 | parent | (2, 63), (-2, 64) and (-2, 62) | establish | proved 0.03 s, 30 MB | proved 0.04 s, 30 MB | corrected |
| A7.2 | fix | (2, 63), (-2, 64) and (-2, 62) | establish | proved 0.04 s, 30 MB | proved 0.05 s, 30 MB | corrected |
| A7.3 | parent | bases -1, 0 and 1 at every nonnegative exponent | establish | proved 0.05 s, 30 MB | proved 0.03 s, 30 MB | corrected |
| A7.3 | fix | bases -1, 0 and 1 at every nonnegative exponent | establish | proved 0.04 s, 30 MB | proved 0.04 s, 30 MB | corrected |
| A7.4 | parent | every base at every negative exponent | establish | proved 0.05 s, 30 MB | proved 0.05 s, 30 MB | corrected |
| A7.4 | fix | every base at every negative exponent | establish | proved 0.05 s, 30 MB | proved 0.05 s, 30 MB | corrected |
| A7.5 | parent | every other base past exponent 63 | establish | proved 0.04 s, 30 MB | proved 0.04 s, 30 MB | corrected |
| A7.5 | fix | every other base past exponent 63 | establish | proved 0.04 s, 30 MB | proved 0.06 s, 30 MB | corrected |
| A7.6 | pair | every base and every nonnegative exponent but (-2, 63) | equivalent | open 121.03 s, 151 MB | proved 109.20 s, 666 MB | corrected |
| A7.n-everywhere | pair | the same with (-2, 63), the only input that may differ | different | open 121.85 s, 155 MB | refuted 80.22 s, 481 MB | corrected |
| A7.int | pair | the int overload but (-2, 31) | equivalent | not asked | proved 10.55 s, 139 MB | corrected |
| A7.int-everywhere | pair | the int overload with (-2, 31) | different | not asked | refuted 6.92 s, 147 MB | corrected |
| A7.jar | pair | the G01 route, the JARs given as they are | different | not asked | refuted 1.50 s, 87 MB | corrected |

<!-- end -->

## What stays open

| Row | First barrier |
|---|---|
| A3.6, parent | Open in the last official run, after 120 s: up to 31 steps, each with up to 31 halvings, had too many paths. Proved locally since those loops are done at once. |
| A7.10 and A7.11 | The exception for a result that does not fit has a message made by `String.format`, which the checker does not run. Records of 15 examples name the same call. |
| A7.9 | The claim's own reference divides a `long` by 16, 15, 14 and so on. Each branch asks whether some number has a certain remainder by each of these at once. From 15 on, the solver finds no such number in time. |
| A2.no-advantage-2 and A5.no-advantage | Registered to stay open. A product of two free factors has no sum, cycle or short list of inputs. The months between two dates depend on both days of the cycle at once. |

## Kinds of evidence

- **Symbolic proof under bounds:** every row marked proved, except the ones whose domain is a single input. Bounds: loops 32 times (A3: 128), arrays up to 16.
- **Exhaustive on a finite domain:** the 1,024 pairs of A3, the 850 calls of A5 and every `int` for two claims of A3, run on the JVM on both sides.
- **Random methods beside a JVM:** a test of the checker and no evidence about any merge.
- **Sampled on the JVM:** 40,000 to 3 million calls a table in A1 to A5 and A7, against `BigInteger`, `Integer.toString`, a longer calculation or the way back. They compare both revisions and carry no verdict.
- **Refuted and run again:** every row marked refuted. The witness failed again on the original classes of its side.
- **No verdict:** an open row, a missing API and a claim that must stay open.

## What the runs found in our own tools

- The checker and its interpreter had [six wrong rules](#six-wrong-rules-and-how-they-were-found), four of this work and two older. Fixed in `cc6ee80e0d9e`, `e8ec2a525695`, `f2a3b5ae63de`, `4eb86b6eeee1`, `45427a4afc68` and the commit that adds this line.
- The interpreter made a new `String` where `replace`, `strip`, `toUpperCase`, `repeat(1)` and `String.valueOf(Object)` give back the one they were called on. Fixed in the same commit.
- The interpreter gave Rust's own `cbrt` and `pow`, which differ from the JVM's in the last bit. It took two NaNs in arrays for different and the two zeros for one, and hashed a NaN by its encoding and a `boolean[]` as one of ints. A `Double` too large for an `int` wrapped when it was read as one. It now runs the image's bytecode for these functions and agrees with the JVM on all of them. Fixed in `93af511393b4` and `e7aad024b757`.
- The random comparison did not hand its JDK to the checker. In a job the checker then had none, and refused half of the claims about the JDK's methods. Fixed in `93af511393b4`.
- One of our tests gave a check no time and counted on that being too little. The drawn inputs now decide its claim without the solver. It has a claim that needs solving in its place.
- The interpreter gave a wrong value for 29 of the 208 integer methods of the JDK it knew. A test now compares all of them with the JVM. Fixed in `c0f060839dcc`.
- A comparison of two versions used a parameter's name from the claim in the generated code, which did not compile. Fixed in the same commit.
- The checker's circuits are now proved equal to the JDK's bytecode for every integer method it computes, `multiplyExact` of longs included.
- Not changed: comparisons of two versions do not look at the contents of an array argument. The contract tester never tries the constants a contract mentions.

## Next

1. **A message made by `String.format`.** It stops claims about code whose exception nobody looks at, here and in 15 earlier examples. The text itself is not needed: a String that is there, whose contents stay unknown, is enough.
2. **Remainders by several small numbers.** Whether a number has certain remainders by 14, 13 and 11 at once is decided by one cycle of their common multiple. The rule for calendars tries such cycles already, up to 1,048,576 positions. It is not told to here.
3. **What random methods do not show yet.** The last wrong rule needed a profile of its own. Two versions that differ in a class or an object have none.
