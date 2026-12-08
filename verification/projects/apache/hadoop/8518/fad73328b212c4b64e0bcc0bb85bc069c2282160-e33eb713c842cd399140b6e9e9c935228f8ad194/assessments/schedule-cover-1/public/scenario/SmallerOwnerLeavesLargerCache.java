import org.apache.hadoop.io.erasurecode.rawcoder.CoderUtil;
import org.apache.hadoop.io.erasurecode.rawcoder.EmptyChunkCalls;

/**
 * T4.13 of the Hadoop #8518 review, the reversed-order control of T4.7: the caller that asks for 4,097 zero
 * bytes owns the real CoderUtil class monitor around its one call to the original getEmptyChunk(int), and the
 * caller that asks for 8,194 makes its one call normally. The property, on both revisions: the larger caller
 * gets 8,194 bytes and the cache ends at 8,194, whoever takes the monitor first, because the smaller caller
 * checks the cache only while it owns the monitor and so cannot replace an array the larger one installed.
 *
 * The monitor the first actor takes is the one the helper itself synchronizes on (CoderUtil.class, a public
 * class), so the helper's own monitorenter in that actor is a re-entry. The observation is the length each
 * actor's own call returned (the smaller request first, then the larger) and the cache's length, read by
 * reflection alone. setup() reads the cache's length the same way and does not warm the slow path.
 */
public final class SmallerOwnerLeavesLargerCache {
    static final int INITIAL = 4096, LARGER = 8194, SMALLER = 4097;
    static byte[] toSmaller, toLarger;

    static void setup() throws Exception {
        int initial = EmptyChunkCalls.capacity();
        if (initial != INITIAL) {
            throw new IllegalStateException("the cache starts at " + initial + " bytes, not " + INITIAL);
        }
        observe();
    }

    static void actor0() {
        synchronized (CoderUtil.class) {
            toSmaller = EmptyChunkCalls.emptyChunk(SMALLER);
        }
    }

    static void actor1() {
        toLarger = EmptyChunkCalls.emptyChunk(LARGER);
    }

    static String length(byte[] array) {
        return array == null ? "none" : Integer.toString(array.length);
    }

    static String observe() throws Exception {
        return length(toSmaller) + "," + length(toLarger) + "," + EmptyChunkCalls.capacity();
    }
}
