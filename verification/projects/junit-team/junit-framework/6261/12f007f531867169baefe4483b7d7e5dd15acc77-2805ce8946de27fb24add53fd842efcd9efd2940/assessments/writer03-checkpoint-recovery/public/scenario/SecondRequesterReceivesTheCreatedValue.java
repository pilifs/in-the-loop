import java.util.concurrent.locks.LockSupport;
import org.junit.platform.engine.support.store.NamespacedHierarchicalStore;

/**
 * T6.15 of JUnit #6261: actor A calls computeIfAbsent for K on an empty store; actor B asks the same store for K,
 * with a counted fallback, once A's creator has let it in. Both revisions are expected to give B the value A
 * created, whether B arrives while A is still creating it (B then waits for A's task) or after it is stored.
 *
 * The scenario of the schedule explorer (examples/tools/targets/schedule_explorer.py): setup() builds the state,
 * actor0() is A's call and actor1() is B's, observe() the terminal observation. It is the same source on both
 * revisions.
 *
 * The gate. B may ask only after A's creator has been entered, so K's pending entry is in the map before B's call
 * and only A can create the value. The gate is one-way and A never waits at it: A's creator sets `admitted` and
 * wakes the thread published in `waiting`, if there is one; B publishes itself, then parks until `admitted` is
 * set. Both fields are volatile, so one of the two sees the other's write under sequential consistency. A park at
 * the gate is the scenario's own wait and says nothing about the store.
 *
 * What setup() warms, on throwaway stores, so that class initialization and linkage are over before the actors
 * start: both actors' calls one after the other on the starting thread (A's creator wakes the thread published at
 * the gate, B's call then finds the stored value), and a second thread that asks for K while K's creator stands in
 * it, waits for the store's task and gets the value, which runs the wait and the wake-up of the store's FutureTask
 * once. That thread is started and joined here.
 *
 * observe() reads the scenario's own fields, and asks the store for K only when both calls have ended: a read of
 * a pending entry would park the observer.
 *
 *   A=, B=     V | W | other       what the actor's call returned, by identity
 *              threw(T)            the exception its call threw
 *              incomplete          its call has neither returned nor thrown
 *   get=       what get(K) returns after both calls, by identity, or `unread` when one of them has not ended
 *   creators=  how often A's creator ran
 *   fallback=  how often B's creator ran
 *
 * The order of the two returns is not in the observation: an actor can be held between its return and the write
 * that records it. The review's job step reads it from the run records, where each return is an instruction of
 * the store's own method.
 */
public final class SecondRequesterReceivesTheCreatedValue {
    static final String NS = "extensions";

    /** An immutable key: equal by its label, hash code 42 whatever the label, displayed as the label. */
    static final class Key {
        final String label;

        Key(String label) {
            this.label = label;
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof Key && ((Key) other).label.equals(label);
        }

        @Override
        public int hashCode() {
            return 42;
        }

        @Override
        public String toString() {
            return label;
        }
    }

    static final Key K = new Key("K");
    static final Object V = new Object(), W = new Object();

    static NamespacedHierarchicalStore<String> store;
    // The gate: opened once, inside A's creator.
    static volatile boolean admitted;
    static volatile Thread waiting;
    // Each written by one actor alone, read by observe() when no actor can move.
    static Object aReturned, bReturned;
    static Throwable aThrew, bThrew;
    static int creators, fallbacks;

    static void setup() throws Exception {
        // Both calls, one after the other: A's creator wakes the published thread, B's call finds the stored value.
        store = new NamespacedHierarchicalStore<>(null);
        waiting = Thread.currentThread();
        createValue();
        LockSupport.park();                 // takes the permit A's creator gave this thread; it does not wait
        requestValue();
        if (!observe().equals("A=V B=V get=V creators=1 fallback=0")) {
            throw new IllegalStateException("the warm-up's two calls observed " + observe());
        }
        // A second thread waits for K's value while its creator runs, and gets it.
        NamespacedHierarchicalStore<String> shared = new NamespacedHierarchicalStore<>(null);
        Object[] got = new Object[1];
        Thread second = new Thread(() -> got[0] = shared.computeIfAbsent(NS, K, key -> W), "itl-warm-second");
        Object first = shared.computeIfAbsent(NS, K, key -> {
            second.start();
            long limit = System.nanoTime() + 20_000_000_000L;
            while (second.getState() != Thread.State.WAITING) {
                if (System.nanoTime() > limit) {
                    throw new IllegalStateException("the warm-up's second thread never waited: " + second.getState());
                }
                LockSupport.parkNanos(1_000_000L);
            }
            return V;
        });
        second.join(20_000L);
        if (second.isAlive() || first != V || got[0] != V) {
            throw new IllegalStateException("the warm-up's second thread did not get the created value");
        }
        admitted = false;
        waiting = null;
        aReturned = null;
        bReturned = null;
        aThrew = null;
        bThrew = null;
        creators = 0;
        fallbacks = 0;
        store = new NamespacedHierarchicalStore<>(null);
        observe();
    }

    /** A's one call. Only an actor's thread may enter this method: the controller holds it at its first instruction. */
    static void actor0() {
        createValue();
    }

    /** B's one call, under the same rule. */
    static void actor1() {
        requestValue();
    }

    /** computeIfAbsent for K; the creator opens the gate, wakes whoever is parked at it, and returns V. */
    static void createValue() {
        try {
            aReturned = store.computeIfAbsent(NS, K, key -> {
                creators++;
                admitted = true;
                Thread behind = waiting;
                if (behind != null) {
                    LockSupport.unpark(behind);
                }
                return V;
            });
        } catch (RuntimeException | Error thrown) {
            aThrew = thrown;
        }
    }

    /** Once let in, computeIfAbsent for K with a creator of its own, which is counted and must not run. */
    static void requestValue() {
        waiting = Thread.currentThread();
        while (!admitted) {
            LockSupport.park();
        }
        try {
            bReturned = store.computeIfAbsent(NS, K, key -> {
                fallbacks++;
                return W;
            });
        } catch (RuntimeException | Error thrown) {
            bThrew = thrown;
        }
    }

    static String name(Object value) {
        return value == V ? "V" : value == W ? "W" : value == null ? "null" : "other";
    }

    static String outcome(Object returned, Throwable threw) {
        return threw != null ? "threw(" + threw.getClass().getName() + ")" : returned != null ? name(returned) : "incomplete";
    }

    static String observe() {
        boolean ended = (aReturned != null || aThrew != null) && (bReturned != null || bThrew != null);
        String read = "unread";
        if (ended) {
            try {
                read = name(store.get(NS, K));
            } catch (RuntimeException | Error thrown) {
                read = "threw(" + thrown.getClass().getName() + ")";
            }
        }
        return "A=" + outcome(aReturned, aThrew) + " B=" + outcome(bReturned, bThrew) + " get=" + read + " creators=" + creators + " fallback=" + fallbacks;
    }
}
