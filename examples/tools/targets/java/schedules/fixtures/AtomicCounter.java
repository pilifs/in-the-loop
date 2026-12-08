import java.util.concurrent.atomic.AtomicInteger;

/** One actor increments atomically, the other reads and then sets: the second can overwrite the first. */
public final class AtomicCounter {
    static final AtomicInteger both = new AtomicInteger();
    static final AtomicInteger split = new AtomicInteger();

    static void setup() {
        both.get();
        split.get();
    }

    static void actor0() {
        both.incrementAndGet();
        split.incrementAndGet();
    }

    static void actor1() {
        both.incrementAndGet();
        split.set(split.get() + 1);
    }

    static String observe() {
        return "both=" + both.get() + " split=" + split.get();
    }
}
