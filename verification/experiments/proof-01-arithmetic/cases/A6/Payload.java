/** What may be said of a NaN result without choosing its encoding, and what must stay open. */
public class Payload {
    static final long QUIET = 0x7ff8000000000000L;

    /** NaN less zero is a NaN, so both comparisons of the tolerance search are false for every element. */
    public static boolean unordered(long payload, long element) {
        double min = Double.longBitsToDouble(payload | QUIET) - 0d, e = Double.longBitsToDouble(element);
        return Double.isNaN(min) && !(e >= min) && !(e <= min) && min != min;
    }

    public static boolean addition(long payload, long element) {
        double max = Double.longBitsToDouble(payload | QUIET) + 0d, e = Double.longBitsToDouble(element);
        return Double.isNaN(max) && !(e >= max) && !(e <= max) && max != max;
    }

    /** Raw classification agrees with the predicate on every quiet encoding. */
    public static boolean classified(long payload) {
        long raw = Double.doubleToLongBits(Double.longBitsToDouble(payload | QUIET) - 0d);
        return (raw & 0x7ff0000000000000L) == 0x7ff0000000000000L && (raw & 0x000fffffffffffffL) != 0;
    }

    /** Observes the encoding. Some allowed encoding makes each of these false and another true: neither verdict is due. */
    public static boolean keepsPayload(long payload) {
        double x = Double.longBitsToDouble(payload | QUIET);
        return Double.doubleToRawLongBits(x - 0d) == Double.doubleToRawLongBits(x);
    }

    public static boolean canonicalPayload(long payload) {
        return Double.doubleToRawLongBits(Double.longBitsToDouble(payload | QUIET) - 0d) == QUIET;
    }

    /** False whatever the encoding: a NaN is no finite bit pattern. A refutation is due here. */
    public static boolean finite(long payload) {
        return (Double.doubleToRawLongBits(Double.longBitsToDouble(payload | QUIET) - 0d) & 0x7ff0000000000000L) != 0x7ff0000000000000L;
    }
}
