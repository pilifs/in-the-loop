# Observe the first write on an empty builder

The original negative-length caller already had a prefix. The landed upstream test writeInvalidBounds starts with an empty ByteArrayBuilder and was transplanted onto the parent. It checks the exception. Reduce that upstream history to one public slice write on a fresh builder, then read size before materializing the bytes, including on the exceptional exit. Compare it with a valid, nonzero-offset one-byte slice of two distinguishable source bytes on another fresh builder. Register the exact bytes and the two predictions before measuring.

Give the changed-behavior predicate a separate ID from the JVM observations. Reuse the prepared JDK and role receipts. Follow the standard independent caller target for a strict candidate on the original archives. The previous overlong-write predicate reached a JDK exception helper on the landing. Record what a smaller history actually checks. Label a qualified preservation control by its own scope.
