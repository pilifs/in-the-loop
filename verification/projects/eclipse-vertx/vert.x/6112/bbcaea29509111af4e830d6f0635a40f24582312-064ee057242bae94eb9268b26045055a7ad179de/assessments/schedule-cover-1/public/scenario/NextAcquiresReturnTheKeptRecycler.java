import com.fasterxml.jackson.core.util.BufferRecycler;

/**
 * A control of T5.7's observer, and no claim: what the next two public acquires return after the same two calls.
 *
 * The pool, A, B, the two actors and the reading of the chain are BothRecyclersKeptByReleaseAndAcquire's
 * own: this class calls them. Its observation is that class's, followed by what two further calls of acquirePooled()
 * on the same pool return once the chain has been read: "acquired=B chain=[A] drain=A then=fresh". "fresh" is a
 * recycler that is none of A, B, the racing acquire's return and the drain before it; one of those two is named
 * "acquired-again" or "drain-again", and no recycler "none".
 */
public final class NextAcquiresReturnTheKeptRecycler {
    static void setup() throws Exception {
        BothRecyclersKeptByReleaseAndAcquire.setup();
    }

    static void actor0() {
        BothRecyclersKeptByReleaseAndAcquire.actor0();
    }

    static void actor1() {
        BothRecyclersKeptByReleaseAndAcquire.actor1();
    }

    static String observe() throws Exception {
        String walked = BothRecyclersKeptByReleaseAndAcquire.observe();
        BufferRecycler first = BothRecyclersKeptByReleaseAndAcquire.pool.acquirePooled();
        BufferRecycler second = BothRecyclersKeptByReleaseAndAcquire.pool.acquirePooled();
        return walked + " drain=" + name(first, null) + " then=" + name(second, first);
    }

    static String name(BufferRecycler recycler, BufferRecycler before) {
        return recycler == null ? "none" : recycler == BothRecyclersKeptByReleaseAndAcquire.a ? "A"
                : recycler == BothRecyclersKeptByReleaseAndAcquire.b ? "B"
                : recycler == BothRecyclersKeptByReleaseAndAcquire.acquired ? "acquired-again"
                : recycler == before ? "drain-again" : "fresh";
    }
}
