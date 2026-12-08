import org.apache.hadoop.io.erasurecode.rawcoder.EmptyChunkCalls;

/**
 * A control of T4.7's observer in the Hadoop #8518 review, and no claim: the two actors of
 * LargerCacheKeptByTwoRequests, unchanged, with an observer that first asks the helper for 8,194 bytes again
 * and only then reads the cache's length. That further call grows a shrunk cache back, so this observer reports
 * 8,194 as the final capacity in every schedule, on the parent too. It shows what T4.7's observer must not do:
 * with it a schedule in which the cache shrank and the larger caller still got its array reads as an allowed
 * observation. A short return stays visible, because the lengths come from the arrays the actors kept.
 */
public final class RepairingReadHidesShrunkCache {
    static final int INITIAL = 4096, LARGER = 8194, SMALLER = 4097;
    static byte[] toLarger, toSmaller;

    static void setup() throws Exception {
        int initial = EmptyChunkCalls.capacity();
        if (initial != INITIAL) {
            throw new IllegalStateException("the cache starts at " + initial + " bytes, not " + INITIAL);
        }
        length(null);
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
        EmptyChunkCalls.emptyChunk(LARGER);
        return length(toLarger) + "," + length(toSmaller) + "," + EmptyChunkCalls.capacity();
    }
}
