import java.util.Objects;

/** Fractions brought to lowest terms, beside the definition of the greatest common divisor. {@link #main} tries each on a JVM. */
public class Fractions {
    /** The greatest common divisor of a number's size and a positive number, by remainders. */
    static long common(long n, long d) {
        long a = Math.abs(n), b = d;
        while (b != 0) {
            long left = a % b;
            a = b;
            b = left;
        }
        return a;
    }

    /** The same as the word says it: the largest number that divides both. */
    static long largest(long n, long d) {
        long g = d;
        while (d % g != 0 || n % g != 0) g--;
        return g;
    }

    static boolean lowest(long n, long d) {
        long g = common(n, d), h = largest(n, d);
        return n / g == n / h && d / g == d / h;
    }

    /** Any int, or some times any int, of either sign, over a few denominators. */
    public static boolean reduced(int n, int which) {
        switch (which) {
            case 0: return lowest(n, 6);
            case 1: return lowest(5L * n, 6);
            case 2: return lowest(-5L * n, 4);
            case 3: return lowest(-2L * n, 6);
            default: return lowest((long) n * Integer.MAX_VALUE, 3);
        }
    }

    /** What the remainders of two numbers have in common says nothing of their signs, so this is false below zero. */
    public static boolean sameLeft(int n) { return Math.abs((long) n) % 7 == n % 7; }

    /** The least int has no size of its own, and its third is below zero. */
    public static boolean thirdOfSize(int n) { return Math.abs(n) / 3 >= 0; }

    /** That one is divided as it stands, and every other number with its sign taken off. */
    public static boolean sizeDivided(int n) {
        int size = Math.abs(n), sign = n < 0 && n != Integer.MIN_VALUE ? -1 : 1;
        return size / 3 == sign * (n / 3) && size % 3 == sign * (n % 3) && size / -5 == sign * (n / -5);
    }

    /** Divided by a number that has a few values, zero among them. */
    public static boolean byFew(int n, int d) {
        try {
            int whole = n / (d % 5), left = n % (d % 5);
            return d % 5 != 0 && whole * (d % 5) + left == n && Math.abs(left) < Math.abs(d % 5);
        } catch (ArithmeticException e) {
            return d % 5 == 0;
        }
    }

    /** The hash of two boxes is that of their numbers, whether the JVM keeps such a box or makes one. */
    public static boolean hashed(int n, int d) { return Objects.hash(n, d) == 31 * (31 + n) + d; }

    /** One of two boxes is not always the first. */
    public static boolean firstOfTwo(int n, int d) {
        Integer one = n > d ? Integer.valueOf(n) : Integer.valueOf(d);
        return one.hashCode() == n;
    }

    static void check(boolean holds, String claim, int at) {
        if (!holds) throw new AssertionError(claim + " at " + at);
    }

    public static void main(String[] args) {
        java.util.Random random = new java.util.Random(7);
        int[] ends = {0, 1, -1, 6, -6, 127, 128, -128, -129, Integer.MAX_VALUE, Integer.MIN_VALUE, Integer.MIN_VALUE + 1};
        for (int i = 0; i < 40_000; i++) {
            int n = i < ends.length ? ends[i] : random.nextInt() >> random.nextInt(31);
            for (int which = 0; which < 5; which++) check(reduced(n, which), "reduced", n);
            check(sizeDivided(n) && byFew(n, i) && byFew(n, -i) && hashed(n, i) && hashed(i, n), "divided", n);
            check(sameLeft(n) == (n % 7 >= 0) && thirdOfSize(n) == (n != Integer.MIN_VALUE), "size", n);
            check(firstOfTwo(n, i) == (n >= i), "first", n);
        }
    }
}
