/** Two unsynchronized increments of one field: a schedule loses an update. */
public final class RacyCounter {
    static final RacyCounter shared = new RacyCounter();
    int count;

    void increment() {
        count = count + 1;
    }

    static void actor0() {
        shared.increment();
    }

    static void actor1() {
        shared.increment();
    }

    static String observe() {
        return "count=" + shared.count;
    }
}
