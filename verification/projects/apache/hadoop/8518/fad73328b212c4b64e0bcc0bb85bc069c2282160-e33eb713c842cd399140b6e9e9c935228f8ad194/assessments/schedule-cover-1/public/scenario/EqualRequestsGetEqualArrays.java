import org.apache.hadoop.io.erasurecode.rawcoder.EmptyChunkCalls;

/**
 * T4.14 of the Hadoop #8518 review, the equal-size control of T4.7: from the class's own 4,096-byte cache two
 * callers each ask the original CoderUtil.getEmptyChunk(int) for 4,097 zero bytes, one call each, with no gate.
 * The property, on both revisions: each gets 4,097 bytes and the cache ends at 4,097, in every order, because
 * either caller's allocation has exactly the size both need.
 *
 * The observation is the length of the array each actor's own call returned, in actor order, and the cache's
 * length, read by reflection alone. setup() reads the cache's length the same way and does not warm the slow
 * path.
 */
public final class EqualRequestsGetEqualArrays {
    static final int INITIAL = 4096, EQUAL = 4097;
    static byte[] toFirst, toSecond;

    static void setup() throws Exception {
        int initial = EmptyChunkCalls.capacity();
        if (initial != INITIAL) {
            throw new IllegalStateException("the cache starts at " + initial + " bytes, not " + INITIAL);
        }
        observe();
    }

    static void actor0() {
        toFirst = EmptyChunkCalls.emptyChunk(EQUAL);
    }

    static void actor1() {
        toSecond = EmptyChunkCalls.emptyChunk(EQUAL);
    }

    static String length(byte[] array) {
        return array == null ? "none" : Integer.toString(array.length);
    }

    static String observe() throws Exception {
        return length(toFirst) + "," + length(toSecond) + "," + EmptyChunkCalls.capacity();
    }
}
