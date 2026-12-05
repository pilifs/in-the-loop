# Streaming XXH32 across every partition through 17 bytes

The caller enters through the released safe factory. For each of 262,144 selectors it hashes a prefix, resets, feeds an empty update and a partitioned word, reads twice and checks both framed input arrays. The scalar oracle follows the locked XXH32 specification. The original JARs come from lz4-java 1.7.1 and 1.8.0. Cold factory initialization and the finite JVM observations have separate obligations.

[Registered comparison and controls](../../verification/experiments/formal-verification-opportunities/registration.json)

## Result

On both shipped lz4-java JARs the safe streaming factory passed every registered seed/length/mask history and the independent controls. The compiled selector mapping was checked separately. The cold strict proof stops at ClassLoader.loadClass in XXHashFactory.classInstance.

[Release comparison](../../verification/projects/lz4/lz4-java/releases/45639f68a3c46df4ddb17ec28ce05738272e3349-78eae489e8163e4df56735a79dd8ef9c4f4ec056/assessments/stream-partitions/review.md) · [Checked receipts and costs](../../llm-dlc/loops/formal-verification-opportunities-brief-results.md)
