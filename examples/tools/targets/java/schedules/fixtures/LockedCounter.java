/** The same two increments under the receiver's monitor: no schedule loses one. */
public final class LockedCounter {
    static final LockedCounter shared = new LockedCounter();
    int count;

    synchronized void increment() {
        count = count + 1;
    }

    static void actor0() {
        shared.increment();
    }

    static void actor1() {
        synchronized (shared) {
            shared.count = shared.count + 1;
        }
    }

    static String observe() {
        return "count=" + shared.count;
    }
}
