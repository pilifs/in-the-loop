# Proof 03 · Prove what a reader consumed and what remains

**What the JDK promises of a stream was asked of 33 classes from 13 libraries, and six of them break it in ways their maintainers will want to know.** One is a regression in Commons IO that no release has yet. The others are in released versions of Commons IO, fastutil, Commons Text and Groovy. Each repeats in [plain calls on the released jars](#defects-found-in-other-projects), with no checker involved.

For the classes that keep the promise the same law is a proof: through any number of reads, skips, marks and resets for most of those asked, and by now also [for a text of any length](#a-text-of-any-length).

The limits: one thread, no negative request, and streams with a buffer of their own only with a buffer of two units and a short text. No class was changed for this, and nothing was reported to any project.

To inspect the evidence, run `python3 verification/experiments/proof-03-stateful-io/report.py`. It lists every question on both sides with a JVM's count and each checker's answer, and it fails if a checker and a JVM disagree. Add `--case L1` for one case or `--open` for what an open claim stopped at.

| Set | Questions with a side | Unmodified checker | Now | What it is |
|---|---|---|---|---|
| [The seven named changes](#i1--how-far-did-the-underlying-reader-move) | 115 | 13 decided | 78 | I1 to I7, both sides |
| [The held-back changes](#the-held-back-set) | 48 | 30 | 47 | Frozen before the checker saw them. 31 were decided at first |
| [One law, first set](#one-law-many-classes) | 67 | 41 | 67 | 15 classes of Commons IO, fastutil, Avro and Spring |
| [One law, unseen set](#one-law-many-classes) | 110 | 54 | 76 at first | 18 classes that no work on the checker had looked at |

No answer contradicts a JVM, and no question that the unmodified checker decided was lost. Three answers stand out:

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

Not listed: Avro's `SeekableByteArrayInput.seek` after a mark, which AVRO-3748 repaired in 2024, streams that document -1 for a read of none at the end, and classes whose own documentation sets another rule.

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
| JDK | java.io.BufferedInputStream, for comparison | proved, 0.28 s | proved, 0.087 s | proved, 21 s | proved, 0.074 s |  |
| Commons IO | UnsynchronizedByteArrayInputStream | proved, 0.081 s | proved, 0.044 s | proved, 0.065 s | proved, 0.047 s | proved, 34 s, open at first |
| Commons IO | UnsynchronizedBufferedInputStream | proved, 0.16 s | proved, 0.07 s | refuted, 0.65 s. A JVM breaks 1,620 of 12,400 | proved, 0.073 s | refuted, 29 s |
| Commons IO | UnsynchronizedBufferedReader | refuted, 0.065 s. A JVM breaks 848 of 1,323 | proved, 0.057 s | proved, 17 s | proved, 0.15 s |  |
| Commons IO | CircularBufferInputStream | refuted, 0.23 s. A JVM breaks 152 of 1,323 | proved, 0.051 s | refuted, 0.19 s. A JVM breaks 6,725 of 12,400 | refuted, 0.15 s. A JVM breaks 108 of 188 |  |
| Commons IO | BoundedInputStream | proved, 0.54 s | refuted, 0.14 s. A JVM breaks 612 of 940 | proved, 0.51 s | proved, 0.1 s | proved, 23 s, open at first |
| Commons IO | NullInputStream | refuted, 0.059 s. A JVM breaks 54 of 135 | proved, 0.047 s | proved, 1.8 s | proved, 0.058 s |  |
| Commons IO | NullReader | refuted, 0.046 s. A JVM breaks 54 of 135 | proved, 0.047 s |  |  |  |
| Commons IO | CharSequenceInputStream | proved, 0.37 s, open at first | proved, 0.09 s, open at first | proved, 0.53 s, open at first | refuted, 0.19 s, open at first. A JVM breaks 146 of 188 |  |
| Commons IO | SequenceReader | proved, 14 s | proved, 0.08 s |  |  |  |
| fastutil | FastByteArrayInputStream | proved, 0.12 s | proved, 0.14 s | proved, 0.14 s | proved, 0.062 s | proved, 9.9 s, open at first |
| fastutil | FastBufferedInputStream | proved, 0.99 s, open at first | proved, 0.11 s |  |  |  |
| Avro | ReusableByteBufferInputStream | proved, 0.081 s | refuted, 0.3 s. A JVM breaks 82 of 188 | proved, 0.14 s | proved, 0.058 s | proved, 8.9 s, open at first |
| Avro | ByteBufferInputStream | proved, 5.5 s | proved, 0.088 s |  |  |  |
| Spring | FastByteArrayOutputStream.getInputStream() | refuted, 0.25 s, open at first. A JVM breaks 441 of 1,323 | proved, 0.15 s, open at first |  |  |  |

| ID | Class | What else is asked | A JVM breaks | The checker |
|---|---|---|---|---|
| L1.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.041 s |
| L1.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.058 s |
| L1.buffered-rereads | UnsynchronizedBufferedInputStream | After a mark and more reads, a reset refuses or brings back everything behind the mark. | 0 of 2,480 | proved, 0.3 s |
| L2.buffered-positions | FastBufferedInputStream | After any reads and a skip the stream is put at any place of the text and goes on from there, as RepositionableStream says. | 534 of 4,959 | refuted, 1.4 s, open at first |
| L2.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.053 s |
| L2.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.097 s |
| L3.seekable-positions | SeekableByteArrayInput | A seek to any place of the text goes on from there, as SeekableInput says, also after a mark. | 298 of 1,102 | refuted, 0.086 s |
| L3.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.05 s |
| L3.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.29 s |
| L4.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.24 s, open at first |
| L4.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.13 s, open at first |
| L4.block-skips-int | FastByteArrayOutputStream.getInputStream() | After any reads a skip of no more than an int can ask goes as far as it says. | 0 of 882 | proved, 0.24 s, open at first |

<!-- end -->

### The unseen set

These are the first answers. What stopped the open ones is [named below](#what-stays-open), and most of it has been lifted since. The next batch asks all of them again.

<!-- results:unseen -->

| Library | Class | Skip | Read of none | Read of some | Reset to a mark | Reset without a mark | Any history |
|---|---|---|---|---|---|---|---|
| Guava | ByteStreams.limit | proved, 0.28 s | refuted, 0.062 s. A JVM breaks 612 of 940 | proved, 0.46 s | proved, 0.39 s | proved, 0.15 s | proved, 69 s |
| Guava | CountingInputStream | proved, 0.064 s | refuted, 0.06 s. A JVM breaks 82 of 188 | proved, 0.17 s | proved, 0.084 s | proved, 0.076 s | proved, 8.2 s |
| Guava | ByteSource.concat | proved, 0.38 s | refuted, 0.15 s. A JVM breaks 294 of 698 | proved, 1.2 s |  |  | open: time |
| Guava | CharSource.wrap | open: `Pattern.compile` | open: `Pattern.compile`. A JVM breaks 82 of 188 | open: `Pattern.compile` | open: `Pattern.compile` |  | open: `Pattern.compile` |
| Guava | CharSource.concat | open: `Pattern.compile` | open: `Pattern.compile`. A JVM breaks 294 of 698 | open: `Pattern.compile` |  |  | open: `Pattern.compile` |
| Jackson | ByteBufferBackedInputStream | proved, 0.37 s | refuted, 3 s. A JVM breaks 82 of 188 | proved, 0.22 s |  |  | proved, 5.6 s |
| Jackson | MergedStream | proved, 0.33 s | refuted, 0.12 s. A JVM breaks 212 of 510 | proved, 0.71 s |  |  | open: a candidate that needs a JVM |
| Jetty | ByteBufferInputStream | proved, 0.3 s | refuted, 2.7 s. A JVM breaks 82 of 188 | proved, 0.16 s |  |  | proved, 5.8 s |
| Woodstox | MergedReader | proved, 0.33 s | proved, 0.11 s | proved, 0.81 s |  |  | open: a candidate that no run repeats |
| Groovy | CharSequenceReader | open: `CharSequence.length`. A JVM breaks 464 of 1,323 | open: `CharSequence.length`. A JVM breaks 82 of 188 | open: `CharSequence.length` | open: `CharSequence.length` |  | open: `CharSequence.length`. A JVM breaks 9,141 of 26,240 |
| Spring | DataBufferInputStream | proved, 0.18 s | refuted, 2.8 s. A JVM breaks 82 of 188 | proved, 0.21 s | refuted, 2.9 s. A JVM breaks 2,480 of 12,400 | proved, 0.14 s | proved, 8.5 s |
| Netty | BoundedInputStream | proved, 0.12 s | refuted, 0.2 s. A JVM breaks 278 of 616 | proved, 0.47 s | open: outside the fragment: an uncaught java.io.IOException leaves the harness. A JVM breaks 13,100 of 39,575 | open: outside the fragment: an uncaught java.io.IOException leaves the harness. A JVM breaks 303 of 616 | open: outside the fragment: an uncaught java.io.IOException leaves the harness. A JVM breaks 4,539 of 88,960 |
| Commons Lang | StrBuilder.asReader | refuted, 0.15 s. A JVM breaks 172 of 1,323 | proved, 0.044 s | proved, 0.53 s | proved, 0.11 s |  | refuted, 1.2 s. A JVM breaks 2,080 of 26,240 |
| HttpCore | ContentLengthInputStream | proved, 0.33 s | proved, 0.066 s | proved, 0.6 s |  |  | open: time |
| fastutil | FastMultiByteArrayInputStream | proved, 0.064 s | proved, 0.07 s | proved, 0.22 s |  |  | open: time |
| Commons IO | CharSequenceReader | open: `CharSequence.length` | open: `CharSequence.length` | open: `CharSequence.length` | open: `CharSequence.length` |  | open: `CharSequence.length` |

| Library | Class | Seek | Negative place | Cut | Write | Any history |
|---|---|---|---|---|---|---|
| Commons IO | ByteArraySeekableByteChannel | open: `String.format`. A JVM breaks 1,640 of 4,510 | open: `String.format` | open: `String.format`. A JVM breaks 1,148 of 3,157 | refuted, 0.3 s. A JVM breaks 1,260 of 10,332 | proved, 15 s |
| Commons Compress | SeekableInMemoryByteChannel | proved, 0.094 s | open: outside the fragment: an uncaught java.io.IOException leaves the harness. A JVM breaks 752 of 752 | refuted, 0.8 s. A JVM breaks 574 of 3,157 | refuted, 0.73 s. A JVM breaks 1,260 of 10,332 | proved, 15 s |

| ID | Class | What else is asked | A JVM breaks | The checker |
|---|---|---|---|---|
| U1.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.053 s |
| U1.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.051 s |
| U2.merged-steady | MergedStream | Whether the stream can be marked does not change. | 308 of 510 | refuted, 0.084 s |
| U2.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.1 s |
| U2.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 2.4 s |
| U2.letters-skips-inside | CharSequenceReader | Before the end a skip of no more than an int can ask goes as far as it says. | 0 of 636 | open: `CharSequence.length` |
| U2.data-resets-some | DataBufferInputStream | A reset to a mark that was set for one unit or more brings back everything behind the mark, or refuses once more was asked for. | 0 of 9,920 | proved, 0.28 s |
| U2.capped-slices-any | BoundedInputStream | After any reads a read of some gives the next units, says how many, and leaves every other place of the array alone. | 1,050 of 14,100 | refuted, 2.9 s |
| U3.channel-seeks-int | ByteArraySeekableByteChannel | At any place that is not negative a read gives what is there, or the end, and moves on by what it gave. | 0 of 2,870 | proved, 0.099 s |
| U3.channel-cuts-int | ByteArraySeekableByteChannel | A cut takes away what is behind it, leaves a shorter text alone, and brings a place behind it back to it. | 0 of 2,009 | proved, 0.11 s |
| U3.channel-writes-some | ByteArraySeekableByteChannel | A write puts its bytes at its place, grows the text if it reaches further, and leaves everything else alone. | 0 of 7,749 | proved, 0.28 s |
| U3.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.065 s |
| U3.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.051 s |
| U3.builder-skips-int | StrBuilder.asReader | After any reads a skip of no more than an int can ask goes as far as it says. | 0 of 882 | proved, 0.05 s |
| U3.builder-history-int | StrBuilder.asReader | The same through any number of reads, skips of no more than an int can ask, marks and resets in any order. | 0 of 19,680 | proved, 4.9 s |
| U4.channel-cuts-int | SeekableInMemoryByteChannel | A cut takes away what is behind it, leaves a shorter text alone, and brings a place behind it back to it. | 0 of 2,009 | proved, 0.11 s |
| U4.channel-writes-some | SeekableInMemoryByteChannel | A write puts its bytes at its place, grows the text if it reaches further, and leaves everything else alone. | 0 of 7,749 | proved, 0.24 s |
| U4.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.08 s |
| U4.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.55 s |
| U5.slab-positions | FastMultiByteArrayInputStream | After any reads and a skip the stream is put at any place of the text and goes on from there, as RepositionableStream says. | 0 of 4,959 | proved, 0.32 s |
| U5.control | controls | Two of four bytes after one was read. | 0 of 1 | proved, 0.082 s |
| U5.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | refuted, 0.051 s |
| U6.control | controls | Two of four bytes after one was read. | 0 of 1 | open: `CharSequence.length` |
| U6.false | controls | A skip that goes as far as it is asked to. | 1 of 1 | open: `CharSequence.length` |

<!-- end -->

## A text of any length

The same laws with every bound on the text and the caller's array taken away: 129 questions, registered and queued. The table fills when the jobs have run. Most were tried on a build of the checker before they were registered, so they show what the checker can do and are no independent test.

Two of the JDK's own classes stand beside the others as a control, `ByteArrayInputStream` and `CharArrayReader`. What stays open for a reason I know: a stream with a buffer of its own, since the checker finds no relation between a buffer's content and the text, and two sources one after the other, where the position is a sum.

<!-- results:any-length -->

| Library | Class | Skip | Read of none | Read of some | Reset to a mark | Reset without a mark | Any history |
|---|---|---|---|---|---|---|---|
| JDK | java.io.ByteArrayInputStream, for comparison | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |
| JDK | java.io.CharArrayReader, for comparison | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  | not asked. A JVM breaks not asked |
| Commons IO | UnsynchronizedByteArrayInputStream | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |
| Commons IO | UnsynchronizedBufferedInputStream | not asked. A JVM breaks not asked |  |  |  |  |  |
| Commons IO | BoundedInputStream | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |
| Commons IO | NullInputStream | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  |
| Commons IO | NullReader | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  |  |  |  |
| fastutil | FastByteArrayInputStream | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |
| Avro | ReusableByteBufferInputStream | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |
| Avro | ByteBufferInputStream | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  |  | not asked. A JVM breaks not asked |
| Spring | FastByteArrayOutputStream.getInputStream() | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  |  | not asked. A JVM breaks not asked |
| Guava | ByteStreams.limit | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |
| Guava | CountingInputStream | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |
| Guava | ByteSource.concat | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  |  | not asked. A JVM breaks not asked |
| Guava | CharSource.wrap | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  | not asked. A JVM breaks not asked |
| Guava | CharSource.concat | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  |  | not asked. A JVM breaks not asked |
| Jackson | ByteBufferBackedInputStream | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  |  | not asked. A JVM breaks not asked |
| Jackson | MergedStream | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  |  | not asked. A JVM breaks not asked |
| Jetty | ByteBufferInputStream | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  |  | not asked. A JVM breaks not asked |
| Woodstox | MergedReader | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  |  | not asked. A JVM breaks not asked |
| Groovy | CharSequenceReader | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  | not asked. A JVM breaks not asked |
| Spring | DataBufferInputStream | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |
| Netty | BoundedInputStream | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |
| Commons Lang | StrBuilder.asReader | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  | not asked. A JVM breaks not asked |
| HttpCore | ContentLengthInputStream | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  |  | not asked. A JVM breaks not asked |
| Commons IO | CharSequenceReader | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked | not asked. A JVM breaks not asked |  | not asked. A JVM breaks not asked |

| ID | Class | What else is asked | A JVM breaks | The checker |
|---|---|---|---|---|
| L3.seekable-positions-far | SeekableByteArrayInput | A seek to any place of the text goes on from there, as SeekableInput says, also after a mark. The text may have any length. | not asked | not asked |
| L4.block-skips-int-far | FastByteArrayOutputStream.getInputStream() | After any reads a skip of no more than an int can ask goes as far as it says. The text may have any length. | not asked | not asked |
| U2.merged-steady-far | MergedStream | Whether the stream can be marked does not change. The text may have any length. | not asked | not asked |
| U2.letters-skips-inside-far | CharSequenceReader | Before the end a skip of no more than an int can ask goes as far as it says. The text may have any length. | not asked | not asked |
| U2.data-resets-some-far | DataBufferInputStream | A reset to a mark that was set for one unit or more brings back everything behind the mark, or refuses once more was asked for. The text may have any length. | not asked | not asked |
| U3.builder-skips-int-far | StrBuilder.asReader | After any reads a skip of no more than an int can ask goes as far as it says. The text may have any length. | not asked | not asked |
| U3.builder-history-int-far | StrBuilder.asReader | The same through any number of reads, skips of no more than an int can ask, marks and resets in any order. The text may have any length. | not asked | not asked |

<!-- end -->

## What changed in the checker, and which changes it served

None of these steps names a library, and none adds an assumption that a proof doesn't state. Every answer on this page is strict: no gap is assumed.

| Change | Served | Where it refuses |
|---|---|---|
| **Counters that move together.** Past the loop bound the checker also searches for relations between two numbers: a fixed distance or an order. `6dde32318714` | I1 for any history. Then unchanged I2.6, I2.9, I5.6, and T1.2 of the held-back set. | An iteration that breaks a relation drops it. I1.12 parts at the thousandth step and is not proved. |
| **A relation with an excuse.** A relation or flag may fail once something else has happened, such as the source ending. `26ce0448de92` | Built for I1.11. Then unchanged I3.6 on Jimfs, whose stream sets a flag at the end. | Losing the excuse in a late iteration. |
| **Loops that replace their objects.** An iteration may put a new buffer in the place of an old one, or make an object at the first read. `0abbbd90b87e` | T2.3, T3.1 and T5.2, which stopped there. Then the unseen histories of Guava, Jackson, Jetty and Spring. | An old object that is still held elsewhere. |
| **Differences and strict orders.** What is left to deliver is at most what the window holds. A piece that is let go with its last unit has one left while it is held. `bebeb2a9a836` and this change | Built for T4.2 and for the first law set. Then Jackson's `MergedStream` and Woodstox's `MergedReader` for the strict one. | An iteration that reaches the limit drops the strict form. |
| **Arrays of any length.** An array over the bound is its length and what was written, copied and filled. Of a caller's array each place has some value, and the same one at each reading. | The laws for a text of any length, and I7.15, where the input names the length to allocate | A buffer that a loop fills. A pair of versions. |
| **The JDK's own code from its image:** readers and streams of `java.io`, atomics and locks for one thread, both ends of a deque, sorted collections, the UTF-8 encoder, copies of a range | All cases. I3 for its locks, T6 for the encoder, the laws for most streams | A class with native code or an initializer that depends on the machine. More than one thread is not looked at. |
| **What a stream keeps beside its text.** A limit in a box, a listener, a buffer called as a `CharSequence`, a message from `String.format` that nobody reads | Made for the unseen classes after their first answers | A message whose text is read. |
| **A solver that starts afresh, and candidates asked one by one.** `c92818f3ab92` | I1.11 from 50 to 21 s, I2.4 from no answer to a proof, I4.6 | |

**Rules that were too broad, and what caught them.**

- My first version of the relations took a missing entry of an object for Java's default. That holds for a field, not for what the checker keeps beside the fields, such as a thread local's value. It proved false statements. I set aside every verdict of the batch `proof-03-coupled` and corrected the rule (`5c2db76bfc81`, `7ca240dcf7cb`). The next batch gave each of those verdicts again. Looking for relatives of that error turned up [an older one in the unmodified checker](../../verification/findings.md#vf-new-proof-03-assumed-objects), outside the strict mode, which nothing recorded rests on.
- The interpreter that repeats counterexamples listed hash sets in the order in which their elements came, so it could confirm a difference that no JVM shows. It now runs the JDK's sorted collections and refuses to list what a JVM orders by hash (`bebeb2a9a836`). No recorded answer rests on it.
- The part that makes a counterexample smaller could report an input on which the claim holds, because static state carried over between tries. It starts on a new machine now (`0abbbd90b87e`). No recorded input is affected.

The checker is held to [small random programs](../../lib/tests/random_programs.rs) whose answers a JVM gave. For arrays of any length they are new. I put thirteen wrong versions of the array model in place, one at a time. My first set of claims noticed almost none of them, so I made the claims name exact values. Now that set notices eleven, and the unit tests notice all thirteen.

## I1 · How far did the underlying reader move?

[Commons IO #860](https://github.com/apache/commons-io/pull/860) · `cfe19ad9dcc9` → `e806e6b59269`

The account is a position and a window's end. After each step the wrapper's answer, the source's position and the account have to agree. The parent charges what was asked, so a short skip ends the wrapper early, and it lets the source run past the window. The landing is proved on the finite questions of the brief, for two skips over any source, and for any number of steps.

Two differences remain on the landing. After `mark(a)`, a skip passes the place where reads stop (I1.5), which was known. And a request to step back goes straight to the source without the count, so the window's end moves back too (I1.6, I1.9). The parent kept the end where it was, so this is new with the change. My prediction for the parent of I1.6 was wrong at one kind of input: `StringReader` answers 0 to a step back from its end.

I1.12 is a false claim that agrees with the truth for 999 steps. It has to stay unproved, and it does. The checker's candidates for it are no runs of the program, so it says nothing.

<!-- results:I1 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I1.4-full | Count, wrapper suffix and delegate position after skip(r) at every window and prefix of 012345, on a delegate that moves as far as asked. | 196 and 0 of 336 | open: constructor of `FilterReader` | refuted, 0.064 s | open: constructor of `FilterReader` | proved, 0.78 s |
| I1.4-capped | The same on a delegate that moves one character per skip. | 216 and 0 of 336 | open: constructor of `FilterReader` | refuted, 0.096 s | open: constructor of `FilterReader` | proved, 0.49 s |
| I1.5-marked | After mark(a), skip stops where repeated reads stop. The recorded divergence. | 1,838 and 931 of 2,352 | open: constructor of `FilterReader` | refuted, 0.061 s | open: constructor of `FilterReader` | refuted, 0.2 s |
| I1.6-back | A step back of k, which StringReader allows, keeps the window's end. Reader.skip promises nothing for a negative request. | 6 and 56 of 56 | open: constructor of `FilterReader` | refuted, 0.6 s (not as predicted) | open: constructor of `FilterReader` | refuted, 0.058 s |
| I1.7-any-source | Two skips over a stand-in source of any length and any progress per call. | 581 and 0 of 1,728 | open: constructor of `FilterReader` | refuted, 0.31 s | open: constructor of `FilterReader` | proved, 10 s |
| I1.8-any-history | Any number of reads and skips in any order over the same stand-in. | 920 and 0 of 1,080 | open: constructor of `FilterReader` | open: time | open: constructor of `FilterReader` | open: time |
| I1.2-control | Request 1 on the short delegate at limit 3. | 0 and 0 of 1 | open: constructor of `FilterReader` | proved, 0.053 s | open: constructor of `FilterReader` | proved, 0.068 s |
| I1.3-false | Charging the request ends the wrapper after one character. | 0 and 1 of 1 | open: constructor of `FilterReader` | refuted, 0.086 s. The opposite was asked. | open: constructor of `FilterReader` | refuted, 0.057 s |
| I1.9-back-inside | A step back of k from inside the text keeps the window's end. | 0 and 50 of 50 | open: constructor of `FilterReader` | proved, 0.27 s | open: constructor of `FilterReader` | refuted, 0.064 s |
| I1.10-any-history | Any number of reads and skips in any order over the stand-in. | 920 and 0 of 1,080 | open: constructor of `FilterReader` | refuted, 0.077 s | open: constructor of `FilterReader` | proved, 14 s |
| I1.11-any-length | The same over a source that may end before the window does. | 864 and 0 of 2,400 | open: constructor of `FilterReader` | refuted, 0.067 s | open: constructor of `FilterReader` | proved, 46 s |
| I1.12-late-drift | A false claim whose account and source part at the thousandth step. No relation found early may prove it. | 20 and 20 of 30 | open: constructor of `FilterReader` | refuted, 0.067 s | open: constructor of `FilterReader` | open: a candidate that no run repeats |

<!-- end -->

## I2 · A filter must count characters that survive

[Commons IO #931](https://github.com/apache/commons-io/pull/931) · `31cc5e824df9` → `1af75d36371f`

Decided on both sides, over every 16-bit value of each character where the brief asked for three letters. A positive read makes progress or reports the end, a skip counts survivors, and discarded characters in front change nothing. One bulk read past a run of discarded characters is proved for a run of any length up to 1,000,000,000.

I2.5 asks for something `Reader` never promises: that cells past the returned count keep the caller's values. Both sides write there.

<!-- results:I2 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I2.1-bulk | Progress or end on every positive read, exact survivors, untouched neighbours. Strict over every UTF-16 unit, JVM over {x, a, b}. | 18,608 and 0 of 29,511 | open: constructor of `FilterReader` | refuted, 0.37 s | open: constructor of `FilterReader` | proved, 18 s |
| I2.2-skip | skip counts survivors and leaves the next one. | 5,822 and 0 of 9,837 | open: constructor of `FilterReader` | refuted, 0.4 s | open: constructor of `FilterReader` | proved, 25 s |
| I2.3-none | A request of none at every cursor, the end included. | 0 and 0 of 8,201 | open: constructor of `FilterReader` | proved, 0.29 s | open: constructor of `FilterReader` | proved, 0.31 s |
| I2.4-prefix | Discarded characters in front change nothing after a skip. | 9,094 and 0 of 17,488 | open: constructor of `FilterReader` | refuted, 0.14 s | open: constructor of `FilterReader` | proved, 78 s |
| I2.5-residue | The requested cells past the returned count keep the caller's values. Reader's contract is silent. | 1,736 and 1,314 of 3,279 | open: constructor of `FilterReader` | refuted, 0.062 s | open: constructor of `FilterReader` | refuted, 0.16 s |
| I2.6-any-run | One bulk read past a run of discarded characters of any length, over a stand-in source. | 31 and 0 of 45 | open: constructor of `FilterReader` | refuted, 0.051 s | open: constructor of `FilterReader` | proved, 0.31 s |
| I2.7-control | Nothing to discard. | 0 and 0 of 1 | open: constructor of `FilterReader` | proved, 0.049 s | open: constructor of `FilterReader` | proved, 0.049 s |
| I2.8-false | Counting what was consumed gives two for xxa. | 1 and 1 of 1 | open: constructor of `FilterReader` | refuted, 0.075 s | open: constructor of `FilterReader` | refuted, 0.051 s |
| I2.9-any-reads | Any number of single reads through a filter that discards nothing. | 0 and 0 of 20 | open: constructor of `FilterReader` | proved, 0.49 s | open: constructor of `FilterReader` | proved, 0.49 s |

<!-- end -->

## I3 · A zero-length read after EOF

[Jimfs #435](https://github.com/google/jimfs/pull/435) · `f0dcab50faa6` → `0e5725b4d44e`

Two results that must stay apart. On the deployed stream over the deployed in-memory file, an empty read gives zero and changes nothing, whatever reads came before it. That is proved. Through `Files.newInputStream` there are only JVM observations, at every cursor and offset: 90 of 180 points fail on the parent and none on the landing. The checker stops there in the startup of the path classes, at `Arrays.sort(char[])`.

<!-- results:I3 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I3.1-empty | Files.newInputStream: zero, kept destination and the twin's later reads, at every cursor and offset. | 90 and 0 of 180 | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` |
| I3.2-memory | The deployed stream, file and disk without the file system in front, over any bytes. | 558 and 0 of 1,440 | open: `FileTime.fromMillis` | refuted, 1.1 s | open: `FileTime.fromMillis` | proved, 0.12 s |
| I3.3-grown | A stream that made an empty read sees bytes appended later as its twin does. | 90 and 0 of 360 | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` |
| I3.4-control | An empty read away from the end. | 0 and 0 of 1 | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` | open: `Arrays.sort` |
| I3.5-false | Reporting the end before looking at the request. | 0 and 1 of 1 | open: `Arrays.sort` | open: `Arrays.sort`. The opposite was asked. | open: `Arrays.sort` | open: `Arrays.sort` |
| I3.6-any-reads | Any number of reads in any order over any bytes, each single, empty or of up to three. Empty ones give zero and move nothing. | 1,473 and 0 of 4,960 | open: `FileTime.fromMillis` | refuted, 0.66 s | open: `FileTime.fromMillis` | proved, 7.1 s |
| I3.7-control | An empty read away from the end, on the memory-only stream. | 0 and 0 of 1 | open: `FileTime.fromMillis` | proved, 0.12 s | open: `FileTime.fromMillis` | proved, 0.079 s |
| I3.8-false | Reporting the end before looking at the request, there. | 0 and 1 of 1 | open: `FileTime.fromMillis` | refuted, 0.55 s. The opposite was asked. | open: `FileTime.fromMillis` | refuted, 0.59 s |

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
| I4.6-slice | Exact data, intact neighbours, a quiet end and a readable second entry. Strict over every byte, JVM over {0, 1, 128, 255}. | 47,208 and 0 of 65,280 | open: `String.equalsIgnoreCase` | refuted, 4.9 s | open: `String.equalsIgnoreCase` | proved, 152 s |
| I4.7-corrupt | A checksum that is off by one is rejected whatever the caller's array held before. | 233 and 0 of 6,800 | open: `String.equalsIgnoreCase` | refuted, 4.1 s | open: `String.equalsIgnoreCase` | proved, 4.3 s |
| I4.8-caller-bytes | The verdict is the sum of the array's first cells, the caller's own among them. | 0 and 4,758 of 6,800 | open: `String.equalsIgnoreCase` | proved, 3.8 s | open: `String.equalsIgnoreCase` | refuted, 3.7 s |
| I4.9-control | The recorded payload at offset zero. | 0 and 0 of 1 | open: `String.equalsIgnoreCase` | proved, 3.2 s | open: `String.equalsIgnoreCase` | proved, 3.6 s |
| I4.10-false | Right bytes alone taken for validation. | 1 and 1 of 1 | open: `String.equalsIgnoreCase` | refuted, 4 s | open: `String.equalsIgnoreCase` | refuted, 4 s |

<!-- end -->

## I5 · Count a write's length independently of its offset

[Spring Boot #52593](https://github.com/spring-projects/spring-boot/pull/52593) · `a938beab5f1d` → `979ccd4e9ff5`

The one case the checker could already decide. New is any number of empty writes before a real one. The archive question (I5.3) writes files and is an observation on a JVM, now on both sides: 15 of 19 points fail on the parent and none on the landing.

<!-- results:I5 -->

| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |
|---|---|---|---|---|---|---|
| I5.1-writes | Up to three legal slices, empty ones among them: the size is the sum of lengths and the contents their concatenation. | 1,872 and 0 of 2,000 | refuted, 0.073 s | refuted, 0.078 s | proved, 0.61 s | proved, 0.65 s |
| I5.2-relayout | One write, two writes and a shifted window of a larger array agree. | 165 and 0 of 180 | refuted, 0.055 s | refuted, 0.095 s | proved, 0.2 s | proved, 0.31 s |
| I5.3-archive | A layer whose declared sizes an independent reader accepts, across the 4,099-byte memory limit. | 15 and 0 of 19 | JVM only | JVM only | JVM only | JVM only |
| I5.4-control | A write from offset zero. | 0 and 0 of 1 | proved, 0.077 s | proved, 0.073 s | proved, 0.053 s | proved, 0.071 s |
| I5.5-false | Taking the offset from the length. | 0 and 1 of 1 | refuted, 0.092 s | refuted, 0.067 s. The opposite was asked. | refuted, 0.064 s | refuted, 0.069 s |
| I5.6-any-empties | Any number of empty writes at an offset before one real write. | 24 and 0 of 44 | refuted, 0.096 s | refuted, 0.096 s | proved, 0.077 s | proved, 0.67 s |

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
| I6.5-bare | The deployed in-memory part with headers that hold nothing, over any bytes. | 546 and 0 of 547 | refuted, 4.8 s | refuted, 3.8 s | proved, 1.9 s | proved, 0.89 s |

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
| I7.8-from-start | The safe region: a view that starts at its array's first byte, whatever follows the value. | 0 of 168 | no such code | no such code | open: outside the fragment: reads static field java.math.BigInteger.posConst from Stud | proved, 0.65 s |
| I7.9-positioned | The same visible bytes behind a position. | 124 of 168 | no such code | no such code | open: outside the fragment: reads static field java.math.BigInteger.posConst from Stud | refuted, 0.95 s |
| I7.10-sliced | The same visible bytes in a slice. | 124 of 168 | no such code | no such code | open: outside the fragment: reads static field java.math.BigInteger.posConst from Stud | refuted, 0.92 s |
| I7.11-cut-short | A view that ends before the value does not decode to it. | 126 of 126 | no such code | no such code | open: outside the fragment: reads static field java.math.BigInteger.posConst from Stud | refuted, 0.84 s |
| I7.12-view-ignored | The mechanism: a view decodes to what its whole backing array decodes to. | 0 of 10,791 | no such code | no such code | open: outside the fragment: reads static field java.math.BigInteger.ZERO from org.apac | open: `String.valueOf` |
| I7.13-control | 12.30 keeps its scale. | 0 of 1 | no such code | no such code | proved, 0.56 s | proved, 0.48 s |
| I7.14-false | Numeric equality taken for the same decimal. | 1 of 1 | no such code | no such code | open: outside the fragment: reads static field java.math.BigInteger.posConst from Stud | refuted, 0.77 s |
| I7.15-view-ignored | The mechanism: a view decodes to what its whole backing array decodes to. | 0 of 10,791 | no such code | no such code | open: outside the fragment: reads static field java.math.BigInteger.ZERO from org.apac | proved, 1.3 s |
| I7.16-control | A byte of magnitude and a scale decode to a value, and an empty array to an exception. | 0 of 1 | no such code | no such code | open: constructor of `RuntimeException` | proved, 0.39 s |
| I7.17-false | Every array taken to decode to a value. | 1 of 1 | no such code | no such code | open: constructor of `RuntimeException` | refuted, 0.53 s |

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
| T1.1-skipped | A skip gives what is left of any window after any reads, however much is asked, and the next read is the unit behind it. | 168 and 0 of 10,125 | refuted, 0.17 s | refuted, 0.31 s | proved, 0.25 s | proved, 0.33 s |
| T1.2-history | Any number of reads, skips, marks and resets in any order. | 27 and 0 of 2,916 | refuted, 88 s | refuted, 94 s | proved, 2.5 s | proved, 6.2 s |
| T1.3-control | Two of four units, after one was read. | 0 and 0 of 1 | proved, 0.029 s | proved, 0.063 s | proved, 0.02 s | proved, 0.036 s |
| T1.4-false | A skip that gives whatever is asked. | 1 and 1 of 1 | refuted, 0.024 s | refuted, 0.038 s | refuted, 0.022 s | refuted, 0.064 s |

<!-- end -->

### T2

<!-- results:T2 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T2.1-unmarked | After any reads and a reset that no mark preceded, everything comes once more and the hidden mark stays hidden. | 9,548 and 0 of 9,555 | refuted, 0.79 s | refuted, 0.27 s | proved, 0.68 s | proved, 0.72 s |
| T2.2-marked | The same from a mark, which both sides kept. | 0 and 0 of 8,525 | proved, 0.93 s | proved, 0.92 s | proved, 1.1 s | proved, 0.8 s |
| T2.3-history | Any number of reads, skips, marks and resets in any order. | 149 and 0 of 960 | open: a loop in `StreamOpFlag$MaskBuilder.build` | refuted, 0.23 s | open: a loop in `Study.history` | proved, 62 s |
| T2.4-control | A mark, one read and a reset behind a hidden mark. | 0 and 0 of 1 | proved, 0.16 s | proved, 0.087 s | proved, 0.1 s | proved, 0.086 s |
| T2.5-false | The hidden mark is the first thing seen after a reset. | 0 and 1 of 1 | refuted, 0.24 s | refuted, 0.24 s. The opposite was asked. | refuted, 0.27 s | refuted, 0.22 s |

<!-- end -->

### T3

<!-- results:T3 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T3.1-reads | What the hook was told of any number of reads is what the delegate gave, over a stand-in of any length and progress. | 528 and 0 of 1,344 | open: a loop in `StreamOpFlag$MaskBuilder.build` | refuted, 0.2 s | open: a loop in `StreamOpFlag$MaskBuilder.build` | proved, 39 s |
| T3.2-told | The same of two bulk reads and single ones to the end, over any bytes. | 1,216 and 0 of 1,408 | refuted, 2.3 s | refuted, 0.29 s | proved, 2.7 s | proved, 1.6 s |
| T3.3-control | Bytes of value one are told alike as values and as counts. | 0 and 0 of 1 | proved, 0.19 s | proved, 0.12 s | proved, 0.18 s | proved, 0.098 s |
| T3.4-false | The hook is told a byte's value. | 0 and 1 of 1 | refuted, 0.38 s | refuted, 0.2 s. The opposite was asked. | refuted, 0.22 s | refuted, 0.2 s |

<!-- end -->

### T4

<!-- results:T4 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T4.1-repeated | A byte written count times stands count times behind what was there, across the buffers the stream grows by. | 0 of 1,920 | no such code | no such code | proved, 1 s | proved, 0.94 s |
| T4.2-counted | The size after any number of bytes, whatever the first buffer was. | 0 of 24 | no such code | no such code | open: a loop in `AbstractByteArrayOutputStream.writeRepeat` | proved, 50 s |
| T4.3-control | Three bytes into a buffer of one. | 0 of 1 | no such code | no such code | proved, 0.073 s | proved, 0.023 s |
| T4.4-false | The count is the size, whatever was there. | 1 of 1 | no such code | no such code | refuted, 0.12 s | refuted, 0.1 s |

<!-- end -->

### T5

<!-- results:T5 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T5.1-over | Cursor, length and bytes after some bytes, a cursor put back among them, a slice from there and one byte more. | 486 and 0 of 1,800 | refuted, 2.1 s | refuted, 2.9 s | proved, 3.6 s | proved, 9 s |
| T5.2-history | Cursor and length after any number of single and slice writes and of cursors put back. | 0 and 0 of 960 | open: a loop in `Study.history` | open: a candidate that needs a JVM | open: a loop in `Study.history` | proved, 11 s |
| T5.3-control | A slice behind the last byte. | 0 and 0 of 1 | proved, 0.065 s | proved, 0.13 s | proved, 0.077 s | proved, 0.1 s |
| T5.4-false | The cursor stays where the overwrite began. | 0 and 1 of 1 | refuted, 0.035 s | refuted, 0.084 s. The opposite was asked. | refuted, 0.061 s | refuted, 0.074 s |
| T5.5-any-place | Cursor and length after any number of single and slice writes and of cursors put back to one of the first 64 places. | not asked | not asked | not asked | not asked | not asked |

<!-- end -->

### T6

<!-- results:T6 -->

| ID | What is asked | A JVM breaks | Parent, first | Parent, now | Landing, first | Landing, now |
|---|---|---|---|---|---|---|
| T6.1-bulk | Two bulk reads to any place, which may part a pair: the count is the UTF-8 length of the units given. | 1,440 and 0 of 2,256 | open: `Charset.newEncoder` | refuted, 0.53 s | open: `Charset.newEncoder` | proved, 12 s |
| T6.2-single | The same one unit at a time. | 0 and 0 of 47 | open: `Charset.newEncoder` | proved, 0.51 s | open: `Charset.newEncoder` | proved, 0.49 s |
| T6.3-at-end | A read that reports the end moves neither count. Both sides look as if it did: the end is counted as a unit of three bytes. | 47 and 47 of 47 | open: `Charset.newEncoder` | refuted, 0.13 s | open: `Charset.newEncoder` | refuted, 0.15 s |
| T6.4-control | Two ASCII letters at the front of the array. | 0 and 0 of 1 | open: `Charset.newEncoder` | proved, 0.062 s | open: `Charset.newEncoder` | proved, 0.067 s |
| T6.5-false | A unit counts for a byte. | 1 and 1 of 1 | open: `Charset.newEncoder` | refuted, 0.18 s | open: `Charset.newEncoder` | refuted, 0.14 s |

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
| U1.sequence, U1.readers | `Pattern.compile` in Guava's startup | Lifted since. Asked again |
| U2.letters, U6 | A char buffer called as a `CharSequence` | Lifted since. Asked again |
| U3 and U4 channels, U2.capped | `String.format` in a message, and a declared exception | Lifted since. Asked again |
| U2.merged-history, U2.unread-history | A strict order between a place and its end | Lifted since. Asked again |
| U1.joined-history, U4.content-history, U5.slab-history | Time. A position that is a sum over two sources, a skip with a loop of its own, and an array of arrays | Open |

## What was run

I5, I6, L4, U2 and U4 ran on Temurin 25.0.5, the others on 21.0.13. Memory peaked at 1.7 GiB. The checker is named by the first digits of its SHA-256.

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
| [`any-length`](../../verification/batches/proof-03-any-length.json), [`any-length-laws`](../../verification/batches/proof-03-any-length-laws.json) | This change | 471 | queued | |

[The registration](../../verification/experiments/proof-03-stateful-io/registration.json) holds all 400 questions with prediction, domain, bounds and 4.3 million JVM points a side. A question is never changed once it was answered. A follow-up has an id of its own and names what it follows.

Two sets of jobs failed before any checker ran, and count for nothing. The first 13 of `unmodified` could not see the old checker's file, and the first job of T5 could not see its JDK. Both were gaps in what I had told the queue.

**Regressions.** None: every question that an earlier checker decided has the same answer from the newest one, in all four sets. The tests that each change of the checker reaches passed before it was committed, and all 70 recorded replays agree.

## Next

Give the checker a relation between a buffer and the text it was filled from: "this buffer holds the text from place p on". The laws for a text of any length are proved for streams without a buffer, and stop at every stream that has one. The same relation is missing where the older law copies its text. It would carry the first law from arrays to files, sockets and decoders, whose streams all read through a buffer. The smallest case to start with is L1.buffered-skips-far, the `UnsynchronizedBufferedInputStream` with a buffer of two bytes.
