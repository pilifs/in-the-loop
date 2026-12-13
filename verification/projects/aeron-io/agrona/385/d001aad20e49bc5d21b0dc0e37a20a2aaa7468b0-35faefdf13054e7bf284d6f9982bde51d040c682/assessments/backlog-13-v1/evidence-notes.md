# Four rejected source slices on a heap receiver

The [caller](public/caller/PublicCaller.java) requires bounds checking. The destination starts with four bytes. Writing three at index 3 needs capacity six. The rejected source slice starts at 1 of 3. On every rejection, both sides throw `IndexOutOfBoundsException` and leave the source unchanged. Only the parent has already grown the receiver to six, retaining its prefix and adding two zero bytes. The fix preserves all four bytes and the capacity.

Each matching successful copy from index 0 writes 31, 32, 33 at indices 3 through 5. Only the relative ByteBuffer success advances its position. Its rejected copy preserves position 1 and limit 3. Array, absolute ByteBuffer and heap-backed DirectBuffer each have separate [before and after readings](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json).

Both [rebuilds](runs/20261213-144200-backlog-13-retained-385-145b861e/fresh-builds.json) differed in `UnsafeApi.class`. The caller ran on the exact resolution JAR for each side, on JDK 25.0.5+8-LTS. The recorded class bindings include that class as well as the receiver and its superclass. The earlier [successful expanding copy](../../../../../../../experiments/java-pr-proof-transfer-20/reviews/16.md) stands.

The whole-array convenience overload has no invalid source slice to select. **Native and off-heap overloads were unexercised.** The profile omits JNI. A separate deployment decision with pinned native inputs and matching positive controls is required before extending this result.
