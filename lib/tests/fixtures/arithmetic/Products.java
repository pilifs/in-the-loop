/** Overflow and products, each beside another way to say the same. */
public class Products {
    /** The exact product against the long one. */
    public static boolean asLong(int a, int b) {
        long m = (long) a * b;
        try { return Math.multiplyExact(a, b) == m; } catch (ArithmeticException e) { return m < Integer.MIN_VALUE || m > Integer.MAX_VALUE; }
    }

    /** The check by division, with the one pair that wraps back to its factor. */
    public static boolean divided(int a, int b) { return over(a, b, a != 0 && (a * b / a != b || a == -1 && b == Integer.MIN_VALUE)); }

    /** False at that pair, which much code forgets. */
    public static boolean dividedAlone(int a, int b) { return over(a, b, a != 0 && a * b / a != b); }

    private static boolean over(int a, int b, boolean over) {
        try { return Math.multiplyExact(a, b) == a * b && !over; } catch (ArithmeticException e) { return over; }
    }

    /** Longs that are ints divide as the ints do. */
    public static boolean quotient(int a, int b) {
        if (b == 0 || a == Integer.MIN_VALUE && b == -1) return true;
        return (long) a / (long) b == a / b && (long) a % (long) b == a % b;
    }

    /** The largest long whose square fits. */
    public static boolean square(long a) { return squares(a, 3037000499L); }

    /** False at the next one. */
    public static boolean squareOneMore(long a) { return squares(a, 3037000500L); }

    private static boolean squares(long a, long largest) {
        boolean fits = a <= largest && a >= -largest;
        try { return Math.multiplyExact(a, a) >= 0 && fits; } catch (ArithmeticException e) { return !fits; }
    }

    /** A power by squaring. The least int is one, and the next exponent is too many for any base but the small ones. */
    public static boolean powers(int k) {
        boolean small = k >= -2 && k <= 1;
        try {
            int p2 = Math.multiplyExact(k, k), p4 = Math.multiplyExact(p2, p2), p8 = Math.multiplyExact(p4, p4), p16 = Math.multiplyExact(p8, p8);
            int p31 = Math.multiplyExact(Math.multiplyExact(Math.multiplyExact(Math.multiplyExact(k, p2), p4), p8), p16);
            return small && p31 == (k == -2 ? Integer.MIN_VALUE : k);
        } catch (ArithmeticException e) {
            return !small;
        }
    }

    public static void main(String[] args) {
        java.util.Random random = new java.util.Random(11);
        int[] ends = {0, 1, -1, 2, -2, 3, 46340, 46341, -46341, Integer.MAX_VALUE, Integer.MIN_VALUE, Integer.MIN_VALUE + 1};
        for (int i = 0; i < 40_000; i++) {
            int a = i % 2 == 0 ? random.nextInt() : ends[random.nextInt(ends.length)], b = i % 3 == 0 ? random.nextInt() : ends[random.nextInt(ends.length)];
            long c = (long) a * 1_000_003 + b;
            if (!asLong(a, b) || !divided(a, b) || !quotient(a, b) || !square(c) || !square(a) || !powers(a >> random.nextInt(32))) throw new AssertionError(a + " " + b);
        }
        if (dividedAlone(-1, Integer.MIN_VALUE) || !square(3037000499L) || !square(3037000500L) || squareOneMore(3037000500L) || !powers(-2) || !powers(2)) throw new AssertionError();
    }
}
