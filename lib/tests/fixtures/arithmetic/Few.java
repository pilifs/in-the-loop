/** Claims about few inputs, over circuits that no solver gets through. {@link #main} tries each on a JVM. */
public class Few {
    static final int P = 1_000_003;

    static long squared(long a, int n) {
        long r = 1;
        for (; n > 0; n >>= 1) {
            if ((n & 1) == 1) r = r * a % P;
            a = a * a % P;
        }
        return r;
    }

    static long repeated(long a, int n) {
        long r = 1;
        for (int i = 0; i < n; i++) r = r * a % P;
        return r;
    }

    /** A power by squaring is the power by multiplying again and again. */
    public static boolean powers(int a, int n) { return squared(a, n) == repeated(a, n); }

    /** False for one pair below 64 and 16, which are 37 and 13. */
    public static boolean allButOne(int a, int n) { return squared(a, n) != 773_597; }

    /** Wrong for about one int in a hundred, which are too many to try. */
    public static boolean noSeven(int a) { return squared(a, 1000) % 100 != 7; }

    /** The parameters of a method that takes few values anyway, without a guard. */
    public static boolean narrow(byte a, boolean b) {
        long x = squared(a & 0xff, 3), y = (long) (a & 0xff) * (a & 0xff) * (a & 0xff) % P;
        return b ? x == y : x + y == 2 * y;
    }

    /** Boxes of one number are equal, and one object where the JVM keeps them, which it may for any number. */
    public static boolean boxes(int a) {
        Integer x = a, y = a;
        return x.equals(y) && (x == y || a < -128 || a > 127);
    }

    /** No number is boxed twice, which is false from 128 on for a JVM with its default cache. */
    public static boolean oneBox(int a) {
        Integer x = a, y = a;
        return x == y;
    }

    /** Every way to compare two longs, against the others. */
    public static boolean relations(long x, long y) {
        boolean less = x < y, same = x == y, more = x > y;
        return (less ? 1 : 0) + (same ? 1 : 0) + (more ? 1 : 0) == 1 && (x <= y) == !more && (x >= y) == !less && (x != y) == !same
            && Long.compare(x, y) == (less ? -1 : same ? 0 : 1);
    }

    static void check(boolean holds, String claim, int at) {
        if (!holds) throw new AssertionError(claim + " at " + at);
    }

    public static void main(String[] args) {
        int found = 0;
        for (int a = 0; a < 64; a++) {
            for (int n = 0; n < 16; n++) {
                check(powers(a, n), "powers", a);
                if (!allButOne(a, n)) check(a == 37 && n == 13 && found++ == 0, "allButOne", a);
            }
        }
        check(found == 1, "allButOne", 37);
        for (int a = 0; a < 10_000; a++) if (!noSeven(a)) found++;
        check(found > 50 && found < 200, "noSeven", found);
        for (int a = -128; a < 128; a++) check(narrow((byte) a, true) && narrow((byte) a, false) && boxes(a) && boxes(9 * a) && oneBox(a), "narrow", a);
        long[] longs = {0, 1, -1, 1L << 32, -1L << 32, Long.MIN_VALUE, Long.MAX_VALUE, 1L << 31, (1L << 31) - 1};
        for (long x : longs) for (long y : longs) check(relations(x, y), "relations", (int) x);
    }
}
