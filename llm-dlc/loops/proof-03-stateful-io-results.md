# Proof 03 · Prove what a reader consumed and what remains

**On 26 December the merged checker proved 319 sides, refuted 158 and left 95 open.**
Two further sides were for the JVM alone. A JVM reproduced all 158 refutations.
No proof contradicted a JVM refutation. The [comparison](merged-proof-answers.md#what-changed)
covers all 501 registered questions.

The [new jobs](#measurements-on-the-merged-checker) used `a9502fa5cfe7`,
binary `13c2c588cc0e`. Their `merged` answers replace the earlier batches and
the partial review in the current tables. Those earlier measurements remain as
history. The [54 proofs combining arithmetic and loop or array rules](merged-proof-answers.md#proofs-for-a-second-look)
and the two new U4 proofs warrant a second look.

**What the JDK promises of a stream was asked of 33 classes from 13 libraries, and six of them break it in ways their maintainers will want to know.** One is a regression in Commons IO that no release has yet. The others are in released versions of Commons IO, fastutil, Commons Text and Groovy. Each repeats in [plain calls on the released jars](#defects-found-in-other-projects), with no checker involved.

Thirteen classes keep the law through the registered histories [on a text of any length](#a-text-of-any-length). Each history uses a seed to generate operations. The proofs cover every seed and step count in the guard. The generator can restrict which sequences occur, as [T5](#t5) illustrates.

The stream laws use one thread and nonnegative requests. I1.6 and I1.9 separately test stepping backwards. The first buffered stream checks used a buffer of two units and a short text. [With buffers of 1–8,192 units](#buffers-of-any-size) 67 of 101 questions are decided. No class was changed for this, and nothing was reported to any project.

To inspect the evidence in a checkout with collected job outputs, run `python3 verification/experiments/proof-03-stateful-io/report.py`. In a separate workspace, supply the collected `runs` directory with `--runs DIR`. The report compares the available JVM counts and checker answers across batches. It fails on an incomplete JVM measurement, a disagreement or a refutation without a matching replay. Add `--case L1` for one case or `--open` for what an open claim stopped at.

| Set | Questions with a side | Unmodified checker | Now | What it is |
|---|---|---|---|---|
| [The seven named changes](#i1--how-far-did-the-underlying-reader-move) | 115 | 13 decided | 79 | I1 to I7. The merged jobs recovered ten CPIO answers and one I1 proof |
| [The held-back changes](#the-held-back-set) | 50 | 30 | 49 | Frozen before the checker saw them. 31 were decided at first |
| [One law, first set](#one-law-many-classes) | 67 | 41 | 63 | 15 classes of Commons IO, fastutil, Avro and Spring |
| [One law, unseen set](#one-law-many-classes) | 110 | 54 | 105 | 18 classes that no work on the checker had looked at. 76 were decided at first |
| [The same laws, any length](#a-text-of-any-length) | 129 | not asked | 114 | No bound on the text or on the caller's array |
| [Buffers of any size](#buffers-of-any-size) | 101 | not asked | 67 | A source that gives as little as it likes per call. Six classes are new |

**How to read the results.** The six rows above account for all 572 checker sides.
The 477 decisions include 30 new proofs and five new JVM-replayed refutations
relative to the latest stored answers. Four proofs and one refutation became open.
The [review](#review-of-the-checker) found false proofs on separate Java programs.
The current measurements check the frozen questions. They cannot certify a general
proof rule.

- **A bounded reader and its source stay in step through the scripted histories** ([Commons IO #860](#i1--how-far-did-the-underlying-reader-move)). I1.11 uses a stand-in source with a fixed positive cap on each skip. For every nonnegative `int` window and source length, the latest recorded checker proved the landing in 17 s and refuted the parent in 0.067 s.
- **The CPIO checksum failed on the parent in 47,208 of 65,280 JVM trials** ([Commons Compress #725](#i4--checksum-the-bytes-actually-delivered)). All these trials passed on the landing. The universal claim reopened when the checker stopped assuming a default charset. The [merged job](#measurements-on-the-merged-checker) proves it on the landing again and refutes it on the parent.
- **Avro #2282 still decodes the whole array behind a buffer** ([I7](#i7--equal-remaining-bytes-at-different-backing-offsets)). Position, limit and slice are ignored, each with a counterexample. The newest revision here, of May 2026, has the same code.

## Defects found in other projects

The checker refuted the law for the first four classes and for the reader of Commons Lang's deprecated `StrBuilder`, whose successor in Commons Text behaves the same. The registered JVM points first exposed Groovy's failure. Later checkers also refuted its skip law. [`PlainCalls.java`](../../verification/experiments/proof-03-stateful-io/PlainCalls.java) repeats all of them beside the JDK's own classes. They are [prepared for the user](../../verification/findings.md#vf-065-real-world-bugs-the-runs-found-in-other-projects-to-confirm-and-report) to report or dismiss.

| Class | Calls | Right | It gives | Seen on |
|---|---|---|---|---|
| Commons IO `UnsynchronizedBufferedReader` | Three reads of `abcdefghij`, then `skip(2)` | 2 | 5, the new position | 2.23.0-SNAPSHOT and `master` of 2026-12-21, since [#851](https://github.com/apache/commons-io/pull/851). Release 2.22.0 is right |
| fastutil `FastBufferedInputStream` over a file | With a buffer of 4: read, `skip(5)`, `position(5)`, read | `f` | `a`, from the old buffer | 8.5.19 |
| Commons IO `CircularBufferInputStream` | `mark(9)`, read, read, `reset()`, read | The first byte | The third byte | 2.21.0, 2.22.0 |
| Commons IO `UnsynchronizedBufferedInputStream` | Of 20,000 bytes: read, `mark(100)`, skip 10,000, `reset()` | Refuses, or 19,999 bytes are left | 18,190 are left | 2.21.0, 2.22.0 |
| Commons Text `TextStringBuilder.asReader()` | Two reads, then `skip(Long.MAX_VALUE)` | What is left | `ArithmeticException` | 1.15.0 |
| Groovy `CharSequenceReader` | The same | What is left | -1, and it stands one further back | 5.1.3 |

Not listed: Avro's `SeekableByteArrayInput.seek` after a mark, which AVRO-3748 repaired in 2024, streams that document -1 for a read of none at the end, and classes whose own documentation sets another rule. Two overflows that take [numbers near 2^31](#a-text-of-any-length) are worth a mention at most.

```sh
java -cp commons-io-2.22.0.jar:commons-text-1.15.0.jar:commons-lang3-3.22.0.jar:fastutil-8.5.19.jar:groovy-5.1.3.jar \
  verification/experiments/proof-03-stateful-io/PlainCalls.java
```

## One law, many classes

The law comes from the documentation of `InputStream` and `Reader` and names no class: a skip goes as far as it says, a read of none gives none, a reset refuses or brings back what was read, and a read of some gives the next units and touches nothing else. It keeps its own account of the position and compares each answer with the text. The first set asks [`Law`](../../verification/experiments/proof-03-stateful-io/shared/Law.java). The unseen set asks [`Promise`](../../verification/experiments/proof-03-stateful-io/shared/Promise.java), which asks for more, and [`Placed`](../../verification/experiments/proof-03-stateful-io/shared/Placed.java) for channels. Texts have up to four units here, over every value of each.

**What carried over.** The unseen classes are the fair test, because their questions and predictions were committed before a JVM or a checker was asked. The checker of that day decided 76 of 110. The unmodified one decides 54, so 22 answers come from what the seven changes had taught it. Nine of these are about any number of operations. Of the held-back changes, on the other hand, the unmodified checker already decides 30 of 48, and at first only one answer needed the new work: the unbounded history of [T1](#t1). All other gains there came after I had read where they stop.

The JVM samples missed the predicted break in L1.buffered-history. All 26,240 sampled histories passed, but the checker found a different input and the JVM reproduced the failure.

### The first set

<!-- results:laws -->

| Library | Class | Skip | Read of none | Reset to a mark | Reset without a mark | Any history |
|---|---|---|---|---|---|---|
| JDK | java.io.BufferedInputStream, for comparison | proved, 0.19 s | proved, 0.074 s | proved, 8 s | proved, 0.11 s |  |
| Commons IO | UnsynchronizedByteArrayInputStream | proved, 0.074 s | proved, 0.047 s | proved, 0.086 s | proved, 0.059 s | proved, 6.2 s, open at first |
| Commons IO | UnsynchronizedBufferedInputStream | proved, 0.08 s | proved, 0.057 s | refuted, 0.27 s. A JVM breaks 1,620 of 12,400 | proved, 0.081 s | refuted, 2.3 s |
| Commons IO | UnsynchronizedBufferedReader | refuted, 0.039 s. A JVM breaks 848 of 1,323 | proved, 0.048 s | proved, 9.2 s | proved, 0.039 s |  |
| Commons IO | CircularBufferInputStream | refuted, 0.16 s. A JVM breaks 152 of 1,323 | proved, 0.056 s | refuted, 0.14 s. A JVM breaks 6,725 of 12,400 | refuted, 0.13 s. A JVM breaks 108 of 188 |  |
| Commons IO | BoundedInputStream | proved, 0.27 s | refuted, 0.16 s. A JVM breaks 612 of 940 | proved, 0.48 s | proved, 0.075 s | proved, 4.1 s, open at first |
| Commons IO | NullInputStream | refuted, 0.057 s. A JVM breaks 54 of 135 | proved, 0.057 s | proved, 0.22 s | proved, 0.03 s |  |
| Commons IO | NullReader | refuted, 0.052 s. A JVM breaks 54 of 135 | proved, 0.055 s |  |  |  |
| Commons IO | CharSequenceInputStream | open: outside the fragment: Charset.defaultCharset | open: outside the fragment: Charset.defaultCharset | open: outside the fragment: Charset.defaultCharset | open: outside the fragment: Charset.defaultCharset. A JVM breaks 146 of 188 |  |
| Commons IO | SequenceReader | proved, 7.4 s | proved, 0.08 s |  |  |  |
| fastutil | FastByteArrayInputStream | proved, 0.088 s | proved, 0.085 s | proved, 0.18 s | proved, 0.087 s | proved, 3.6 s, open at first |
| fastutil | FastBufferedInputStream | proved, 0.89 s, open at first | proved, 0.078 s |  |  |  |
| Avro | ReusableByteBufferInputStream | proved, 0.098 s | refuted, 0.35 s. A JVM breaks 82 of 188 | proved, 0.32 s | proved, 0.077 s | proved, 4.4 s, open at first |
| Avro | ByteBufferInputStream | proved, 4.5 s | proved, 0.1 s |  |  |  |
| Spring | FastByteArrayOutputStream.getInputStream() | refuted, 0.29 s, open at first. A JVM breaks 441 of 1,323 | proved, 0.1 s, open at first |  |  |  |

| ID | Class | What else is asked | A JVM breaks | The checker |
|---|---|---|---|---|
| L1.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.033 s |
| L1.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.027 s |
| L1.buffered-rereads | UnsynchronizedBufferedInputStream | After a mark and more reads, a reset refuses or brings back everything behind the mark. | 0 of 2,480 | proved, 0.22 s |
| L2.buffered-positions | FastBufferedInputStream | After any reads and a skip the stream is put at any place of the text and goes on from there, as RepositionableStream says. | 534 of 4,959 | refuted, 1.4 s, open at first |
| L2.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.065 s |
| L2.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.098 s |
| L3.seekable-positions | SeekableByteArrayInput | A seek to any place of the text goes on from there, as SeekableInput says, also after a mark. | 298 of 1,102 | refuted, 0.27 s |
| L3.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.055 s |
| L3.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.38 s |
| L4.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.15 s, open at first |
| L4.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.14 s, open at first |
| L4.block-skips-int | FastByteArrayOutputStream.getInputStream() | After any reads a skip of no more than an int can ask goes as far as it says. | 0 of 882 | proved, 0.23 s, open at first |

<!-- end -->

### The unseen set

The table has the newest answers and marks those that were open at first. What stops the last five is [named below](#what-stays-open).

<!-- results:unseen -->

| Library | Class | Skip | Read of none | Read of some | Reset to a mark | Reset without a mark | Any history |
|---|---|---|---|---|---|---|---|
| Guava | ByteStreams.limit | proved, 0.18 s | refuted, 0.065 s. A JVM breaks 612 of 940 | proved, 0.77 s | proved, 0.69 s | proved, 0.12 s | proved, 12 s |
| Guava | CountingInputStream | proved, 0.093 s | refuted, 0.06 s. A JVM breaks 82 of 188 | proved, 0.21 s | proved, 0.087 s | proved, 0.073 s | proved, 2.5 s |
| Guava | ByteSource.concat | proved, 0.48 s | refuted, 0.15 s. A JVM breaks 294 of 698 | proved, 2 s |  |  | open: time |
| Guava | CharSource.wrap | proved, 0.12 s, open at first | refuted, 0.48 s, open at first. A JVM breaks 82 of 188 | proved, 0.3 s, open at first | proved, 0.16 s, open at first |  | open: the loops in `Promise.history`, `CharSequenceReader.read` |
| Guava | CharSource.concat | proved, 0.49 s, open at first | refuted, 0.39 s, open at first. A JVM breaks 294 of 698 | proved, 1.4 s, open at first |  |  | open: time |
| Jackson | ByteBufferBackedInputStream | proved, 0.21 s | refuted, 3.6 s. A JVM breaks 82 of 188 | proved, 0.18 s |  |  | proved, 2.1 s |
| Jackson | MergedStream | proved, 0.35 s | refuted, 0.12 s. A JVM breaks 212 of 510 | proved, 0.86 s |  |  | proved, 6.2 s, open at first |
| Jetty | ByteBufferInputStream | proved, 0.17 s | refuted, 3.3 s. A JVM breaks 82 of 188 | proved, 0.22 s |  |  | proved, 2.2 s |
| Woodstox | MergedReader | proved, 0.29 s | proved, 0.12 s | proved, 1.1 s |  |  | proved, 13 s, open at first |
| Groovy | CharSequenceReader | refuted, 3.2 s, open at first. A JVM breaks 464 of 1,323 | refuted, 3.3 s, open at first. A JVM breaks 82 of 188 | proved, 0.3 s, open at first | proved, 0.24 s, open at first |  | refuted, 3.3 s, open at first. A JVM breaks 9,141 of 26,240 |
| Spring | DataBufferInputStream | proved, 0.24 s | refuted, 3.7 s. A JVM breaks 82 of 188 | proved, 0.35 s | refuted, 3.6 s. A JVM breaks 2,480 of 12,400 | proved, 0.15 s | proved, 6.5 s |
| Netty | BoundedInputStream | proved, 0.18 s | refuted, 0.15 s. A JVM breaks 278 of 616 | proved, 0.38 s | refuted, 0.22 s, open at first. A JVM breaks 13,100 of 39,575 | refuted, 0.15 s, open at first. A JVM breaks 303 of 616 | refuted, 56 s, open at first. A JVM breaks 4,539 of 88,960 |
| Commons Lang | StrBuilder.asReader | refuted, 0.12 s. A JVM breaks 172 of 1,323 | proved, 0.048 s | proved, 0.42 s | proved, 0.12 s |  | refuted, 28 s. A JVM breaks 2,080 of 26,240 |
| HttpCore | ContentLengthInputStream | proved, 0.32 s | proved, 0.066 s | proved, 0.6 s |  |  | open: time |
| fastutil | FastMultiByteArrayInputStream | proved, 0.17 s | proved, 0.15 s | proved, 0.25 s |  |  | open: time |
| Commons IO | CharSequenceReader | proved, 0.11 s, open at first | proved, 0.071 s, open at first | proved, 0.38 s, open at first | proved, 0.15 s, open at first |  | proved, 24 s, open at first |

| Library | Class | Seek | Negative place | Cut | Write | Any history |
|---|---|---|---|---|---|---|
| Commons IO | ByteArraySeekableByteChannel | refuted, 0.4 s, open at first. A JVM breaks 1,640 of 4,510 | proved, 0.064 s, open at first | refuted, 0.46 s, open at first. A JVM breaks 1,148 of 3,157 | refuted, 0.31 s. A JVM breaks 1,260 of 10,332 | proved, 8.7 s |
| Commons Compress | SeekableInMemoryByteChannel | proved, 0.13 s | refuted, 0.7 s, open at first. A JVM breaks 752 of 752 | refuted, 0.67 s. A JVM breaks 574 of 3,157 | refuted, 0.75 s. A JVM breaks 1,260 of 10,332 | proved, 4.8 s |

| ID | Class | What else is asked | A JVM breaks | The checker |
|---|---|---|---|---|
| U1.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.052 s |
| U1.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.079 s |
| U2.merged-steady | MergedStream | Whether the stream can be marked does not change. | 308 of 510 | refuted, 0.13 s |
| U2.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.13 s |
| U2.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 3.1 s |
| U2.letters-skips-inside | CharSequenceReader | Before the end a skip of no more than an int can ask goes as far as it says. | 0 of 636 | proved, 0.14 s, open at first |
| U2.data-resets-some | DataBufferInputStream | A reset to a mark that was set for one unit or more brings back everything behind the mark, or refuses once more was asked for. | 0 of 9,920 | proved, 0.24 s |
| U2.capped-slices-any | BoundedInputStream | After any reads a read of some gives the next units, says how many, and leaves every other place of the array alone. | 1,050 of 14,100 | refuted, 4.6 s |
| U3.channel-seeks-int | ByteArraySeekableByteChannel | At any place that is not negative a read gives what is there, or the end, and moves on by what it gave. | 0 of 2,870 | proved, 0.1 s |
| U3.channel-cuts-int | ByteArraySeekableByteChannel | A cut takes away what is behind it, leaves a shorter text alone, and brings a place behind it back to it. | 0 of 2,009 | proved, 0.085 s |
| U3.channel-writes-some | ByteArraySeekableByteChannel | A write puts its bytes at its place, grows the text if it reaches further, and leaves everything else alone. | 0 of 7,749 | proved, 0.29 s |
| U3.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.066 s |
| U3.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.071 s |
| U3.builder-skips-int | StrBuilder.asReader | After any reads a skip of no more than an int can ask goes as far as it says. | 0 of 882 | proved, 0.078 s |
| U3.builder-history-int | StrBuilder.asReader | The same through any number of reads, skips of no more than an int can ask, marks and resets in any order. | 0 of 19,680 | proved, 1.9 s |
| U4.channel-cuts-int | SeekableInMemoryByteChannel | A cut takes away what is behind it, leaves a shorter text alone, and brings a place behind it back to it. | 0 of 2,009 | proved, 0.11 s |
| U4.channel-writes-some | SeekableInMemoryByteChannel | A write puts its bytes at its place, grows the text if it reaches further, and leaves everything else alone. | 0 of 7,749 | proved, 0.24 s |
| U4.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.051 s |
| U4.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.6 s |
| U5.slab-positions | FastMultiByteArrayInputStream | After any reads and a skip the stream is put at any place of the text and goes on from there, as RepositionableStream says. | 0 of 4,959 | proved, 0.4 s |
| U5.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.066 s |
| U5.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.072 s |
| U6.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.056 s, open at first |
| U6.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.23 s, open at first |

<!-- end -->

## A text of any length

With the bounds on text and caller array length removed, the first checker
decided 97 of 129 questions. The earlier full pass decided 110. The merged
checker decides 114, with 85 proofs and 29 JVM-replayed refutations.
The table below has thirteen classes with a proof for every registered history.
The JDK's `ByteArrayInputStream` and `CharArrayReader` serve as controls.

I had tried most of these questions on a build of the checker before I registered them. They show what it can do and are no independent test.

**Two of my predictions were wrong.** I had predicted that a read into the caller's array keeps the law everywhere. For two classes it fails with numbers near 2^31, where no registered point lies:

- Netty's internal `BoundedInputStream` with the limit `Integer.MAX_VALUE` computes `limit - read + 1`, which wraps around. The first bulk read throws an `IndexOutOfBoundsException`. Plain calls on JDK 21.0.13 repeat it for 4.2.20. With a limit one smaller there is no fault.
- Commons Lang's `StrBuilder.asReader()` computes `pos + len > size()`, which wraps around for an array of nearly 2^31 elements once three units were read. The checker says so, and so does the bytecode. No JVM was asked, since it would take an array of 4 GB.

**Fifteen sides are still open.** Eleven are in U1 and L3, including the difficulty
of following a position across consecutive sources. One remains in U3.
Two are in U4, where the checker stopped on formatted text in one measurement
and a memory-limit kill interrupted the other. Both were previously open.
Two other U4 sides gained proofs that need review of formatting and loop reasoning
together. The last open side is L1. Its `BoundedInputStream` history proof took
8.30 s in the earlier job and reached the 300 s limit in this one.

<!-- results:any-length -->

| Library | Class | Skip | Read of none | Read of some | Reset to a mark | Reset without a mark | Any history |
|---|---|---|---|---|---|---|---|
| JDK | java.io.ByteArrayInputStream, for comparison | proved, 0.13 s | refuted, 0.066 s. A JVM breaks 84 of 236 | proved, 0.13 s | proved, 0.47 s | proved, 0.2 s | proved, 0.81 s |
| JDK | java.io.CharArrayReader, for comparison | proved, 0.18 s | proved, 0.11 s | proved, 0.16 s | proved, 0.45 s |  | proved, 1 s |
| Commons IO | UnsynchronizedByteArrayInputStream | proved, 0.12 s | proved, 0.17 s | proved, 0.18 s | proved, 0.39 s | proved, 0.23 s | proved, 2 s |
| Commons IO | UnsynchronizedBufferedInputStream | proved, 0.72 s, open at first |  |  |  |  |  |
| Commons IO | BoundedInputStream | proved, 0.18 s | refuted, 0.18 s. A JVM breaks 634 of 988 | proved, 0.25 s | proved, 1.1 s | proved, 0.27 s | open: time |
| Commons IO | NullInputStream | refuted, 0.085 s. A JVM breaks 64 of 183 | proved, 0.17 s |  | proved, 0.57 s | proved, 0.17 s |  |
| Commons IO | NullReader | refuted, 0.031 s. A JVM breaks 67 of 183 | proved, 0.11 s |  |  |  |  |
| fastutil | FastByteArrayInputStream | proved, 0.18 s | proved, 0.13 s | proved, 0.15 s | proved, 0.84 s | proved, 0.58 s | proved, 1.2 s |
| Avro | ReusableByteBufferInputStream | proved, 0.34 s | refuted, 0.33 s. A JVM breaks 86 of 236 | proved, 0.21 s | proved, 0.77 s | proved, 0.43 s | proved, 2.8 s |
| Avro | ByteBufferInputStream | open: the loops in `Promise.reads`, `InputStream.skip`, `ByteBufferInputStream.getBuffer` | open: the loops in `Promise.reads`, `ByteBufferInputStream.getBuffer` | open: the loops in `Promise.reads`, `ByteBufferInputStream.getBuffer` |  |  | open: a candidate that needs a JVM |
| Spring | FastByteArrayOutputStream.getInputStream() | refuted, 0.22 s. A JVM breaks 451 of 1,371 | proved, 0.29 s | proved, 0.47 s |  |  | refuted, 0.39 s. A JVM breaks 2,510 of 26,288 |
| Guava | ByteStreams.limit | proved, 0.17 s | refuted, 0.077 s. A JVM breaks 624 of 988 | proved, 0.28 s | proved, 0.57 s | proved, 0.1 s | proved, 3 s, open at first |
| Guava | CountingInputStream | proved, 0.13 s | refuted, 0.061 s. A JVM breaks 84 of 236 | proved, 0.18 s | proved, 0.54 s | proved, 0.17 s | proved, 0.99 s |
| Guava | ByteSource.concat | open: the search for a smaller witness spent its work. The candidate was joinedSkips | refuted, 0.1 s. A JVM breaks 300 of 746 | open: the search for a smaller witness spent its work. The candidate was joinedSlices |  |  | open: time |
| Guava | CharSource.wrap | proved, 0.3 s | refuted, 0.31 s. A JVM breaks 85 of 236 | proved, 0.88 s, open at first | proved, 2 s |  | open: the loops in `Promise.history`, `CharSequenceReader.read` |
| Guava | CharSource.concat | open: the loops in `Promise.reads`, `MultiReader.skip` | refuted, 0.39 s. A JVM breaks 296 of 746 | open: the loops in `Promise.reads`, `CharSequenceReader.read` |  |  | open: time |
| Jackson | ByteBufferBackedInputStream | proved, 0.33 s | refuted, 4.9 s. A JVM breaks 83 of 236 | proved, 0.48 s |  |  | proved, 86 s, open at first |
| Jackson | MergedStream | proved, 0.37 s | refuted, 0.2 s. A JVM breaks 216 of 558 | proved, 0.87 s |  |  | proved, 9.3 s |
| Jetty | ByteBufferInputStream | proved, 0.44 s | refuted, 4.5 s. A JVM breaks 85 of 236 | proved, 0.28 s |  |  | proved, 84 s, open at first |
| Woodstox | MergedReader | proved, 0.33 s | proved, 0.29 s | proved, 0.44 s |  |  | proved, 5.5 s |
| Groovy | CharSequenceReader | refuted, 3.2 s. A JVM breaks 472 of 1,371 | refuted, 3.9 s. A JVM breaks 82 of 236 | proved, 0.73 s, open at first | proved, 1.9 s |  | refuted, 2.6 s. A JVM breaks 9,189 of 26,288 |
| Spring | DataBufferInputStream | proved, 0.34 s, open at first | refuted, 2.7 s. A JVM breaks 84 of 236 | proved, 0.46 s, open at first | refuted, 2.9 s. A JVM breaks 2,490 of 12,448 | proved, 0.83 s, open at first | proved, 3.4 s, open at first |
| Netty | BoundedInputStream | proved, 0.14 s | refuted, 3 s, open at first. A JVM breaks 282 of 664 | refuted, 2.8 s (not as predicted), open at first | refuted, 0.17 s. A JVM breaks 13,122 of 39,623 | refuted, 0.17 s. A JVM breaks 328 of 664 | refuted, 3.1 s. A JVM breaks 4,547 of 89,008 |
| Commons Lang | StrBuilder.asReader | refuted, 0.27 s. A JVM breaks 178 of 1,371 | proved, 0.82 s | open: a loop in `Promise.reads` | proved, 2.5 s |  | refuted, 0.39 s. A JVM breaks 2,088 of 26,288 |
| HttpCore | ContentLengthInputStream | open: outside the fragment: the text that String.format makes, a String whose text dep | proved, 1.5 s, open at first | proved, 2.9 s, open at first |  |  | open: the verifier was killed by signal 9: |
| Commons IO | CharSequenceReader | proved, 0.19 s | proved, 0.22 s | proved, 1.2 s, open at first | proved, 2.1 s |  | proved, 9.7 s, open at first |

| ID | Class | What else is asked | A JVM breaks | The checker |
|---|---|---|---|---|
| L3.seekable-positions-far | SeekableByteArrayInput | A seek to any place of the text goes on from there, as SeekableInput says, also after a mark. The text may have any length. | 424 of 1,150 | refuted, 0.077 s |
| L4.block-skips-int-far | FastByteArrayOutputStream.getInputStream() | After any reads a skip of no more than an int can ask goes as far as it says. The text may have any length. | 0 of 930 | proved, 0.26 s |
| U2.merged-steady-far | MergedStream | Whether the stream can be marked does not change. The text may have any length. | 333 of 558 | refuted, 0.15 s |
| U2.letters-skips-inside-far | CharSequenceReader | Before the end a skip of no more than an int can ask goes as far as it says. The text may have any length. | 0 of 684 | proved, 0.38 s |
| U2.data-resets-some-far | DataBufferInputStream | A reset to a mark that was set for one unit or more brings back everything behind the mark, or refuses once more was asked for. The text may have any length. | 0 of 9,968 | proved, 2.4 s, open at first |
| U3.builder-skips-int-far | StrBuilder.asReader | After any reads a skip of no more than an int can ask goes as far as it says. The text may have any length. | 0 of 930 | proved, 0.68 s |
| U3.builder-history-int-far | StrBuilder.asReader | The same through any number of reads, skips of no more than an int can ask, marks and resets in any order. The text may have any length. | 0 of 19,728 | proved, 7.9 s |

<!-- end -->

## Buffers of any size

The buffered streams above held two units, over a source that gave whatever it was asked for. Real ones hold thousands, over a source that gives what has arrived. These questions let the buffer hold 1 to 8,192 units and put no bound on the text. The source is [`Paced`](../../verification/experiments/proof-03-stateful-io/shared/Paced.java): the caller says of each call how far it may go at most, and a skip may stay where it is, as `InputStream` allows.

- **Known classes:** the buffered ones of the first set. I tried most of these rows on the checker before they were frozen.
- **New classes:** the JDK's two pushback streams, protobuf's `CodedInputStream`, Woodstox's `ISOLatinReader`, Avro's `BinaryDecoder` with the stream that it hands out, and ANTLR's `UnbufferedCharStream`. Rows and predictions come from their bytecode and were committed before a JVM or a checker was asked. Each question is asked of short texts and of any.

A decoder promises more than a stream. [`Whole`](../../verification/experiments/proof-03-stateful-io/shared/Whole.java) asks that a skip or a read of n moves exactly n, or refuses where fewer are left. From the bytecode I expected four of the new classes' promises to break. All four do, on a JVM and in the checker:

| Class | What breaks | Because |
|---|---|---|
| protobuf `CodedInputStream` | `skipRawBytes(n)` goes too far | When the source's skip gives 0 after some of the way is done, the decoder reads on, and passes all n again |
| Avro `BinaryDecoder` | `skipFixed(n)` refuses though n bytes are left | It takes the second 0 from the source's skip for the end, also where a skip in between moved |
| The stream that Avro's decoder hands out | `skip(n)` goes further than n | After a skip that went part of the way it asks the source for the whole way again |
| ANTLR `UnbufferedCharStream` | `seek` ahead stops one short | It fetches one character fewer than the place needs, unless that was looked at before |

These four are not among the [defects to report](#defects-found-in-other-projects) yet. I have not repeated them in plain calls on the released jars yet, or looked at the projects' trackers and main branches.

**The checker decided 67 of the 101 questions,** 51 proved and 16 refuted, and no answer contradicts a JVM. Two results are not what I had expected:

- **One question was wrong.** B1.lines-history-far is refuted. It marks with a limit of `Integer.MAX_VALUE`, and `BufferedReader` then makes a buffer that large. A JVM breaks it at 11,523 of 13,548 points.
- **fastutil has no answer.** The constructor of `FastBufferedInputStream` calls `Class.getMethod`, which the checker does not follow. All six of its questions stopped there.

Of the 53 sides left open in `paced-laws`, the merged jobs proved 19.
This matches the count from the [development trials](#what-changed-in-the-checker-and-which-changes-it-served).
The 34 remaining sides include the six involving `Class.getMethod`.

<!-- results:buffers -->

| Library | Class | Skip | Read of none | Read of some | Any history |
|---|---|---|---|---|---|
| JDK | java.io.PushbackInputStream | proved, 66 s | proved, 25 s | proved, 63 s |  |
| JDK | java.io.PushbackReader | proved, 14 s | proved, 7.8 s | proved, 16 s |  |
| Woodstox | ISOLatinReader | proved, 51 s | proved, 22 s | proved, 24 s | open: time |
| Avro | BinaryDecoder.inputStream() | refuted, 0.43 s. A JVM breaks 8 of 4,900 | proved, 24 s | proved, 50 s | open: time. A JVM breaks 40 of 27,000 |
| ANTLR | UnbufferedCharStream |  |  |  | open: the loops in `Streams.charsHistory`, `UnbufferedCharStream.fill` |

| ID | Class | What else is asked | A JVM breaks | The checker |
|---|---|---|---|---|
| B1.pushed-returns | java.io.PushbackInputStream | What was put back in one piece is read again, and then everything up to the end. | 0 of 450 | proved, 0.26 s |
| B1.pushed-returns-singly | java.io.PushbackInputStream | What was put back unit by unit is read again, and then everything up to the end. | 0 of 450 | proved, 0.45 s |
| B1.letters-returns | java.io.PushbackReader | What was put back in one piece is read again, and then everything up to the end. | 0 of 450 | proved, 0.14 s |
| B1.letters-returns-singly | java.io.PushbackReader | What was put back unit by unit is read again, and then everything up to the end. | 0 of 450 | proved, 0.3 s |
| B1.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.045 s |
| B1.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.19 s |
| B2.control | controls | Two of four bytes after one was read. | 0 of 1 | open: `Class.getMethod` |
| B2.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | open: `Class.getMethod` |
| B3.coded-skips-steady | CodedInputStream | After any reads a skip of n gives or passes exactly the next n units, or is refused where fewer are left. The source's skip moves before the end, however little. | 0 of 1,800 | proved, 57 s |
| B3.coded-takes | CodedInputStream | After any reads a read of n gives or passes exactly the next n units, or is refused where fewer are left. | 0 of 4,500 | open: a candidate that needs a JVM |
| B3.coded-history | CodedInputStream | Any number of reads, of exact skips and of exact reads in any order, each of no more than is left, over a source that moves. | 0 of 18,000 | open: a candidate that needs a JVM |
| B3.coded-limits | CodedInputStream | A limit behind p reads is an end for q reads, says how far it is, and goes away again. | 0 of 5,400 | proved, 184 s |
| B3.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.11 s |
| B3.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 2.7 s |
| B4.decoded-skips | BinaryDecoder | After any reads a skip of n gives or passes exactly the next n units, or is refused where fewer are left. | 18 of 1,200 | refuted, 1.6 s |
| B4.decoded-skips-steady | BinaryDecoder | After any reads a skip of n gives or passes exactly the next n units, or is refused where fewer are left. The source's skip moves before the end, however little. | 0 of 1,200 | proved, 35 s |
| B4.decoded-takes | BinaryDecoder | After any reads a read of n gives or passes exactly the next n units, or is refused where fewer are left. | 0 of 3,000 | proved, 41 s |
| B4.decoded-history | BinaryDecoder | Any number of reads, of exact skips and of exact reads in any order, each of no more than is left, over a source that moves. | 0 of 12,000 | open: a loop in `Whole.history` |
| B4.decoded-woven | BinaryDecoder | Each byte is decoded or read from the stream that the decoder hands out, as the script says, and is the next one. | 0 of 6,000 | open: a loop in `Streams.decodedWoven` |
| B4.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.056 s |
| B4.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.054 s |
| B4.handed-skips-prompt | BinaryDecoder.inputStream() | After any reads a skip goes as far as it says, and that is no further than asked or than there is, in the stream that is handed out after d bytes were decoded. The source goes as far as it is asked to. | 0 of 980 | proved, 5.9 s |
| B4.handed-history-prompt | BinaryDecoder.inputStream() | The same through any number of reads of one or of some, skips, marks and resets in any order, in the stream that is handed out after d bytes were decoded. The source goes as far as it is asked to. | 0 of 5,400 | open: time |
| B5.chars-looks | UnbufferedCharStream | After p units the k-th from there is what the text has there, or the end, and to look at it moves nothing. | 0 of 270 | proved, 0.23 s |
| B5.chars-returns | UnbufferedCharStream | A mark after p units brings back what q more consumed and what was looked at behind them, up to the end. | 0 of 315 | proved, 6.4 s |
| B5.chars-seeks | UnbufferedCharStream | After p units the stream is put at any place from there on, or at the end where the text does not reach so far. | 60 of 255 | refuted, 0.08 s |
| B5.chars-seeks-seen | UnbufferedCharStream | The same where what is at that place was looked at first. | 0 of 255 | proved, 1.7 s |
| B5.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.069 s |
| B5.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.17 s |

<!-- end -->

The same of any text, with a buffer of any size:

<!-- results:any-buffer -->

| Library | Class | Skip | Read of none | Read of some | Any history |
|---|---|---|---|---|---|
| JDK | java.io.BufferedInputStream | proved, 9.1 s, open at first | proved, 5.1 s, open at first | proved, 101 s, open at first | open: time |
| JDK | java.io.BufferedReader | proved, 8 s, open at first | proved, 1.4 s | proved, 30 s, open at first | refuted, 0.088 s (not as predicted). A JVM breaks 11,523 of 13,548 |
| Commons IO | UnsynchronizedBufferedInputStream | proved, 2.9 s | proved, 2 s | proved, 27 s, open at first | open: a loop in `Promise.history`. A JVM breaks 1,431 of 13,548 |
| Commons IO | UnsynchronizedBufferedReader | refuted, 0.13 s. A JVM breaks 1,293 of 2,148 | proved, 2.4 s | proved, 11 s, open at first |  |
| Commons IO | CircularBufferInputStream | refuted, 181 s. A JVM breaks 121 of 2,148 | open: a candidate that needs a JVM |  |  |
| JDK | java.io.PushbackInputStream | proved, 3.9 s, open at first | proved, 1.4 s, open at first | proved, 8.7 s, open at first |  |
| JDK | java.io.PushbackReader | proved, 0.55 s, open at first | proved, 0.36 s, open at first | proved, 1.3 s, open at first |  |
| fastutil | FastBufferedInputStream | open: `Class.getMethod` | open: `Class.getMethod` | open: `Class.getMethod` | open: `Class.getMethod` |
| Woodstox | ISOLatinReader | open: The tool's own checker's counterexample latinSkips | proved, 2 s | open: a loop in `Streams.latinSlices` | open: time |
| Avro | BinaryDecoder.inputStream() | refuted, 12 s. A JVM breaks 8 of 4,948 | open: the loops in `Promise.reads`, `Whole.reads` | open: a loop in `Promise.reads` | refuted, 57 s. A JVM breaks 40 of 27,048 |
| ANTLR | UnbufferedCharStream |  |  |  | open: the loops in `Streams.charsHistory`, `UnbufferedCharStream.fill` |

| ID | Class | What else is asked | A JVM breaks | The checker |
|---|---|---|---|---|
| B1.pushed-returns-far | java.io.PushbackInputStream | What was put back in one piece is read again, and then everything up to the end. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 0 of 498 | proved, 1 s, open at first |
| B1.pushed-returns-singly-far | java.io.PushbackInputStream | What was put back unit by unit is read again, and then everything up to the end. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 0 of 498 | open: the loops in `Promise.from`, `Streams.pushedReturnsSingly` |
| B1.letters-returns-far | java.io.PushbackReader | What was put back in one piece is read again, and then everything up to the end. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 0 of 498 | proved, 0.28 s, open at first |
| B1.letters-returns-singly-far | java.io.PushbackReader | What was put back unit by unit is read again, and then everything up to the end. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 0 of 498 | open: the loops in `Promise.from`, `Streams.lettersReturnsSingly` |
| B3.coded-skips-steady-far | CodedInputStream | After any reads a skip of n gives or passes exactly the next n units, or is refused where fewer are left. The source's skip moves before the end, however little. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 0 of 1,848 | proved, 27 s |
| B3.coded-takes-far | CodedInputStream | After any reads a read of n gives or passes exactly the next n units, or is refused where fewer are left. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 0 of 4,548 | open: a loop in `CodedInputStream$StreamDecoder.readRawBytesSlowPathRemainingChunks` |
| B3.coded-history-far | CodedInputStream | Any number of reads, of exact skips and of exact reads in any order, each of no more than is left, over a source that moves. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 0 of 18,048 | open: a candidate that needs a JVM |
| B3.coded-limits-far | CodedInputStream | A limit behind p reads is an end for q reads, says how far it is, and goes away again. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 0 of 5,448 | open: a candidate that needs a JVM |
| B4.decoded-skips-far | BinaryDecoder | After any reads a skip of n gives or passes exactly the next n units, or is refused where fewer are left. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 18 of 1,248 | refuted, 0.15 s |
| B4.decoded-skips-steady-far | BinaryDecoder | After any reads a skip of n gives or passes exactly the next n units, or is refused where fewer are left. The source's skip moves before the end, however little. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 0 of 1,248 | proved, 23 s, open at first |
| B4.decoded-takes-far | BinaryDecoder | After any reads a read of n gives or passes exactly the next n units, or is refused where fewer are left. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 0 of 3,048 | proved, 26 s, open at first |
| B4.decoded-history-far | BinaryDecoder | Any number of reads, of exact skips and of exact reads in any order, each of no more than is left, over a source that moves. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 0 of 12,048 | open: a loop in `Whole.history` |
| B4.decoded-woven-far | BinaryDecoder | Each byte is decoded or read from the stream that the decoder hands out, as the script says, and is the next one. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 0 of 6,048 | proved, 13 s, open at first |
| B4.handed-skips-prompt-far | BinaryDecoder.inputStream() | After any reads a skip goes as far as it says, and that is no further than asked or than there is, in the stream that is handed out after d bytes were decoded. The text may have any length, the buffer any size up to 8,192. The source goes as far as it is asked to. | 0 of 1,008 | open: a loop in `Promise.reads` |
| B4.handed-history-prompt-far | BinaryDecoder.inputStream() | The same through any number of reads of one or of some, skips, marks and resets in any order, in the stream that is handed out after d bytes were decoded. The text may have any length, the buffer any size up to 8,192. The source goes as far as it is asked to. | 0 of 5,428 | open: a loop in `Promise.history` |
| B5.chars-looks-far | UnbufferedCharStream | After p units the k-th from there is what the text has there, or the end, and to look at it moves nothing. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 0 of 318 | open: a loop in `UnbufferedCharStream.fill` |
| B5.chars-returns-far | UnbufferedCharStream | A mark after p units brings back what q more consumed and what was looked at behind them, up to the end. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 0 of 363 | open: a loop in `Streams.moves` |
| B5.chars-seeks-far | UnbufferedCharStream | After p units the stream is put at any place from there on, or at the end where the text does not reach so far. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 99 of 303 | refuted, 0.075 s |
| B5.chars-seeks-seen-far | UnbufferedCharStream | The same where what is at that place was looked at first. The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes. | 0 of 303 | open: a loop in `UnbufferedCharStream.fill` |

<!-- end -->

## What changed in the checker, and which changes it served

None of these steps names a library, and none adds an assumption that a proof doesn't state. Every answer on this page is strict: no gap is assumed.

| Change | Served | Where it refuses |
|---|---|---|
| **Counters that move together.** Past the loop bound the checker also searches for relations between two numbers: a fixed distance or an order. `6dde32318714` | I1 for any history. Then unchanged I2.6, I2.9, I5.6, and T1.2 of the held-back set. | An iteration that breaks a relation drops it. I1.12 parts at the thousandth step and is not proved. |
| **A relation with an excuse.** A relation or flag may fail once something else has happened, such as the source ending. `26ce0448de92` | Built for I1.11. Then unchanged I3.6 on Jimfs, whose stream sets a flag at the end. | Losing the excuse in a late iteration. |
| **Loops that replace their objects.** An iteration may put a new buffer in the place of an old one, or make an object at the first read. `0abbbd90b87e` | T2.3, T3.1 and T5.2, which stopped there. Then the unseen histories of Guava, Jackson, Jetty and Spring. | An old object that is still held elsewhere. |
| **Differences and strict orders.** What is left to deliver is at most what the window holds. A piece that is let go with its last unit has one left while it is held. `0abbbd90b87e`, `bebeb2a9a836` | Built for T4.2 and for the first law set. Then Jackson's `MergedStream` and Woodstox's `MergedReader` for the strict one. | An iteration that reaches the limit drops the strict form. |
| **Arrays of any length.** An array over the bound is its length and what was written, copied and filled. Of a caller's array each place has some value, and the same one at each reading. `8634fccbc20a` | The laws for a text of any length, and I7.15, where the input names the length to allocate | A pair of versions |
| **A buffer holds a piece of its text.** Of an array that a loop fills by copying from a caller's text, the checker keeps where in the text its content begins and how much of it there is, beside the loop's own numbers. `5f6cad3a0f8d` | A small reader with a buffer of any size up to 1,000, for any text and any number of reads. In the batch `buffers` 13 more questions about any length are decided, among them Spring's `DataBufferInputStream` and the skips of `UnsynchronizedBufferedInputStream` | An array filled place after place |
| **A buffer of any size, also one that is emptied.** An array of a computed size is one case and no longer a small and a large one. A count that no longer says what the buffer holds is stated with what excuses it: nothing is left to read. `40762d171484` | In tries, the skips and the reads of none of the JDK's `BufferedInputStream` and of Commons IO's `UnsynchronizedBufferedInputStream`, and reads into any slice through the JDK's `BufferedReader`, each for any text, any buffer up to 8,192 and any number of reads before | Reads into a slice through `BufferedInputStream`, which goes round a second loop. A ring buffer |
| **A few inputs go round first.** Up to 48 inputs run 16 times round a loop before anything is guessed about it, and what one of them breaks is not stated. `5f6cad3a0f8d` | Every history. In tries before the commit the 47 slowest proofs took mostly a half to a sixth of their time | Nothing rests on these runs. What is left is shown as before |
| **A short counterexample beside a long one.** One that is too long to write down no longer ends the search. `5f6cad3a0f8d` | U2.capped, whose first counterexample takes a long array | Where all are too long the claim stays open, and the reason names the length |
| **The JDK's own code from its image:** readers and streams of `java.io`, atomics and locks for one thread, both ends of a deque, sorted collections, the UTF-8 encoder, copies of a range | All cases. I3 for its locks, T6 for the encoder, the laws for most streams | A class with native code or an initializer that depends on the machine. More than one thread is not looked at. |
| **What a stream keeps beside its text.** A limit in a box, a listener, a buffer called as a `CharSequence`, a message from `String.format` that nobody reads | Made for the unseen classes after their first answers | A message whose text is read. |
| **A solver that starts afresh, and candidates asked one by one.** `c92818f3ab92` | I1.11 from 50 to 21 s, I2.4 from no answer to a proof, I4.6 | |
| **A default charset that is only kept.** What the JVM chose when it started is a reference that the checker knows nothing of. A field, a constructor or a static method of the application can take it. `5482ea1a9ffc` | In tries, I4.6 to I4.10 and 20 other questions about streams that Commons IO's builders make | Whatever depends on which charset it is, also a null test or a return |
| **Numbers answered as numbers.** With arrays of any length, what a question says of sums, differences and orders is worked out first by exact arithmetic on machine integers. The solver over bits has the rest. `4afa8eb0a445` | In tries every question about any length. The refutation of B4.handed-skips-far takes 4.5 s, and took 187 | Products of two numbers. A run recorded for a certificate |
| **A slice laid down piece by piece.** Of an array that a loop fills with a text's next units the checker keeps the piece that was laid down so far, also where the units are made wider on the way. `4afa8eb0a445` | In tries, reads into a slice for the JDK's `BufferedReader`, `BufferedInputStream` and both pushback streams, for two buffered classes of Commons IO and for Woodstox's reader. In the set before, U1.sequence, U2.letters and U6.window | A piece that grows downwards, as when units are put back one by one. A ring buffer. An `int[]` with a mark at its end |
| **What three numbers come to,** such as what is left to skip, the source's position and what the buffer has left. And what the code asks of two numbers, stated as the one or the other. `4afa8eb0a445` | In tries, the skips of the JDK's `BufferedReader` and `BufferedInputStream`, the exact skips of protobuf and Avro, and Avro's exact reads | Questions with a bound on their arrays. There a history of a stream took eight times as long with it |

**The last three rows describe development trials.** The author tried the questions one at a time before `4afa8eb0a445`. That build proved 19 of the 53 buffer questions that are open, and 3 of the 19 for a text of any length, each within 100 s. That trial reported that all 457 earlier decisions held. The [merged jobs](#measurements-on-the-merged-checker) lost five. The 82 quickest of those about any length take 41 s together, and took 120. Of nine others that I timed, eight got shorter, such as B4.handed-history-far with 42 s instead of 257. U2.wrapped-history-far got longer, 73 s instead of 57.

**Rules that were too broad, and what caught them.**

- The checker once took absent state, including a thread local's binding, for a field's default. The fixes are `5c2db76bfc81` and `7ca240dcf7cb`. The latter also fixed [merging a returned object of uncertain class](../../verification/findings.md#vf-162-a-proof-under---gaps-assume-could-take-a-returned-object-for-one-of-exactly-its-declared-class). That fault requires an assumed reference return. The raw checker outputs examined at review all report strict mode. The checks on the old batch are [below](#what-was-run).
- The interpreter that repeats counterexamples listed hash sets in the order in which their elements came, so it could confirm a difference that no JVM shows. It now runs the JDK's sorted collections and refuses to list what a JVM orders by hash (`bebeb2a9a836`). No recorded answer rests on it.
- A JVM run that ended because a class was missing on the class path counted as a refutation. I left a library out of a try, and the checker reported a violation of a law that holds. Such a run gives no answer now, and the reason names the class (`40762d171484`). No recorded answer names such an error.
- The part that makes a counterexample smaller could report an input on which the claim holds, because static state carried over between tries. It starts on a new machine now (`0abbbd90b87e`). No recorded input is affected.
- A draft of `4afa8eb0a445` stated what three numbers come to in every question. It passed all tests, and still U4.channel-history took 48 s instead of 5, and U3.channel-history had no answer after 60 s. Only the recorded answers showed that. The rule is now for arrays of any length alone.
- A draft of `5f6cad3a0f8d` proved a false statement. The [random programs](../../lib/tests/random_programs.rs) caught it before it was committed. The search leaves out what other statements already say. It took a statement for said that it had itself written into the state, so that no iteration was asked whether it keeps it. Such a statement is always asked about now, and two of the tests fail without that.

The checker is held to [small random programs](../../lib/tests/random_programs.rs) whose answers a JVM gave. For arrays of any length they are new. I put thirteen wrong versions of the array model in place, one at a time. My first set of claims noticed almost none of them, so I made the claims name exact values. Now that set notices eleven, and the unit tests notice all thirteen. Of the rules on loops and buffers in `5f6cad3a0f8d` I tried 25 wrong versions. The tests notice 24. The last one only lists assumptions that a proof does not need.

## I1 · How far did the underlying reader move?

[Commons IO #860](https://github.com/apache/commons-io/pull/860) · `cfe19ad9dcc9` → `e806e6b59269`

The account is a position and a window's end. After each step the wrapper's answer, the source's position and the account have to agree. The parent charges what was asked, so a short skip ends the wrapper early, and it lets the source run past the window. The landing passes the full and capped delegate checks on `012345`. The two-skip and history proofs use [Positions](../../verification/experiments/proof-03-stateful-io/shared/Positions.java), whose skip advances by the least of the request, the remaining length and one cap fixed for the history.

Two differences remain on the landing. After `mark(a)`, a skip passes the place where reads stop (I1.5), which was known. And a request to step back goes straight to the source without the count, so the window's end moves back too (I1.6, I1.9). The parent kept the end where it was, so this is new with the change. My prediction for the parent of I1.6 was wrong at one kind of input: `StringReader` answers 0 to a step back from its end.

I1.12 is a false claim that agrees with the truth for 999 steps. It has to stay unproved, and it does. The checker's candidates for it are no runs of the program, so it says nothing.

<!-- results:I1 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I1.4-full | Count, wrapper suffix and delegate position after skip(r) at every window and prefix of 012345, on a delegate that moves as far as asked. | 196 and 0 of 336 | open: constructor of `FilterReader` | refuted, 0.07 s | open: constructor of `FilterReader` | proved, 0.43 s |
| I1.4-capped | The same on a delegate that moves one character per skip. | 216 and 0 of 336 | open: constructor of `FilterReader` | refuted, 0.055 s | open: constructor of `FilterReader` | proved, 0.44 s |
| I1.5-marked | After mark(a), skip stops where repeated reads stop. The recorded divergence. | 1,838 and 931 of 2,352 | open: constructor of `FilterReader` | refuted, 0.051 s | open: constructor of `FilterReader` | refuted, 0.081 s |
| I1.6-back | A step back of k, which StringReader allows, keeps the window's end. Reader.skip promises nothing for a negative request. | 6 and 56 of 56 | open: constructor of `FilterReader` | refuted, 0.24 s (not as predicted) | open: constructor of `FilterReader` | refuted, 0.055 s |
| I1.7-any-source | Two skips over a stand-in source of any length and any progress per call. | 581 and 0 of 1,728 | open: constructor of `FilterReader` | refuted, 0.07 s | open: constructor of `FilterReader` | proved, 9.9 s |
| I1.8-any-history | Any number of reads and skips in any order over the same stand-in. | 920 and 0 of 1,080 | open: constructor of `FilterReader` | open: time | open: constructor of `FilterReader` | proved, 86 s |
| I1.2-control | Request 1 on the short delegate at limit 3. | 0 and 0 of 1 | open: constructor of `FilterReader` | proved, 0.039 s | open: constructor of `FilterReader` | proved, 0.052 s |
| I1.3-false | Charging the request ends the wrapper after one character. | 0 and 1 of 1 | open: constructor of `FilterReader` | refuted, 0.056 s. The opposite was asked. | open: constructor of `FilterReader` | refuted, 0.051 s |
| I1.9-back-inside | A step back of k from inside the text keeps the window's end. | 0 and 50 of 50 | open: constructor of `FilterReader` | proved, 0.36 s | open: constructor of `FilterReader` | refuted, 0.082 s |
| I1.10-any-history | Any number of reads and skips in any order over the stand-in. | 920 and 0 of 1,080 | open: constructor of `FilterReader` | refuted, 0.07 s | open: constructor of `FilterReader` | proved, 9.5 s |
| I1.11-any-length | The same over a source that may end before the window does. | 864 and 0 of 2,400 | open: constructor of `FilterReader` | refuted, 0.081 s | open: constructor of `FilterReader` | proved, 30 s |
| I1.12-late-drift | A false claim whose account and source part at the thousandth step. No relation found early may prove it. | 20 and 20 of 30 | open: constructor of `FilterReader` | refuted, 0.13 s | open: constructor of `FilterReader` | open: a loop in `History.drifts` |

<!-- end -->

## I2 · A filter must count characters that survive

[Commons IO #931](https://github.com/apache/commons-io/pull/931) · `31cc5e824df9` → `1af75d36371f`

Decided on both sides, over every 16-bit value of each character where the brief asked for three letters. On the landing a positive read makes progress or reports the end, a skip counts survivors, and discarded characters in front change nothing. I2.1 alternates two delegate caps of 1–3 characters, with a fixed caller length of 1–3. One bulk read past a run of discarded characters is proved for a run of any length up to 1,000,000,000.

I2.5 asks for something `Reader` never promises: that cells past the returned count keep the caller's values. Both sides write there.

<!-- results:I2 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I2.1-bulk | Progress or end on every positive read, exact survivors, untouched neighbours. Strict over every UTF-16 unit, JVM over {x, a, b}. | 18,608 and 0 of 29,511 | open: constructor of `FilterReader` | refuted, 0.33 s | open: constructor of `FilterReader` | proved, 12 s |
| I2.2-skip | skip counts survivors and leaves the next one. | 5,822 and 0 of 9,837 | open: constructor of `FilterReader` | refuted, 0.2 s | open: constructor of `FilterReader` | proved, 10 s |
| I2.3-none | A request of none at every cursor, the end included. | 0 and 0 of 8,201 | open: constructor of `FilterReader` | proved, 0.42 s | open: constructor of `FilterReader` | proved, 0.27 s |
| I2.4-prefix | Discarded characters in front change nothing after a skip. | 9,094 and 0 of 17,488 | open: constructor of `FilterReader` | refuted, 0.053 s | open: constructor of `FilterReader` | proved, 72 s |
| I2.5-residue | The requested cells past the returned count keep the caller's values. Reader's contract is silent. | 1,736 and 1,314 of 3,279 | open: constructor of `FilterReader` | refuted, 0.07 s | open: constructor of `FilterReader` | refuted, 0.15 s |
| I2.6-any-run | One bulk read past a run of discarded characters of any length, over a stand-in source. | 31 and 0 of 45 | open: constructor of `FilterReader` | refuted, 0.055 s | open: constructor of `FilterReader` | proved, 0.65 s |
| I2.7-control | Nothing to discard. | 0 and 0 of 1 | open: constructor of `FilterReader` | proved, 0.045 s | open: constructor of `FilterReader` | proved, 0.042 s |
| I2.8-false | Counting what was consumed gives two for xxa. | 1 and 1 of 1 | open: constructor of `FilterReader` | refuted, 0.062 s | open: constructor of `FilterReader` | refuted, 0.13 s |
| I2.9-any-reads | Any number of single reads through a filter that discards nothing. | 0 and 0 of 20 | open: constructor of `FilterReader` | proved, 0.52 s | open: constructor of `FilterReader` | proved, 0.41 s |

<!-- end -->

## I3 · A zero-length read after EOF

[Jimfs #435](https://github.com/google/jimfs/pull/435) · `f0dcab50faa6` → `0e5725b4d44e`

Two results that must stay apart. On the deployed stream over the deployed in-memory file, an empty read gives zero and changes nothing, whatever reads came before it. That is proved. Through `Files.newInputStream` there are only JVM observations, at every cursor and offset: 90 of 180 points fail on the parent and none on the landing. The checker stops there in the startup of the path classes, at `Arrays.sort(char[])`.

<!-- results:I3 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I3.1-empty | Files.newInputStream: zero, kept destination and the twin's later reads, at every cursor and offset. | 90 and 0 of 180 | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` |
| I3.2-memory | The deployed stream, file and disk without the file system in front, over any bytes. | 558 and 0 of 1,440 | open: `FileTime.fromMillis` | refuted, 0.83 s | open: `FileTime.fromMillis` | proved, 0.2 s |
| I3.3-grown | A stream that made an empty read sees bytes appended later as its twin does. | 90 and 0 of 360 | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` |
| I3.4-control | An empty read away from the end. | 0 and 0 of 1 | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` |
| I3.5-false | Reporting the end before looking at the request. | 0 and 1 of 1 | open: `Arrays.sort` | open: `Arrays.sort`. The opposite was asked. | open: `Arrays.sort` | open: `Arrays.sort` |
| I3.6-any-reads | Any number of reads in any order over any bytes, each single, empty or of up to three. Empty ones give zero and move nothing. | 1,473 and 0 of 4,960 | open: `FileTime.fromMillis` | refuted, 0.88 s | open: `FileTime.fromMillis` | proved, 8.9 s |
| I3.7-control | An empty read away from the end, on the memory-only stream. | 0 and 0 of 1 | open: `FileTime.fromMillis` | proved, 0.085 s | open: `FileTime.fromMillis` | proved, 0.072 s |
| I3.8-false | Reporting the end before looking at the request, there. | 0 and 1 of 1 | open: `FileTime.fromMillis` | refuted, 0.51 s. The opposite was asked. | open: `FileTime.fromMillis` | refuted, 0.44 s |

<!-- end -->

## I4 · Checksum the bytes actually delivered

[Commons Compress #725](https://github.com/apache/commons-compress/pull/725) · `a7a749f028a3` → `befbfe070270`

Both sides use the same reconstructed Commons IO snapshot from `e19519ad1a61`. I4.6–I4.10 specify UTF-8 and use the startup of `Charsets` observed on a JVM under `C.UTF-8`. The archive is built independently and holds two entries. On the landing, the registered JVM trials preserved data, neighbours, the quiet end and the second entry for alternating requests. Some splits, such as 1, 1, 2 on a four-byte payload, fall outside this pattern. The parent sums the first cells of the caller's array, whatever they hold, so it rejects a good entry and can accept a bad one. The JVM trials of I4.8 agree with that explanation.

**Why the ten strict answers reopened.** The [repeat](../../verification/jobs/2026/12/25/20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4.json) on `4af140cf348a` reproduced all 157,764 JVM points across both sides. Each strict attempt on I4.6–I4.10 stopped at `AbstractStreamBuilder.<init>:71`. The builder reads `Charset.defaultCharset()` before the caller supplies UTF-8. The observed initializer of `Charsets` cannot establish this separate runtime call. The five earlier proofs and five earlier refutations remain historical. The independent JVM observations still stand.

**The merged I4 job recovered all ten verdicts.** The five proofs state the
64 KiB JVM memory premise. They do not assume a particular default charset.
A JVM reproduced all five refutations. The builder carries the default until
the caller supplies UTF-8. The earlier full pass had the same results, and
[the partial review](#final-pass) had left all ten open.

To compare sides, run `python3 verification/experiments/proof-03-stateful-io/report.py --case I4 --labels buffers heap-only review-heap merged --open` with `--runs DIR` pointing to the collected runs.

<!-- results:I4 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I4.1-slice | Exact data, intact neighbours, a quiet end and a readable second entry. Strict over every byte, JVM over {0, 1, 128, 255}. | 47,208 and 0 of 65,280 | open: initializer of `Charsets` | open: `Charset.aliases` | open: initializer of `Charsets` | open: `Charset.aliases` |
| I4.2-corrupt | A checksum that is off by one is rejected whatever the caller's array held before. | 233 and 0 of 6,800 | open: initializer of `Charsets` | open: `Charset.aliases` | open: initializer of `Charsets` | open: `Charset.aliases` |
| I4.3-caller-bytes | The verdict is the sum of the array's first cells, the caller's own among them. | 0 and 4,758 of 6,800 | open: initializer of `Charsets` | open: `Charset.aliases` | open: initializer of `Charsets` | open: `Charset.aliases` |
| I4.4-control | The recorded payload at offset zero. | 0 and 0 of 1 | open: initializer of `Charsets` | open: `Charset.aliases` | open: initializer of `Charsets` | open: `Charset.aliases` |
| I4.5-false | Right bytes alone taken for validation. | 1 and 1 of 1 | open: initializer of `Charsets` | open: `Charset.aliases` | open: initializer of `Charsets` | open: `Charset.aliases` |
| I4.6-slice | Exact data, intact neighbours, a quiet end and a readable second entry. Strict over every byte, JVM over {0, 1, 128, 255}. | 47,208 and 0 of 65,280 | open: `String.equalsIgnoreCase` | refuted, 4 s | open: `String.equalsIgnoreCase` | proved, 141 s |
| I4.7-corrupt | A checksum that is off by one is rejected whatever the caller's array held before. | 233 and 0 of 6,800 | open: `String.equalsIgnoreCase` | refuted, 3.4 s | open: `String.equalsIgnoreCase` | proved, 3.5 s |
| I4.8-caller-bytes | The verdict is the sum of the array's first cells, the caller's own among them. | 0 and 4,758 of 6,800 | open: `String.equalsIgnoreCase` | proved, 3.5 s | open: `String.equalsIgnoreCase` | refuted, 3 s |
| I4.9-control | The recorded payload at offset zero. | 0 and 0 of 1 | open: `String.equalsIgnoreCase` | proved, 2.7 s | open: `String.equalsIgnoreCase` | proved, 2.7 s |
| I4.10-false | Right bytes alone taken for validation. | 1 and 1 of 1 | open: `String.equalsIgnoreCase` | refuted, 2.8 s | open: `String.equalsIgnoreCase` | refuted, 2.8 s |

<!-- end -->

## I5 · Count a write's length independently of its offset

[Spring Boot #52593](https://github.com/spring-projects/spring-boot/pull/52593) · `a938beab5f1d` → `979ccd4e9ff5`

The one case the checker could already decide. New is any number of empty writes before a real one. The archive question (I5.3) writes files and is an observation on a JVM, now on both sides: 15 of 19 points fail on the parent and none on the landing.

<!-- results:I5 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I5.1-writes | Up to three legal slices, empty ones among them: the size is the sum of lengths and the contents their concatenation. | 1,872 and 0 of 2,000 | refuted, 0.073 s | refuted, 0.082 s | proved, 0.61 s | proved, 0.79 s |
| I5.2-relayout | One write, two writes and a shifted window of a larger array agree. | 165 and 0 of 180 | refuted, 0.055 s | refuted, 0.081 s | proved, 0.2 s | proved, 0.26 s |
| I5.3-archive | A layer whose declared sizes an independent reader accepts, across the 4,099-byte memory limit. | 15 and 0 of 19 | JVM only | JVM only | JVM only | JVM only |
| I5.4-control | A write from offset zero. | 0 and 0 of 1 | proved, 0.077 s | proved, 0.054 s | proved, 0.053 s | proved, 0.077 s |
| I5.5-false | Taking the offset from the length. | 0 and 1 of 1 | refuted, 0.092 s | refuted, 0.097 s. The opposite was asked. | refuted, 0.064 s | refuted, 0.086 s |
| I5.6-any-empties | Any number of empty writes at an offset before one real write. | 24 and 0 of 44 | refuted, 0.096 s | refuted, 0.096 s | proved, 0.077 s | proved, 0.32 s |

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
| I6.5-bare | The deployed in-memory part with headers that hold nothing, over any bytes. | 546 and 0 of 547 | refuted, 4.8 s | refuted, 5.3 s | proved, 1.9 s | proved, 1.3 s |

<!-- end -->

## I7 · Equal remaining bytes at different backing offsets

[Avro #2282](https://github.com/apache/avro/pull/2282) · `4ec81bd0cdc8` → `3ea027ac26b4`

The converter is absent on the parent, so there is no answer for that side. On the landing I7.15 proves that a heap slice and its whole backing array give the same value and scale or the same exception class for arrays of up to four bytes. I7.8 proves correct decoding from byte zero for a one-byte unscaled value, a scale from −64 to 63 and up to three trailing bytes. Position, slice and limit each have a counterexample.

The frozen descriptions of I7.6 and I7.13 below say 12.30. The caller uses 123 at scale 2, which is 1.23. The scale comparison in I7.7 and I7.14 uses 1.20 and 1.2. Encoding 12.30 requires an unscaled value of 1,230, outside this caller's one-byte range.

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
| I7.8-from-start | The safe region: a view that starts at its array's first byte, whatever follows the value. | 0 of 168 | no such code | no such code | open: the static field `BigInteger.posConst` | proved, 1.1 s |
| I7.9-positioned | The same visible bytes behind a position. | 124 of 168 | no such code | no such code | open: the static field `BigInteger.posConst` | refuted, 1.1 s |
| I7.10-sliced | The same visible bytes in a slice. | 124 of 168 | no such code | no such code | open: the static field `BigInteger.posConst` | refuted, 1.2 s |
| I7.11-cut-short | A view that ends before the value does not decode to it. | 126 of 126 | no such code | no such code | open: the static field `BigInteger.posConst` | refuted, 0.96 s |
| I7.12-view-ignored | The mechanism: a view decodes to what its whole backing array decodes to. | 0 of 10,791 | no such code | no such code | open: the static field `BigInteger.ZERO` | open: `String.valueOf` |
| I7.13-control | 12.30 keeps its scale. | 0 of 1 | no such code | no such code | proved, 0.56 s | proved, 0.66 s |
| I7.14-false | Numeric equality taken for the same decimal. | 1 of 1 | no such code | no such code | open: the static field `BigInteger.posConst` | refuted, 0.96 s |
| I7.15-view-ignored | The mechanism: a view decodes to what its whole backing array decodes to. | 0 of 10,791 | no such code | no such code | open: the static field `BigInteger.ZERO` | proved, 2.4 s |
| I7.16-control | A byte of magnitude and a scale decode to a value, and an empty array to an exception. | 0 of 1 | no such code | no such code | open: constructor of `RuntimeException` | proved, 1.4 s |
| I7.17-false | Every array taken to decode to a value. | 1 of 1 | no such code | no such code | open: constructor of `RuntimeException` | refuted, 1.6 s |

<!-- end -->

## The held-back set

26 questions on six other changes, frozen before the checker was run on them. Both sides together make 48 answers. At first 31 were decided, 30 of which the unmodified checker decides as well. The checker was then improved with the remaining barriers in view. It decides 47 of the original 48 and both sides of the later T5.5, giving 49 of 50 in the overview.

| Case | Change | Outcome |
|---|---|---|
| T1 | [Commons IO #932](https://github.com/apache/commons-io/pull/932) `841736875c17` → `8b35938f9809`, a text reader's skip | All decided at first, the unbounded history included |
| T2 | [Commons IO #879](https://github.com/apache/commons-io/pull/879) `16bcc65a4931` → `4f1e3e564d0b`, a hidden byte order mark after a reset | All decided, the unbounded history since loops may replace objects |
| T3 | [Commons IO #905](https://github.com/apache/commons-io/pull/905) `b35bb9a9a407` → `c2114db0c6ab`, what a hook is told of each read | All decided, likewise |
| T4 | [Commons IO #868](https://github.com/apache/commons-io/pull/868) `274cd956de35` → `774079888218`, a byte written many times | All decided, the size after a million bytes since differences are related. The method is absent on the parent. |
| T5 | [fastutil #384](https://github.com/vigna/fastutil/pull/384) `a3d44187dca3` → `cbf3c2ec706d`, writing over old bytes | All decided but T5.2 on the parent, whose question was at fault |
| T6 | [Commons CSV #613](https://github.com/apache/commons-csv/pull/613) `d8e12423b471` → `871f7457b937`, byte positions of characters | All decided since the JDK's UTF-8 encoder runs |

**T5.2 asked less than it said.** None of the 40 sampled scripts moved the cursor back among the written bytes within 1,000 steps. The parent remains open. T5.5 restricts repositioning to the first 64 places and keeps the 1,000-step bound. The checker refuted the parent and proved the landing. A JVM broke the rule on 308 of 960 parent inputs and on none of the landing inputs.

T6.3 finds the same slip on both sides: a single read that reports the end adds three bytes to the count, since -1 as a character is encoded in three. The class is internal, and no caller of the public API was seen to notice.

### T1

<!-- results:T1 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T1.1-skipped | A skip gives what is left of any window after any reads, however much is asked, and the next read is the unit behind it. | 168 and 0 of 10,125 | refuted, 0.17 s | refuted, 0.36 s | proved, 0.25 s | proved, 0.43 s |
| T1.2-history | Any number of reads, skips, marks and resets in any order. | 27 and 0 of 2,916 | refuted, 88 s | refuted, 103 s | proved, 2.5 s | proved, 5 s |
| T1.3-control | Two of four units, after one was read. | 0 and 0 of 1 | proved, 0.029 s | proved, 0.053 s | proved, 0.02 s | proved, 0.035 s |
| T1.4-false | A skip that gives whatever is asked. | 1 and 1 of 1 | refuted, 0.024 s | refuted, 0.04 s | refuted, 0.022 s | refuted, 0.045 s |

<!-- end -->

### T2

<!-- results:T2 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T2.1-unmarked | After any reads and a reset that no mark preceded, everything comes once more and the hidden mark stays hidden. | 9,548 and 0 of 9,555 | refuted, 0.79 s | refuted, 0.48 s | proved, 0.68 s | proved, 1.2 s |
| T2.2-marked | The same from a mark, which both sides kept. | 0 and 0 of 8,525 | proved, 0.93 s | proved, 2.7 s | proved, 1.1 s | proved, 1.9 s |
| T2.3-history | Any number of reads, skips, marks and resets in any order. | 149 and 0 of 960 | open: a loop in `StreamOpFlag$MaskBuilder.build` | refuted, 0.4 s | open: a loop in `Study.history` | proved, 54 s |
| T2.4-control | A mark, one read and a reset behind a hidden mark. | 0 and 0 of 1 | proved, 0.16 s | proved, 0.12 s | proved, 0.1 s | proved, 0.12 s |
| T2.5-false | The hidden mark is the first thing seen after a reset. | 0 and 1 of 1 | refuted, 0.24 s | refuted, 0.33 s. The opposite was asked. | refuted, 0.27 s | refuted, 0.41 s |

<!-- end -->

### T3

<!-- results:T3 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T3.1-reads | What the hook was told of any number of reads is what the delegate gave, over a stand-in of any length and progress. | 528 and 0 of 1,344 | open: a loop in `StreamOpFlag$MaskBuilder.build` | refuted, 0.22 s | open: a loop in `StreamOpFlag$MaskBuilder.build` | proved, 24 s |
| T3.2-told | The same of two bulk reads and single ones to the end, over any bytes. | 1,216 and 0 of 1,408 | refuted, 2.3 s | refuted, 0.3 s | proved, 2.7 s | proved, 1.2 s |
| T3.3-control | Bytes of value one are told alike as values and as counts. | 0 and 0 of 1 | proved, 0.19 s | proved, 0.11 s | proved, 0.18 s | proved, 0.12 s |
| T3.4-false | The hook is told a byte's value. | 0 and 1 of 1 | refuted, 0.38 s | refuted, 0.22 s. The opposite was asked. | refuted, 0.22 s | refuted, 0.25 s |

<!-- end -->

### T4

<!-- results:T4 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T4.1-repeated | A byte written count times stands count times behind what was there, across the buffers the stream grows by. | 0 of 1,920 | no such code | no such code | proved, 1 s | proved, 1.2 s |
| T4.2-counted | The size after any number of bytes, whatever the first buffer was. | 0 of 24 | no such code | no such code | open: a loop in `AbstractByteArrayOutputStream.writeRepeat` | proved, 67 s |
| T4.3-control | Three bytes into a buffer of one. | 0 of 1 | no such code | no such code | proved, 0.073 s | proved, 0.038 s |
| T4.4-false | The count is the size, whatever was there. | 1 of 1 | no such code | no such code | refuted, 0.12 s | refuted, 0.11 s |

<!-- end -->

### T5

<!-- results:T5 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T5.1-over | Cursor, length and bytes after some bytes, a cursor put back among them, a slice from there and one byte more. | 486 and 0 of 1,800 | refuted, 2.1 s | refuted, 1.9 s | proved, 3.6 s | proved, 8.7 s |
| T5.2-history | Cursor and length after any number of single and slice writes and of cursors put back. | 0 and 0 of 960 | open: a loop in `Study.history` | open: a loop in `Study.history` | open: a loop in `Study.history` | proved, 2 s |
| T5.3-control | A slice behind the last byte. | 0 and 0 of 1 | proved, 0.065 s | proved, 0.079 s | proved, 0.077 s | proved, 0.063 s |
| T5.4-false | The cursor stays where the overwrite began. | 0 and 1 of 1 | refuted, 0.035 s | refuted, 0.072 s. The opposite was asked. | refuted, 0.061 s | refuted, 0.074 s |
| T5.5-any-place | Cursor and length after any number of single and slice writes and of cursors put back to one of the first 64 places. | 308 and 0 of 960 | not asked | refuted, 4 s | not asked | proved, 0.94 s |

<!-- end -->

### T6

<!-- results:T6 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T6.1-bulk | Two bulk reads to any place, which may part a pair: the count is the UTF-8 length of the units given. | 1,440 and 0 of 2,256 | open: `Charset.newEncoder` | refuted, 0.64 s | open: `Charset.newEncoder` | proved, 20 s |
| T6.2-single | The same one unit at a time. | 0 and 0 of 47 | open: `Charset.newEncoder` | proved, 0.67 s | open: `Charset.newEncoder` | proved, 0.67 s |
| T6.3-at-end | A read that reports the end moves neither count. Both sides look as if it did: the end is counted as a unit of three bytes. | 47 and 47 of 47 | open: `Charset.newEncoder` | refuted, 0.19 s | open: `Charset.newEncoder` | refuted, 0.26 s |
| T6.4-control | Two ASCII letters at the front of the array. | 0 and 0 of 1 | open: `Charset.newEncoder` | proved, 0.1 s | open: `Charset.newEncoder` | proved, 0.085 s |
| T6.5-false | A unit counts for a byte. | 1 and 1 of 1 | open: `Charset.newEncoder` | refuted, 0.19 s | open: `Charset.newEncoder` | refuted, 0.25 s |

<!-- end -->

## What stays open

| Questions | First barrier | Standing |
|---|---|---|
| I3.1, I3.3 to I3.5 | `Arrays.sort(char[])` in the startup of Jimfs's `PathType` | Answered without the file system in front by I3.2 and I3.6 to I3.8 |
| I4.1 to I4.5 | `Charset.aliases()` in the startup of `Charsets` | I4.6 to I4.10 observe that startup on a JVM |
| I4.6 to I4.10 | `Charset.defaultCharset()` in `AbstractStreamBuilder` | All ten decided in `merged` after reopening in `review-heap` |
| I6.1 to I6.4 | Startup of `HttpLogging` and `HttpHeaders` | I6.5 decides the in-memory part. The converter has JVM answers only |
| I7.1 to I7.7, I7.12 | Startup of `SystemLimitException`, then the text of a number | Followed by I7.8 to I7.11 and I7.13 to I7.17. All decided |
| I1.8 | Time. The script's multiplications hide the claim | Followed by I1.10 and I1.11, both decided |
| I1.12 | None. It is false, and only after 999 steps | Has to stay unproved |
| T5.2 on the parent | Time. The rule most likely holds there | Followed by T5.5 |
| U1.joined-history, U1.sequence-history, U1.readers-history | Time. Two sources one after the other make the position a sum | Open |
| U4.content-history, U5.slab-history | Time. A skip with a loop of its own, and an array of arrays | Open |
| 15 questions for a text of any length | [Listed there](#a-text-of-any-length) | Open |
| 34 questions about buffers of any size | Loop coverage, time and unsupported calls | [Open](#buffers-of-any-size) |

## What was run

In the earlier batches, I5, I6, L4, U2, U4, B3 and B5 ran on Temurin 25.0.5, the others on 21.0.13. Memory peaked at 2.1 GiB. The checker is named by the first digits of its SHA-256.

| Batch | Checker | Answers | Decided | Checking |
|---|---|---|---|---|
| [`baseline`](../../verification/batches/proof-03-baseline.json) | `013c08c9b14c`, unmodified, from `0dad3736c209` | 75 | 8 | 8 s |
| [`coupled`](../../verification/batches/proof-03-coupled.json), set aside | `6d1e0d480896`, from `bff78b4223c9` | 96 | 54 | 359 s |
| [`settled`](../../verification/batches/proof-03-settled.json) | `6d0da4ffd8f8`, from `f4440633f5c2` | 115 | 77 | 806 s |
| [`held-back`](../../verification/batches/proof-03-held-back.json), first answers | `6d0da4ffd8f8`, from `db7f4ad16d8b` | 48 | 31 | 110 s |
| [`unmodified`](../../verification/batches/proof-03-unmodified.json) | `013c08c9b14c` | 163 | 43 | 271 s |
| [`renewed`](../../verification/batches/proof-03-renewed.json) | `e1aba7baad63`, from `defefa717788` | 163 | 124 | 1,056 s |
| [`related`](../../verification/batches/proof-03-related.json) | `c569ccf840b9`, from `0003c9b05431` | 163 | 125 | 1,279 s |
| [`unmodified-laws`](../../verification/batches/proof-03-unmodified-laws.json) | `013c08c9b14c` | 67 | 41 | 109 s |
| [`laws`](../../verification/batches/proof-03-laws.json), first answers | `e1aba7baad63`, from `defefa717788` | 67 | 52 | 140 s |
| [`related-laws`](../../verification/batches/proof-03-related-laws.json) | `c569ccf840b9`, from `0003c9b05431` | 67 | 67 | 175 s |
| [`unmodified-unseen-laws`](../../verification/batches/proof-03-unmodified-unseen-laws.json) | `013c08c9b14c` | 110 | 54 | 80 s |
| [`unseen-laws`](../../verification/batches/proof-03-unseen-laws.json), first answers | `c569ccf840b9`, from `62aec1ca1177` | 110 | 76 | 948 s |
| [`any-length`](../../verification/batches/proof-03-any-length.json) | `b835e549aefb`, from `aa9f6399e4dd` | 165 | 126 | 2,013 s |
| [`any-length-laws`](../../verification/batches/proof-03-any-length-laws.json) | `b835e549aefb`, from `aa9f6399e4dd` | 306 | 268 | 7,944 s |
| [`buffers`](../../verification/batches/proof-03-buffers.json), [`buffers-laws`](../../verification/batches/proof-03-buffers-laws.json) | `cb9faced697e`, from `5f6cad3a0f8d` | 471 | 409 | 5,684 s |
| [`paced-laws`](../../verification/batches/proof-03-paced-laws.json), first answers | `ba55ff7b155d`, from `9a589ee944a1` | 101 | 48 | 9,936 s |
| [`heap-only`](../../verification/jobs/2026/12/25/20261225-184835-isolate-the-usable-heap-change-in-the-cp-b3883eb92cc7.json), diagnostic | `4cf9799aced8`, from `89bae68e7385` | 10 | 5 | 264 s |
| [`review-heap`](../../verification/jobs/2026/12/25/20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4.json) | `f6cfdc8e6bb4`, from `4af140cf348a` | 10 | 0 | 30 s |
| [`merged`](../../verification/batches/ask-merged-io.json) | `13c2c588cc0e`, from `a9502fa5cfe7` | 572 | 477 | 9,603 s |

[The registration](../../verification/experiments/proof-03-stateful-io/registration.json) holds all 501 questions with prediction, domain, bounds and the JVM points for each side. The merged results cover 4,980,398 point observations across all sides. A question is never changed once it was answered. A follow-up has an id of its own and names what it follows.

The first 13 jobs of `unmodified` lacked the baseline binary. Two attempts at T5 lacked `javac`. All 15 failed before checking and have passing replacements.

**Repetition after the fixes.** Compare `coupled` at `bff78b4223c9` with `settled` at `f4440633f5c2` using the inspection command above with `--labels coupled settled`. The latter revision contains both fixes. The registered statements, caller digests and deployments agree for the shared rows. All 96 checker rows recur. All 98 JVM measurements agree, including I5.3-archive on both sides, which ran on a JVM alone. The 24 proofs and 30 refutations keep their verdicts, and 38 stay open. Four open rows changed. The checker proved I1.11-any-length, I2.4-prefix and I3.2-memory on the landing and refuted I3.2-memory on the parent. The parent of I1.12-late-drift stayed open in `settled` and was refuted in `renewed`. Four refutations have different witnesses and the same verdict. These are I6.5-bare on the parent and I7.9-positioned, I7.10-sliced and I7.11-cut-short on the landing. Use the later evidence for decisions.

**Measured results for any length.** The two batches from `aa9f6399e4dd` ran 609,743 and 3,981,227 JVM points respectively, including the JVM-only questions. The first gave 63 proofs, 63 refutations and 39 open answers. The laws gave 190 proofs, 78 refutations and 38 open answers. No registered point broke a proved statement. Each of the 141 refutations has a matching single-point JVM replay on its own side. Run the inspection command with `--labels any-length any-length-laws` for those rows alone. The tables above include later measurements.

**Regressions.** T2.3-history on the landing and U1.limited-history ran out of 240 s in these batches after earlier proofs. The checker of `5f6cad3a0f8d` proved them in 32 and 12 s. It retained all 394 decisions and settled 15 more among the same 471 questions in 5,684 s of checking, against 9,957 s before. Development trials on later revisions do not establish coverage of the final checker.

## Review of the checker

The earlier review matched each of 140 available job receipts to its result and raw archive. Both gap-mode fields say strict on all 2,267 checker outputs, including repeats. The old and fixed `coupled` and `settled` jobs used the builds of library trees `2039a18cc4e0` and `82bcafa0e9e0` respectively. Each tree matches the job's source revision.

- `f5d809809a49` repeats induction when even one entry condition weakens. A heap join that would give two live objects the same allocation number now leaves the paths separate. A first write to unknown numeric state needs a separate state unless it is a field with a known default. Arithmetic outside JVM word widths goes to the bit solver.
- `6c7153f3e345` leaves clock identity to the JDK's `Instant.create`. A clock reading at zero can return `Instant.EPOCH`. The new [boundary cases](../../lib/tests/fixtures/loop-countermodels/README.md#boundary-cases-in-lolimits) each have a passing control and a JVM counterexample. None of the false claims was proved with early or late merging.
- [Review job](../../verification/jobs/2026/12/25/20261225-170400-compare-stateful-i-o-proofs-with-jvm-wit-a1aaf3b1eff6.json) on `6c7153f3e345` passed 45 tests across six steps in 6 min 4 s, peaking at 3.3 GiB. The generated JVM programs showed no wrong answer. The default refill seed gave one proof, three refutations and two open claims. Across 240 seeds the arithmetic test checked 4,671 refutations and 1,018 satisfying answers against the bit solver. The other 71 of 5,760 questions stayed open in the arithmetic procedure.

### Two false proofs found in review

- `c7c38a930f11` corrected [a false proof about successive loops](../../verification/findings.md#vf-164-a-later-loop-could-keep-two-changed-arrays-equal). The [old checker](../../verification/jobs/2026/12/25/20261225-173210-read-the-second-loop-comparison-as-text-b471af42f4f4.json) verified equality of two versions returning 1 and 2. A later loop that writes to the array must account for the change even if individual cells are unknown. The 2,267 recorded stream outcomes came from single-side checks. None used the paired rule.
- `30374af398da` bounded the search through repeated copies and joins. The [repeat](../../verification/jobs/2026/12/25/20261225-173212-compare-the-corrected-array-summaries-wi-19d40416eaec.json) refuted the paired claim at x = 0. All 71 tests passed. The first attempt to measure the old checker (`20261225-172220-measure-two-loops-writing-one-array-on-t-2bfdf844e2a8`) failed in the Python wrapper and supplied no verdict. Its replacement reads the output as text.
- `132b0a42cf87` requires strict mode in both the search and the stated proof. The report now checks a proof against a witness repeated by another batch, including inputs outside the sampled points.
- `9871ab90a1b8` fixed [a second false proof](../../verification/findings.md#vf-163-a-boolean-array-could-pass-for-a-byte-array). [The previous checker](../../verification/jobs/2026/12/25/20261225-173940-check-the-component-type-of-a-new-array-8acca23436d1.json) treated a new boolean array as a byte array. The JVM rejected a copy between them even at length zero. No registered stream caller directly allocates a boolean array. The records do not exclude an allocation in a callee.
- On `9871ab90a1b8` (library tree `c028e0fa2c9d`), [both strict claims](../../verification/jobs/2026/12/25/20261225-174441-recheck-both-false-array-claims-against-2a67e05c0472.json) were refuted. The two-loop witness was x = 0 and the mixed copy witness was n = 0. Both repeated in the interpreter and independently on the JVM. [All 73 tests](../../verification/jobs/2026/12/25/20261225-174439-test-stream-and-paired-proofs-after-corr-2593260745f3.json) passed in seven steps, with none skipped. The steps took 7 min and peaked at 3.3 GiB. The generated programs showed no disagreement with the JVM. The arithmetic decisions and open count matched the earlier review.

### Ten independent cases

The [baseline](../../verification/jobs/2026/12/25/20261225-181943-build-the-baseline-checker-for-the-ten-v-42c573eb5015.json) ran on `9ad09ed1b58c` (library tree `c028e0fa2c9d`). The [earlier repeat](../../verification/jobs/2026/12/25/20261225-185434-confirm-all-ten-cases-on-the-final-strea-36442fac09f9.json) ran on `3faa65e6fef1` (`aa451bf5f521`). The jobs compile the same Java files with parameter names and run the JVM controls separately. The data files in `verification/experiments/proof-03-stateful-io/review/` are `verdicts-before.json` and `final-verdicts-after.json`. Each holds the file digests, JVM results and a row for each of the 21 checks. In seven cases the baseline proved a claim contradicted by a JVM or dependent on a JVM setting. It aborted in one more. Two earlier corrections already held. The identical NaN control used bytecode identity. The other 20 checks used strict gap handling.

| Case | What the caller observes | Baseline | Final result |
|---|---|---|---|
| 1 | [Base64 after a loop](../../verification/findings.md#vf-171-base64-could-encode-stale-bytes) | False proof | Refuted for n = 30, also with full unwinding |
| 2 | Base64 after an unrelated allocation and a computed store | False proof | Open. The encoder refuses stale bytes |
| 3 | [A labelled continue](../../verification/findings.md#vf-170-a-labelled-continue-could-hide-the-rest-of-an-iteration) | False proof | Open at bounds 2 and 16. The JVM returns one at 5,000 |
| 4 | [A covered backward jump](../../verification/findings.md#vf-169-one-covered-back-edge-could-discard-a-loop-exit) | False proof | Refuted for a = b = c = 0, as for the small-product control |
| 5 | A weaker condition at entry | Refuted | Still refuted for q = 65,536 and n = 5,001 |
| 6 | [Boolean array type](../../verification/findings.md#vf-163-a-boolean-array-could-pass-for-a-byte-array) | Correct | All four checks agree with the JVM, including the failed cast |
| 7 | [Usable JVM memory](../../verification/findings.md#vf-168-configured-heap-limits-could-be-mistaken-for-usable-memory) | Proved under a floor that excludes a working JVM | Open. A 2 MiB heap gave 1,966,080 usable bytes |
| 8 | [The default charset](../../verification/findings.md#vf-167-an-unnamed-utf-8-default-could-determine-a-proof) | Two proofs with an implicit default | Both open. Under COMPAT in the C locale both results change |
| 9 | [Signed zeros](../../verification/findings.md#vf-166-equivalence-could-hide-the-sign-of-a-floating-zero) | Both widths reported equivalent | Both refuted at a = 0. NaNs still agree |
| 10 | [An oversized witness](../../verification/findings.md#vf-165-shortening-a-large-array-witness-could-abort-the-checker) | Abort or stale length | Open with an exit code of 1 and 70,001 elements at both bounds |

The [first repeat](../../verification/jobs/2026/12/25/20261225-183743-check-all-ten-java-verdict-cases-after-c-f8b7beacb108.json) on `4af140cf348a` and the [second](../../verification/jobs/2026/12/25/20261225-184426-repeat-java-counterexamples-after-separa-198c232d323f.json) on `b86070ea4e42` agreed with the final case results. The second revision separates choices used in arithmetic reasoning. A unit test demonstrated that the same bits first read as a zero extension and later as a sum reused names for different alternatives. No Java verdict is known to depend on that collision.

The [first suite](../../verification/jobs/2026/12/25/20261225-183746-check-the-corrected-java-verdicts-and-ge-0bc87f4158bb.json) and its [repeat](../../verification/jobs/2026/12/25/20261225-184424-retest-stream-and-arithmetic-choices-aft-d64c88e231f9.json) exposed the same extra failure. The harness tried to read a double array with an integer instruction. The [85-test suite](../../verification/jobs/2026/12/25/20261225-185432-test-stream-and-floating-array-regressio-bfa26e7335b7.json) checks the decoded instructions, scalar results, both array widths and distinct NaN payloads. The comparison step for the ten cases and their controls ran in 106 s. All 85 tests ran without skips or failures in 375 s, peaking at 3.1 GiB. The generated programs showed no JVM disagreement. Across 240 arithmetic seeds, 5,689 decisions agreed with the bit solver and 71 stayed open.

**Heap and charset dependencies.** Of 2,267 archived checker outputs, 50 named the old heap floor. These are ten I4 sides in each of `settled`, `renewed`, `related`, `any-length` and `buffers`. The [diagnostic](../../verification/jobs/2026/12/25/20261225-184835-isolate-the-usable-heap-change-in-the-cp-b3883eb92cc7.json) at `89bae68e7385` used the earlier UTF-8 default with the heap floors removed. It repeated all five refutations with JVM witnesses. The five proofs reopened on candidates that require an independent JVM memory observation. These were I4.6 and I4.7 on the landing, I4.8 on the parent and I4.9 on both sides. No JVM point contradicted them. This comparison does not identify which individual floor mattered. The [later check](#i4--checksum-the-bytes-actually-delivered) refused the charset lookup on all ten sides.

The [first submission](../../verification/jobs/2026/12/25/20261225-181547-repeat-ten-java-verdict-cases-before-cor-603b210b51b5.json) looked for an installed checker and stopped before the first case. The verification workload built the pinned checker for the replacement. The full slow selection ran only on the first review tree. The 501 registered questions and both sets of generated comparisons still need a run on the combined checker.

### Interpreter replay and arithmetic evidence

The [repeat on the review revision](../../verification/jobs/2026/12/25/20261225-192626-check-ten-java-cases-and-the-exact-loop-2815a5304bdb.json) checked the original 21 answers at `e2de711ce3e4` before further edits. The Java program digests, JVM observations, verdicts and counterexample inputs matched the previous comparison.

[Additional Java controls](../../verification/findings.md#vf-172-replay-could-lose-the-callers-array-or-list-observation) exposed replay errors in the same operations. The interpreter now distinguishes signed zeros, treats NaN payloads equally, hashes boolean arrays correctly and narrows boxed values as Java does. It refuses array overloads whose extra arguments it cannot honor. A list search calls `equals` on the query and sees replacements made by callbacks. Structural changes stop replay. The original claims and JVM measurements did not change.

The [new comparison](../../verification/jobs/2026/12/25/20261225-194503-repeat-the-ten-java-cases-with-the-repla-860c14b9898a.json) on `7bd6130eef4c` (library tree `eeea79a56ea4`) matched all 21 checks in 111 s. A 22nd check proved that `C.a1` returns zero or one for arrays up to 100,000 elements. Its proof and JSON report one answer from linear arithmetic and zero SAT calls. The small boolean control reported no arithmetic answers. The count includes implications found during loop search, even for candidates later discarded. The [regression suite](../../verification/jobs/2026/12/25/20261225-194501-check-the-interpreter-against-java-and-r-fb2e1f03f5cf.json) passed all 94 tests without skips in 572 s, peaking at 3.1 GiB. The generated programs showed no JVM disagreement. Of 5,760 arithmetic queries, 5,689 answers agreed with the bit solver and 71 stayed open.

Including the two CPIO checks, 142 receipts now match both their result files and their raw archives. All 2,287 checker answers used strict gap handling. The comparison found no conflict with a registered JVM point or an independently repeated counterexample. The heap-only comparison remains diagnostic. The tables still describe the named builds.

### Final pass

I read the review's changes to the checker against my own code and kept all of them. One had a cost that the review did not see. After `c12fd6ed837f` every call of `Charset.defaultCharset()` was a gap. Every stream that Commons IO's `AbstractStreamBuilder` makes reads the default, also where the caller names a charset afterwards. The initial count identified 20 more open answers, 18 of L1 about `BoundedInputStream` and `UnsynchronizedBufferedInputStream`, and two of B1.

- **The default charset is carried** (`5482ea1a9ffc`). A field, a local, an application constructor or a static application method can take it. Whatever depends on which charset it is stays open: a null test, a comparison, a return, an array store, an encoder or a text of it. The [control](../../lib/tests/fixtures/claims/claims/Defaults.java) has eleven such ways, and a JVM answers each differently under UTF-8 and under COMPAT in the C locale.
- **A JVM has at least 64 KiB** of total and of maximum memory. A result that asked for them states this. I measured 77 combinations of JDK 8, 17, 21 and 25, their collectors and the smallest heaps that they accept. The least figures were 1,048,576 bytes in total and 1,507,328 at most. Any claim about more memory stays open, and free memory may be zero.
- **The separate trials recovered the 30 answers they checked.** These were the ten CPIO sides and the 20 named above, tried individually on `5482ea1a9ffc`. Apart from the I4.6 landing, the trial reported at most 5 s per side. The trials were outside the queue. They missed four more L1 answers about `CharSequenceInputStream`. The merged job leaves those four open because the return depends on the JVM default charset. One earlier refutation still has 146 failures in 188 JVM points.
- **The merged L1 job also lost a history proof on time.** The earlier jobs and the individual trial used different builds. The measurements do not isolate the cause. Comparing the same side and limits on `5482ea1a9ffc` and the merged source would test whether the merge introduced the cost.
- **Other answers.** I asked a sample of 82 of the 457 decided questions, and no other answer was lost. The 457 answers use 23 covered loops, and the stricter rules of the review refuse none of them.
- **Tests.** On these sources 497 tests of the checker passed: all of `claims` and `observed_countermodels`, the unit tests, and the guards of the review's fixes in `loop_countermodels` and `pairing`. The quick checks passed too, with [one flaky test](../../verification/findings.md#vf-085-two-jbmc-stand-in-tests-are-flaky-in-the-default-run-while-a-run-works-beside-it) that has nothing to do with this work. The quick selection leaves out 1,636 slower tests. Except for those named here they were not run and wait for the merged checker.

The 19 faults that the review and this pass found are kept as [records](../regressions/) with the tests that guard them. Eleven were mine, and the loss above came with the review. Seven were in the checker already at `0dad3736c209`, from which this brief started.

To tell them apart I asked the review's small Java cases on each build. None of these claims holds. A JVM breaks each, and for the charset, the memory and the clock it depends on how or when the JVM runs.

| Claim | Unmodified, `0dad3736c209` | Mine, `4afa8eb0a445` | After the review and now |
|---|---|---|---|
| Base64 of an array that a covered loop filled | false proof | false proof | refuted |
| Base64 of an array beside a very large one | open | false proof | open |
| The default charset is UTF-8 | proved | proved | open |
| The JVM has 2 MiB of memory | open | proved | open |
| `Instant.now()` is never `Instant.EPOCH` | open | false proof | open |
| A new `boolean[]` is a `byte[]` | false proof | false proof | refuted |
| No array has more than 70,000 elements | killed at 4 GB | aborted | open, naming 70,001 |
| `lo.L.outer` and `lo.L.thrown`, a labelled continue | false proofs | false proofs | open |
| `lo.L.retry`, a scan that starts again | open | false proof | refuted |
| `lo.L.f2`, a weaker entry condition | open | false proof | refuted |
| `lo.L.g36`, a loop with no body | refuted | false proof | refuted |
| Two versions are equal that differ after a second loop | false proof | false proof | refuted |
| 0.0 and -0.0 are equal results | false proof | false proof | refuted |

## Left out of this commit

These parts of the work on the checker are not in the checkout, because they are not finished or no test of the checker notices them. They lie on this machine in `~/.cache/in-the-loop/agent-tmp/proof-03/left-out/`. The patches were prepared against `4afa8eb0a445`, one after the other.

| What | What it did in tries | What is missing | File |
|---|---|---|---|
| **`Class.getMethod` for a method that the class lacks.** It throws `NoSuchMethodException`, as a JVM does | The constructor of fastutil's `FastBufferedInputStream` goes on. With the other patch its skip, its reads of none and of some are proved for a buffer of any size | A test | `get-method.patch` |
| **Four additions to the search for invariants:** fixed numbers of objects far from the loop's frame, a second excuse for a relation, relations read off a single iteration, and an excuse that no sample shows | B4.handed-empties-far and B4.handed-skips-prompt-far of Avro are proved, and stay open without it | With any one of them switched off all claims of the new loop tests are still proved. With all four the skip in those tests takes 13 s to prove, and 9 s without them | `search-parts.patch` |
| **20 wrong versions** of the arithmetic and of the pieces laid down | Only three were asked, on an earlier draft. Two were noticed | A run that shows which the tests notice. They go on top of `wrong-versions-earlier.py` | `wrong-versions.py` |

One answer that an earlier draft gave did not come back. B4.handed-slices-far stays open even with the second patch, and I don't know why.

The merged jobs covered all 101 buffer questions. Still to do are a question about `BufferedReader` with a small mark limit in place of B1.lines-history-far, and plain calls for the [four breaks](#buffers-of-any-size) of protobuf, Avro and ANTLR.

## Next

The checker of proof-01 at `33ad3c1a1011` still verifies [two versions that differ after a second loop](../../verification/findings.md#vf-164-a-later-loop-could-keep-two-changed-arrays-equal) as equal. The correction is in this brief alone.

The [merged comparison](merged-proof-answers.md) now covers both sets of
registered questions and both random comparisons. Review the two U4 proofs,
the combined proof rules and the five L1 losses before drawing stronger conclusions.
Further work on the relation between a buffer and its text remains separate.


## Measurements on the merged checker

The 28 case jobs and the program controls used `a9502fa5cfe72169edaa4bdd3bcceb716e726f99`.
The receipts are recorded by `1b01ba89bb98d86d9818a51e85db29b094e5b1b3`.
The interpreter and random-program comparisons ran 97 tests in eleven steps,
up from 94 with the same commands. All passed.

The older B3 answers were read at `2157a6e54ddf`. That commit is available only
on the original machine. The current tables can be regenerated from `develop`.
Rechecking that part of the [historical comparison](merged-proof-answers.md#evidence-and-limits)
also requires the local commit.

<details>
<summary>28 case jobs and one program comparison</summary>

| Batch | Recorded job |
|---|---|
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-i1-e0b2b8ef`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-i1-e0b2b8ef/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-i2-5f21e40c`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-i2-5f21e40c/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-i3-620a659b`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-i3-620a659b/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-i4-73b3d3ec`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-i4-73b3d3ec/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-i5-bb425d34`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-i5-bb425d34/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-i6-825a50eb`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-i6-825a50eb/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-i7-86316fd1`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-i7-86316fd1/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-t1-a9355066`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-t1-a9355066/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-t2-14cc18cd`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-t2-14cc18cd/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-t3-9f26cb65`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-t3-9f26cb65/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-t4-b1672d7a`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-t4-b1672d7a/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-t5-b463ad2e`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-t5-b463ad2e/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-t6-2616546d`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-t6-2616546d/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-l1-468e2ac3`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-l1-468e2ac3/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-l2-c58f416d`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-l2-c58f416d/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-l3-b02f8daa`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-l3-b02f8daa/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-l4-aea388c1`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-l4-aea388c1/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-u1-13d164fd`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-u1-13d164fd/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-u2-c788e56b`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-u2-c788e56b/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-u3-c0babd51`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-u3-c0babd51/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-u4-65ff409d`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-u4-65ff409d/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-u5-7df3c763`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-u5-7df3c763/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-u6-5a6a0dca`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-u6-5a6a0dca/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-b1-a150bb5d`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-b1-a150bb5d/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-b2-58ab184c`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-b2-58ab184c/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-b3-acdfcb57`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-b3-acdfcb57/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-b4-21292c08`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-b4-21292c08/result.json) |
| [ask-merged-io](../../verification/batches/ask-merged-io.json) | [`20261226-155039-ask-merged-io-b5-1d7063a8`](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-b5-1d7063a8/result.json) |
| [ask-merged-programs](../../verification/batches/ask-merged-programs.json) | [`20261226-155039-ask-merged-programs-programs-d2b063af`](../../verification/results/2026/12/26/20261226-155039-ask-merged-programs-programs-d2b063af/result.json) |

</details>
