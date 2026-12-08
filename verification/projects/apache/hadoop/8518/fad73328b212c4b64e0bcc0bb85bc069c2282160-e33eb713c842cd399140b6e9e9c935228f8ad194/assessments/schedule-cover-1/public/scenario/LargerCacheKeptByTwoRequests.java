import org.apache.hadoop.io.erasurecode.rawcoder.EmptyChunkCalls;

/**
 * T4.7 of the Hadoop #8518 review: from the class's own 4,096-byte cache, one caller asks the original
 * CoderUtil.getEmptyChunk(int) for 8,194 zero bytes and another for 4,097, one call each, with no gate and no
 * outer monitor. The property: each caller gets an array at least as long as it asked for, and the cache still
 * holds 8,194 bytes after both calls.
 *
 * The call goes through EmptyChunkCalls, the first review's class in Hadoop's package, because the method is
 * package-private: that is a package-local boundary, not a public one. setup() reads the cache's length by
 * reflection, which initializes CoderUtil and calls nothing of it: the slow path is not warmed, since a call
 * that grows the cache would change the state under study. The observation is the length of the array each
 * actor's own call returned (the larger request first, then the smaller) and the cache's length, read by
 * reflection alone: no further call to the helper, which could grow the cache again and hide a shrink.
 */
public final class LargerCacheKeptByTwoRequests {
    static final int INITIAL = 4096, LARGER = 8194, SMALLER = 4097;
    static byte[] toLarger, toSmaller;

    static void setup() throws Exception {
        int initial = EmptyChunkCalls.capacity();
        if (initial != INITIAL) {
            throw new IllegalStateException("the cache starts at " + initial + " bytes, not " + INITIAL);
        }
        observe();
    }

    static void actor0() {
        toLarger = EmptyChunkCalls.emptyChunk(LARGER);
    }

    static void actor1() {
        toSmaller = EmptyChunkCalls.emptyChunk(SMALLER);
    }

    static String length(byte[] array) {
        return array == null ? "none" : Integer.toString(array.length);
    }

    static String observe() throws Exception {
        return length(toLarger) + "," + length(toSmaller) + "," + EmptyChunkCalls.capacity();
    }
}
