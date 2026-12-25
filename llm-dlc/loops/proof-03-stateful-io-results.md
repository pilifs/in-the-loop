# Proof 03 · Prove what a reader consumed and what remains

**What the JDK promises of a stream was asked of 33 classes from 13 libraries, and six of them break it in ways their maintainers will want to know.** One is a regression in Commons IO that no release has yet. The others are in released versions of Commons IO, fastutil, Commons Text and Groovy. Each repeats in [plain calls on the released jars](#defects-found-in-other-projects), with no checker involved.

For the classes that keep the promise the same law is a proof: through any number of reads, skips, marks and resets for most of those asked, and for eight of them also [on a text of any length](#a-text-of-any-length).

The limits: one thread, no negative request, and streams with a buffer of their own only with a buffer of two units and a short text. No class was changed for this, and nothing was reported to any project.

To inspect the evidence, run `python3 verification/experiments/proof-03-stateful-io/report.py`. It lists every question on both sides with a JVM's count and each checker's answer, and it fails if a checker and a JVM disagree. Add `--case L1` for one case or `--open` for what an open claim stopped at.

| Set | Questions with a side | Unmodified checker | Now | What it is |
|---|---|---|---|---|
| [The seven named changes](#i1--how-far-did-the-underlying-reader-move) | 115 | 13 decided | 78 | I1 to I7, both sides |
| [The held-back changes](#the-held-back-set) | 50 | 30 | 48 | Frozen before the checker saw them. 31 were decided at first |
| [One law, first set](#one-law-many-classes) | 67 | 41 | 67 | 15 classes of Commons IO, fastutil, Avro and Spring |
| [One law, unseen set](#one-law-many-classes) | 110 | 54 | 104 | 18 classes that no work on the checker had looked at. 76 were decided at first |
| [The same laws, any length](#a-text-of-any-length) | 129 | not asked | 97 | No bound on the text or on the caller's array |

No answer contradicts a JVM, and no question that the unmodified checker decided was lost. Two that an earlier state of this work had proved [ran out of time](#what-was-run). Three answers stand out:

- **A bounded reader and its source stay in step after any history** ([Commons IO #860](#i1--how-far-did-the-underlying-reader-move)). The landing is proved in 31 s for every window, a source of any length and any progress per call. The parent is refuted in 1 s.
- **A CPIO checksum covers the bytes that were delivered** ([Commons Compress #725](#i4--checksum-the-bytes-actually-delivered)), for every payload of one to four bytes, at each offset and in every split. The parent is refuted.
- **Avro #2282 still decodes the whole array behind a buffer** ([I7](#i7--equal-remaining-bytes-at-different-backing-offsets)). Position, limit and slice are ignored, each with a counterexample. The newest revision here, of May 2026, has the same code.

## Defects found in other projects

The checker refuted the law for the first four classes and for the reader of Commons Lang's deprecated `StrBuilder`, whose successor in Commons Text behaves the same. Groovy's was found by the registered JVM points, since the checker stopped at a call there. [`PlainCalls.java`](../../verification/experiments/proof-03-stateful-io/PlainCalls.java) repeats all of them beside the JDK's own classes. They are [prepared for the user](../../verification/findings.md#vf-065-real-world-bugs-the-runs-found-in-other-projects-to-confirm-and-report) to report or dismiss.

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

Every JVM answer came out as predicted from the bytecode, in both sets.

### The first set

<!-- results:laws -->

| Library | Class | Skip | Read of none | Reset to a mark | Reset without a mark | Any history |
|---|---|---|---|---|---|---|
| JDK | java.io.BufferedInputStream, for comparison | proved, 0.36 s | proved, 0.087 s | proved, 26 s | proved, 0.45 s |  |
| Commons IO | UnsynchronizedByteArrayInputStream | proved, 0.16 s | proved, 0.052 s | proved, 0.069 s | proved, 0.045 s | proved, 59 s, open at first |
| Commons IO | UnsynchronizedBufferedInputStream | proved, 0.21 s | proved, 0.24 s | refuted, 0.29 s. A JVM breaks 1,620 of 12,400 | proved, 0.047 s | refuted, 77 s |
| Commons IO | UnsynchronizedBufferedReader | refuted, 0.065 s. A JVM breaks 848 of 1,323 | proved, 0.06 s | proved, 31 s | proved, 0.21 s |  |
| Commons IO | CircularBufferInputStream | refuted, 0.54 s. A JVM breaks 152 of 1,323 | proved, 0.055 s | refuted, 0.67 s. A JVM breaks 6,725 of 12,400 | refuted, 0.25 s. A JVM breaks 108 of 188 |  |
| Commons IO | BoundedInputStream | proved, 0.73 s | refuted, 0.11 s. A JVM breaks 612 of 940 | proved, 0.6 s | proved, 0.12 s | proved, 42 s, open at first |
| Commons IO | NullInputStream | refuted, 0.056 s. A JVM breaks 54 of 135 | proved, 0.056 s | proved, 2.6 s | proved, 0.07 s |  |
| Commons IO | NullReader | refuted, 0.067 s. A JVM breaks 54 of 135 | proved, 0.055 s |  |  |  |
| Commons IO | CharSequenceInputStream | proved, 2.5 s, open at first | proved, 0.14 s, open at first | proved, 0.93 s, open at first | refuted, 0.26 s, open at first. A JVM breaks 146 of 188 |  |
| Commons IO | SequenceReader | proved, 18 s | proved, 0.096 s |  |  |  |
| fastutil | FastByteArrayInputStream | proved, 0.25 s | proved, 1 s | proved, 0.14 s | proved, 0.11 s | proved, 25 s, open at first |
| fastutil | FastBufferedInputStream | proved, 1.1 s, open at first | proved, 0.078 s |  |  |  |
| Avro | ReusableByteBufferInputStream | proved, 0.23 s | refuted, 0.46 s. A JVM breaks 82 of 188 | proved, 0.28 s | proved, 0.071 s | proved, 27 s, open at first |
| Avro | ByteBufferInputStream | proved, 17 s | proved, 0.12 s |  |  |  |
| Spring | FastByteArrayOutputStream.getInputStream() | refuted, 0.24 s, open at first. A JVM breaks 441 of 1,323 | proved, 0.15 s, open at first |  |  |  |

| ID | Class | What else is asked | A JVM breaks | The checker |
|---|---|---|---|---|
| L1.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.039 s |
| L1.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.062 s |
| L1.buffered-rereads | UnsynchronizedBufferedInputStream | After a mark and more reads, a reset refuses or brings back everything behind the mark. | 0 of 2,480 | proved, 0.28 s |
| L2.buffered-positions | FastBufferedInputStream | After any reads and a skip the stream is put at any place of the text and goes on from there, as RepositionableStream says. | 534 of 4,959 | refuted, 1.6 s, open at first |
| L2.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.068 s |
| L2.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.076 s |
| L3.seekable-positions | SeekableByteArrayInput | A seek to any place of the text goes on from there, as SeekableInput says, also after a mark. | 298 of 1,102 | refuted, 0.13 s |
| L3.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.057 s |
| L3.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.67 s |
| L4.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.12 s, open at first |
| L4.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.16 s, open at first |
| L4.block-skips-int | FastByteArrayOutputStream.getInputStream() | After any reads a skip of no more than an int can ask goes as far as it says. | 0 of 882 | proved, 0.22 s, open at first |

<!-- end -->

### The unseen set

The table has the newest answers and marks those that were open at first. What stops the last six is [named below](#what-stays-open).

<!-- results:unseen -->

| Library | Class | Skip | Read of none | Read of some | Reset to a mark | Reset without a mark | Any history |
|---|---|---|---|---|---|---|---|
| Guava | ByteStreams.limit | proved, 0.23 s | refuted, 0.12 s. A JVM breaks 612 of 940 | proved, 0.67 s | proved, 0.69 s | proved, 0.076 s | open: time |
| Guava | CountingInputStream | proved, 0.13 s | refuted, 0.18 s. A JVM breaks 82 of 188 | proved, 0.36 s | proved, 0.16 s | proved, 0.11 s | proved, 19 s |
| Guava | ByteSource.concat | proved, 0.98 s | refuted, 0.28 s. A JVM breaks 294 of 698 | proved, 4.6 s |  |  | open: time |
| Guava | CharSource.wrap | proved, 0.078 s, open at first | refuted, 0.39 s, open at first. A JVM breaks 82 of 188 | proved, 0.32 s, open at first | proved, 0.21 s, open at first |  | open: the loops in `Promise.history`, `CharSequenceReader.read` |
| Guava | CharSource.concat | proved, 1.1 s, open at first | refuted, 0.6 s, open at first. A JVM breaks 294 of 698 | proved, 2.6 s, open at first |  |  | open: time |
| Jackson | ByteBufferBackedInputStream | proved, 0.44 s | refuted, 4.1 s. A JVM breaks 82 of 188 | proved, 0.56 s |  |  | proved, 12 s |
| Jackson | MergedStream | proved, 0.56 s | refuted, 0.16 s. A JVM breaks 212 of 510 | proved, 1.5 s |  |  | proved, 26 s, open at first |
| Jetty | ByteBufferInputStream | proved, 0.95 s | refuted, 5 s. A JVM breaks 82 of 188 | proved, 0.25 s |  |  | proved, 14 s |
| Woodstox | MergedReader | proved, 0.64 s | proved, 0.56 s | proved, 1.2 s |  |  | proved, 27 s, open at first |
| Groovy | CharSequenceReader | refuted, 3.7 s, open at first. A JVM breaks 464 of 1,323 | refuted, 9.2 s, open at first. A JVM breaks 82 of 188 | proved, 0.68 s, open at first | proved, 0.23 s, open at first |  | refuted, 7.2 s, open at first. A JVM breaks 9,141 of 26,240 |
| Spring | DataBufferInputStream | proved, 1.1 s | refuted, 5.3 s. A JVM breaks 82 of 188 | proved, 0.78 s | refuted, 5.2 s. A JVM breaks 2,480 of 12,400 | proved, 0.12 s | proved, 18 s |
| Netty | BoundedInputStream | proved, 0.13 s | refuted, 0.14 s. A JVM breaks 278 of 616 | proved, 0.52 s | refuted, 0.18 s, open at first. A JVM breaks 13,100 of 39,575 | refuted, 0.2 s, open at first. A JVM breaks 303 of 616 | refuted, 23 s, open at first. A JVM breaks 4,539 of 88,960 |
| Commons Lang | StrBuilder.asReader | refuted, 0.13 s. A JVM breaks 172 of 1,323 | proved, 0.053 s | proved, 0.61 s | proved, 0.13 s |  | refuted, 1.3 s. A JVM breaks 2,080 of 26,240 |
| HttpCore | ContentLengthInputStream | proved, 0.42 s | proved, 0.067 s | proved, 1.5 s |  |  | open: time |
| fastutil | FastMultiByteArrayInputStream | proved, 0.15 s | proved, 0.099 s | proved, 0.39 s |  |  | open: time |
| Commons IO | CharSequenceReader | proved, 0.12 s, open at first | proved, 0.13 s, open at first | proved, 0.42 s, open at first | proved, 0.24 s, open at first |  | proved, 60 s, open at first |

| Library | Class | Seek | Negative place | Cut | Write | Any history |
|---|---|---|---|---|---|---|
| Commons IO | ByteArraySeekableByteChannel | refuted, 1.2 s, open at first. A JVM breaks 1,640 of 4,510 | proved, 0.068 s, open at first | refuted, 0.52 s, open at first. A JVM breaks 1,148 of 3,157 | refuted, 0.75 s. A JVM breaks 1,260 of 10,332 | proved, 40 s |
| Commons Compress | SeekableInMemoryByteChannel | proved, 0.14 s | refuted, 1.2 s, open at first. A JVM breaks 752 of 752 | refuted, 0.76 s. A JVM breaks 574 of 3,157 | refuted, 2.1 s. A JVM breaks 1,260 of 10,332 | proved, 43 s |

| ID | Class | What else is asked | A JVM breaks | The checker |
|---|---|---|---|---|
| U1.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.059 s |
| U1.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.072 s |
| U2.merged-steady | MergedStream | Whether the stream can be marked does not change. | 308 of 510 | refuted, 0.14 s |
| U2.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.14 s |
| U2.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 3.6 s |
| U2.letters-skips-inside | CharSequenceReader | Before the end a skip of no more than an int can ask goes as far as it says. | 0 of 636 | proved, 0.16 s, open at first |
| U2.data-resets-some | DataBufferInputStream | A reset to a mark that was set for one unit or more brings back everything behind the mark, or refuses once more was asked for. | 0 of 9,920 | proved, 0.26 s |
| U2.capped-slices-any | BoundedInputStream | After any reads a read of some gives the next units, says how many, and leaves every other place of the array alone. | 1,050 of 14,100 | refuted, 3.8 s |
| U3.channel-seeks-int | ByteArraySeekableByteChannel | At any place that is not negative a read gives what is there, or the end, and moves on by what it gave. | 0 of 2,870 | proved, 0.41 s |
| U3.channel-cuts-int | ByteArraySeekableByteChannel | A cut takes away what is behind it, leaves a shorter text alone, and brings a place behind it back to it. | 0 of 2,009 | proved, 0.087 s |
| U3.channel-writes-some | ByteArraySeekableByteChannel | A write puts its bytes at its place, grows the text if it reaches further, and leaves everything else alone. | 0 of 7,749 | proved, 0.25 s |
| U3.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.13 s |
| U3.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.089 s |
| U3.builder-skips-int | StrBuilder.asReader | After any reads a skip of no more than an int can ask goes as far as it says. | 0 of 882 | proved, 0.095 s |
| U3.builder-history-int | StrBuilder.asReader | The same through any number of reads, skips of no more than an int can ask, marks and resets in any order. | 0 of 19,680 | proved, 17 s |
| U4.channel-cuts-int | SeekableInMemoryByteChannel | A cut takes away what is behind it, leaves a shorter text alone, and brings a place behind it back to it. | 0 of 2,009 | proved, 0.3 s |
| U4.channel-writes-some | SeekableInMemoryByteChannel | A write puts its bytes at its place, grows the text if it reaches further, and leaves everything else alone. | 0 of 7,749 | proved, 0.31 s |
| U4.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.12 s |
| U4.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 1.7 s |
| U5.slab-positions | FastMultiByteArrayInputStream | After any reads and a skip the stream is put at any place of the text and goes on from there, as RepositionableStream says. | 0 of 4,959 | proved, 0.31 s |
| U5.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.13 s |
| U5.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.1 s |
| U6.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.063 s, open at first |
| U6.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.16 s, open at first |

<!-- end -->

## A text of any length

The same laws with every bound on the text and on the caller's array taken away. The first checker that was asked decided 97 of 129 questions: 70 proved, 27 refuted. Eight classes keep the law through any history on a text of any length. Two of them are the JDK's own `ByteArrayInputStream` and `CharArrayReader`, which stand beside the others as a control.

I had tried most of these questions on a build of the checker before I registered them. They show what it can do and are no independent test.

**Two of my predictions were wrong.** I had predicted that a read into the caller's array keeps the law everywhere. For two classes it fails with numbers near 2^31, where no registered point lies:

- Netty's internal `BoundedInputStream` with the limit `Integer.MAX_VALUE` computes `limit - read + 1`, which wraps around. The first bulk read throws an `IndexOutOfBoundsException`. Plain calls on JDK 21.0.13 repeat it for 4.2.20. With a limit one smaller there is no fault.
- Commons Lang's `StrBuilder.asReader()` computes `pos + len > size()`, which wraps around for an array of nearly 2^31 elements once three units were read. The checker says so, and so does the bytecode. No JVM was asked, since it would take an array of 4 GB.

**What stops the 32 open ones,** by the first barrier:

- **Time, for twelve.** Ten of them are histories.
- **An array that a loop fills.** A stream fills its own buffer again and again, or the caller's array is filled place after place. The checker kept no link between such an array and the text. [Since `5f6cad3a0f8d`](#what-changed-in-the-checker-and-which-changes-it-served) it keeps one for a buffer that is filled by copying.
- **Two sources one after the other.** The position is then a sum over both, which is not followed yet.
- **A message read as text,** which `String.format` made, in three questions about HttpCore.
- **A counterexample that is too long to write down,** for three. For Netty's read of none there is a short one too, which is looked for now.

The batch `buffers` asks all of them again.

<!-- results:any-length -->

| Library | Class | Skip | Read of none | Read of some | Reset to a mark | Reset without a mark | Any history |
|---|---|---|---|---|---|---|---|
| JDK | java.io.ByteArrayInputStream, for comparison | proved, 0.43 s | refuted, 0.098 s. A JVM breaks 84 of 236 | proved, 1.7 s | proved, 1.2 s | proved, 0.68 s | proved, 33 s |
| JDK | java.io.CharArrayReader, for comparison | proved, 0.31 s | proved, 0.68 s | proved, 2 s | proved, 2.1 s |  | proved, 54 s |
| Commons IO | UnsynchronizedByteArrayInputStream | proved, 0.36 s | proved, 0.98 s | proved, 2 s | proved, 1.2 s | proved, 0.82 s | proved, 82 s |
| Commons IO | UnsynchronizedBufferedInputStream | open: a loop in `Promise.reads` |  |  |  |  |  |
| Commons IO | BoundedInputStream | proved, 4.1 s | refuted, 0.17 s. A JVM breaks 634 of 988 | proved, 11 s | proved, 13 s | proved, 5 s | open: time |
| Commons IO | NullInputStream | refuted, 0.39 s. A JVM breaks 64 of 183 | proved, 0.94 s |  | proved, 13 s | proved, 1.9 s |  |
| Commons IO | NullReader | refuted, 0.36 s. A JVM breaks 67 of 183 | proved, 0.71 s |  |  |  |  |
| fastutil | FastByteArrayInputStream | proved, 0.46 s | proved, 0.64 s | proved, 2.8 s | proved, 2.2 s | proved, 0.65 s | proved, 29 s |
| Avro | ReusableByteBufferInputStream | proved, 1.1 s | refuted, 1.2 s. A JVM breaks 86 of 236 | proved, 1.8 s | proved, 1.9 s | proved, 0.72 s | proved, 39 s |
| Avro | ByteBufferInputStream | open: the loops in `Promise.reads`, `InputStream.skip`, `ByteBufferInputStream.getBuffer` | open: the loops in `Promise.reads`, `ByteBufferInputStream.getBuffer` | open: the loops in `Promise.reads`, `ByteBufferInputStream.getBuffer` |  |  | open: time |
| Spring | FastByteArrayOutputStream.getInputStream() | refuted, 0.32 s. A JVM breaks 451 of 1,371 | proved, 2.1 s | proved, 12 s |  |  | refuted, 0.41 s. A JVM breaks 2,510 of 26,288 |
| Guava | ByteStreams.limit | proved, 8.3 s | refuted, 0.27 s. A JVM breaks 624 of 988 | proved, 5.6 s | proved, 19 s | proved, 2.3 s | open: time |
| Guava | CountingInputStream | proved, 1.4 s | refuted, 0.065 s. A JVM breaks 84 of 236 | proved, 1.9 s | proved, 1.4 s | proved, 1.1 s | proved, 34 s |
| Guava | ByteSource.concat | open: the loops in `Promise.reads`, `MultiInputStream.read` | refuted, 0.1 s. A JVM breaks 300 of 746 | open: the loops in `Promise.reads`, `MultiInputStream.read` |  |  | open: time |
| Guava | CharSource.wrap | proved, 0.56 s | refuted, 0.5 s. A JVM breaks 85 of 236 | open: the loops in `Promise.reads`, `CharSequenceReader.read` | proved, 7.8 s |  | open: the loops in `Promise.history`, `CharSequenceReader.read` |
| Guava | CharSource.concat | open: time | refuted, 0.52 s. A JVM breaks 296 of 746 | open: time |  |  | open: time |
| Jackson | ByteBufferBackedInputStream | proved, 6.6 s | refuted, 3.5 s. A JVM breaks 83 of 236 | proved, 1.5 s |  |  | open: time |
| Jackson | MergedStream | proved, 6.4 s | refuted, 0.14 s. A JVM breaks 216 of 558 | proved, 12 s |  |  | proved, 116 s |
| Jetty | ByteBufferInputStream | proved, 8.5 s | refuted, 5.6 s. A JVM breaks 85 of 236 | proved, 1.9 s |  |  | open: time |
| Woodstox | MergedReader | proved, 10 s | proved, 7 s | proved, 16 s |  |  | proved, 114 s |
| Groovy | CharSequenceReader | refuted, 3.9 s. A JVM breaks 472 of 1,371 | refuted, 3.8 s. A JVM breaks 82 of 236 | open: the loops in `Promise.reads`, `CharSequenceReader.read` | proved, 4.8 s |  | refuted, 5.1 s. A JVM breaks 9,189 of 26,288 |
| Spring | DataBufferInputStream | open: a loop in `Promise.reads` | refuted, 3.8 s. A JVM breaks 84 of 236 | open: a loop in `Promise.reads` | refuted, 3.9 s. A JVM breaks 2,490 of 12,448 | open: a loop in `Promise.from` | open: time |
| Netty | BoundedInputStream | proved, 2.1 s | open: a counterexample too long to write down. A JVM breaks 282 of 664 | open: a counterexample too long to write down | refuted, 0.25 s. A JVM breaks 13,122 of 39,623 | refuted, 0.14 s. A JVM breaks 328 of 664 | refuted, 4.1 s. A JVM breaks 4,547 of 89,008 |
| Commons Lang | StrBuilder.asReader | refuted, 0.74 s. A JVM breaks 178 of 1,371 | proved, 2 s | open: a counterexample too long to write down | proved, 6.5 s |  | refuted, 1.2 s. A JVM breaks 2,088 of 26,288 |
| HttpCore | ContentLengthInputStream | open: a text that `String.format` made | open: a text that `String.format` made | open: a text that `String.format` made |  |  | open: time |
| Commons IO | CharSequenceReader | proved, 2.4 s | proved, 1.9 s | open: the loops in `Promise.reads`, `CharSequenceReader.read` | proved, 17 s |  | open: time |

| ID | Class | What else is asked | A JVM breaks | The checker |
|---|---|---|---|---|
| L3.seekable-positions-far | SeekableByteArrayInput | A seek to any place of the text goes on from there, as SeekableInput says, also after a mark. The text may have any length. | 424 of 1,150 | refuted, 0.17 s |
| L4.block-skips-int-far | FastByteArrayOutputStream.getInputStream() | After any reads a skip of no more than an int can ask goes as far as it says. The text may have any length. | 0 of 930 | proved, 1.6 s |
| U2.merged-steady-far | MergedStream | Whether the stream can be marked does not change. The text may have any length. | 333 of 558 | refuted, 7.9 s |
| U2.letters-skips-inside-far | CharSequenceReader | Before the end a skip of no more than an int can ask goes as far as it says. The text may have any length. | 0 of 684 | proved, 0.95 s |
| U2.data-resets-some-far | DataBufferInputStream | A reset to a mark that was set for one unit or more brings back everything behind the mark, or refuses once more was asked for. The text may have any length. | 0 of 9,968 | open: a loop in `Promise.from` |
| U3.builder-skips-int-far | StrBuilder.asReader | After any reads a skip of no more than an int can ask goes as far as it says. The text may have any length. | 0 of 930 | proved, 2.6 s |
| U3.builder-history-int-far | StrBuilder.asReader | The same through any number of reads, skips of no more than an int can ask, marks and resets in any order. The text may have any length. | 0 of 19,728 | proved, 73 s |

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
| **A buffer holds a piece of its text.** Of an array that a loop fills by copying from a caller's text, the checker keeps where in the text its content begins and how much of it there is, beside the loop's own numbers. `5f6cad3a0f8d` | A small reader with a buffer of any size up to 1,000, for any text and any number of reads. The batch `buffers` tells which registered questions it decides | An array filled place after place |
| **A buffer of any size, also one that is emptied.** An array of a computed size is one case and no longer a small and a large one. A count that no longer says what the buffer holds is stated with what excuses it: nothing is left to read. This change | In tries, the skips and the reads of none of the JDK's `BufferedInputStream` and of Commons IO's `UnsynchronizedBufferedInputStream`, and reads into any slice through the JDK's `BufferedReader`, each for any text, any buffer up to 8,192 and any number of reads before | Reads into a slice through `BufferedInputStream`, which goes round a second loop. A ring buffer |
| **A few inputs go round first.** Up to 48 inputs run 16 times round a loop before anything is guessed about it, and what one of them breaks is not stated. `5f6cad3a0f8d` | Every history. In tries before the commit the 47 slowest proofs took mostly a half to a sixth of their time | Nothing rests on these runs. What is left is shown as before |
| **A short counterexample beside a long one.** One that is too long to write down no longer ends the search. `5f6cad3a0f8d` | U2.capped, whose first counterexample takes a long array | Where all are too long the claim stays open, and the reason names the length |
| **The JDK's own code from its image:** readers and streams of `java.io`, atomics and locks for one thread, both ends of a deque, sorted collections, the UTF-8 encoder, copies of a range | All cases. I3 for its locks, T6 for the encoder, the laws for most streams | A class with native code or an initializer that depends on the machine. More than one thread is not looked at. |
| **What a stream keeps beside its text.** A limit in a box, a listener, a buffer called as a `CharSequence`, a message from `String.format` that nobody reads | Made for the unseen classes after their first answers | A message whose text is read. |
| **A solver that starts afresh, and candidates asked one by one.** `c92818f3ab92` | I1.11 from 50 to 21 s, I2.4 from no answer to a proof, I4.6 | |

**Rules that were too broad, and what caught them.**

- My first version of the relations took a missing entry of an object for Java's default. That holds for a field, not for what the checker keeps beside the fields, such as a thread local's value. It proved false statements. I set aside every verdict of the batch `proof-03-coupled` and corrected the rule (`5c2db76bfc81`, `7ca240dcf7cb`). The next batch gave each of those verdicts again. Looking for relatives of that error turned up [an older one in the unmodified checker](../../verification/findings.md#vf-new-proof-03-assumed-objects), outside the strict mode, which nothing recorded rests on.
- The interpreter that repeats counterexamples listed hash sets in the order in which their elements came, so it could confirm a difference that no JVM shows. It now runs the JDK's sorted collections and refuses to list what a JVM orders by hash (`bebeb2a9a836`). No recorded answer rests on it.
- A JVM run that ended because a class was missing on the class path counted as a refutation. I left a library out of a try, and the checker reported a violation of a law that holds. Such a run gives no answer now, and the reason names the class (this change). No recorded answer names such an error.
- The part that makes a counterexample smaller could report an input on which the claim holds, because static state carried over between tries. It starts on a new machine now (`0abbbd90b87e`). No recorded input is affected.
- A draft of the newest change proved a false statement. The [random programs](../../lib/tests/random_programs.rs) caught it before it was committed. The search leaves out what other statements already say. It took a statement for said that it had itself written into the state, so that no iteration was asked whether it keeps it. Such a statement is always asked about now, and two of the tests fail without that.

The checker is held to [small random programs](../../lib/tests/random_programs.rs) whose answers a JVM gave. For arrays of any length they are new. I put thirteen wrong versions of the array model in place, one at a time. My first set of claims noticed almost none of them, so I made the claims name exact values. Now that set notices eleven, and the unit tests notice all thirteen. Of the newest change's rules on loops and buffers I tried 25 wrong versions. The tests notice 24. The last one only lists assumptions that a proof does not need.

## I1 · How far did the underlying reader move?

[Commons IO #860](https://github.com/apache/commons-io/pull/860) · `cfe19ad9dcc9` → `e806e6b59269`

The account is a position and a window's end. After each step the wrapper's answer, the source's position and the account have to agree. The parent charges what was asked, so a short skip ends the wrapper early, and it lets the source run past the window. The landing is proved on the finite questions of the brief, for two skips over any source, and for any number of steps.

Two differences remain on the landing. After `mark(a)`, a skip passes the place where reads stop (I1.5), which was known. And a request to step back goes straight to the source without the count, so the window's end moves back too (I1.6, I1.9). The parent kept the end where it was, so this is new with the change. My prediction for the parent of I1.6 was wrong at one kind of input: `StringReader` answers 0 to a step back from its end.

I1.12 is a false claim that agrees with the truth for 999 steps. It has to stay unproved, and it does. The checker's candidates for it are no runs of the program, so it says nothing.

<!-- results:I1 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I1.4-full | Count, wrapper suffix and delegate position after skip(r) at every window and prefix of 012345, on a delegate that moves as far as asked. | 196 and 0 of 336 | open: constructor of `FilterReader` | refuted, 0.093 s | open: constructor of `FilterReader` | proved, 1.2 s |
| I1.4-capped | The same on a delegate that moves one character per skip. | 216 and 0 of 336 | open: constructor of `FilterReader` | refuted, 0.076 s | open: constructor of `FilterReader` | proved, 1.4 s |
| I1.5-marked | After mark(a), skip stops where repeated reads stop. The recorded divergence. | 1,838 and 931 of 2,352 | open: constructor of `FilterReader` | refuted, 0.5 s | open: constructor of `FilterReader` | refuted, 0.1 s |
| I1.6-back | A step back of k, which StringReader allows, keeps the window's end. Reader.skip promises nothing for a negative request. | 6 and 56 of 56 | open: constructor of `FilterReader` | refuted, 0.76 s (not as predicted) | open: constructor of `FilterReader` | refuted, 0.13 s |
| I1.7-any-source | Two skips over a stand-in source of any length and any progress per call. | 581 and 0 of 1,728 | open: constructor of `FilterReader` | refuted, 0.1 s | open: constructor of `FilterReader` | proved, 9.6 s |
| I1.8-any-history | Any number of reads and skips in any order over the same stand-in. | 920 and 0 of 1,080 | open: constructor of `FilterReader` | open: time | open: constructor of `FilterReader` | open: time |
| I1.2-control | Request 1 on the short delegate at limit 3. | 0 and 0 of 1 | open: constructor of `FilterReader` | proved, 0.059 s | open: constructor of `FilterReader` | proved, 0.054 s |
| I1.3-false | Charging the request ends the wrapper after one character. | 0 and 1 of 1 | open: constructor of `FilterReader` | refuted, 0.056 s. The opposite was asked. | open: constructor of `FilterReader` | refuted, 0.13 s |
| I1.9-back-inside | A step back of k from inside the text keeps the window's end. | 0 and 50 of 50 | open: constructor of `FilterReader` | proved, 0.3 s | open: constructor of `FilterReader` | refuted, 0.06 s |
| I1.10-any-history | Any number of reads and skips in any order over the stand-in. | 920 and 0 of 1,080 | open: constructor of `FilterReader` | refuted, 0.18 s | open: constructor of `FilterReader` | proved, 20 s |
| I1.11-any-length | The same over a source that may end before the window does. | 864 and 0 of 2,400 | open: constructor of `FilterReader` | refuted, 0.06 s | open: constructor of `FilterReader` | proved, 91 s |
| I1.12-late-drift | A false claim whose account and source part at the thousandth step. No relation found early may prove it. | 20 and 20 of 30 | open: constructor of `FilterReader` | refuted, 0.13 s | open: constructor of `FilterReader` | open: a loop in `History.drifts` |

<!-- end -->

## I2 · A filter must count characters that survive

[Commons IO #931](https://github.com/apache/commons-io/pull/931) · `31cc5e824df9` → `1af75d36371f`

Decided on both sides, over every 16-bit value of each character where the brief asked for three letters. A positive read makes progress or reports the end, a skip counts survivors, and discarded characters in front change nothing. One bulk read past a run of discarded characters is proved for a run of any length up to 1,000,000,000.

I2.5 asks for something `Reader` never promises: that cells past the returned count keep the caller's values. Both sides write there.

<!-- results:I2 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I2.1-bulk | Progress or end on every positive read, exact survivors, untouched neighbours. Strict over every UTF-16 unit, JVM over {x, a, b}. | 18,608 and 0 of 29,511 | open: constructor of `FilterReader` | refuted, 0.29 s | open: constructor of `FilterReader` | proved, 18 s |
| I2.2-skip | skip counts survivors and leaves the next one. | 5,822 and 0 of 9,837 | open: constructor of `FilterReader` | refuted, 0.2 s | open: constructor of `FilterReader` | proved, 22 s |
| I2.3-none | A request of none at every cursor, the end included. | 0 and 0 of 8,201 | open: constructor of `FilterReader` | proved, 0.59 s | open: constructor of `FilterReader` | proved, 0.44 s |
| I2.4-prefix | Discarded characters in front change nothing after a skip. | 9,094 and 0 of 17,488 | open: constructor of `FilterReader` | refuted, 0.07 s | open: constructor of `FilterReader` | proved, 120 s |
| I2.5-residue | The requested cells past the returned count keep the caller's values. Reader's contract is silent. | 1,736 and 1,314 of 3,279 | open: constructor of `FilterReader` | refuted, 0.078 s | open: constructor of `FilterReader` | refuted, 0.15 s |
| I2.6-any-run | One bulk read past a run of discarded characters of any length, over a stand-in source. | 31 and 0 of 45 | open: constructor of `FilterReader` | refuted, 0.062 s | open: constructor of `FilterReader` | proved, 0.76 s |
| I2.7-control | Nothing to discard. | 0 and 0 of 1 | open: constructor of `FilterReader` | proved, 0.047 s | open: constructor of `FilterReader` | proved, 0.044 s |
| I2.8-false | Counting what was consumed gives two for xxa. | 1 and 1 of 1 | open: constructor of `FilterReader` | refuted, 0.056 s | open: constructor of `FilterReader` | refuted, 0.063 s |
| I2.9-any-reads | Any number of single reads through a filter that discards nothing. | 0 and 0 of 20 | open: constructor of `FilterReader` | proved, 0.55 s | open: constructor of `FilterReader` | proved, 0.63 s |

<!-- end -->

## I3 · A zero-length read after EOF

[Jimfs #435](https://github.com/google/jimfs/pull/435) · `f0dcab50faa6` → `0e5725b4d44e`

Two results that must stay apart. On the deployed stream over the deployed in-memory file, an empty read gives zero and changes nothing, whatever reads came before it. That is proved. Through `Files.newInputStream` there are only JVM observations, at every cursor and offset: 90 of 180 points fail on the parent and none on the landing. The checker stops there in the startup of the path classes, at `Arrays.sort(char[])`.

<!-- results:I3 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I3.1-empty | Files.newInputStream: zero, kept destination and the twin's later reads, at every cursor and offset. | 90 and 0 of 180 | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` |
| I3.2-memory | The deployed stream, file and disk without the file system in front, over any bytes. | 558 and 0 of 1,440 | open: `FileTime.fromMillis` | refuted, 1.5 s | open: `FileTime.fromMillis` | proved, 0.11 s |
| I3.3-grown | A stream that made an empty read sees bytes appended later as its twin does. | 90 and 0 of 360 | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` |
| I3.4-control | An empty read away from the end. | 0 and 0 of 1 | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` |
| I3.5-false | Reporting the end before looking at the request. | 0 and 1 of 1 | open: `Arrays.sort` | open: `Arrays.sort`. The opposite was asked. | open: `Arrays.sort` | open: `Arrays.sort` |
| I3.6-any-reads | Any number of reads in any order over any bytes, each single, empty or of up to three. Empty ones give zero and move nothing. | 1,473 and 0 of 4,960 | open: `FileTime.fromMillis` | refuted, 1.6 s | open: `FileTime.fromMillis` | proved, 11 s |
| I3.7-control | An empty read away from the end, on the memory-only stream. | 0 and 0 of 1 | open: `FileTime.fromMillis` | proved, 0.095 s | open: `FileTime.fromMillis` | proved, 0.1 s |
| I3.8-false | Reporting the end before looking at the request, there. | 0 and 1 of 1 | open: `FileTime.fromMillis` | refuted, 0.69 s. The opposite was asked. | open: `FileTime.fromMillis` | refuted, 0.6 s |

<!-- end -->

## I4 · Checksum the bytes actually delivered

[Commons Compress #725](https://github.com/apache/commons-compress/pull/725) · `a7a749f028a3` → `befbfe070270`

Decided with one class's startup observed on a JVM instead of run: `Charsets` of Commons IO, under `C.UTF-8`. The archive is built independently and holds two entries. Data, neighbours, the quiet end and the second entry are right on the landing for every payload and split. The parent sums the first cells of the caller's array, whatever they hold, so it rejects a good entry and can accept a bad one. I4.8 proves that this is the rule it follows.

<!-- results:I4 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I4.1-slice | Exact data, intact neighbours, a quiet end and a readable second entry. Strict over every byte, JVM over {0, 1, 128, 255}. | 47,208 and 0 of 65,280 | open: initializer of `Charsets` | open: `Charset.aliases` | open: initializer of `Charsets` | open: `Charset.aliases` |
| I4.2-corrupt | A checksum that is off by one is rejected whatever the caller's array held before. | 233 and 0 of 6,800 | open: initializer of `Charsets` | open: `Charset.aliases` | open: initializer of `Charsets` | open: `Charset.aliases` |
| I4.3-caller-bytes | The verdict is the sum of the array's first cells, the caller's own among them. | 0 and 4,758 of 6,800 | open: initializer of `Charsets` | open: `Charset.aliases` | open: initializer of `Charsets` | open: `Charset.aliases` |
| I4.4-control | The recorded payload at offset zero. | 0 and 0 of 1 | open: initializer of `Charsets` | open: `Charset.aliases` | open: initializer of `Charsets` | open: `Charset.aliases` |
| I4.5-false | Right bytes alone taken for validation. | 1 and 1 of 1 | open: initializer of `Charsets` | open: `Charset.aliases` | open: initializer of `Charsets` | open: `Charset.aliases` |
| I4.6-slice | Exact data, intact neighbours, a quiet end and a readable second entry. Strict over every byte, JVM over {0, 1, 128, 255}. | 47,208 and 0 of 65,280 | open: `String.equalsIgnoreCase` | refuted, 8.9 s | open: `String.equalsIgnoreCase` | proved, 264 s |
| I4.7-corrupt | A checksum that is off by one is rejected whatever the caller's array held before. | 233 and 0 of 6,800 | open: `String.equalsIgnoreCase` | refuted, 6.7 s | open: `String.equalsIgnoreCase` | proved, 6.1 s |
| I4.8-caller-bytes | The verdict is the sum of the array's first cells, the caller's own among them. | 0 and 4,758 of 6,800 | open: `String.equalsIgnoreCase` | proved, 7.7 s | open: `String.equalsIgnoreCase` | refuted, 7.7 s |
| I4.9-control | The recorded payload at offset zero. | 0 and 0 of 1 | open: `String.equalsIgnoreCase` | proved, 6 s | open: `String.equalsIgnoreCase` | proved, 7.2 s |
| I4.10-false | Right bytes alone taken for validation. | 1 and 1 of 1 | open: `String.equalsIgnoreCase` | refuted, 9.6 s | open: `String.equalsIgnoreCase` | refuted, 6.4 s |

<!-- end -->

## I5 · Count a write's length independently of its offset

[Spring Boot #52593](https://github.com/spring-projects/spring-boot/pull/52593) · `a938beab5f1d` → `979ccd4e9ff5`

The one case the checker could already decide. New is any number of empty writes before a real one. The archive question (I5.3) writes files and is an observation on a JVM, now on both sides: 15 of 19 points fail on the parent and none on the landing.

<!-- results:I5 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I5.1-writes | Up to three legal slices, empty ones among them: the size is the sum of lengths and the contents their concatenation. | 1,872 and 0 of 2,000 | refuted, 0.073 s | refuted, 0.34 s | proved, 0.61 s | proved, 0.77 s |
| I5.2-relayout | One write, two writes and a shifted window of a larger array agree. | 165 and 0 of 180 | refuted, 0.055 s | refuted, 0.12 s | proved, 0.2 s | proved, 0.47 s |
| I5.3-archive | A layer whose declared sizes an independent reader accepts, across the 4,099-byte memory limit. | 15 and 0 of 19 | JVM only | JVM only | JVM only | JVM only |
| I5.4-control | A write from offset zero. | 0 and 0 of 1 | proved, 0.077 s | proved, 0.11 s | proved, 0.053 s | proved, 0.12 s |
| I5.5-false | Taking the offset from the length. | 0 and 1 of 1 | refuted, 0.092 s | refuted, 0.28 s. The opposite was asked. | refuted, 0.064 s | refuted, 0.094 s |
| I5.6-any-empties | Any number of empty writes at an offset before one real write. | 24 and 0 of 44 | refuted, 0.096 s | refuted, 0.097 s | proved, 0.077 s | proved, 0.9 s |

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
| I6.5-bare | The deployed in-memory part with headers that hold nothing, over any bytes. | 546 and 0 of 547 | refuted, 4.8 s | refuted, 4.6 s | proved, 1.9 s | proved, 1.5 s |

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
| I7.8-from-start | The safe region: a view that starts at its array's first byte, whatever follows the value. | 0 of 168 | no such code | no such code | open: the static field `BigInteger.posConst` | proved, 1.3 s |
| I7.9-positioned | The same visible bytes behind a position. | 124 of 168 | no such code | no such code | open: the static field `BigInteger.posConst` | refuted, 2.3 s |
| I7.10-sliced | The same visible bytes in a slice. | 124 of 168 | no such code | no such code | open: the static field `BigInteger.posConst` | refuted, 1.6 s |
| I7.11-cut-short | A view that ends before the value does not decode to it. | 126 of 126 | no such code | no such code | open: the static field `BigInteger.posConst` | refuted, 2.2 s |
| I7.12-view-ignored | The mechanism: a view decodes to what its whole backing array decodes to. | 0 of 10,791 | no such code | no such code | open: the static field `BigInteger.ZERO` | open: `String.valueOf` |
| I7.13-control | 12.30 keeps its scale. | 0 of 1 | no such code | no such code | proved, 0.56 s | proved, 2.2 s |
| I7.14-false | Numeric equality taken for the same decimal. | 1 of 1 | no such code | no such code | open: the static field `BigInteger.posConst` | refuted, 1.8 s |
| I7.15-view-ignored | The mechanism: a view decodes to what its whole backing array decodes to. | 0 of 10,791 | no such code | no such code | open: the static field `BigInteger.ZERO` | proved, 2.9 s |
| I7.16-control | A byte of magnitude and a scale decode to a value, and an empty array to an exception. | 0 of 1 | no such code | no such code | open: constructor of `RuntimeException` | proved, 0.86 s |
| I7.17-false | Every array taken to decode to a value. | 1 of 1 | no such code | no such code | open: constructor of `RuntimeException` | refuted, 1.6 s |

<!-- end -->

## The held-back set

26 questions on six other changes, frozen before the checker was run on them. Both sides together make 48 answers. At first 31 were decided, 30 of which the unmodified checker decides as well. What stopped the others I read afterwards, and the checker was then worked on with it in view, so the newest answers are a second measurement and no transfer. 47 are decided now.

| Case | Change | Outcome |
|---|---|---|
| T1 | [Commons IO #932](https://github.com/apache/commons-io/pull/932) `841736875c17` → `8b35938f9809`, a text reader's skip | All decided at first, the unbounded history included |
| T2 | [Commons IO #879](https://github.com/apache/commons-io/pull/879) `16bcc65a4931` → `4f1e3e564d0b`, a hidden byte order mark after a reset | All decided, the unbounded history since loops may replace objects |
| T3 | [Commons IO #905](https://github.com/apache/commons-io/pull/905) `b35bb9a9a407` → `c2114db0c6ab`, what a hook is told of each read | All decided, likewise |
| T4 | [Commons IO #868](https://github.com/apache/commons-io/pull/868) `274cd956de35` → `774079888218`, a byte written many times | All decided, the size after a million bytes since differences are related. The method is absent on the parent. |
| T5 | [fastutil #384](https://github.com/vigna/fastutil/pull/384) `a3d44187dca3` → `cbf3c2ec706d`, writing over old bytes | All decided but T5.2 on the parent, whose question was at fault |
| T6 | [Commons CSV #613](https://github.com/apache/commons-csv/pull/613) `d8e12423b471` → `871f7457b937`, byte positions of characters | All decided since the JDK's UTF-8 encoder runs |

**T5.2 asked less than it said.** I predicted that the parent breaks it, and neither a JVM nor the checker found a break. The fault is in my script: it puts the cursor back to places from 4,096 on only, and in 1,000 steps it writes some 2,000 bytes. So nothing is ever overwritten, on either side, and the proof on the landing says no more than that appending counts rightly. T5.5 asks the same with a script that does put the cursor back. It is queued with a prediction for both sides.

T6.3 finds the same slip on both sides: a single read that reports the end adds three bytes to the count, since -1 as a character is encoded in three. The class is internal, and no caller of the public API was seen to notice.

### T1

<!-- results:T1 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T1.1-skipped | A skip gives what is left of any window after any reads, however much is asked, and the next read is the unit behind it. | 168 and 0 of 10,125 | refuted, 0.17 s | refuted, 0.59 s | proved, 0.25 s | proved, 0.55 s |
| T1.2-history | Any number of reads, skips, marks and resets in any order. | 27 and 0 of 2,916 | refuted, 88 s | refuted, 125 s | proved, 2.5 s | proved, 7.7 s |
| T1.3-control | Two of four units, after one was read. | 0 and 0 of 1 | proved, 0.029 s | proved, 0.049 s | proved, 0.02 s | proved, 0.072 s |
| T1.4-false | A skip that gives whatever is asked. | 1 and 1 of 1 | refuted, 0.024 s | refuted, 0.071 s | refuted, 0.022 s | refuted, 0.068 s |

<!-- end -->

### T2

<!-- results:T2 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T2.1-unmarked | After any reads and a reset that no mark preceded, everything comes once more and the hidden mark stays hidden. | 9,548 and 0 of 9,555 | refuted, 0.79 s | refuted, 0.68 s | proved, 0.68 s | proved, 0.8 s |
| T2.2-marked | The same from a mark, which both sides kept. | 0 and 0 of 8,525 | proved, 0.93 s | proved, 2.3 s | proved, 1.1 s | proved, 1.9 s |
| T2.3-history | Any number of reads, skips, marks and resets in any order. | 149 and 0 of 960 | open: a loop in `StreamOpFlag$MaskBuilder.build` | refuted, 0.39 s | open: a loop in `Study.history` | open: time |
| T2.4-control | A mark, one read and a reset behind a hidden mark. | 0 and 0 of 1 | proved, 0.16 s | proved, 0.13 s | proved, 0.1 s | proved, 0.19 s |
| T2.5-false | The hidden mark is the first thing seen after a reset. | 0 and 1 of 1 | refuted, 0.24 s | refuted, 0.28 s. The opposite was asked. | refuted, 0.27 s | refuted, 0.34 s |

<!-- end -->

### T3

<!-- results:T3 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T3.1-reads | What the hook was told of any number of reads is what the delegate gave, over a stand-in of any length and progress. | 528 and 0 of 1,344 | open: a loop in `StreamOpFlag$MaskBuilder.build` | refuted, 0.88 s | open: a loop in `StreamOpFlag$MaskBuilder.build` | proved, 102 s |
| T3.2-told | The same of two bulk reads and single ones to the end, over any bytes. | 1,216 and 0 of 1,408 | refuted, 2.3 s | refuted, 0.67 s | proved, 2.7 s | proved, 3.5 s |
| T3.3-control | Bytes of value one are told alike as values and as counts. | 0 and 0 of 1 | proved, 0.19 s | proved, 0.18 s | proved, 0.18 s | proved, 0.11 s |
| T3.4-false | The hook is told a byte's value. | 0 and 1 of 1 | refuted, 0.38 s | refuted, 0.28 s. The opposite was asked. | refuted, 0.22 s | refuted, 0.25 s |

<!-- end -->

### T4

<!-- results:T4 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T4.1-repeated | A byte written count times stands count times behind what was there, across the buffers the stream grows by. | 0 of 1,920 | no such code | no such code | proved, 1 s | proved, 3.8 s |
| T4.2-counted | The size after any number of bytes, whatever the first buffer was. | 0 of 24 | no such code | no such code | open: a loop in `AbstractByteArrayOutputStream.writeRepeat` | proved, 137 s |
| T4.3-control | Three bytes into a buffer of one. | 0 of 1 | no such code | no such code | proved, 0.073 s | proved, 0.096 s |
| T4.4-false | The count is the size, whatever was there. | 1 of 1 | no such code | no such code | refuted, 0.12 s | refuted, 0.18 s |

<!-- end -->

### T5

<!-- results:T5 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T5.1-over | Cursor, length and bytes after some bytes, a cursor put back among them, a slice from there and one byte more. | 486 and 0 of 1,800 | refuted, 2.1 s | refuted, 3.8 s | proved, 3.6 s | proved, 14 s |
| T5.2-history | Cursor and length after any number of single and slice writes and of cursors put back. | 0 and 0 of 960 | open: a loop in `Study.history` | open: a loop in `Study.history` | open: a loop in `Study.history` | proved, 4.3 s |
| T5.3-control | A slice behind the last byte. | 0 and 0 of 1 | proved, 0.065 s | proved, 0.15 s | proved, 0.077 s | proved, 0.11 s |
| T5.4-false | The cursor stays where the overwrite began. | 0 and 1 of 1 | refuted, 0.035 s | refuted, 0.073 s. The opposite was asked. | refuted, 0.061 s | refuted, 0.088 s |
| T5.5-any-place | Cursor and length after any number of single and slice writes and of cursors put back to one of the first 64 places. | 308 and 0 of 960 | not asked | refuted, 5.8 s | not asked | proved, 2.3 s |

<!-- end -->

### T6

<!-- results:T6 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T6.1-bulk | Two bulk reads to any place, which may part a pair: the count is the UTF-8 length of the units given. | 1,440 and 0 of 2,256 | open: `Charset.newEncoder` | refuted, 0.76 s | open: `Charset.newEncoder` | proved, 29 s |
| T6.2-single | The same one unit at a time. | 0 and 0 of 47 | open: `Charset.newEncoder` | proved, 0.9 s | open: `Charset.newEncoder` | proved, 0.68 s |
| T6.3-at-end | A read that reports the end moves neither count. Both sides look as if it did: the end is counted as a unit of three bytes. | 47 and 47 of 47 | open: `Charset.newEncoder` | refuted, 0.25 s | open: `Charset.newEncoder` | refuted, 0.25 s |
| T6.4-control | Two ASCII letters at the front of the array. | 0 and 0 of 1 | open: `Charset.newEncoder` | proved, 0.061 s | open: `Charset.newEncoder` | proved, 0.15 s |
| T6.5-false | A unit counts for a byte. | 1 and 1 of 1 | open: `Charset.newEncoder` | refuted, 0.21 s | open: `Charset.newEncoder` | refuted, 0.33 s |

<!-- end -->

## What stays open

| Questions | First barrier | Standing |
|---|---|---|
| I3.1, I3.3 to I3.5 | `Arrays.sort(char[])` in the startup of Jimfs's `PathType` | Answered without the file system in front by I3.2 and I3.6 to I3.8 |
| I4.1 to I4.5 | `Charset.aliases()` in the startup of `Charsets` | Followed by I4.6 to I4.10, which observe that startup on a JVM. All decided |
| I6.1 to I6.4 | Startup of `HttpLogging` and `HttpHeaders` | I6.5 decides the in-memory part. The converter has JVM answers only |
| I7.1 to I7.7, I7.12 | Startup of `SystemLimitException`, then the text of a number | Followed by I7.8 to I7.11 and I7.13 to I7.17. All decided |
| I1.8 | Time. The script's multiplications hide the claim | Followed by I1.10 and I1.11, both decided |
| I1.12 | None. It is false, and only after 999 steps | Has to stay unproved |
| T5.2 on the parent | Time. The rule most likely holds there | Followed by T5.5 |
| U1.joined-history, U1.sequence-history, U1.readers-history | Time. Two sources one after the other make the position a sum | Open |
| U4.content-history, U5.slab-history | Time. A skip with a loop of its own, and an array of arrays | Open |
| T2.3-history, U1.limited-history | Time, in the newest batch only | Proved by an earlier checker, and again in tries with the one of `5f6cad3a0f8d` |
| 32 questions for a text of any length | [Listed there](#a-text-of-any-length) | Asked again |

## What was run

I5, I6, L4, U2 and U4 ran on Temurin 25.0.5, the others on 21.0.13. Memory peaked at 1.8 GiB. The checker is named by the first digits of its SHA-256.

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
| [`any-length`](../../verification/batches/proof-03-any-length.json), [`any-length-laws`](../../verification/batches/proof-03-any-length-laws.json) | `b835e549aefb`, from `aa9f6399e4dd` | 471 | 394 | 9,957 s |
| [`buffers`](../../verification/batches/proof-03-buffers.json), [`buffers-laws`](../../verification/batches/proof-03-buffers-laws.json) | from `5f6cad3a0f8d` | 471 | queued | |

[The registration](../../verification/experiments/proof-03-stateful-io/registration.json) holds all 400 questions with prediction, domain, bounds and 4.3 million JVM points a side. A question is never changed once it was answered. A follow-up has an id of its own and names what it follows.

Two sets of jobs failed before any checker ran, and count for nothing. The first 13 of `unmodified` could not see the old checker's file, and the first job of T5 could not see its JDK. Both were gaps in what I had told the queue.

**Regressions.** Two, and both are a matter of time. T2.3-history on the landing was proved in 32 and 62 s, and U1.limited-history in 69 s. The checker of the any-length batch ran out of 240 s on both. In tries before the commit the newest one proves them in 57 and 20 s. Every other question that an earlier checker decided has the same answer from that batch, in all sets.

The second of the four attempts at a claim now gets three quarters of the time that is left, and no longer half. In these 471 answers no later attempt decided a claim on which the second had run out of time.

The tests that the change reaches passed before it was committed. The slow tests were not run.

## Next

**The buffered streams that programs use, with a buffer of any size.** Files, sockets and decoders are all read through such buffers. In tries, which are no recorded answers yet, the newest checker proves the law for the JDK's `BufferedReader` and `BufferedInputStream` and for two of Commons IO's, for any text, any buffer up to 8,192 and any number of reads. Two things come next.

- **Register it.** The known buffered classes over a source that gives as little as it likes per call. Beside them buffered classes that no work here has looked at, such as protobuf's `CodedInputStream`, with predictions that are committed before anything is asked.
- **A piece that is laid down bit by bit.** A bulk read fills the caller's array unit after unit, or piece after piece. The checker still loses that in a loop. It stops reads into an array for four classes on a text of any length, and for `BufferedInputStream`.
