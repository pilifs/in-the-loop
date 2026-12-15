import java.lang.reflect.Field;
import java.util.concurrent.locks.LockSupport;
import org.junit.platform.engine.support.store.NamespacedHierarchicalStore;

/**
 * T6.8 of JUnit #6261: one actor calls computeIfAbsent for K on an empty store, and K's creator asks the same store
 * for K again, with a counted fallback. The landed store is expected to reject the inner request before the actor
 * waits on anything; the parent is expected to leave the actor parked on the task it is itself running.
 *
 * The scenario of the schedule explorer (examples/tools/targets/schedule_explorer.py): setup() builds the state,
 * actor0() is the one call, observe() the terminal observation. It is the same source on both revisions.
 *
 * What setup() warms, on throwaway stores, so that class initialization and linkage are over before the actor
 * starts. Only paths that end are run:
 *   - K's creator computes the unequal key L (same hash code), then K and L are read back and asked for again;
 *   - a creator that throws an ordinary exception, which the outer call lets through;
 *   - a second thread asks for K while K's creator stands in it, waits for the store's task and gets the value:
 *     this runs the wait and the wake-up of the store's FutureTask once. The thread is started and joined here;
 *   - where the supplier class declares the field `runner` (the landed revision), the measured request itself:
 *     the guard rejects it and it ends. On the parent that request never ends, so it is left to the actor, and
 *     what then loads or links for the first time runs whole and is listed in the receipt.
 *
 * observe() reads the scenario's own fields alone. It never asks the store for K: at the parent's terminal state
 * K's value is still pending, and a read would park the observer too.
 *
 *   inner=     PVE         the inner call threw org.junit.platform.commons.PreconditionViolationException, first
 *                          thrown in Preconditions.condition under DeferredSupplier.rejectSimpleDeadlock under
 *                          DeferredSupplier.get, with the message that names this actor's thread (by its number
 *                          and name), the namespace and the key
 *              PVE(...)    that exception, with what differs: its origin or its message
 *              threw(T)    another exception
 *              returned(V|W|other)
 *              incomplete  the inner call was entered and has neither returned nor thrown
 *              not-made    the creator was not entered
 *   outer=     same        the outer call threw the very object the inner call threw
 *              threw(T), returned(...), incomplete
 *   fallback=  how often the inner call's own creator ran
 */
public final class OwnValueRequestRejectedBeforeWaiting {
    static final String NS = "extensions";
    static final String VIOLATION = "org.junit.platform.commons.PreconditionViolationException";
    static final String STORE = "org.junit.platform.engine.support.store.NamespacedHierarchicalStore";
    static final String SUPPLIER = STORE + "$DeferredSupplier";
    static final String PRECONDITIONS = "org.junit.platform.commons.util.Preconditions";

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

    static final class WarmFailure extends RuntimeException {
        WarmFailure() {
            super("an ordinary failure of a creator, in the warm-up only");
        }
    }

    static final Key K = new Key("K"), L = new Key("L");
    static final Object V = new Object(), W = new Object();

    static NamespacedHierarchicalStore<String> store;
    // Written by the actor alone, read by observe() when no actor can move.
    static Thread actor;
    static boolean innerEntered;
    static Object innerReturned, outerReturned;
    static Throwable innerThrew, outerThrew;
    static int fallbacks;
    static String warmed;

    static void setup() throws Exception {
        StringBuilder done = new StringBuilder();
        NamespacedHierarchicalStore<String> warm = new NamespacedHierarchicalStore<>(null);
        // An unequal key with the same hash code, asked for by K's creator; then both read back and asked for again.
        Object outer = warm.computeIfAbsent(NS, K, key -> {
            warm.computeIfAbsent(NS, L, other -> W);
            return V;
        });
        Object again = warm.computeIfAbsent(NS, K, key -> W);
        if (outer != V || again != V || warm.get(NS, K) != V || warm.get(NS, L) != W) {
            throw new IllegalStateException("the warm-up's ordinary calls did not return their values");
        }
        done.append("unequal-key,completed-key");
        // A creator that fails: the outer call lets its exception through.
        NamespacedHierarchicalStore<String> failing = new NamespacedHierarchicalStore<>(null);
        WarmFailure failure = new WarmFailure();
        try {
            failing.computeIfAbsent(NS, K, key -> {
                throw failure;
            });
            throw new IllegalStateException("the warm-up's failing creator did not fail its call");
        } catch (WarmFailure expected) {
            if (expected != failure) {
                throw new IllegalStateException("the warm-up's failing creator threw another object");
            }
        }
        done.append(",creator-throws");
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
        done.append(",second-requester");
        // The measured request itself, where it ends: only the landed supplier has the field the guard reads.
        boolean guarded = false;
        for (Field field : Class.forName(SUPPLIER).getDeclaredFields()) {
            guarded |= field.getName().equals("runner");
        }
        if (guarded) {
            NamespacedHierarchicalStore<String> own = new NamespacedHierarchicalStore<>(null);
            store = own;
            askForOwnValue();
            String seen = observe();
            if (!seen.equals("inner=PVE outer=same fallback=0")) {
                throw new IllegalStateException("the warm-up of the guarded request observed " + seen);
            }
            done.append(",own-value-request");
        }
        warmed = done.toString();
        actor = null;
        innerEntered = false;
        innerReturned = null;
        outerReturned = null;
        innerThrew = null;
        outerThrew = null;
        fallbacks = 0;
        store = new NamespacedHierarchicalStore<>(null);
        observe();
    }

    /** The one call an actor makes. Only an actor's thread may enter this method: the controller holds it at its first instruction. */
    static void actor0() {
        askForOwnValue();
    }

    /** computeIfAbsent for K, whose creator asks for K again and lets a failure through unchanged. */
    static void askForOwnValue() {
        actor = Thread.currentThread();
        try {
            outerReturned = store.computeIfAbsent(NS, K, key -> {
                innerEntered = true;
                try {
                    innerReturned = store.computeIfAbsent(NS, K, same -> {
                        fallbacks++;
                        return W;
                    });
                } catch (RuntimeException | Error thrown) {
                    innerThrew = thrown;
                    throw thrown;
                }
                return V;
            });
        } catch (RuntimeException | Error thrown) {
            outerThrew = thrown;
        }
    }

    static String name(Object value) {
        return value == V ? "V" : value == W ? "W" : "other";
    }

    static boolean frame(StackTraceElement[] frames, int index, String type, String method) {
        return frames.length > index && frames[index].getClassName().equals(type) && frames[index].getMethodName().equals(method);
    }

    static String inner() {
        if (innerThrew != null) {
            if (!innerThrew.getClass().getName().equals(VIOLATION)) {
                return "threw(" + innerThrew.getClass().getName() + ")";
            }
            StackTraceElement[] frames = innerThrew.getStackTrace();
            if (!(frame(frames, 0, PRECONDITIONS, "condition") && frame(frames, 1, SUPPLIER, "rejectSimpleDeadlock") && frame(frames, 2, SUPPLIER, "get"))) {
                return "PVE(not thrown at the guard of DeferredSupplier.get)";
            }
            // The thread is named by its number and name: its display ends differently once it has ended.
            String message = String.valueOf(innerThrew.getMessage());
            String who = "Thread [Thread[#" + actor.threadId() + "," + actor.getName() + ",";
            String what = "] can not get the stored value for [CompositeKey[namespace=" + NS + ", key=" + K + "]] while computing it.";
            return message.startsWith(who) && message.endsWith(what) ? "PVE" : "PVE(another message)";
        }
        if (innerReturned != null) {
            return "returned(" + name(innerReturned) + ")";
        }
        return innerEntered ? "incomplete" : "not-made";
    }

    static String outer() {
        if (outerThrew != null) {
            return outerThrew == innerThrew ? "same" : "threw(" + outerThrew.getClass().getName() + ")";
        }
        return outerReturned != null ? "returned(" + name(outerReturned) + ")" : "incomplete";
    }

    static String observe() {
        return "inner=" + inner() + " outer=" + outer() + " fallback=" + fallbacks;
    }
}
