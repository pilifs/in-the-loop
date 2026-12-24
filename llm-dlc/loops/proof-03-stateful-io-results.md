# Proof 03 · Prove what a reader consumed and what remains

**After Commons IO #860, a `BoundedReader` and the reader behind it stay in step through any number of reads and skips.** The checker proves it on the original bytecode in 31 s, for every window, a source of any length, and any limit on how far one call moves it. The parent is refuted in 1 s. At the start of this brief the checker stopped at the constructor of `FilterReader`.

The limits: the source is a stand-in whose character at position i is i, one thread calls the reader, no request is negative, and no mark is set. After a mark the landing still lets a skip pass the place where reads stop, and the checker finds that too.

To inspect the evidence, run `python3 verification/experiments/proof-03-stateful-io/report.py`. It lists every question on both sides with a JVM's count and each checker's answer, and it fails if a checker and a JVM disagree. Add `--case I1` for one case or `--open` for what an open claim stopped at.

| What stands out | Before | Now | What it means |
|---|---|---|---|
| [A bounded reader after any history](#i1--how-far-did-the-underlying-reader-move) | Open | Landing proved in 31 s, parent refuted in 1 s | The wrapper's count, the source's position and an independent account agree after every step, also after the source has ended. |
| [The same idea on a change it was not built for](#the-held-back-set) | Not asked yet | Landing proved in 2.5 s, parent refuted in 88 s | Commons IO #932: any number of reads, skips, marks and resets over any text of up to six characters. No line of the checker was written for it. |
| [A filter that counts survivors](#i2--a-filter-must-count-characters-that-survive) | Open | All 9 questions decided on both sides | `skip` counts the characters that survive, for all 65,536 values of each of up to six characters. |
| [A CPIO checksum at any offset](#i4--checksum-the-bytes-actually-delivered) | Open | Landing proved in 128 s, parent refuted in 4 s | Every payload of one to four bytes, at each offset, in every split, with any bytes of the caller around it. |
| [What Avro #2282 still gets wrong](#i7--equal-remaining-bytes-at-different-backing-offsets) | Open | Proved in 1.2 s | A heap buffer decodes to what its whole array decodes to. Position, limit and slice are ignored, and each has a counterexample. |

Of 115 answers asked of the strict checker on the seven cases, 77 are now decided. The unmodified checker decided 8 of the first 75, all of them in Spring Boot. Every one of the 40 refutations was repeated by a fresh JVM at the input it names, and no proof meets a JVM result against it. The other 38 [have their first barrier named](#what-stays-open).

A second set of six changes was frozen before the checker saw it. [It decides 31 of 48 there](#the-held-back-set).

## What changed in the checker, and which changes it served

None of these steps names a library, and none adds an assumption that a proof doesn't state. Every answer on this page is strict: no gap is assumed.

| Change | Served | Where it refuses |
|---|---|---|
| **Counters that move together.** Past the loop bound the checker now also searches for relations between two numbers: a fixed distance or an order. `6dde32318714` | I1 for any history. Then unchanged I2.6, I2.9, I5.6, and T1.2 of the held-back set. | An iteration that breaks a relation drops it. I1.12 parts at the thousandth step and is not proved. |
| **A relation with an excuse.** A relation or flag may fail once something else has happened, such as the source ending. `26ce0448de92` | Built for I1.11. Then unchanged I3.6 on Jimfs, whose stream sets a flag at the end. | Losing the excuse in a late iteration. |
| **Readers and streams of `java.io` run from the JDK image**, with thread locals and the wrappers over an array. `6dde32318714`, `143bf1214e08` | I1, I2, I4 and all of T1 to T3 | A class with native code or an initializer that depends on the machine. |
| **Atomics, the read-write lock and the clock for one thread.** `602b35b6fc29` | I3, whose stream locks, registers itself and stamps the file | A claim that depends on what the clock reads. More than one thread is not looked at. |
| **Arrays of any length.** An array over the bound keeps its length and may hold anything. `143bf1214e08` | I7.15, where the input names the length to allocate | A claim about the contents of such an array. |
| **A solver that starts afresh, and candidates asked one by one.** `c92818f3ab92` | I1.11 from 50 to 21 s, I2.4 from no answer to a proof, I4.6 | |

**Rules that were too broad, and what caught them.** My first version of the relations took a missing entry of an object for Java's default. That holds for a field, not for what the checker keeps beside the fields, such as a thread local's value. It proved false statements. I found it while adding a constructor, set aside every verdict of the batch `proof-03-coupled`, and corrected the rule (`5c2db76bfc81`, `7ca240dcf7cb`). The next batch gave each of those verdicts again. Looking for relatives of that error turned up [an older one in the unmodified checker](../../verification/findings.md#vf-new-proof-03-assumed-objects), outside the strict mode, which nothing recorded rests on. The checker is now held to [small random programs](../../lib/tests/random_programs.rs) whose answers a JVM gave.

## I1 · How far did the underlying reader move?

[Commons IO #860](https://github.com/apache/commons-io/pull/860) · `cfe19ad9dcc9` → `e806e6b59269`

The account is a position and a window's end. After each step the wrapper's answer, the source's position and the account have to agree. The parent charges what was asked, so a short skip ends the wrapper early, and it lets the source run past the window. The landing is proved on the finite questions of the brief, for two skips over any source, and for any number of steps.

Two differences remain on the landing. After `mark(a)`, a skip passes the place where reads stop (I1.5), which was known. And a request to step back goes straight to the source without the count, so the window's end moves back too (I1.6, I1.9). The parent kept the end where it was, so this is new with the change. My prediction for the parent of I1.6 was wrong at one kind of input: `StringReader` answers 0 to a step back from its end.

I1.12 is a false claim that agrees with the truth for 999 steps. It has to stay unproved, and it does. The checker's candidates for it are no runs of the program, so it says nothing.

<!-- results:I1 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I1.4-full | Count, wrapper suffix and delegate position after skip(r) at every window and prefix of 012345, on a delegate that moves as far as asked. | 196 and 0 of 336 | open: constructor of `FilterReader` | refuted, 0.055 s | open: constructor of `FilterReader` | proved, 0.21 s |
| I1.4-capped | The same on a delegate that moves one character per skip. | 216 and 0 of 336 | open: constructor of `FilterReader` | refuted, 0.048 s | open: constructor of `FilterReader` | proved, 0.4 s |
| I1.5-marked | After mark(a), skip stops where repeated reads stop. The recorded divergence. | 1,838 and 931 of 2,352 | open: constructor of `FilterReader` | refuted, 0.044 s | open: constructor of `FilterReader` | refuted, 0.071 s |
| I1.6-back | A step back of k, which StringReader allows, keeps the window's end. Reader.skip promises nothing for a negative request. | 6 and 56 of 56 | open: constructor of `FilterReader` | refuted, 0.26 s (not as predicted) | open: constructor of `FilterReader` | refuted, 0.04 s |
| I1.7-any-source | Two skips over a stand-in source of any length and any progress per call. | 581 and 0 of 1,728 | open: constructor of `FilterReader` | refuted, 0.074 s | open: constructor of `FilterReader` | proved, 7.2 s |
| I1.8-any-history | Any number of reads and skips in any order over the same stand-in. | 920 and 0 of 1,080 | open: constructor of `FilterReader` | open: time | open: constructor of `FilterReader` | open: time |
| I1.2-control | Request 1 on the short delegate at limit 3. | 0 and 0 of 1 | open: constructor of `FilterReader` | proved, 0.045 s | open: constructor of `FilterReader` | proved, 0.044 s |
| I1.3-false | Charging the request ends the wrapper after one character. | 0 and 1 of 1 | open: constructor of `FilterReader` | refuted, 0.042 s. The opposite was asked. | open: constructor of `FilterReader` | refuted, 0.055 s |
| I1.9-back-inside | A step back of k from inside the text keeps the window's end. | 0 and 50 of 50 | not asked | proved, 0.25 s | not asked | refuted, 0.044 s |
| I1.10-any-history | Any number of reads and skips in any order over the stand-in. | 920 and 0 of 1,080 | not asked | refuted, 0.93 s | not asked | proved, 13 s |
| I1.11-any-length | The same over a source that may end before the window does. | 864 and 0 of 2,400 | not asked | refuted, 1 s | not asked | proved, 31 s |
| I1.12-late-drift | A false claim whose account and source part at the thousandth step. No relation found early may prove it. | 20 and 20 of 30 | not asked | open: a candidate that no run repeats | not asked | open: a candidate that no run repeats |

<!-- end -->

## I2 · A filter must count characters that survive

[Commons IO #931](https://github.com/apache/commons-io/pull/931) · `31cc5e824df9` → `1af75d36371f`

Decided on both sides, over every 16-bit value of each character where the brief asked for three letters. A positive read makes progress or reports the end, a skip counts survivors, and discarded characters in front change nothing. One bulk read past a run of discarded characters is proved for a run of any length up to 1,000,000,000.

I2.5 asks for something `Reader` never promises: that cells past the returned count keep the caller's values. Both sides write there.

<!-- results:I2 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I2.1-bulk | Progress or end on every positive read, exact survivors, untouched neighbours. Strict over every UTF-16 unit, JVM over {x, a, b}. | 18,608 and 0 of 29,511 | open: constructor of `FilterReader` | refuted, 0.3 s | open: constructor of `FilterReader` | proved, 11 s |
| I2.2-skip | skip counts survivors and leaves the next one. | 5,822 and 0 of 9,837 | open: constructor of `FilterReader` | refuted, 0.18 s | open: constructor of `FilterReader` | proved, 14 s |
| I2.3-none | A request of none at every cursor, the end included. | 0 and 0 of 8,201 | open: constructor of `FilterReader` | proved, 0.49 s | open: constructor of `FilterReader` | proved, 0.28 s |
| I2.4-prefix | Discarded characters in front change nothing after a skip. | 9,094 and 0 of 17,488 | open: constructor of `FilterReader` | refuted, 0.048 s | open: constructor of `FilterReader` | proved, 60 s |
| I2.5-residue | The requested cells past the returned count keep the caller's values. Reader's contract is silent. | 1,736 and 1,314 of 3,279 | open: constructor of `FilterReader` | refuted, 0.063 s | open: constructor of `FilterReader` | refuted, 0.15 s |
| I2.6-any-run | One bulk read past a run of discarded characters of any length, over a stand-in source. | 31 and 0 of 45 | open: constructor of `FilterReader` | refuted, 0.05 s | open: constructor of `FilterReader` | proved, 0.69 s |
| I2.7-control | Nothing to discard. | 0 and 0 of 1 | open: constructor of `FilterReader` | proved, 0.036 s | open: constructor of `FilterReader` | proved, 0.045 s |
| I2.8-false | Counting what was consumed gives two for xxa. | 1 and 1 of 1 | open: constructor of `FilterReader` | refuted, 0.049 s | open: constructor of `FilterReader` | refuted, 0.05 s |
| I2.9-any-reads | Any number of single reads through a filter that discards nothing. | 0 and 0 of 20 | not asked | proved, 0.19 s | not asked | proved, 0.17 s |

<!-- end -->

## I3 · A zero-length read after EOF

[Jimfs #435](https://github.com/google/jimfs/pull/435) · `f0dcab50faa6` → `0e5725b4d44e`

Two results that must stay apart. On the deployed stream over the deployed in-memory file, an empty read gives zero and changes nothing, whatever reads came before it. That is proved. Through `Files.newInputStream` there are only JVM observations, at every cursor and offset: 90 of 180 points fail on the parent and none on the landing. The checker stops there in the startup of the path classes, at `Arrays.sort(char[])`.

<!-- results:I3 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I3.1-empty | Files.newInputStream: zero, kept destination and the twin's later reads, at every cursor and offset. | 90 and 0 of 180 | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` |
| I3.2-memory | The deployed stream, file and disk without the file system in front, over any bytes. | 558 and 0 of 1,440 | open: `FileTime.fromMillis` | refuted, 0.69 s | open: `FileTime.fromMillis` | proved, 0.17 s |
| I3.3-grown | A stream that made an empty read sees bytes appended later as its twin does. | 90 and 0 of 360 | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` |
| I3.4-control | An empty read away from the end. | 0 and 0 of 1 | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` |
| I3.5-false | Reporting the end before looking at the request. | 0 and 1 of 1 | open: `Arrays.sort` | open: `Arrays.sort`. The opposite was asked. | open: `Arrays.sort` | open: `Arrays.sort` |
| I3.6-any-reads | Any number of reads in any order over any bytes, each single, empty or of up to three. Empty ones give zero and move nothing. | 1,473 and 0 of 4,960 | not asked | refuted, 2 s | not asked | proved, 2.2 s |
| I3.7-control | An empty read away from the end, on the memory-only stream. | 0 and 0 of 1 | not asked | proved, 0.051 s | not asked | proved, 0.077 s |
| I3.8-false | Reporting the end before looking at the request, there. | 0 and 1 of 1 | not asked | refuted, 0.4 s. The opposite was asked. | not asked | refuted, 0.42 s |

<!-- end -->

## I4 · Checksum the bytes actually delivered

[Commons Compress #725](https://github.com/apache/commons-compress/pull/725) · `a7a749f028a3` → `befbfe070270`

Decided with one class's startup observed on a JVM instead of run: `Charsets` of Commons IO, under `C.UTF-8`. The archive is built independently and holds two entries. Data, neighbours, the quiet end and the second entry are right on the landing for every payload and split. The parent sums the first cells of the caller's array, whatever they hold, so it rejects a good entry and can accept a bad one. I4.8 proves that this is the rule it follows.

<!-- results:I4 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I4.1-slice | Exact data, intact neighbours, a quiet end and a readable second entry. Strict over every byte, JVM over {0, 1, 128, 255}. | 47,208 and 0 of 65,280 | open: initializer of `Charsets` | open: initializer of `Charsets` | open: initializer of `Charsets` | open: initializer of `Charsets` |
| I4.2-corrupt | A checksum that is off by one is rejected whatever the caller's array held before. | 233 and 0 of 6,800 | open: initializer of `Charsets` | open: initializer of `Charsets` | open: initializer of `Charsets` | open: initializer of `Charsets` |
| I4.3-caller-bytes | The verdict is the sum of the array's first cells, the caller's own among them. | 0 and 4,758 of 6,800 | open: initializer of `Charsets` | open: initializer of `Charsets` | open: initializer of `Charsets` | open: initializer of `Charsets` |
| I4.4-control | The recorded payload at offset zero. | 0 and 0 of 1 | open: initializer of `Charsets` | open: initializer of `Charsets` | open: initializer of `Charsets` | open: initializer of `Charsets` |
| I4.5-false | Right bytes alone taken for validation. | 1 and 1 of 1 | open: initializer of `Charsets` | open: initializer of `Charsets` | open: initializer of `Charsets` | open: initializer of `Charsets` |
| I4.6-slice | Exact data, intact neighbours, a quiet end and a readable second entry. Strict over every byte, JVM over {0, 1, 128, 255}. | 47,208 and 0 of 65,280 | not asked | refuted, 4.2 s | not asked | proved, 128 s |
| I4.7-corrupt | A checksum that is off by one is rejected whatever the caller's array held before. | 233 and 0 of 6,800 | not asked | refuted, 3.9 s | not asked | proved, 3.5 s |
| I4.8-caller-bytes | The verdict is the sum of the array's first cells, the caller's own among them. | 0 and 4,758 of 6,800 | not asked | proved, 3.3 s | not asked | refuted, 3.3 s |
| I4.9-control | The recorded payload at offset zero. | 0 and 0 of 1 | not asked | proved, 2.7 s | not asked | proved, 2.7 s |
| I4.10-false | Right bytes alone taken for validation. | 1 and 1 of 1 | not asked | refuted, 2.7 s | not asked | refuted, 2.7 s |

<!-- end -->

## I5 · Count a write's length independently of its offset

[Spring Boot #52593](https://github.com/spring-projects/spring-boot/pull/52593) · `a938beab5f1d` → `979ccd4e9ff5`

The one case the checker could already decide. New is any number of empty writes before a real one. The archive question (I5.3) writes files and is an observation on a JVM, now on both sides: 15 of 19 points fail on the parent and none on the landing.

<!-- results:I5 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I5.1-writes | Up to three legal slices, empty ones among them: the size is the sum of lengths and the contents their concatenation. | 1,872 and 0 of 2,000 | refuted, 0.069 s | refuted, 0.087 s | proved, 0.8 s | proved, 0.72 s |
| I5.2-relayout | One write, two writes and a shifted window of a larger array agree. | 165 and 0 of 180 | refuted, 0.13 s | refuted, 0.1 s | proved, 0.28 s | proved, 0.29 s |
| I5.3-archive | A layer whose declared sizes an independent reader accepts, across the 4,099-byte memory limit. | 15 and 0 of 19 | JVM only | JVM only | JVM only | JVM only |
| I5.4-control | A write from offset zero. | 0 and 0 of 1 | proved, 0.049 s | proved, 0.071 s | proved, 0.065 s | proved, 0.067 s |
| I5.5-false | Taking the offset from the length. | 0 and 1 of 1 | refuted, 0.062 s | refuted, 0.064 s. The opposite was asked. | refuted, 0.079 s | refuted, 0.07 s |
| I5.6-any-empties | Any number of empty writes at an offset before one real write. | 24 and 0 of 44 | not asked | refuted, 0.09 s | not asked | proved, 0.13 s |

<!-- end -->

## I6 · Two consumers of one multipart upload

[Spring Framework #37531](https://github.com/spring-projects/spring-framework/pull/37531) · `a38ebf4b7cff` → `18860f5732ac`

Proved for the in-memory part, over any body of up to four bytes and any prefix: a second reader sees everything, and the first one then sees its own rest. The headers' startup is observed on a JVM, and they hold nothing. The transfer to a file and the public converter have JVM observations only: 174 of 284 points fail on the parent, none on the landing.

<!-- results:I6 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I6.1-independent | The public converter and a real file: B and the transfer see everything, A its own suffix, and nothing stale remains. | 174 and 0 of 284 | open: initializer of `HttpLogging` | open: initializer of `HttpLogging` | open: initializer of `HttpLogging` | open: initializer of `HttpLogging` |
| I6.2-memory | The deployed in-memory part alone, over any bytes. | 546 and 0 of 547 | open: initializer of `HttpHeaders` | open: initializer of `HttpHeaders` | open: initializer of `HttpHeaders` | open: initializer of `HttpHeaders` |
| I6.3-control | The upload on disk. | 0 and 0 of 1 | open: initializer of `HttpLogging` | open: initializer of `HttpLogging` | open: initializer of `HttpLogging` | open: initializer of `HttpLogging` |
| I6.4-false | One cursor for both readers. | 0 and 1 of 1 | open: initializer of `HttpLogging` | open: initializer of `HttpLogging`. The opposite was asked. | open: initializer of `HttpLogging` | open: initializer of `HttpLogging` |
| I6.5-bare | The deployed in-memory part with headers that hold nothing, over any bytes. | 546 and 0 of 547 | not asked | refuted, 3 s | not asked | proved, 0.73 s |

<!-- end -->

## I7 · Equal remaining bytes at different backing offsets

[Avro #2282](https://github.com/apache/avro/pull/2282) · `4ec81bd0cdc8` → `3ea027ac26b4`

The converter is absent on the parent, so there is no answer for that side. On the landing it reads the array behind the buffer and nothing else (I7.15). That gives the smallest counterexamples and the safe region at once. A buffer that starts at its array's first byte decodes rightly, whatever follows (I7.8). A position, a slice or a limit is ignored. The register of upstream findings had the slice. Position and limit are new.

Read-only and direct buffers were not asked. They hand out no array.

<!-- results:I7 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I7.1-from-start | The safe region: a view that starts at its array's first byte, whatever follows the value. | 0 of 168 | no such code | no such code | open: initializer of `SystemLimitException` | open: initializer of `SystemLimitException` |
| I7.2-positioned | The same visible bytes behind a position. | 124 of 168 | no such code | no such code | open: initializer of `SystemLimitException` | open: initializer of `SystemLimitException` |
| I7.3-sliced | The same visible bytes in a slice. | 124 of 168 | no such code | no such code | open: initializer of `SystemLimitException` | open: initializer of `SystemLimitException` |
| I7.4-cut-short | A view that ends before the value does not decode to it. | 126 of 126 | no such code | no such code | open: initializer of `SystemLimitException` | open: initializer of `SystemLimitException` |
| I7.5-view-ignored | The mechanism: a view decodes to what its whole backing array decodes to. | 0 of 10,791 | no such code | no such code | open: constructor of `RuntimeException` | open: initializer of `SystemLimitException` |
| I7.6-control | 12.30 keeps its scale. | 0 of 1 | no such code | no such code | open: initializer of `SystemLimitException` | open: initializer of `SystemLimitException` |
| I7.7-false | Numeric equality taken for the same decimal. | 1 of 1 | no such code | no such code | open: initializer of `SystemLimitException` | open: initializer of `SystemLimitException` |
| I7.8-from-start | The safe region: a view that starts at its array's first byte, whatever follows the value. | 0 of 168 | no such code | no such code | not asked | proved, 0.73 s |
| I7.9-positioned | The same visible bytes behind a position. | 124 of 168 | no such code | no such code | not asked | refuted, 0.89 s |
| I7.10-sliced | The same visible bytes in a slice. | 124 of 168 | no such code | no such code | not asked | refuted, 1 s |
| I7.11-cut-short | A view that ends before the value does not decode to it. | 126 of 126 | no such code | no such code | not asked | refuted, 0.96 s |
| I7.12-view-ignored | The mechanism: a view decodes to what its whole backing array decodes to. | 0 of 10,791 | no such code | no such code | not asked | open: `String.valueOf` |
| I7.13-control | 12.30 keeps its scale. | 0 of 1 | no such code | no such code | not asked | proved, 0.48 s |
| I7.14-false | Numeric equality taken for the same decimal. | 1 of 1 | no such code | no such code | not asked | refuted, 0.77 s |
| I7.15-view-ignored | The mechanism: a view decodes to what its whole backing array decodes to. | 0 of 10,791 | no such code | no such code | not asked | proved, 1.2 s |
| I7.16-control | A byte of magnitude and a scale decode to a value, and an empty array to an exception. | 0 of 1 | no such code | no such code | not asked | proved, 0.39 s |
| I7.17-false | Every array taken to decode to a value. | 1 of 1 | no such code | no such code | not asked | refuted, 0.52 s |

<!-- end -->

## The held-back set

To find out what carries over, I froze 26 questions on six other changes before the checker was run on them, and didn't touch the checker in between. Both sides together make 48 answers: 17 proved, 14 refuted and 17 open, with no conflict with a JVM.

| Case | Change | Outcome |
|---|---|---|
| T1 | [Commons IO #932](https://github.com/apache/commons-io/pull/932) `841736875c17` → `8b35938f9809`, a text reader's skip | All decided, the unbounded history included |
| T2 | [Commons IO #879](https://github.com/apache/commons-io/pull/879) `16bcc65a4931` → `4f1e3e564d0b`, a hidden byte order mark after a reset | Decided but for the unbounded history |
| T3 | [Commons IO #905](https://github.com/apache/commons-io/pull/905) `b35bb9a9a407` → `c2114db0c6ab`, what a hook is told of each read | Decided but for the unbounded history |
| T4 | [Commons IO #868](https://github.com/apache/commons-io/pull/868) `274cd956de35` → `774079888218`, a byte written many times | Decided but for the unbounded count. The method is absent on the parent. |
| T5 | [fastutil #384](https://github.com/vigna/fastutil/pull/384) `a3d44187dca3` → `cbf3c2ec706d`, writing over old bytes | Decided but for the unbounded history |
| T6 | [Commons CSV #613](https://github.com/apache/commons-csv/pull/613) `d8e12423b471` → `871f7457b937`, byte positions of characters | Open, at `Charset.newEncoder()`. A JVM confirms the predictions. |

The four unbounded histories stop at the same place: an iteration replaces an array or an object that a field holds. Counters may change past the loop bound, references may not. That is the next step for the checker.

One prediction was not met, and the sample is to blame. No registered point of T5.2 breaks the parent, because the scripts are too short to put the cursor back and then write a slice. The rule is still expected to be false there.

T6.3 finds the same slip on both sides: a single read that reports the end adds three bytes to the count, since −1 as a character is encoded in three. The class is internal, and no caller of the public API was seen to notice.

### T1

<!-- results:T1 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| T1.1-skipped | A skip gives what is left of any window after any reads, however much is asked, and the next read is the unit behind it. | 168 and 0 of 10,125 | not asked | refuted, 0.17 s | not asked | proved, 0.25 s |
| T1.2-history | Any number of reads, skips, marks and resets in any order. | 27 and 0 of 2,916 | not asked | refuted, 88 s | not asked | proved, 2.5 s |
| T1.3-control | Two of four units, after one was read. | 0 and 0 of 1 | not asked | proved, 0.029 s | not asked | proved, 0.02 s |
| T1.4-false | A skip that gives whatever is asked. | 1 and 1 of 1 | not asked | refuted, 0.024 s | not asked | refuted, 0.022 s |

<!-- end -->

### T2

<!-- results:T2 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| T2.1-unmarked | After any reads and a reset that no mark preceded, everything comes once more and the hidden mark stays hidden. | 9,548 and 0 of 9,555 | not asked | refuted, 0.79 s | not asked | proved, 0.68 s |
| T2.2-marked | The same from a mark, which both sides kept. | 0 and 0 of 8,525 | not asked | proved, 0.93 s | not asked | proved, 1.1 s |
| T2.3-history | Any number of reads, skips, marks and resets in any order. | 149 and 0 of 960 | not asked | open: a loop in `StreamOpFlag$MaskBuilder.build` | not asked | open: a loop in `Study.history` |
| T2.4-control | A mark, one read and a reset behind a hidden mark. | 0 and 0 of 1 | not asked | proved, 0.16 s | not asked | proved, 0.1 s |
| T2.5-false | The hidden mark is the first thing seen after a reset. | 0 and 1 of 1 | not asked | refuted, 0.24 s. The opposite was asked. | not asked | refuted, 0.27 s |

<!-- end -->

### T3

<!-- results:T3 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| T3.1-reads | What the hook was told of any number of reads is what the delegate gave, over a stand-in of any length and progress. | 528 and 0 of 1,344 | not asked | open: a loop in `StreamOpFlag$MaskBuilder.build` | not asked | open: a loop in `StreamOpFlag$MaskBuilder.build` |
| T3.2-told | The same of two bulk reads and single ones to the end, over any bytes. | 1,216 and 0 of 1,408 | not asked | refuted, 2.3 s | not asked | proved, 2.7 s |
| T3.3-control | Bytes of value one are told alike as values and as counts. | 0 and 0 of 1 | not asked | proved, 0.19 s | not asked | proved, 0.18 s |
| T3.4-false | The hook is told a byte's value. | 0 and 1 of 1 | not asked | refuted, 0.38 s. The opposite was asked. | not asked | refuted, 0.22 s |

<!-- end -->

### T4

<!-- results:T4 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| T4.1-repeated | A byte written count times stands count times behind what was there, across the buffers the stream grows by. | 0 of 1,920 | no such code | no such code | not asked | proved, 1 s |
| T4.2-counted | The size after any number of bytes, whatever the first buffer was. | 0 of 24 | no such code | no such code | not asked | open: a loop in `AbstractByteArrayOutputStream.writeRepeat` |
| T4.3-control | Three bytes into a buffer of one. | 0 of 1 | no such code | no such code | not asked | proved, 0.073 s |
| T4.4-false | The count is the size, whatever was there. | 1 of 1 | no such code | no such code | not asked | refuted, 0.12 s |

<!-- end -->

### T5

<!-- results:T5 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| T5.1-over | Cursor, length and bytes after some bytes, a cursor put back among them, a slice from there and one byte more. | 486 and 0 of 1,800 | not asked | refuted, 2.1 s | not asked | proved, 3.6 s |
| T5.2-history | Cursor and length after any number of single and slice writes and of cursors put back. | 0 and 0 of 960 | not asked | open: a loop in `Study.history` | not asked | open: a loop in `Study.history` |
| T5.3-control | A slice behind the last byte. | 0 and 0 of 1 | not asked | proved, 0.065 s | not asked | proved, 0.077 s |
| T5.4-false | The cursor stays where the overwrite began. | 0 and 1 of 1 | not asked | refuted, 0.035 s. The opposite was asked. | not asked | refuted, 0.061 s |

<!-- end -->

### T6

<!-- results:T6 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| T6.1-bulk | Two bulk reads to any place, which may part a pair: the count is the UTF-8 length of the units given. | 1,440 and 0 of 2,256 | not asked | open: `Charset.newEncoder` | not asked | open: `Charset.newEncoder` |
| T6.2-single | The same one unit at a time. | 0 and 0 of 47 | not asked | open: `Charset.newEncoder` | not asked | open: `Charset.newEncoder` |
| T6.3-at-end | A read that reports the end moves neither count. Both sides look as if it did: the end is counted as a unit of three bytes. | 47 and 47 of 47 | not asked | open: `Charset.newEncoder` | not asked | open: `Charset.newEncoder` |
| T6.4-control | Two ASCII letters at the front of the array. | 0 and 0 of 1 | not asked | open: `Charset.newEncoder` | not asked | open: `Charset.newEncoder` |
| T6.5-false | A unit counts for a byte. | 1 and 1 of 1 | not asked | open: `Charset.newEncoder` | not asked | open: `Charset.newEncoder` |

<!-- end -->

## What stays open

| Questions | First barrier | Standing |
|---|---|---|
| I3.1, I3.3 to I3.5 | `Arrays.sort(char[])` in the startup of Jimfs's `PathType` | Answered without the file system in front by I3.2 and I3.6 to I3.8 |
| I4.1 to I4.5 | Startup of `Charsets` | Followed by I4.6 to I4.10, which observe it. All decided |
| I6.1 to I6.4 | Startup of `HttpLogging` and `HttpHeaders` | I6.5 decides the in-memory part. The converter has JVM answers only |
| I7.1 to I7.7, I7.12 | Startup of `SystemLimitException`, then the text of a number | Followed by I7.8 to I7.11 and I7.13 to I7.17. All decided |
| I1.8 | Time. The script's multiplications hide the claim | Followed by I1.10 and I1.11, both decided |
| I1.12 | None. It is false, and only after 999 steps | Has to stay unproved |
| T2.3, T3.1, T4.2, T5.2 | An iteration replaces what a field holds | Next |
| T6, all questions | `Charset.newEncoder()` | After that |

## What was run

| Batch | Checker | Jobs | Checking | Peak memory |
|---|---|---|---|---|
| [`baseline`](../../verification/batches/proof-03-baseline.json), 42 questions | `013c08c9b14c`, from `0dad3736c209` | 7 | 8 s | 0.5 GiB |
| [`coupled`](../../verification/batches/proof-03-coupled.json), 56 questions, set aside | `6d1e0d480896`, from `bff78b4223c9` | 7 | 359 s | 1.0 GiB |
| [`settled`](../../verification/batches/proof-03-settled.json), 67 questions | `6d0da4ffd8f8`, from `f4440633f5c2` | 7 | 806 s | 1.5 GiB |
| [`held-back`](../../verification/batches/proof-03-held-back.json), 26 questions | `6d0da4ffd8f8`, from `db7f4ad16d8b` | 6 | 110 s | 0.2 GiB |
| [`unmodified`](../../verification/batches/proof-03-unmodified.json), all 93 questions | `013c08c9b14c` | 13 | waiting | |

The baseline is cheap because it stops early. [The registration](../../verification/experiments/proof-03-stateful-io/registration.json) holds every question with its prediction, domain, bounds and 321,704 JVM points a side. The 25 questions that follow an earlier answer were tried once before they were registered, and it says so.

Two sets of jobs failed before any checker ran, and count for nothing. The first 13 of `unmodified` could not see the old checker's file, and the first job of T5 could not see its JDK. Both were gaps in what I had told the queue.

**Regressions.** The four proofs and four refutations of the baseline came out the same. The tests that the checker's changes reach passed, 2,471 over 220 targets, and all 70 recorded replays agree.

## Next

Let an iteration replace what a field holds: a buffer that grows, or one that is made at the first read. A trial version already finds the relations that T3.1 and T5.2 need. It has to show that it refuses an old buffer that is still held elsewhere before it is used.
