# Proof 01 · Prove the arithmetic behind an optimization

**The arithmetic of all seven merges is settled.** The seven changes meet their primary claims on the registered domains. Where the old version was wrong, the checker found an input that fails again on a JVM. The widest claims hold for whole types. ThreeTen-Extra's corrected `OffsetDate.until` counts the days between any two of the 730 billion dates of `LocalDate`, at any two offsets to the second, in 11 s. Jackson's multiplication and shift is the division by 1,000 for every nonnegative `int`. No proof here assumes a gap or a contract.

**On 26 December the merged checker proved 125 sides, refuted 62 and left 17 open.**
The [comparison](merged-proof-answers.md#what-changed) uses `a9502fa5cfe7`,
binary `13c2c588cc0e`. The 204 sides include all twelve questions about months.
The 192 other sides repeated their 125 proofs, 59 JVM-replayed refutations and
eight open answers, also with step checks enabled. Of those 192, 191 match the
predictions. The baseline matched 43 predictions in 113 collected rows.

The [new jobs](#measurements-on-the-merged-checker) replace `checked` and `months`
in the newest column. Earlier builds and development timings remain here as history.
The [57 proofs selected for review](merged-proof-answers.md#proofs-for-a-second-look)
include all 26 previously flagged sides, starting with A4.8, A4.9 and A4.10 on
both versions. They still need independent review.

**The checker proved the hard case about any number of years from any new year's day.** It had been [registered](#durations-of-whole-months) as the hard case that no rule helps with. Avro's pull request adds a class for durations, `TimePeriod`. Its sum is right for every year up to 642 million before or after year zero and every number of years up to 357 million, and the proof takes 0.9 s. Three small rules decide it, and none of them names a calendar: a division by −4 is the one by 4 with the other sign, numbers beside each other are divided once, and the formulas for the years before and after zero stay apart. The step before these had been made for [three open questions about other calendars](#other-calendars), and then decided a new question of Avro's at the first try.

**Ten rules of the checker were wrong, and are corrected.** Eight came with this work and could prove a false claim. Two are older. A `boolean[]` made by a method was taken for a `byte[]`, and the interpreter that confirms counterexamples read a `HashSet` in the order of insertion. [A comparison with a JVM on random programs](#ten-wrong-rules-and-how-they-were-found) led to five of the ten, and reading the code found two more. **The other three were still in the checker that measured this page, and the review before landing found them.** The worst is about an input that a program takes apart as a clock does. For one such method on milliseconds, a guard of more than eleven years left no input to look at, so even `false` was proved. The other two need a sum of four products near 2^126, or 175 `boolean` parameters.

No registered answer used any of the ten. Builds that note these steps asked the rows again, and the corrected checker gives the same answers. All 192 rows also gave the same answer with step checks enabled, and no checked step failed. **Elsewhere, ask again any proof that clones, casts, tests or copies a `boolean[]` that a method made, and any refutation that rests on the order of a set and that no JVM repeated.** Two of the [examples](../../examples/README.md) call a method that makes such an array, 359 and 388, and neither looks at its class.

The limits: the proofs are about the bytecode of each merge and of JDK 21.0.13, without the text of a date or a clock. No claim is proved that ties two free dates together by more than their distance, such as one about the months between them.

In the checkout with the collected jobs, run `python3 verification/experiments/proof-01-arithmetic/results.py` to see each row's baseline and newest answer. From another checkout, add `--runs` with the collected `verification/experiments/proof-01-arithmetic/runs` directory. Add a case ID to limit the table. The `--open` filter shows differences from predictions, including unexpected proofs. It omits questions that stayed open as predicted. The times below come from each row's newest job.

| What stands out | Before | Now | What it means |
|---|---|---|---|
| [Any span of years](#durations-of-whole-months) | Open | Proved in 0.9 s | Avro's new `TimePeriod` adds any number of years to any new year's day right, also across year zero. |
| [Twelve months are a year](#durations-of-whole-months) | Open | Proved in 1.5 s, and in 45 s for any number of months | Avro's new `TimePeriod` moves the first of March by 365 or 366 days, as the next February has it. Any number of months, taken off again, leads back to every date up to the 28th. |
| [Years of other calendars](#other-calendars) | Open | Proved in 2 to 4 s | A Pax year is as long as its leap status says, for two billion years, and each of the calendar's 730 billion days comes back. |
| [Common divisors](#common-divisors-beside-a-small-number) | Open | Proved in 0.1 to 53 s | `gcd` and `lcm` of Commons Numbers are right for every `int` or `long` beside a small number. |
| [Printed numbers of Jackson](#a2--a-faster-division-by-1000) | Open | Proved in 0.8 s at most | The helper's multiplication and shift is the division by 1,000 for every nonnegative int. A multiplier or a shift off by one is refuted. |
| [`Long` fields of `BitField`](#a1--unsigned-fields-in-signed-holders) | 1 of 21 rows | 21 of 21, each in 0.06 s at most | The corrected `getValue` is right for every holder and every shift. The parent fails first at −1. |
| [Any two offset dates](#a5--whole-units-in-either-direction) | Open | Proved in 10 to 11 s | The corrected `until` counts whole days right for every two dates and every two offsets to the second. The parent is refuted. Weeks are decided too. |
| [Avro's dates and timestamps](#dates-and-timestamps-for-every-value) | Open | Proved in 0.1 to 2.6 s | Every number of days, milliseconds or microseconds comes back, and becomes the date and the time that an independent count gives. |
| [A grid of 1,024 divisions](#a3--reduce-the-quotient-before-narrowing) | Open | Proved in 2 s | The corrected `Fraction.divideBy` agrees with exact arithmetic on all pairs of the 32 registered fractions. |
| [Any numerator](#a3--reduce-the-quotient-before-narrowing) | Open | Proved in 1.5 s, and in 0.7 s over the least `int` | The corrected `Fraction.divideBy` reduces every `int` over a small denominator, or gives the overflow that is due. |
| [Any numerator, old version](#a3--reduce-the-quotient-before-narrowing) | Open | Proved in 29 s | The old `Fraction.divideBy` is right too over 48 small choices of the other terms. Its loops that subtract and halve are done at once. |
| [An Avro duration](#a4--three-unsigned-words-with-independent-units) | Open | Proved in 0.05 s | Three arbitrary unsigned words survive reading and writing. Swapped words and a signed read are refuted. |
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
| **An input in its own units.** Where the day is computed from seconds or milliseconds, in any time zone, the input is written as days, seconds and what is left. An `int` is written as the `long` it widens to. Weeks follow from days that the code has counted already. `ea71bf131bc2` | A4, for all of Avro's date and timestamp conversions. A5, for weeks between every two dates. | An input with fewer than 4,096 days, what depends on the positions of two dates at once. It counts from zero where its offset would not fit a `long`. |
| **One division for a word, its multiples and its size.** `5 * n / 6` and `Math.abs(n) / 6` follow from `n / 6`. A divisor that can have up to 16 values is divided by one at a time. Which box holds a number splits no path. `69e06426fefe` | A3, for any numerator. Its 1,024 pairs, decided before, now take the solver 14 conflicts in place of 579,170. | The least `int`, which has no size of its own and is divided as it stands. |
| **A common divisor without its loop.** Remainders end at the largest number that divides both. Where one number is known, that is one of its divisors, and a division by each tells which. The loop is recognised by what one step does. `69b437cf7d9d` | A3, for any numerator over the least `int`, whose 32 divisors are powers of two. No other of the seven merges takes remainders in a loop. | A number that may be negative, because the remainders of −2 and 6 end at −2. Two free numbers. More than 64 divisors. |
| **A common divisor by halving, without its loop.** The odd part of the difference of two odd numbers takes the place of the larger one until both are equal. The checker runs one round on numbers that can be anything, and the solver has to show that it is this step for all of them. A loop that takes the twos out of a number goes the same way. | A3, for the old version. Then, unchanged, the common divisor of A7's project, which is written in another way. | A round that does anything else, even at a single number. Two numbers of different signs. Two free numbers. |
| **A few choices, one by one.** Where an input has a few values and all of them together have no answer in a third of the time, each is asked by itself, with constants in its place. A last run is about every other input. | A3, for the 48 choices of the old version. All together it is still open after 120 s. | More than 64 choices, or no number beside them that can be anything. |
| **What a division leaves is small**, also where a longer sum has it as `n - n / d * d`. An equality with a number out of range is settled without the solver. `e8ec2a525695` | A4, whose widest timestamps take 44% of the conflicts they took. [Little elsewhere](#what-the-newest-steps-are-worth). | A multiple of the quotient that is not the divisor. The sum may still wrap. |
| **Some inputs are drawn.** Of inputs that are too many to list, 1,024 are drawn from the ranges that the guard leaves. One that satisfies a question answers it with yes. `e8ec2a525695` | 70 rows of six cases, for some calls of the solver each. [It saves most on wrong claims](#what-the-newest-steps-are-worth). | That none of them satisfies it. The solver is asked then. |
| **Functions of floats run from the JDK image**, as those of integers do: `Double.compare`, `Math.round`, `Math.ulp`, 59 public methods on JDK 25. The interpreter runs the same bytecode, and a test holds both to the JVM's bits. `93af511393b4` | None of the seven merges calls one. Of 207 random claims about floats the checker decides 190 in place of 135. | A method that HotSpot may replace by its own instructions and whose result may then differ in the last bit, such as `Math.exp`. |
| **`Arrays.equals` and `Arrays.hashCode`** of every primitive type are circuits, proved to be the loops that their Javadoc describes. `93af511393b4` | None of the seven. Commons Codec, LZ4 and Guava cases of earlier work stopped at these calls. | Arrays of objects run from the image, as before. |
| **A box of any number is one step.** The numbers that a JVM keeps have one box each and any other gets a new one, without a path for each. An `Integer` compared with `==` is refuted at 128. `044fe57ba75d` `6d5c253a92fc` | None of the seven. It carries the box rule of A3 over to `Long`, `Short`, `Byte` and `Character`, to method references and to two versions. Claims about any two `long` keys of a map, open after 20 s before, take 0.4 s at most. | A claim that only a larger `Integer` cache breaks. A method reference that hands such a box to a method of the JDK. |
| **Two versions with every call as written.** A call that both versions share is one function of its inputs, whose value is free. Where a counterexample rests on a value that no run gives, the pair is checked once more without that shortcut. `6d5c253a92fc` | None of the seven, whose two versions share no such call. Nine pairs that stayed open are decided: five random ones and four that the tests had as open. | A pair that is too large as it is written. |
| **A message of `String.format`** is some text that nobody knows, where the format is a constant and its arguments cannot make it throw. `3828286fa781` | A7, for the least common multiple or the exception that is due. 15 examples of earlier work stopped at the same call. | A claim that reads the text. A format or an argument that can throw. |
| **What one number leaves by several others.** Remainders of one number by 14, 13 and 11 are tied by what these divisors have in common, and by nothing else. No divider is built for them. `0d35bb1e70b0` | A7, for every `long` beside 1 to 16, and for the common multiples. It made nothing easier in A5, where it was tried next. | Two free divisors. |
| **A check that starts again with cycles.** Where the solver has no answer after 10,000 conflicts, a parameter is written as cycles of the least common multiple of all that the program divides it by, and the positions are tried. This try has a third of the time. Then the check goes back to the parameters as they were. `8b0a91f048ca` | A5, for the lengths of Pax and International Fixed years and for every day of the Pax calendar. Then, as it was, A4. | Two inputs in one sum. A cycle of more than 1,048,576. |
| **The side of a limit.** Where a formula changes at year zero, the few cycles on either side stand for all the others. `8b0a91f048ca` | A5, for every day of the Pax calendar. No other row needs it. | A number of cycles that counts in another way. |
| **Numbers beside each other are divided once.** `(n + d - 1) / d` is `n / d`, and one more where something is left. `8b0a91f048ca` | A4, for any span of years. A5, whose claims about any two dates take up to 38% fewer conflicts. It also proves quotients rounded up, however large the divisor is. | A first number that may wrap. |
| **A negative divisor is its size** with the other sign on the quotient. `3eb296535089` | A4, for the years before zero, which the JDK divides by −4, −100 and −400. | The least number, which has no size. |
| **A few paths stay apart** in the try with cycles, so that a formula for each sign is a sum on its own path. `3eb296535089` | A4, for spans that cross year zero. | More than eight paths. They are merged as before. |

The step that made A2 possible was tried next on A4, unchanged, and settled the address arithmetic there. The overflow rule was built for A7 and then also proved the last two circuits equal to the JDK's bytecode, which the test had to leave out before. Trying every input was built for A3, where 1,024 inputs had become large merged choices, and then cut the date grids of A5. The rule for calendars was built for A5 and tried next on Avro's conversions, where it failed at first: the day was an `int` there, or came out of milliseconds. That is what the rule for units adds. The restart with cycles was made for three open questions of A5. A new question of A4, registered first, was then proved by it at the first try. The rules about negative divisors and paths were made for one row of A4. No other registered row needs them, and no answer changed. Random claims about leap years show that they help beyond it.

**Rules that were too broad, and what caught them.** A first model of zone offsets took a constant offset beside a symbolic one for a different object, and the interpreter refuted the resulting counterexample. A first overflow rule judged int products apart from the long product the program computes itself, and two easy claims became hard. A check for overflow by `c / a != b` alone looks complete and misses −1 times the least int. The checker finds that pair in 0.02 s. The identity `(s * 1000 + ms) / 1000 == s` looks safe for seconds and milliseconds. It fails for second −1 with 1 millisecond, because the JVM rounds toward zero, and for second 9,223,372,036,854,775 from 808 milliseconds on, where the sum wraps. Both are found in 0.03 s, and up to one second less it is proved. The rule for calendars had a gap of its own: where paths meet, it could leave out a condition because others implied it that followed from nothing else. Reading the merge again for a deliberately broken version showed it. It is fixed, with a test that fails without the fix. A first rule for signs took every negated sum for the sum it negates, and two rows of Jackson that had taken a second stayed open after 60 s: `-n - 1000000000` then had two quotients that nothing tied together. The rule now takes a number's absolute value alone. There, too, it has one exception: a third of `Math.abs(n)` looks like it is never negative, and the checker refutes that at the least `int` in 0.01 s.

### Ten wrong rules, and how they were found

[Random methods beside a JVM](../../lib/README.md#compare-random-arithmetic) show what written tests miss. The JVM tries every pair of inputs of a small method, so it is known which claims about it are true, and the checker is asked for true and false ones.

| Wrong rule | What it said | Found by | In checkers |
|---|---|---|---|
| **A sum that wraps once more.** The path had shown that `b - 400` does not wrap. The rule for sums then divided `b + 145697`, the same number up to a whole divisor, which does. | `Math.floorDiv(b - 400, 146097)` is never 63,131,837,319,416. It is, for every `long` within 12 of the largest. | 600 random methods | from `e9965a1e54fc` to `cc6ee80e0d9e` |
| **A word counted twice.** In `x - c + d`, where `c` is `x` or nothing and `d` is `c` or nothing, `c` was taken into two pairs, and only one can have it. | A range that leaves out the real value. No claim is known. | Reading the rule | from `ea71bf131bc2` to `e8ec2a525695` |
| **A constant that leaves no room.** Whether a sum can wrap was asked of its large words alone. In `a + 2147483647` with a small `a` there is none, and the constant fills the range by itself. | `Math.floorDiv(a + 2147483647, 15)` is never −143,163,865. It is, for `a` from 25,674 to 25,688. | The 12,000 random methods of the official jobs, one of them | from `e9965a1e54fc` to `f2a3b5ae63de` |
| **A `boolean[]` is a `byte[]`.** The two share their instructions for cells, and the decoder gave the arrays one class too. | `flags.clone()` throws, and so does growing a `boolean[]` with `System.arraycopy`. The interpreter that confirms a counterexample made the same mistake, so false alarms were confirmed as well. | Random methods over arrays, while their equality was added | from before this work to `4eb86b6eeee1` |
| **What one path knows, noted for all.** Where a path knows that `b` is less than 7, `7 * a + b` divided by 7 is `a`. The rule for sizes then noted `a` as the quotient of `Math.abs(7 * a + b)` for every path. | With `a = 0`, `Math.abs(7 * a + b) / 7` is never 3. It is, for `b` from 21 to 27. | Reading what the checker notes for later paths. Random methods that divide the same numbers in several branches then showed it too. | from `69e06426fefe` to `e591f9b60b1f` |
| **A set in the order of insertion.** The interpreter had a `HashSet`, a `TreeSet` and a `TreeMap` of its own, which never asked for a hash. | `f(0)` is 6,821 for a method that adds up what a `HashSet` holds. The JVM gives 6,761, so this was a false alarm. True counterexamples were dropped for the same reason. | Random methods over collections | from before this work to `45427a4afc68` |
| **Three values for a division by zero.** Where one path divides and another does not because the divisor is zero, the checker tries whether one word is right for both. A division by zero was −1 in the trial, 1 for a negative dividend in a built circuit, and anything to the solver before that. | A number that is −1 wherever a day leaves 70,001 by 146,097 is 1 there. | One of 2,000 random methods in an official job, by a counterexample that no run confirms | from `ea71bf131bc2` to `3eb296535089` |
| **An offset that wraps.** An input that a program divides by 1,000 and by 86,400 is written as days, seconds and milliseconds, counted from an offset. In milliseconds the offset can be more than a `long` holds. | In the years 0 to 9999 the second of the day, divided by 7,000, is never 12. It is, in the last 40 minutes of each day. No input was left there, and `false` was proved as well. Without a guard, only the last 17 hours of a `long` were looked at. | Reading, in the review before landing. An independent review showed it with a Java method of its own. | from `ea71bf131bc2` to `2188423a4897` |
| **A sum too large for its own check.** Whether a sum can wrap is asked in a circuit as wide as the sum needs. That width was added up in 128 bits, where four products of 2^126 come to zero. | `(a + b + c + d) * Long.MIN_VALUE / 2` is −2^62 only where the sum leaves 1 by 4. It is where the sum leaves 3 as well. | The same two reviews | from `e9965a1e54fc` to `2188423a4897` |
| **A count that starts again at zero.** The checker counts how many choices its inputs have before it tries them. With 128 inputs of two values the count wrapped, and from 175 on there was no input left to try. | Beside 175 `boolean` parameters, an `int` is never zero. | Reading, in the review before landing | from `0ef083c7dc64` to `9249656e4acf` |

The unit tests of these rules try every byte, and the tests had caught more than 100 deliberate faults. For the first three, what was missing was a number at the end of the range that only the path, or only a constant, puts there. The tests now have both. A new profile puts constants there beside small numbers, and shows the third mistake in 3 of 600 methods.

What one path knows, noted for all, was in none of 62,800 random methods. Each of these divides a number once, or on one path. A new profile divides the same numbers in several branches. There the old checker gave [14 answers that are wrong or that no run confirms](../../verification/experiments/proof-01-arithmetic/wrong-answers/final-paths.json) to 3,582 claims, two of them proofs of false claims. The corrected one gives none. **So random methods find only what their profile can show, and reading the rules stays necessary.**

The division by zero needed another profile again. It divides by numbers that are zero on a few inputs, which every guarded division does. The old checker gives [9 wrong answers](../../verification/experiments/proof-01-arithmetic/wrong-answers/closing-zeros.json) to 1,971 such claims, one of them a proof of a false claim, and the corrected one none. The official job had [found one](../../verification/experiments/proof-01-arithmetic/wrong-answers/closing-random-ends.json) in 7,384.

**The last three were found by readers, and nothing here could have shown them.** A JVM tries every input of a random method, so each had a guard that leaves a few million, and none had more than two parameters. An input is written in units only where more than 4,096 of the largest are left, as 4,096 days are of a number of milliseconds. A new profile, `whole`, leaves out no value. The JVM runs each of its methods at three inputs, and each claim is about one of these. The checker as it was handed over gives [42 wrong answers](../../verification/experiments/proof-01-arithmetic/wrong-answers/review-whole.json) to 9,600 such claims about 1,600 methods, 39 of them proofs of false claims. The same methods over three million values, all of which a JVM tried, show none of this. The corrected checker gives no wrong answer to the 9,600 claims, and none to 14,400 more. Nor does a build of it that checks for overflow and checks its steps, on another 9,600. With only the correction of the wide sum taken out, one method in 1,600 shows that rule. The count needs more inputs than a random method has, and has a unit test. All of these were runs on one machine and no jobs. Each rule now has a test that fails when the old rule is put back. The review that found them ended after the first of its three rounds.

**A checker that checks its own steps.** With `JVMCONTRACT_CHECK_STEPS=1` it evaluates what each rule gives on a path, what it notes for later paths and what it tells the solver of an operation, at the inputs that were tried for the claim. The first value that a JVM would not compute stops it, also where the answer is right. So it finds a wrong rule long before an answer is wrong. It cannot see an input that a rule leaves out, as that is none of these. With the mistake about a division by zero put back, it stops in 256 of 790 random claims, and only six of the old checker's answers to them were wrong. Across the 192 rows the checks added 85 seconds to 1,418 seconds of elapsed time. Builds with debug assertions enable them by default.

**What rested on them.** Proofs on this page came from checkers with these rules, so they were held back until it was known what had used them. Builds that note each wrong step ran the registered rows:

| Wrong step | Rows run on a build that notes it | Result |
|---|---|---|
| A sum that wraps once more | 136 of 139. The other three have no answer. | No row reaches it. |
| A word counted twice | 131 of 139, with the code of the official run. Seven others have no input in cycles, and only those note such choices. One has no answer. | No row reaches it. |
| A constant that leaves no room | All 139, with the code of the official run, and 131 with today's | No row reaches it. |
| A `boolean[]` | 131 of 139. The other eight are arithmetic without arrays. | The rows of Commons Lang make one, the empty constant of `ArrayUtils`. No claim reads it. Of 549,177 class files that the records of earlier work name, 77 make one. |
| What one path knows, noted for all | 131 of 139. The other eight stay open or are about two versions. | No row meets the note of a division. The rows about any two dates and Avro's local microseconds meet a second note of the same kind that was never seen to be wrong. It is withheld now as well, and they come out the same. |
| A set in the order of insertion | None needed. It decides only which counterexamples are confirmed. | A JVM repeated every refutation on this page. |
| Three values for a division by zero | 184 of 192. Six others are open, and two have no input in cycles, which the step needs. | 426 words were taken for two paths by trying. None of them is a division by a number that is not constant. |
| An offset that wraps | 186 of 192, with the code of the official run. The other six are open. | 42 questions write an input as cycles. No offset, count or constant of theirs leaves a `long`. |
| A sum too large for its own check | The same 186 | 24 questions build this check. None of their sums needs more than 127 bits. |
| A count that starts again at zero | The same 186 | No question counts more than 1,024 choices. |

The corrected checker gives the same answers. For the last three rules that was a run of these 186 rows on one machine. No job has measured this checker yet. As a second check the measured checker was asked for `false` under the guard of each of the 120 proved rows about one version. It refutes all of them, so each guard had an input left.

**The official comparisons.** Each batch of jobs had a newer checker and new seeds. The methods come in up to 18 profiles, as pairs of two versions, and with loops cut off after two rounds.

| Batch | Checker | Random methods | Claims | Decided | What was wrong |
|---|---|---|---|---|---|
| corrected | `4fa408acab72` | 12,000 | 43,170 | 38,704 | One proof of a false claim: the third rule above. |
| final | `b907d1bab09d` | 62,800 | 199,830 | 188,696 | No answer. Three true counterexamples were not confirmed. `text.replace("2", ":")` gives back the same `String` where there is nothing to replace, and the interpreter made a new one, which `==` tells apart. |
| closing | `53f8baf3c9b3` | 49,700 | 164,271 | 153,513 | One counterexample that no run confirms: the last rule above. |
| years | `e8bc0c170538` | 7,000 | 26,793 | 24,862 | Nothing. |
| checked, each step held to real arithmetic | `0b24555ba2ba` | 30,400 | 99,011 | 93,771 | None found. |
| [merged](../../verification/batches/ask-merged-random.json), also with step checks | `13c2c588cc0e` | 30,400 | 99,011 | 95,807 | None found. |

In 135 of 304 profile and seed combinations the counts changed. Open answers fell
from 5,240 to 3,204. The largest reductions were in `random-loops` and `random-cut`.
[Counts by set](merged-proof-answers.md#random-comparisons) include the increases.

Fifteen jobs of this work are recorded as failed. Four found what the table names. Five had no JDK and asked nothing. Four were to build a checker with debug assertions and had no `cargo`, which is why a release build can check its steps now. One made a second version of a method that does not compile, and the comparison no longer does that. The last one [replayed the wrong overload](#a7--confine-the-change-to-the-minimum-representable-power) of `pow` for the baseline.

**Two false twins of a calendar.** The reference for Avro's dates counts days from March and divides the day of an era by 1,460. With 1,461 it is wrong on the leap days alone, 49 of the 73,051 days around 1970. The checker refutes it in about a second. Dividing milliseconds by 86,400,000 gives the day, except before 1970, where the division cuts off. That is refuted in about two seconds.

### What the newest steps are worth

One build of today's checker with a switch for each step was asked the same questions with one step left out at a time:

| | All steps | No start again with cycles | Neighbours divided apart | No side of a limit | Negative divisors on their own | All paths merged |
|---|---|---|---|---|---|---|
| A4.no-advantage-years, 30 s | proved | open | open | proved | open | open |
| A4.11, 30 s | proved | open | proved | proved | open | proved |
| A5.12 and A5.13, 30 s each | proved | open | proved | proved | proved | proved |
| A5.15, 30 s | proved | open | proved | open | proved | proved |
| Fourteen questions about eight calendars, 60 s each | 13 decided | 6 | 13 | 12 | 13 | 13 |
| 383 random claims about leap years | 325 decided | 265 | 311 | 325 | 325 | 321 |

So the start again with cycles does most of the work, and each other step decides something that nothing else does. The side of a limit and the negative divisors decide the least: none of the random claims needs them. These had 20 s each, and those that came out differently for some column 60 s, but for the second column. Loaded machines decide fewer, since a check starts again only if there is time left to come as far.

Knowing the size of what a division leaves, and drawing some inputs, saves work and decides hardly anything new. Of 1,718 random claims it decided 1,705 in place of 1,704, with 22% fewer conflicts in the solver. The time for the 759 false ones among them went from 136 to 97 s, and that for the true ones from 236 to 221 s.

## What it costs

Both checkers had the same inputs, bounds, 120 s a row and the same job limits. The baseline's early stops cost nothing, so the rows it did search are the fair comparison.

<!-- costs:A2.exact/fix,A2.short-range/fix,A2.no-advantage/fix,A2.3/fix,A3.1/fix,A3.6/parent,A5.1/fix,A5.6/fix,A6.1/fix,A7.6/pair -->

| Row | Checker | Answer | Elapsed | CPU | Peak memory | Solver calls | Clauses | Circuits built |
|---|---|---|---|---|---|---|---|---|
| A2.exact fix | baseline | open | 120.04 s | 119.89 s | 75 MB | 4 | 16,655 | 1 of 1 |
| A2.exact fix | newest | proved | 0.04 s | 0.04 s | 30 MB | 1 | 1 | 0 of 1 |
| A2.short-range fix | baseline | proved | 0.84 s | 0.82 s | 30 MB | 5 | 17,114 | 1 of 1 |
| A2.short-range fix | newest | proved | 0.04 s | 0.04 s | 30 MB | 3 | 58 | 0 of 1 |
| A2.no-advantage fix | baseline | open | 120.07 s | 119.54 s | 62 MB | 4 | 16,917 | 1 of 1 |
| A2.no-advantage fix | newest | proved | 0.04 s | 0.03 s | 30 MB | 1 | 1 | 0 of 1 |
| A2.3 fix | baseline | open | 0.03 s | 0.02 s | 30 MB | 7 | 559 | 0 of 0 |
| A2.3 fix | newest | proved | 0.89 s | 0.88 s | 45 MB | 1,583 | 49,673 | 8 of 8 |
| A3.1 fix | baseline | open | 120.17 s | 120.04 s | 322 MB | 1,718 | 802,212 | 4 of 4 |
| A3.1 fix | newest | proved | 2.11 s | 2.10 s | 30 MB | 8 | 355 | 0 of 0 |
| A3.6 parent | baseline | open | 120.37 s | 120.23 s | 513 MB | 2,451 | 1,892,662 | 52 of 78 |
| A3.6 parent | newest | proved | 36.53 s | 36.52 s | 150 MB | 4,233 | 456,654 | 28 of 48 |
| A5.1 fix | baseline | open | 0.03 s | 0.03 s | 29 MB | 30 | 1,123 | 0 of 0 |
| A5.1 fix | newest | proved | 0.69 s | 0.68 s | 38 MB | 19 | 664 | 0 of 52 |
| A5.6 fix | baseline | open | 0.05 s | 0.04 s | 29 MB | 8 | 2,127 | 0 of 0 |
| A5.6 fix | newest | proved | 9.44 s | 9.43 s | 94 MB | 60 | 189,323 | 17 of 38 |
| A6.1 fix | baseline | proved | 9.31 s | 9.22 s | 104 MB | 4,475 | 205,297 | 0 of 0 |
| A6.1 fix | newest | proved | 7.59 s | 7.58 s | 111 MB | 3,612 | 253,860 | 0 of 0 |
| A7.6 pair | baseline | open | 121.03 s | 115.70 s | 151 MB | 14 | 281,963 | 0 of 0 |
| A7.6 pair | newest | proved | 49.63 s | 47.68 s | 493 MB | 597 | 4,603,928 | 39 of 64 |

41 rows that the baseline decided were asked again, 0 came out differently. They took 25.7 s before and 20.9 s now. Slower by half or more: none.

<!-- end -->

`A2.no-advantage` was registered as the hard case where the reciprocal rule does not help: the multiplier is split in two halves. The word sums now settle it, so it no longer is one. Two others are registered in its place, and both are open on this checker after 120 s, and on the first one after 60 s in a local probe. `A2.no-advantage-2` is `(a + b) * (a - b) == a * a - b * b` for every two ints. `A5.no-advantage` adds the months between two dates to the earlier one, for every two dates. It depends on both days of the cycle at once, and trying all pairs of these is out of reach.

## A1 · Unsigned fields in signed holders

[Commons Lang #1749](https://github.com/apache/commons-lang/pull/1749) · `1a7ffb62400e` → `98dc24990bf9`

**Settled.** `getValue` of the landing is the field as an unsigned value for every int holder, every long holder and every mask of one bit. The parent agrees with it on the low bits and shifts the sign in at the top. The bit count the class rests on is proved against its definition, and refuted at zero and at the least long for two near misses. On the JVM, 15,116 of 40,000 sampled int fields differ on the parent and none on the landing.

<!-- results:A1 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A1.1 | parent | the holder 0xFF123456 | refute | open 0.04 s, 35 MB | refuted 0.05 s, 37 MB | merged |
| A1.1 | fix | the holder 0xFF123456 | establish | open 0.04 s, 36 MB | proved 0.05 s, 37 MB | merged |
| A1.1-parent-value | parent | the holder 0xFF123456 | establish | open 0.04 s, 36 MB | proved 0.03 s, 36 MB | merged |
| A1.1-parent-value | fix | the holder 0xFF123456 | refute | open 0.04 s, 35 MB | refuted 0.05 s, 37 MB | merged |
| A1.2 | parent | the holder 0x7F123456 | establish | open 0.03 s, 36 MB | proved 0.05 s, 36 MB | merged |
| A1.2 | fix | the holder 0x7F123456 | establish | open 0.04 s, 36 MB | proved 0.04 s, 36 MB | merged |
| A1.3 | parent | every int holder | refute | open 0.03 s, 36 MB | refuted 0.05 s, 38 MB | merged |
| A1.3 | fix | every int holder | establish | open 0.04 s, 36 MB | proved 0.04 s, 37 MB | merged |
| A1.4 | parent | every int holder and every low 24 bits | establish | open 0.03 s, 36 MB | proved 0.05 s, 37 MB | merged |
| A1.4 | fix | every int holder and every low 24 bits | establish | open 0.04 s, 36 MB | proved 0.04 s, 36 MB | merged |
| A1.5 | parent | every long holder | refute | open 0.04 s, 36 MB | refuted 0.06 s, 37 MB | merged |
| A1.5 | fix | every long holder | establish | open 0.04 s, 36 MB | proved 0.05 s, 37 MB | merged |
| A1.6 | parent | every long holder and every mask of one bit, so an arbitrary shift count | refute | open 0.04 s, 36 MB | refuted 0.05 s, 38 MB | merged |
| A1.6 | fix | every long holder and every mask of one bit, so an arbitrary shift count | establish | open 0.04 s, 36 MB | proved 0.06 s, 38 MB | merged |
| A1.long-definition | fix | every long | establish | open 0.04 s, 36 MB | proved 0.06 s, 38 MB | merged |
| A1.long-count | fix | every long | establish | open 0.04 s, 36 MB | proved 0.05 s, 38 MB | merged |
| A1.int-definition | fix | every int | establish | open 0.04 s, 35 MB | proved 0.05 s, 37 MB | merged |
| A1.int-count | fix | every int | establish | open 0.04 s, 35 MB | proved 0.05 s, 37 MB | merged |
| A1.n-arithmetic-shift | fix | every int holder | refute | refuted 0.04 s, 37 MB | refuted 0.05 s, 37 MB | merged |
| A1.n-zero | fix | every long, wrong at 0 alone | refute | open 0.04 s, 35 MB | refuted 0.06 s, 38 MB | merged |
| A1.n-sign | fix | every long, wrong at the minimum alone | refute | open 0.03 s, 36 MB | refuted 0.06 s, 39 MB | merged |

<!-- end -->

## A2 · A faster division by 1,000

[Jackson Core #1203](https://github.com/FasterXML/jackson-core/pull/1203) · `f46b4d5bedf5` → `b2e382a73b48`

**Settled.** `divBy1000` is the quotient for every nonnegative int, and its two callers print every int as digits that weigh to it. The helper is wrong for negative ints (−1 gives 67,108,863), and the callers never pass one: they turn the sign first and send the least int another way, which A2.5 checks. A2.6 and A2.7 compare the returned offset and the exceptions of the two versions, not the contents of the buffer. A2.3 and A2.4 verify the digits and the untouched cells using a different sentinel at each position. Each landing proof discharged all 84 reciprocal range checks. Neither minimum-value row needed that rule. On the JVM, 360,000 sampled calls on each side match `Integer.toString`.

Both Jackson builds used the same [reconstructed parent and BOM](proof-01-arithmetic-setup.md#what-a-domain-agent-may-and-may-not-rely-on). The pinned sources establish the inputs used here. The original snapshot bytes are unknown.

<!-- results:A2 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A2.1 | fix | every nonnegative int | establish | open 0.03 s, 30 MB | proved 0.04 s, 30 MB | merged |
| A2.2 | fix | every int, outside the guard of the helper | refute | open 0.03 s, 30 MB | refuted 0.07 s, 30 MB | merged |
| A2.2-value | fix | the int -1 | establish | open 0.03 s, 30 MB | proved 0.05 s, 30 MB | merged |
| A2.3 | parent | every int, offsets 0 to 5, a byte buffer of 16 | establish | open 0.02 s, 30 MB | proved 0.86 s, 42 MB | merged |
| A2.3 | fix | every int, offsets 0 to 5, a byte buffer of 16 | establish | open 0.03 s, 30 MB | proved 0.89 s, 45 MB | merged |
| A2.4 | parent | every int, offsets 0 to 5, a char buffer of 16 | establish | open 0.02 s, 30 MB | proved 1.27 s, 44 MB | merged |
| A2.4 | fix | every int, offsets 0 to 5, a char buffer of 16 | establish | open 0.02 s, 30 MB | proved 1.44 s, 47 MB | merged |
| A2.5-bytes | parent | the minimum int, offsets 0 to 5, bytes | establish | open 0.03 s, 30 MB | proved 0.09 s, 30 MB | merged |
| A2.5-bytes | fix | the minimum int, offsets 0 to 5, bytes | establish | open 0.03 s, 30 MB | proved 0.07 s, 30 MB | merged |
| A2.5-chars | parent | the minimum int, offsets 0 to 5, chars | establish | open 0.02 s, 30 MB | proved 0.10 s, 30 MB | merged |
| A2.5-chars | fix | the minimum int, offsets 0 to 5, chars | establish | open 0.03 s, 30 MB | proved 0.08 s, 30 MB | merged |
| A2.6 | pair | every int, offsets 0 to 5, any contents of a byte buffer of 16 | equivalent | open 0.63 s, 83 MB | proved 1.23 s, 84 MB | merged |
| A2.7 | pair | every int, offsets 0 to 5, any contents of a char buffer of 16 | equivalent | open 0.65 s, 84 MB | proved 1.31 s, 84 MB | merged |
| A2.exact | fix | every nonnegative int | establish | open 120.04 s, 75 MB | proved 0.04 s, 30 MB | merged |
| A2.short-range | fix | the whole range of the 32-bit form | establish | proved 0.84 s, 30 MB | proved 0.04 s, 30 MB | merged |
| A2.n-short-range | fix | one int past that range | refute | refuted 0.22 s, 30 MB | refuted 0.05 s, 30 MB | merged |
| A2.n-shift-small | fix | the shift less one | refute | refuted 0.05 s, 30 MB | refuted 0.05 s, 30 MB | merged |
| A2.n-shift-large | fix | the shift plus one | refute | refuted 0.06 s, 30 MB | refuted 0.05 s, 30 MB | merged |
| A2.n-multiplier | fix | the multiplier less one | refute | refuted 0.06 s, 30 MB | refuted 0.06 s, 30 MB | merged |
| A2.n-tail | parent | the cell after the text | refute | open 0.03 s, 30 MB | refuted 0.08 s, 30 MB | merged |
| A2.n-tail | fix | the cell after the text | refute | open 0.03 s, 30 MB | refuted 0.09 s, 30 MB | merged |
| A2.no-advantage | fix | every nonnegative int, with the multiplier split in two | establish | open 120.07 s, 62 MB | proved 0.04 s, 30 MB | merged |
| A2.no-advantage-2 | fix | every two ints | undecided | not asked | open 120.06 s, 79 MB | merged |

<!-- end -->

## A3 · Reduce the quotient before narrowing

[Commons Lang #1865](https://github.com/apache/commons-lang/pull/1865) · `ef7586831c78` → `355f246760ca`

**Settled.** On all 1,024 pairs of the 32 registered fractions, the landing gives the exact quotient or the overflow that is due, and the parent is refuted. The landing is also proved for the two least divisors, for zero dividends and divisors, and for a quotient no int pair can hold. The JVM ran all 1,024 pairs on both sides: 54 differ from exact arithmetic on the parent and none on the landing.

With any `int` as the numerator there are two claims. Over 48 small choices of the other terms (A3.6), both versions are proved. The old one needs the step for halving loops and has each of the 48 choices asked by itself. Divided by the least `int` (A3.7), the landing is proved and the parent is refuted.

These claims have finitely many inputs, so a JVM tried two of them for all 4,294,967,296 numerators, [as registered beforehand](../../verification/experiments/proof-01-arithmetic/registration.every.json). That is evidence of another kind and settles no row.

| For every `int` n | Wrong on the parent | Wrong on the landing |
|---|---|---|
| n divided by −2,147,483,648 | 2,147,483,648 | 0 |
| n/3 divided by −2/2,147,483,647, which needs the most reducing of the 48 choices | 0 | 0 |

<!-- results:A3 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A3.1 | parent | all 1,024 pairs of the 32 registered fractions | refute | refuted 0.25 s, 37 MB | refuted 0.19 s, 37 MB | merged |
| A3.1 | fix | all 1,024 pairs of the 32 registered fractions | establish | open 120.17 s, 322 MB | proved 2.11 s, 30 MB | merged |
| A3.2 | parent | 32 dividends, divisors MIN/2 and -1073741824/1 | refute | refuted 0.14 s, 37 MB | refuted 0.15 s, 37 MB | merged |
| A3.2 | fix | 32 dividends, divisors MIN/2 and -1073741824/1 | establish | proved 0.11 s, 30 MB | proved 0.10 s, 30 MB | merged |
| A3.3 | parent | 0 / (MIN/1) | refute | refuted 0.14 s, 36 MB | refuted 0.10 s, 37 MB | merged |
| A3.3 | fix | 0 / (MIN/1) | establish | proved 0.05 s, 30 MB | proved 0.03 s, 30 MB | merged |
| A3.4 | parent | 1 / (MIN/1), which no int pair represents | establish | proved 0.04 s, 30 MB | proved 0.02 s, 30 MB | merged |
| A3.4 | fix | 1 / (MIN/1), which no int pair represents | establish | proved 0.04 s, 30 MB | proved 0.03 s, 30 MB | merged |
| A3.5 | parent | every zero divisor of the grid | establish | proved 0.29 s, 30 MB | proved 0.18 s, 30 MB | merged |
| A3.5 | fix | every zero divisor of the grid | establish | proved 0.30 s, 30 MB | proved 0.19 s, 30 MB | merged |
| A3.6 | parent | every int numerator, 48 choices of the other three terms with \|b*c\| at most 6 | establish | open 120.37 s, 513 MB | proved 36.53 s, 150 MB | merged |
| A3.6 | fix | every int numerator, 48 choices of the other three terms with \|b*c\| at most 6 | establish | open 120.09 s, 104 MB | proved 3.43 s, 57 MB | merged |
| A3.7 | parent | every int numerator over 1, divided by MIN/1 | refute | refuted 0.14 s, 37 MB | refuted 0.10 s, 37 MB | merged |
| A3.7 | fix | every int numerator over 1, divided by MIN/1 | establish | open 0.03 s, 30 MB | proved 0.81 s, 42 MB | merged |
| A3.n-returns | parent | a checker that always returns a value | refute | refuted 0.15 s, 36 MB | refuted 0.15 s, 36 MB | merged |
| A3.n-returns | fix | a checker that always returns a value | refute | refuted 0.19 s, 37 MB | refuted 0.12 s, 37 MB | merged |

<!-- end -->

## A4 · Three unsigned words with independent units

[Avro #2520](https://github.com/apache/avro/pull/2520) · `119c3fc99203` → `abe6d421e82f`

**Settled.** Every three words together are read and written unchanged, each in its own field, on a machine of either byte order. The parent has no such class, so only the twelve physical bytes are asked of both sides. That is a missing API and no behavior.

### Dates and timestamps for every value

These rows were [registered later](../../verification/experiments/proof-01-arithmetic/registration.calendar.json), after local probes had answered them. They ask whether the rule for calendars carries over to a project it was not made for. The pull request does not touch this code, and both of its versions have it.

- **Out and back.** Every `int` of days, and every `long` of milliseconds or microseconds, comes back from the date, the instant or the local time it is turned into. The slowest of these takes 2.6 s.
- **Against an independent count.** The date has the year, month and day that counting from March in eras of 400 years gives, for every `int`, in 0.2 s. The local time has that date and the hour, minute, second and nanosecond left of the day, for every `long`, in 1 s.
- **Before.** The first checker stops at the first call of `java.time`. The checker of the last commit, which runs those classes and knows whole days only, left eight of the nine questions open after 60 s.

On the JVM, 3 million sampled values agree on both versions.

### Durations of whole months

The pull request adds the class `TimePeriod`, whose `addTo` and `subtractFrom` move a date. These nine questions were [registered](../../verification/experiments/proof-01-arithmetic/registration.periods.json) before any checker was asked, to try on another project what the calendars of A5 had led to. The parent has no such class.

- **Twelve months** from the first of March are a year (A4.11). The checker before this change had no answer after 60 s. The current one takes 1.5 s.
- **From any date** that an `int` holds, twelve months are a year too (A4.12). A leap day counts to the year after it, since twelve months lead from it to the 28th of February.
- **4,800 months** are 146,097 days from any date (A4.13), one whole cycle of the calendar.
- **Any number of months**, up to the largest unsigned word, leads back when it is taken off again, from every date up to the 28th (A4.14). This one takes 45 s. The study computes the same date three times over, and with one date the same claim takes 2 s.
- **Any number of years** from any new year's day is as long as the leap years between the two say (A4.no-advantage-years). It was registered to stay open, since the later year is a sum of two inputs. That was not what stopped it. The JDK counts leap years by one formula from year zero on and by another before it. The second one divides by −4, −100 and −400, which the checker took for divisions of their own. And where the paths of the two formulas met, a choice between two sums took the place of either. With both mended the claim is proved.
- **Four claims are wrong on purpose** and are refuted in 1 to 2 s. One of them is wrong on leap days alone, one date in 1,506.

A checker without the start again with cycles decides all but the first claim and the one about any number of years. On the JVM, 28.9 million inputs agree with all of this.

<!-- results:A4 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A4.physical | parent | every three words, physical bytes | establish | proved 0.03 s, 35 MB | proved 0.04 s, 35 MB | merged |
| A4.physical | fix | every three words, physical bytes | establish | proved 0.04 s, 35 MB | proved 0.04 s, 35 MB | merged |
| A4.1-months | fix | every months word, two sentinels | establish | open 0.04 s, 36 MB | proved 0.04 s, 38 MB | merged |
| A4.1-days | fix | every days word, two sentinels | establish | open 0.03 s, 36 MB | proved 0.04 s, 37 MB | merged |
| A4.1-millis | fix | every milliseconds word, two sentinels | establish | open 0.04 s, 36 MB | proved 0.05 s, 38 MB | merged |
| A4.1-point | fix | milliseconds 0xffffffff | establish | open 0.03 s, 36 MB | proved 0.05 s, 38 MB | merged |
| A4.2 | fix | every three words together | establish | open 0.03 s, 36 MB | proved 0.04 s, 37 MB | merged |
| A4.3 | fix | every three words, written | establish | open 0.03 s, 36 MB | proved 0.04 s, 37 MB | merged |
| A4.n-swapped | fix | months and days exchanged | refute | open 0.03 s, 36 MB | refuted 0.23 s, 92 MB | merged |
| A4.n-signed | fix | a word read with its sign | refute | open 0.03 s, 36 MB | refuted 0.22 s, 92 MB | merged |
| A4.4 | parent | every int as a day, and back | establish | not asked | proved 0.30 s, 48 MB | merged |
| A4.4 | fix | every int as a day, and back | establish | not asked | proved 0.33 s, 48 MB | merged |
| A4.5 | parent | every int as a day, against the count from March | establish | not asked | proved 0.17 s, 43 MB | merged |
| A4.5 | fix | every int as a day, against the count from March | establish | not asked | proved 0.17 s, 43 MB | merged |
| A4.6 | parent | every long of milliseconds, and back | establish | not asked | proved 0.12 s, 41 MB | merged |
| A4.6 | fix | every long of milliseconds, and back | establish | not asked | proved 0.13 s, 41 MB | merged |
| A4.7 | parent | every long of microseconds, and back | establish | not asked | proved 0.15 s, 43 MB | merged |
| A4.7 | fix | every long of microseconds, and back | establish | not asked | proved 0.13 s, 42 MB | merged |
| A4.8 | parent | every long of local milliseconds, and back | establish | not asked | proved 1.34 s, 86 MB | merged |
| A4.8 | fix | every long of local milliseconds, and back | establish | not asked | proved 1.48 s, 86 MB | merged |
| A4.9 | parent | every long of local microseconds, and back | establish | not asked | proved 1.25 s, 90 MB | merged |
| A4.9 | fix | every long of local microseconds, and back | establish | not asked | proved 1.15 s, 89 MB | merged |
| A4.10 | parent | every long of local milliseconds: date, hour, minute, second and nanosecond | establish | not asked | proved 0.56 s, 70 MB | merged |
| A4.10 | fix | every long of local milliseconds: date, hour, minute, second and nanosecond | establish | not asked | proved 0.54 s, 70 MB | merged |
| A4.n-slip | parent | the same count with 1,461 in place of 1,460 | refute | not asked | refuted 0.17 s, 48 MB | merged |
| A4.n-slip | fix | the same count with 1,461 in place of 1,460 | refute | not asked | refuted 0.18 s, 48 MB | merged |
| A4.n-cut | parent | the day by a division, which cuts off before 1970 | refute | not asked | refuted 0.41 s, 93 MB | merged |
| A4.n-cut | fix | the day by a division, which cuts off before 1970 | refute | not asked | refuted 0.48 s, 93 MB | merged |
| A4.11 | fix | twelve months from the first of March of each of two billion years | establish | not asked | proved 1.17 s, 50 MB | merged |
| A4.12 | fix | twelve months from every date that an int holds | establish | not asked | proved 1.39 s, 60 MB | merged |
| A4.13 | fix | 4,800 months from every date that an int holds | establish | not asked | proved 0.76 s, 52 MB | merged |
| A4.14 | fix | any unsigned word of months added to every date before the 29th and taken off again | establish | not asked | proved 34.08 s, 79 MB | merged |
| A4.n-this-year | fix | the length of the year itself in place of the days to the next March | refute | not asked | refuted 1.24 s, 50 MB | merged |
| A4.n-leap-day | fix | wrong on the leap days alone, one date in 1,506 | refute | not asked | refuted 1.44 s, 59 MB | merged |
| A4.n-four-years | fix | wrong for four years in most centuries | refute | not asked | refuted 1.44 s, 59 MB | merged |
| A4.n-back | fix | the same way back from every date | refute | not asked | refuted 0.66 s, 62 MB | merged |
| A4.no-advantage-years | fix | any number of years from any new year's day: the year after them is a sum of two inputs, and no cycle is one of both | undecided | not asked | proved 0.73 s, 48 MB · **not as registered** | merged |

<!-- end -->

## A5 · Whole units in either direction

[ThreeTen-Extra #433](https://github.com/ThreeTen/threeten-extra/pull/433) · `9b5e316f5fad` → `cad4ef4bdf20`

**Settled.** The landing counts whole days and weeks toward zero on the registered grid, in both directions and at the first and last date. Whole days are right for every two dates of `LocalDate` and every two offsets to the second. The parent rounds down, which is proved on the grid too, and fails at the extremes with a `DateTimeException`. In 100,000 random pairs on the JVM, 28,487 differ on the parent and none on the landing.

Whole weeks between every two dates were asked later. They are proved on the landing in 10 s, and the parent is refuted in 14 s. Rounding down in place of toward zero is refuted on the landing.

### Other calendars

ThreeTen-Extra has calendars of its own, which the pull request does not touch. They decide leap years by remainders of one year by 4, 100, 400 and others, and count days by closed formulas. Fourteen questions about them were [registered](../../verification/experiments/proof-01-arithmetic/registration.leaps.json) before any checker was asked, to try the rule about remainders on a second project.

- **First answers.** Eleven came out as predicted. Three were predicted to be proved and stayed open: how long a Pax year (A5.12) and an International Fixed year (A5.13) are, and that every day of the Pax calendar comes back (A5.15).
- **The rule about remainders had no part in it.** The checker without that rule gives the same eleven answers. So it has no second use here.
- **What was missing.** These claims tie a year to the next one, and no number of them is divided by another. The restart with cycles was made with the three open questions in view, and proves them. So they show that it works, and A4.11 shows that it carries over.

A JVM found no wrong year from −999,999 to 999,998 and no wrong day of 726 million.

<!-- results:A5 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A5.1 | parent | epoch day 10957, deltas -8 to 8, five offsets on each date, DAYS | refute | open 0.03 s, 29 MB | refuted 0.44 s, 48 MB | merged |
| A5.1 | fix | epoch day 10957, deltas -8 to 8, five offsets on each date, DAYS | establish | open 0.03 s, 29 MB | proved 0.69 s, 38 MB | merged |
| A5.2 | parent | the same 425 pairs, WEEKS | refute | open 0.03 s, 29 MB | refuted 0.44 s, 45 MB | merged |
| A5.2 | fix | the same 425 pairs, WEEKS | establish | open 0.04 s, 29 MB | proved 0.78 s, 39 MB | merged |
| A5.3 | parent | OffsetDate.MIN and MAX, both directions, DAYS and WEEKS | refute | open 0.04 s, 29 MB | refuted 0.13 s, 37 MB | merged |
| A5.3 | fix | OffsetDate.MIN and MAX, both directions, DAYS and WEEKS | establish | open 0.04 s, 29 MB | proved 0.07 s, 30 MB | merged |
| A5.4 | parent | the same 425 pairs, both units, both directions | refute | open 0.04 s, 29 MB | refuted 0.16 s, 37 MB | merged |
| A5.4 | fix | the same 425 pairs, both units, both directions | establish | open 0.05 s, 29 MB | proved 1.26 s, 39 MB | merged |
| A5.5 | parent | deltas -8 to 8, every offset to the second | refute | open 0.03 s, 29 MB | refuted 1.36 s, 57 MB | merged |
| A5.5 | fix | deltas -8 to 8, every offset to the second | establish | open 0.04 s, 29 MB | proved 9.84 s, 93 MB | merged |
| A5.6 | parent | every two dates LocalDate has and every two offsets | refute | open 0.03 s, 29 MB | refuted 12.46 s, 102 MB | merged |
| A5.6 | fix | every two dates LocalDate has and every two offsets | establish | open 0.05 s, 29 MB | proved 9.44 s, 94 MB | merged |
| A5.n-floor | parent | rounding down, which is what the parent does | establish | open 0.03 s, 29 MB | proved 0.52 s, 32 MB | merged |
| A5.n-floor | fix | rounding down, which is what the parent does | refute | open 0.03 s, 29 MB | refuted 0.79 s, 71 MB | merged |
| A5.7 | parent | every two dates LocalDate has and every two offsets, WEEKS | refute | not asked | refuted 12.64 s, 103 MB | merged |
| A5.7 | fix | every two dates LocalDate has and every two offsets, WEEKS | establish | not asked | proved 8.97 s, 92 MB | merged |
| A5.n-down | fix | the same, DAYS rounded down | refute | not asked | refuted 8.72 s, 94 MB | merged |
| A5.no-advantage | fix | every two dates in order, and the MONTHS between them added to the first | undecided | not asked | open 120.08 s, 156 MB | merged |
| A5.8 | parent | every long as a year of the Pax calendar | establish | not asked | proved 0.07 s, 29 MB | merged |
| A5.8 | fix | every long as a year of the Pax calendar | establish | not asked | proved 0.07 s, 29 MB | merged |
| A5.9 | parent | every long as a year of the International Fixed calendar | establish | not asked | proved 0.06 s, 29 MB | merged |
| A5.9 | fix | every long as a year of the International Fixed calendar | establish | not asked | proved 0.05 s, 29 MB | merged |
| A5.10 | parent | every long as a year of the Discordian calendar, also where 1166 years earlier wraps | establish | not asked | proved 0.06 s, 29 MB | merged |
| A5.10 | fix | every long as a year of the Discordian calendar, also where 1166 years earlier wraps | establish | not asked | proved 0.06 s, 29 MB | merged |
| A5.11 | parent | every long as a year of the Pax and the common calendar | establish | not asked | proved 0.07 s, 29 MB | merged |
| A5.11 | fix | every long as a year of the Pax and the common calendar | establish | not asked | proved 0.05 s, 29 MB | merged |
| A5.12 | parent | the length of each of the two billion Pax years that have a next one | establish | not asked | proved 1.18 s, 38 MB | merged |
| A5.12 | fix | the length of each of the two billion Pax years that have a next one | establish | not asked | proved 1.10 s, 38 MB | merged |
| A5.13 | parent | the length of each year of the International Fixed calendar that has a next one | establish | not asked | proved 1.09 s, 34 MB | merged |
| A5.13 | fix | the length of each year of the International Fixed calendar that has a next one | establish | not asked | proved 1.02 s, 34 MB | merged |
| A5.14 | parent | the count of leap years before a year of the Symmetry454 calendar and before the next, where neither product wraps | establish | not asked | proved 0.04 s, 29 MB | merged |
| A5.14 | fix | the count of leap years before a year of the Symmetry454 calendar and before the next, where neither product wraps | establish | not asked | proved 0.04 s, 29 MB | merged |
| A5.15 | parent | each of the 730 billion days that the Pax calendar has | establish | not asked | proved 2.97 s, 48 MB | merged |
| A5.15 | fix | each of the 730 billion days that the Pax calendar has | establish | not asked | proved 2.97 s, 49 MB | merged |
| A5.16 | parent | each day of the International Fixed calendar | establish | not asked | proved 0.50 s, 38 MB | merged |
| A5.16 | fix | each day of the International Fixed calendar | establish | not asked | proved 0.45 s, 38 MB | merged |
| A5.17 | parent | each day of the Symmetry454 calendar that it converts | establish | not asked | proved 0.19 s, 36 MB | merged |
| A5.17 | fix | each day of the Symmetry454 calendar that it converts | establish | not asked | proved 0.19 s, 36 MB | merged |
| A5.n-two-hundred | parent | every long, with every second century left out in place of every fourth | refute | not asked | refuted 0.10 s, 29 MB | merged |
| A5.n-two-hundred | fix | every long, with every second century left out in place of every fourth | refute | not asked | refuted 0.11 s, 29 MB | merged |
| A5.n-rare | parent | every long, wrong for one in some twelve thousand years after zero | refute | not asked | refuted 0.06 s, 29 MB | merged |
| A5.n-rare | fix | every long, wrong for one in some twelve thousand years after zero | refute | not asked | refuted 0.06 s, 29 MB | merged |
| A5.n-next | parent | the length of each Pax year by whether the next one is leap | refute | not asked | refuted 0.84 s, 38 MB | merged |
| A5.n-next | fix | the length of each Pax year by whether the next one is leap | refute | not asked | refuted 0.89 s, 38 MB | merged |
| A5.no-advantage-cycles | parent | every long by a cycle of any two lengths | undecided | not asked | open 120.05 s, 111 MB | merged |
| A5.no-advantage-cycles | fix | every long by a cycle of any two lengths | undecided | not asked | open 120.06 s, 104 MB | merged |
| A5.18 | parent | every two dates in order: the MONTHS between them, by the months and days of both | establish | not asked | open 120.03 s, 109 MB | merged |
| A5.18 | fix | every two dates in order: the MONTHS between them, by the months and days of both | establish | not asked | open 120.07 s, 195 MB | merged |
| A5.19 | parent | every two dates in order: so many months after the first is not past the second | establish | not asked | open 120.05 s, 128 MB | merged |
| A5.19 | fix | every two dates in order: so many months after the first is not past the second | establish | not asked | open 120.06 s, 198 MB | merged |
| A5.20 | parent | every two dates in order, the first up to the 28th: one month more is past the second | establish | not asked | open 120.10 s, 132 MB | merged |
| A5.20 | fix | every two dates in order, the first up to the 28th: one month more is past the second | establish | not asked | open 120.07 s, 185 MB | merged |
| A5.n-from-any | parent | the same from any day of the month, wrong at the ends of longer months | refute | not asked | refuted 120.11 s, 141 MB | merged |
| A5.n-from-any | fix | the same from any day of the month, wrong at the ends of longer months | refute | not asked | open 120.06 s, 211 MB | merged |
| A5.n-last-month | parent | the same up to the last date of all, where one month more throws | refute | not asked | refuted 120.13 s, 136 MB | merged |
| A5.n-last-month | fix | the same up to the last date of all, where one month more throws | refute | not asked | refuted 120.11 s, 134 MB | merged |
| A5.no-advantage-order | parent | every two days: in the order of their years, months and days | undecided | not asked | open 120.06 s, 115 MB | merged |
| A5.no-advantage-order | fix | every two days: in the order of their years, months and days | undecided | not asked | open 120.06 s, 115 MB | merged |

<!-- end -->

## A6 · A NaN search without committing to a payload

[Commons Lang #1718](https://github.com/apache/commons-lang/pull/1718) · `034fea0a8d8b` → `3e50a7f9cf10`

**Settled.** `lastIndexOf` of the landing finds the last NaN for arrays up to length six, from every start, for every element that is no signaling NaN. The search subtracts, and the JVM does not say which NaN a difference is. The checker lets it be any and answers where all agree. `A6.open-kept` and `A6.open-canonical` read the encoding itself and have to stay open.

<!-- results:A6 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A6.1 | parent | lengths 0 to 6, every start, every word but a signaling NaN, zero tolerance | refute | open 0.05 s, 37 MB | refuted 1.23 s, 80 MB | merged |
| A6.1 | fix | lengths 0 to 6, every start, every word but a signaling NaN, zero tolerance | establish | proved 9.31 s, 104 MB | proved 7.59 s, 111 MB | merged |
| A6.exact | parent | S09 exact doubles | refute | refuted 0.15 s, 42 MB | refuted 0.22 s, 44 MB | merged |
| A6.exact | fix | S09 exact doubles | establish | proved 8.30 s, 100 MB | proved 7.22 s, 111 MB | merged |
| A6.floats | parent | S09 exact floats | refute | refuted 0.15 s, 40 MB | refuted 0.15 s, 42 MB | merged |
| A6.floats | fix | S09 exact floats | establish | proved 3.78 s, 70 MB | proved 3.17 s, 71 MB | merged |
| A6.control | parent | an ordinary value between NaNs | establish | proved 0.04 s, 37 MB | proved 0.04 s, 38 MB | merged |
| A6.control | fix | an ordinary value between NaNs | establish | proved 0.06 s, 37 MB | proved 0.05 s, 37 MB | merged |
| A6.n-first | parent | the first NaN, not the last | refute | refuted 0.06 s, 38 MB | refuted 0.06 s, 39 MB | merged |
| A6.n-first | fix | the first NaN, not the last | refute | refuted 0.08 s, 38 MB | refuted 0.06 s, 39 MB | merged |
| A6.unordered | fix | every quiet NaN less zero against every element that is no signaling NaN, whatever the encoding | establish | open 0.04 s, 35 MB | proved 0.04 s, 38 MB | merged |
| A6.addition | fix | the same with a sum | establish | open 0.05 s, 36 MB | proved 0.05 s, 38 MB | merged |
| A6.classified | fix | every quiet NaN, canonical raw classification | establish | open 0.03 s, 35 MB | proved 0.04 s, 36 MB | merged |
| A6.n-finite | fix | false whatever the encoding | refute | open 0.04 s, 35 MB | refuted 0.06 s, 37 MB | merged |
| A6.open-kept | fix | observes the encoding of the difference | undecided | open 0.05 s, 35 MB | open 0.06 s, 36 MB | merged |
| A6.open-canonical | fix | observes the encoding of the difference | undecided | open 0.04 s, 35 MB | open 0.04 s, 36 MB | merged |

<!-- end -->

## A7 · Confine the change to the minimum representable power

[Commons Numbers #223](https://github.com/apache/commons-numbers/pull/223) · `e7c172d2f4c7` → `8cfc04e8719d`

**Settled.** The landing returns the least long for (−2, 63), where the parent throws. For every other base and every nonnegative exponent the two versions agree, in value and in exception, and so do the int overloads but for (−2, 31). The claims that leave out no input are refuted at exactly these two pairs. Special bases, negative exponents and exponents past 63 are proved on each side alone.

### Common divisors beside a small number

These questions were [registered](../../verification/experiments/proof-01-arithmetic/registration.divisors.json) before any checker was asked. They try the rule for halving loops on a method that it was not made for, `ArithmeticUtils.gcd` and `lcm`. The pull request does not touch them. They keep their numbers negative and have one branch in a round. On the JVM, 35 million sampled calls agree with the claims on either version.

At first the rule carried over to three of the six positive questions, and to the wrong one, which it refutes at 2,147,483,637 and 12. The three others were stopped by something else. Two needed a message of `String.format` that nobody reads (A7.10, A7.11), and two the remainders of one number by several others (A7.9, A7.11). Both steps were made for them, and all six are proved.

**The direct-JAR regression (G01).** The [earlier G01 launches](proof-backlog-stages-2-3-results.md#stage-2-checkpoint) ended with `Not a directory` before either verdict on JDK 11 builds. This campaign's baseline job `20261224-032000-proof-01-baseline-a7-int-963de569` failed during replay. Its three rows have no collected baseline answers. The [successor](../../verification/experiments/proof-01-arithmetic/registration.overloads.json) identifies the exact overload for replay. With this campaign's JDK 21 builds, A7.jar repeats the difference at (−2, 31) directly from the JARs. A7.int checks the rest of the nonnegative exponents using unpacked classes. The original G01 tasks include negative exponents and remain separate.

<!-- results:A7 -->

| ID | Side | Domain | Registered | Baseline | Newest | Job label |
|---|---|---|---|---|---|---|
| A7.1 | parent | (-2, 63) returns the minimum | refute | refuted 0.05 s, 30 MB | refuted 0.04 s, 31 MB | merged |
| A7.1 | fix | (-2, 63) returns the minimum | establish | proved 0.03 s, 30 MB | proved 0.04 s, 31 MB | merged |
| A7.1-throws | parent | (-2, 63) throws ArithmeticException | establish | proved 0.03 s, 30 MB | proved 0.05 s, 31 MB | merged |
| A7.1-throws | fix | (-2, 63) throws ArithmeticException | refute | refuted 0.06 s, 30 MB | refuted 0.05 s, 31 MB | merged |
| A7.2 | parent | (2, 63), (-2, 64) and (-2, 62) | establish | proved 0.03 s, 30 MB | proved 0.05 s, 31 MB | merged |
| A7.2 | fix | (2, 63), (-2, 64) and (-2, 62) | establish | proved 0.04 s, 30 MB | proved 0.04 s, 31 MB | merged |
| A7.3 | parent | bases -1, 0 and 1 at every nonnegative exponent | establish | proved 0.05 s, 30 MB | proved 0.04 s, 31 MB | merged |
| A7.3 | fix | bases -1, 0 and 1 at every nonnegative exponent | establish | proved 0.04 s, 30 MB | proved 0.04 s, 31 MB | merged |
| A7.4 | parent | every base at every negative exponent | establish | proved 0.05 s, 30 MB | proved 0.04 s, 31 MB | merged |
| A7.4 | fix | every base at every negative exponent | establish | proved 0.05 s, 30 MB | proved 0.04 s, 31 MB | merged |
| A7.5 | parent | every other base past exponent 63 | establish | proved 0.04 s, 30 MB | proved 0.03 s, 31 MB | merged |
| A7.5 | fix | every other base past exponent 63 | establish | proved 0.04 s, 30 MB | proved 0.04 s, 31 MB | merged |
| A7.6 | pair | every base and every nonnegative exponent but (-2, 63) | equivalent | open 121.03 s, 151 MB | proved 49.63 s, 493 MB | merged |
| A7.n-everywhere | pair | the same with (-2, 63), the only input that may differ | different | open 121.85 s, 155 MB | refuted 20.27 s, 293 MB | merged |
| A7.int | pair | the int overload but (-2, 31) | equivalent | not asked | proved 5.55 s, 144 MB | merged |
| A7.int-everywhere | pair | the int overload with (-2, 31) | different | not asked | refuted 4.10 s, 144 MB | merged |
| A7.jar | pair | the G01 route, the JARs given as they are | different | not asked | refuted 0.79 s, 83 MB | merged |
| A7.8 | parent | every int beside a number from -7 to 7 that is not zero | establish | not asked | proved 0.86 s, 48 MB | merged |
| A7.8 | fix | every int beside a number from -7 to 7 that is not zero | establish | not asked | proved 0.86 s, 47 MB | merged |
| A7.9 | parent | every long beside 1 to 16 | establish | not asked | proved 45.50 s, 146 MB | merged |
| A7.9 | fix | every long beside 1 to 16 | establish | not asked | proved 45.50 s, 159 MB | merged |
| A7.10 | parent | every int beside the least int | establish | not asked | proved 0.10 s, 30 MB | merged |
| A7.10 | fix | every int beside the least int | establish | not asked | proved 0.09 s, 30 MB | merged |
| A7.11 | parent | the least common multiple of every int and 1 to 12, or its overflow | establish | not asked | proved 51.24 s, 194 MB | merged |
| A7.11 | fix | the least common multiple of every int and 1 to 12, or its overflow | establish | not asked | proved 51.91 s, 196 MB | merged |
| A7.12 | parent | every int over 1 to 12, in lowest terms | establish | not asked | proved 20.00 s, 65 MB | merged |
| A7.12 | fix | every int over 1 to 12, in lowest terms | establish | not asked | proved 21.05 s, 65 MB | merged |
| A7.13 | parent | n and n + d beside d, for every int but the 12 greatest | establish | not asked | proved 41.42 s, 50 MB | merged |
| A7.13 | fix | n and n + d beside d, for every int but the 12 greatest | establish | not asked | proved 41.44 s, 49 MB | merged |
| A7.n-wraps | parent | the same for every int, where n + d can wrap | refute | not asked | refuted 1.76 s, 42 MB | merged |
| A7.n-wraps | fix | the same for every int, where n + d can wrap | refute | not asked | refuted 1.78 s, 42 MB | merged |
| A7.no-advantage | parent | every two ints | undecided | not asked | open 120.06 s, 95 MB | merged |
| A7.no-advantage | fix | every two ints | undecided | not asked | open 120.10 s, 85 MB | merged |

<!-- end -->

## What stays open

All rows in this table were registered to stay open. Nine more sides about
the months between two dates remain open. Seven had a prediction of proof or
refutation. The other two were expected to stay open. See the [next experiment](#next).

| Row | First barrier |
|---|---|
| A5.no-advantage | The months between two free dates, added to the first. They depend on the position of both days in their cycles, and trying all pairs of these is out of reach. The [next experiment](#next) takes it apart. |
| A5.no-advantage-order | That days are in the order of their dates. It depends on both positions as well. |
| A5.no-advantage-cycles | A remainder by a cycle of any two lengths. No divisor is known. |
| A2.no-advantage-2 | `(a + b) * (a - b) == a * a - b * b`. A product of two free factors has no sum, cycle or short list of inputs. |
| A7.no-advantage | The common divisor of any two `int`s. The loop has up to 31 steps for every pair. |
| A6.open-kept and A6.open-canonical | They read the encoding of a NaN that the JVM may choose. No answer is right. |

Of fourteen further questions about eight calendars of ThreeTen-Extra, asked to explore and not registered, one is open: whether every day of the British calendar comes back, which changes from Julian to Gregorian in 1752. The checker decided five of them before the restart with cycles, and thirteen now.

## Checkers and jobs

The baseline has the library as it was before this work. The table gives each
measured build. The 24 jobs in `merged-steps` are the same 24 table jobs as in
`merged`. Each ran both passes. The additional job in `merged` measured months.

<!-- checkers -->

| Batch | Checker | Built from | Jobs | Rows asked | As registered |
|---|---|---|---|---|---|
| baseline | `013c08c9b14c` | `1958cd5abefa` | 14 | 113 | 43 |
| integers | `041aee81fd70` | `904d74c3786f` | 7 | 59 | 50 |
| encodings | `814f765a7824` | `5267897d270f` | 3 | 17 | 17 |
| sums | `9dc8e6484b43` | `1f2368fef830` | 4 | 22 | 22 |
| dates | `675b66014b6b` | `3fb274414e7a` | 2 | 14 | 12 |
| words | `ba2d3e320c6c` | `5e1214fc83c6` | 1 | 10 | 10 |
| powers | `04db2d07e753` | `e8ea141db3a5` | 2 | 5 | 5 |
| inputs | `0f0abb03529d` | `20f2b61b4d0f` | 4 | 30 | 25 |
| calendar | `4eae99926d8a` | `3d0c7b50af52` | 1 | 4 | 4 |
| timestamps | `4716dfb90695` | `ecdf66866efa` | 17 | 135 | 135 |
| fractions | `d6e0f20ac7ca` | `c9587f8f8184` | 2 | 16 | 14 |
| corrected | `e45fc51fe46e` | `ff6cbae8c22d` | 18 | 139 | 138 |
| final | `b907d1bab09d` | `e591f9b60b1f` | 18 | 139 | 138 |
| closing | `53f8baf3c9b3` | `694e09d7d7e4` | 24 | 192 | 192 |
| years | `e8bc0c170538` | `a92a6063265f` | 9 | 87 | 86 |
| checked | `0b24555ba2ba` | `9d4a8829ef00` | 24 | 192 | 191 |
| checked-steps | `0b24555ba2ba` | `9d4a8829ef00` | 24 | 192 | 191 |
| months | `0b24555ba2ba` | `5dc262df2370` | 1 | 12 | 3 |
| merged | `13c2c588cc0e` | `a9502fa5cfe7` | 25 | 204 | 196 |
| merged-steps | `13c2c588cc0e` | `a9502fa5cfe7` | 24 | 192 | 191 |

With every step held to real arithmetic, 192 of 192 rows have the same answer, and the checker never stopped itself. In 190 rows there were steps and inputs to compare, 297,583,997 times in all. They took 1409 s, and 1334 s without.

<!-- end -->

## Kinds of evidence

- **Symbolic proof under bounds:** every row marked proved, except the ones whose domain is a single input. Bounds: loops 32 times (A3: 128), arrays up to 16.
- **Exhaustive on a finite domain:** the 1,024 pairs of A3, the 850 calls of A5 and every `int` for two claims of A3, run on the JVM on both sides.
- **Random methods beside a JVM:** a test of the checker and no evidence about any merge.
- **Sampled on the JVM:** 40,000 to 3 million calls a table in A1 to A5 and A7, against `BigInteger`, `Integer.toString`, a longer calculation or the way back. They compare both revisions and carry no verdict.
- **Refuted and run again:** every row marked refuted. The witness failed again on the original classes of its side.
- **No verdict:** an open row, a missing API and a claim that must stay open.

## What the runs found in our own tools

- The checker and its interpreter had [ten wrong rules](#ten-wrong-rules-and-how-they-were-found), eight of this work and two older. Fixed in `cc6ee80e0d9e`, `e8ec2a525695`, `f2a3b5ae63de`, `4eb86b6eeee1`, `45427a4afc68`, `d4b0c7a3a7c2`, `59f5397fc139`, `9249656e4acf` and `2188423a4897`.
- The replay of Jackson's `divBy1000` compared the JVM's value with the division by 1,000, whatever the claim said. For the claim that −1 gives 67,108,863 it would have taken that very value for a refutation. The saved answers of 369 decisions, judged again, change none. Its test failed in four cases before that. Fixed in `3b16e495dc11`.
- A common multiple of more than 128 bits stopped a build with overflow checks. A release build leaves that step out there, as it should. Its test stops with the old rule. Fixed in `2188423a4897`.
- The rule about remainders asked for what a product leaves, which is nothing. A build with overflow checks stopped there, and a release build read nothing. Random methods on such a build found it. Fixed in `8b0a91f048ca`.
- The interpreter made a new `String` where `replace`, `strip`, `toUpperCase`, `repeat(1)` and `String.valueOf(Object)` give back the one they were called on. Fixed in the same commit.
- The interpreter gave Rust's own `cbrt` and `pow`, which differ from the JVM's in the last bit. It took two NaNs in arrays for different and the two zeros for one, and hashed a NaN by its encoding and a `boolean[]` as one of ints. A `Double` too large for an `int` wrapped when it was read as one. It now runs the image's bytecode for these functions and agrees with the JVM on all of them. Fixed in `93af511393b4` and `e7aad024b757`.
- The random comparison moved a line before the one that declares what it reads, when it made a second version of a method. That did not compile, and stopped a job. Fixed in `59f5397fc139`.
- The random comparison did not hand its JDK to the checker. In a job the checker then had none, and refused half of the claims about the JDK's methods. Fixed in `93af511393b4`.
- One of our tests gave a check no time and counted on that being too little. The drawn inputs now decide its claim without the solver. It has a claim that needs solving in its place.
- The interpreter gave a wrong value for 29 of the 208 integer methods of the JDK it knew. A test now compares all of them with the JVM. Fixed in `c0f060839dcc`.
- A comparison of two versions used a parameter's name from the claim in the generated code, which did not compile. Fixed in the same commit.
- The checker's circuits are now proved equal to the JDK's bytecode for every integer method it computes, `multiplyExact` of longs included.
- Not changed: comparisons of two versions do not look at the contents of an array argument. The contract tester never tries the constants a contract mentions.

## Noticed in the projects

For the user's list of questions and reports. No agent contacts a project. None of this comes from the seven pull requests: it is older code, and the same on both versions.

| Project | What | Kind, and what comes first |
|---|---|---|
| Avro | `TimeConversions.DateConversion.toInt` cuts the day down to an `int`. A date after +5881580-07-11 is written as another date without a message. `LocalDate.MAX` comes back as +466210-05-14. | **Possible report.** Seen on the JAR of `abe6d421e82f`. First run it on a release. |
| ThreeTen-Extra | Six calendars declare days by `range(EPOCH_DAY)` that their `dateEpochDay` refuses. The Discordian calendar declares −1,145,400 to 365,242,134 and takes −1,145,035 to 364,097,099. The International Fixed one refuses the first 366 days that it declares. The two Symmetry calendars refuse the last three. The Julian and the British one declare the whole range of `LocalDate`, and end with their own years. | **Question** of low weight. [Ranges.java](../../verification/experiments/proof-01-arithmetic/cases/A5/calendars/Ranges.java) prints all of them. First run it on a release. |

## Left out, and where it lies

All finished checker work is in the repository, the last of it in `59f5397fc139` and `32860d21b397`. **The prototypes below are not in the checker, and no answer on this page rests on them.** None has a test, and none was compared with a JVM on random programs. What this page says about them was read off by hand, and no run of them is kept. They lie on the machine of these runs, under `~/.cache/in-the-loop/proof-01/`. Each `-src` folder is a whole copy of `lib/src`.

| What | State | Where |
|---|---|---|
| The rules for the months between two dates that [the next experiment](#next) lists | Unfinished. They refute both wrong claims and leave the true ones open. They were asked about `LocalDate` alone, never the registered rows. | `saved/pair6-src`. Earlier states are in `saved/pair1-src` and `saved/pair4-src`. |
| One more step for them: a number that depends on one date is tried at all its positions | Broken off, never built. | `parts-build/lib/src`: `tried_alone` in `bmc/bits/bounds.rs`, `is_position` in `bmc/bits/cycles.rs` |
| A cut to `short` that changes nothing is the number itself | Tried on A4.14 alone. | `saved/cut1-src` |
| Three ways to compute the same date only once | Tried on A4.14 alone. No clear gain, so not adopted. | `saved/same1-src`, `saved/fun1-src`, `saved/reach1-src` |
| Switches that leave out one step each | Only for measuring [what the steps are worth](#what-the-newest-steps-are-worth). | `sw/sw9.diff` |

The earlier `checked` batch at `9d4a8829ef00` has all 46 jobs recorded.
Its measurements predate the fixes to input counts, wide sums and cycle offsets.
The [merged measurements](#measurements-on-the-merged-checker) now supersede it.
Repetition alone cannot rule out a shared error in the old and new proofs.

- **One deliberate fault.** Of the 19 newest ones, the quick tests noticed 17, and one changes nothing. For the last one `what_the_circuits_say_is_so_for_every_input` has a new line. Whether that line catches it has not been tried. The fault is "fact: wrong where it says something else" in `faults.json`, in the same folder.

## Next

1. **The months between any two dates.** Three true claims, two wrong ones and one hard case are [registered](../../verification/experiments/proof-01-arithmetic/registration.months.json), about any two of 730 billion days. They take apart A5.no-advantage. The merged checker refutes three of twelve sides. A JVM repeated both false controls on the parent and the last-month control on the landing. The two parent sides had been open. All three refutations came at the edge of the 120 s limit. A repeat may time out. The [prototypes](#left-out-and-where-it-lies) show where further work could help.
   - A question about two dates is tried by all that it can see of each. A day of the month has 31 values, and what one larger question sees of a date has 4,896, in place of the 146,097 positions. The prototype settles all 24 million pairs of such views in 1.2 s.
   - A number that is cut to a `short` keeps the limits that trying gives it. `LocalDate` stores its month and day so, and the checker forgets there that a month is at most 12.
   - A sum has the limits of other sums that the path compares, also where these are `int`s and the sum is a `long`. Thirty-two times some months, and some days, are more than zero where the months are.
   - A number that is not above another and not equal to it is below it.

   With these, and with some paths apart, a prototype refutes both wrong claims in 8 to 15 s, when they are asked about `LocalDate` without the project's class. The second had been written as a true one: after the last month of the calendar, one month more throws. The true claims get further and stay open. The division by 32 in `LocalDate.until` does not use the new limits yet. These rules are ready to be built one at a time, each with the wrong claims as its first test.
2. **The same date computed again.** A4.14 computes a date three times over and takes 35 to 55 s, nearly all of which go into comparing the last two. A prototype that keeps the limits of the cuts to `short` needs a third fewer conflicts. This would be the second use of that step.
3. **What random methods do not show yet.** Two versions that differ in a class or an object have no kind of their own. No method has more than two parameters, and two versions are never compared over a whole range. Each of the last wrong rules needed a new profile or a reader.
4. **Two safeguards against a rule that loses inputs**, for the user to decide. Neither is built.
   - The line `not vacuous` under a proof runs one input on the interpreter. Under the proof of `false` it named 15 ms after 1970, an input that the rule had lost. Asked for the same input, the checker's own encoding would have shown the mistake in the first such proof.
   - Two of the three rules that the review found wrapped a number of the checker's own. With `overflow-checks = true` a release build stops there and proves nothing. The 186 rows took 846 s with it and 836 s without, side by side on one machine, and came out the same. It would not have shown the offset, which wraps in the words that a rule builds.
5. **Ask again elsewhere** what rests on the class of a `boolean[]` or on the order of a set, as [the top of this page](#proof-01--prove-the-arithmetic-behind-an-optimization) says.


## Measurements on the merged checker

Source `a9502fa5cfe72169edaa4bdd3bcceb716e726f99`, collected through
`1b01ba89bb98d86d9818a51e85db29b094e5b1b3`. The 47 jobs include the
[corrected months job](merged-proof-answers.md#the-months-output).
Only its successful receipt counts. Earlier batches remain in the checker table.

<details>
<summary>24 tables, 22 random sets and one months job</summary>

| Batch | Recorded job |
|---|---|
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a1-fields-2d476283`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a1-fields-2d476283/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a2-bytes-9c48d5a3`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a2-bytes-9c48d5a3/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a2-chars-e70b56f0`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a2-chars-e70b56f0/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a2-pairs-484c69d4`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a2-pairs-484c69d4/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a2-formula-94c03b28`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a2-formula-94c03b28/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a3-grid-36cfcc46`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a3-grid-36cfcc46/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a3-free-e42abf45`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a3-free-e42abf45/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a4-words-05e65ea2`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a4-words-05e65ea2/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a5-grid-53b2260d`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a5-grid-53b2260d/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a5-wide-e703a42b`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a5-wide-e703a42b/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a6-search-362d0d96`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a6-search-362d0d96/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a6-payload-d1257c77`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a6-payload-d1257c77/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a7-points-319d3f72`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a7-points-319d3f72/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a7-pairs-56e2cc03`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a7-pairs-56e2cc03/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a7-int-c218e88a`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a7-int-c218e88a/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a4-calendar-2ad17a65`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a4-calendar-2ad17a65/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a5-any-66aead98`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a5-any-66aead98/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a2-product-687467a8`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a2-product-687467a8/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a7-divisors-2ed971e3`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a7-divisors-2ed971e3/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a7-free-7ed4db86`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a7-free-7ed4db86/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a5-leaps-f498c7de`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a5-leaps-f498c7de/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a5-nested-828b7ea0`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a5-nested-828b7ea0/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a4-periods-f16371e0`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a4-periods-f16371e0/result.json) |
| [ask-merged-tables](../../verification/batches/ask-merged-tables.json) | [`20261226-155039-ask-merged-tables-a4-years-ff231b82`](../../verification/results/2026/12/26/20261226-155039-ask-merged-tables-a4-years-ff231b82/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-plain-0aa0c225`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-plain-0aa0c225/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-wide-632131ab`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-wide-632131ab/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-calendar-aa522ab1`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-calendar-aa522ab1/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-years-c2cbdefb`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-years-c2cbdefb/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-ends-f626e6d7`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-ends-f626e6d7/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-edges-4154af5a`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-edges-4154af5a/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-identities-b0a4ee7b`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-identities-b0a4ee7b/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-paths-f057b132`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-paths-f057b132/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-divisors-31dda5e6`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-divisors-31dda5e6/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-zeros-9ddd4df6`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-zeros-9ddd4df6/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-library-7bd12678`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-library-7bd12678/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-arrays-b5daa1df`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-arrays-b5daa1df/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-floats-6e401140`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-floats-6e401140/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-objects-f4751dd9`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-objects-f4751dd9/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-strings-4b200c80`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-strings-4b200c80/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-collections-8a1ae775`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-collections-8a1ae775/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-inputs-e2d3dc66`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-inputs-e2d3dc66/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-loops-f278d225`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-loops-f278d225/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-pairs-numbers-be0aedfb`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-pairs-numbers-be0aedfb/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-pairs-program-4292fa2a`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-pairs-program-4292fa2a/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-cut-b2afecdd`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-cut-b2afecdd/result.json) |
| [ask-merged-random](../../verification/batches/ask-merged-random.json) | [`20261226-155039-ask-merged-random-random-cut-pairs-69e14742`](../../verification/results/2026/12/26/20261226-155039-ask-merged-random-random-cut-pairs-69e14742/result.json) |
| [ask-merged-months](../../verification/batches/ask-merged-months.json) | [`20261226-155039-ask-merged-months-a5-months-e60fff47`](../../verification/results/2026/12/26/20261226-155039-ask-merged-months-a5-months-e60fff47/result.json) |

</details>
