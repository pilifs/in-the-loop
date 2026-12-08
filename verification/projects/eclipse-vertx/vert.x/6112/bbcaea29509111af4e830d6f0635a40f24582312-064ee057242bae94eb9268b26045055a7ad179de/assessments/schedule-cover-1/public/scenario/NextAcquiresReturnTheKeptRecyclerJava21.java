import tools.jackson.core.util.BufferRecycler;

/**
 * A control of T5.8's observer, and no claim: what the next two public acquires return after the same two calls.
 *
 * The pool, A, B, the two actors and the reading of the chain are BothRecyclersKeptByReleaseAndAcquireJava21's
 * own: this class calls them. Its observation is that class's, followed by what two further calls of acquirePooled()
 * on the same pool return once the chain has been read: "acquired=B chain=[A] drain=A then=fresh". "fresh" is a
 * recycler that is none of A, B, the racing acquire's return and the drain before it; one of those two is named
 * "acquired-again" or "drain-again", and no recycler "none".
 */
public final class NextAcquiresReturnTheKeptRecyclerJava21 {
    static void setup() throws Exception {
        BothRecyclersKeptByReleaseAndAcquireJava21.setup();
    }

    static void actor0() {
        BothRecyclersKeptByReleaseAndAcquireJava21.actor0();
    }

    static void actor1() {
        BothRecyclersKeptByReleaseAndAcquireJava21.actor1();
    }

    static String observe() throws Exception {
        String walked = BothRecyclersKeptByReleaseAndAcquireJava21.observe();
        BufferRecycler first = BothRecyclersKeptByReleaseAndAcquireJava21.pool.acquirePooled();
        BufferRecycler second = BothRecyclersKeptByReleaseAndAcquireJava21.pool.acquirePooled();
        return walked + " drain=" + name(first, null) + " then=" + name(second, first);
    }

    static String name(BufferRecycler recycler, BufferRecycler before) {
        return recycler == null ? "none" : recycler == BothRecyclersKeptByReleaseAndAcquireJava21.a ? "A"
                : recycler == BothRecyclersKeptByReleaseAndAcquireJava21.b ? "B"
                : recycler == BothRecyclersKeptByReleaseAndAcquireJava21.acquired ? "acquired-again"
                : recycler == before ? "drain-again" : "fresh";
    }
}
