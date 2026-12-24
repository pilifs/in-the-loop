/** The trailing zero count itself, at both widths, against a definition and an independent count. */
public class Zeros {
    /** The lowest one bit is at the count, and nothing is set below it. Zero has the full width. */
    public static boolean longDefinition(long x) {
        int n = Long.numberOfTrailingZeros(x);
        if (x == 0) return n == 64;
        return n >= 0 && n < 64 && ((x >>> n) & 1L) == 1L && (x & ((1L << n) - 1)) == 0;
    }

    public static boolean intDefinition(int x) {
        int n = Integer.numberOfTrailingZeros(x);
        if (x == 0) return n == 32;
        return n >= 0 && n < 32 && ((x >>> n) & 1) == 1 && (x & ((1 << n) - 1)) == 0;
    }

    /** The bits below the lowest one, counted in parallel. It shares no step with a priority encoder. */
    static int count(long x) {
        long below = ~x & (x - 1);
        below = below - ((below >>> 1) & 0x5555555555555555L);
        below = (below & 0x3333333333333333L) + ((below >>> 2) & 0x3333333333333333L);
        below = (below + (below >>> 4)) & 0x0f0f0f0f0f0f0f0fL;
        return (int) ((below * 0x0101010101010101L) >>> 56);
    }

    public static boolean longCount(long x) { return Long.numberOfTrailingZeros(x) == count(x); }

    public static boolean intCount(int x) {
        return Integer.numberOfTrailingZeros(x) == (x == 0 ? 32 : count(x & 0xffffffffL));
    }

    /** Wrong at zero alone: the smallest mistake a priority encoder could make. */
    public static boolean wrongAtZero(long x) {
        return Long.numberOfTrailingZeros(x) == (x == 0 ? 63 : count(x));
    }

    /** Wrong at the sign bit alone. */
    public static boolean wrongAtSignBit(long x) {
        return Long.numberOfTrailingZeros(x) == (x == Long.MIN_VALUE ? 62 : count(x));
    }
}
