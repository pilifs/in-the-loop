# Streaming XXH32 after the safe factory has returned

Example 649 asks its question from a cold JVM, and a strict proof of it stops where the factory looks its classes up by name. This entry registers the same caller under one stated premise: an earlier `XXHashFactory.safeInstance()` returned in this JVM, with the caller and the library defined by the application loader. The caller, the payload, the two seeds and the 262,144 selectors are example 649's.

The [prologue](controls/WarmPrologue.java) makes that first call on the original JVM, prints the singleton, the classes its fields hold and the receiver's class chain with their loader and archive, and then runs every history. The [other-loader launch](controls/IsolatedLoader.java) is one the premise does not cover. The [claim](claims/history.json) carries the premise as its assumptions.

[Registration, arms and controls](../../verification/experiments/proof-follow-ups/stripe.json) · [Cold entry](../649-lz4-streaming-xxh32/README.md)
