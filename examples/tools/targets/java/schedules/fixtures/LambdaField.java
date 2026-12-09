import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntSupplier;

/** One actor reads what a lambda captured, the other compare-and-sets a counter the lambda never sees: neither order matters. */
public final class LambdaField {
    static final AtomicInteger counter = new AtomicInteger();
    static int seen;

    static void setup() {
        counter.compareAndSet(0, 0);
        held(7).getAsInt();
    }

    static IntSupplier held(int value) {
        Integer captured = value;
        return () -> captured;
    }

    static void actor0() {
        seen = held(1).getAsInt();
    }

    static void actor1() {
        counter.compareAndSet(0, 1);
    }

    static String observe() {
        return "seen=" + seen + " counter=" + counter.get();
    }
}
