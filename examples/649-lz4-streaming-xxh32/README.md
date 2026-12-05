# Streaming XXH32 across every partition through 17 bytes

The caller enters through the released safe factory. For each of 262,144 selectors it hashes a prefix, resets, feeds an empty update and a partitioned word, reads twice and checks both framed input arrays. The scalar oracle follows the locked XXH32 specification. The original JARs come from lz4-java 1.7.1 and 1.8.0. Cold factory initialization and the finite JVM observations have separate obligations.

[Registered comparison and controls](../../verification/experiments/formal-verification-opportunities/registration.json)
