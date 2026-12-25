import org.apache.commons.numbers.core.ArithmeticUtils;

/**
 * The greatest common divisor and the least common multiple of any number and a small one. The pull request does not touch them.
 * They are found by subtracting and halving, on negative numbers and with one branch in a round.
 */
public class Divisors {
    /** The largest number that divides both, by counting down from the second, which is not zero. */
    static long largest(long n, long d) {
        long g = Math.abs(d);
        while (n % g != 0 || d % g != 0) g--;
        return g;
    }

    public static boolean ofInt(int n, int d) { return ArithmeticUtils.gcd(n, d) == largest(n, d); }

    public static boolean ofLong(long n, long d) { return ArithmeticUtils.gcd(n, d) == largest(n, d); }

    /** Beside the least int it is the last bit of n that is set. That does not fit for the least int itself, nor does the divisor of zero. */
    public static boolean ofLeast(int n) {
        boolean fits = n != 0 && n != Integer.MIN_VALUE;
        try {
            return ArithmeticUtils.gcd(n, Integer.MIN_VALUE) == Integer.lowestOneBit(n) && fits;
        } catch (ArithmeticException e) {
            return !fits;
        }
    }

    /** The exact multiple where it fits, and an exception where it does not. */
    public static boolean multiple(int n, int d) {
        long exact = Math.abs((long) n) / largest(n, d) * Math.abs((long) d);
        try {
            return ArithmeticUtils.lcm(n, d) == exact;
        } catch (ArithmeticException e) {
            return exact > Integer.MAX_VALUE;
        }
    }

    /** Divided by their common divisor, two numbers have none but one. */
    public static boolean lowest(int n, int d) {
        int g = ArithmeticUtils.gcd(n, d);
        return ArithmeticUtils.gcd(n / g, d / g) == 1;
    }

    /** One more d changes nothing, unless the sum wraps. */
    public static boolean oneMore(int n, int d) { return ArithmeticUtils.gcd(n + d, d) == ArithmeticUtils.gcd(n, d); }

    /** Of any two numbers, that it divides both. */
    public static boolean ofAny(int a, int b) {
        long g;
        try {
            g = ArithmeticUtils.gcd(a, b);
        } catch (ArithmeticException e) {
            return (a == 0 || a == Integer.MIN_VALUE) && (b == 0 || b == Integer.MIN_VALUE);
        }
        return g == 0 ? a == 0 && b == 0 : a % g == 0 && b % g == 0;
    }
}
