# Default block reader rejects its own writer on the submitted revision

**Local report draft for [lz4-java #181](https://github.com/lz4/lz4-java/pull/181).** The repository is archived and the proposal remains unmerged. This concerns the Ant build of `d0106013a0e28ad9b8b70216ff8939ffceddc904`. Neither published control, `org.lz4:lz4-java:1.7.1` or `org.lz4:lz4-java:1.8.0`, exhibits this round-trip failure.

Run the [standalone caller](BlockRead.java) in this directory with JDK 21 and the original head JAR. Its SHA-256 is `0685742ab6472a87c449dae4c2319f2108df3e7b6080724a1b739c035f8145e3`.

```sh
java -cp lz4-java-head.jar BlockRead.java
```

Write one zero byte, close, and open the one-argument reader. Expect the first read to give 0 and the next −1. Instead the first read throws `java.io.IOException: Stream is corrupted` at [refill line 261](https://github.com/lz4/lz4-java/blob/d0106013a0e28ad9b8b70216ff8939ffceddc904/src/java/net/jpountz/lz4/LZ4BlockInputStream.java#L258-L262). Closing twice reproduces `testDoubleClose`. Appending a second independent stream containing byte 01 reproduces the first read in `testConcatenationOfSerializedStreams`. The one-close case isolates the common cause. Both the second close and the second stream can be removed. [Source-launch output](BlockRead.txt) · [Upstream tests](https://github.com/lz4/lz4-java/blob/d0106013a0e28ad9b8b70216ff8939ffceddc904/src/test/net/jpountz/lz4/LZ4BlockStreamingTest.java)

The [writer](https://github.com/lz4/lz4-java/blob/d0106013a0e28ad9b8b70216ff8939ffceddc904/src/java/net/jpountz/lz4/LZ4BlockOutputStream.java#L149-L154) deliberately stores the old 28-bit checksum. At seed `0x9747b28c` the scalar for byte 00 is `ba2acfb9`. The file holds `0a2acfb9` at offset 17. The [default reader](https://github.com/lz4/lz4-java/blob/d0106013a0e28ad9b8b70216ff8939ffceddc904/src/java/net/jpountz/lz4/LZ4BlockInputStream.java#L103-L131) delegates to the decompressor overload, which takes the full-width view. Only the boolean overload wraps the view with `Drop4BitsChecksum`. Passing `true` preserves the first-stream stopping rule and reads the file correctly. Passing `false` returns both payloads in order. A reader using a user-supplied checksum should keep honoring that explicit choice.

The [file matrix](compatibility/matrix.json) stores every emitted file, header and read outcome. JNI and Java-only loading agree. Old readers accept the head writer's files. The head default reader rejects high-nibble files from old writers as well as its own. The intermediate mask-only revision reads and writes the full word. Changing just the top nibble selects which readers accept a file. A one-bit error in the low part is rejected throughout. The compressed payload checks the same distinction after actual decompression. Byte 0c is the control where both checksum words coincide.

[Published PR comparison](review.md) · [Receipt readback](readback.json) · [Provider and cross-read code](compatibility/measure.py)
