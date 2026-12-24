import org.apache.commons.lang3.math.Fraction;

/** Fraction.divideBy against the rational quotient in long arithmetic, which every product here fits. */
public class Study {
    static final int MIN = Integer.MIN_VALUE, MAX = Integer.MAX_VALUE;

    /** The eight registered numerators. */
    static int numerator(int s) {
        switch (s) {
            case 0: return MIN;
            case 1: return MIN + 1;
            case 2: return -2;
            case 3: return -1;
            case 4: return 0;
            case 5: return 1;
            case 6: return 2;
            default: return MAX;
        }
    }

    /** The four registered denominators. */
    static int denominator(int s) {
        switch (s) {
            case 0: return 1;
            case 1: return 2;
            case 2: return 3;
            default: return MAX;
        }
    }

    /** The larger common divisor by repeated subtraction of shifted multiples, not by a remainder. */
    static long common(long a, long b) {
        while (b != 0) {
            while (a >= b) {
                long step = b;
                while (step <= a - step) step += step;
                a -= step;
            }
            long t = a;
            a = b;
            b = t;
        }
        return a;
    }

    /** (a/b) / (c/d) is the normalized pair, or an ArithmeticException where c is zero or the pair leaves int. */
    static boolean quotient(int a, int b, int c, int d) {
        boolean value = c != 0;
        long num = 0, den = 1;
        if (value && a != 0) {
            num = (long) a * d;
            den = (long) b * c;
            if (den < 0) { num = -num; den = -den; }
            long g = common(Math.abs(num), den);
            num /= g;
            den /= g;
            value = num >= MIN && num <= MAX && den <= MAX;
        }
        try {
            Fraction r = Fraction.getFraction(a, b).divideBy(Fraction.getFraction(c, d));
            return value && r.getNumerator() == num && r.getDenominator() == den;
        } catch (ArithmeticException e) {
            return !value;
        }
    }

    /** Every pair of the 32 registered fractions. */
    public static boolean grid(int a, int b, int c, int d) {
        return quotient(numerator(a), denominator(b), numerator(c), denominator(d));
    }

    /** MIN/2 and -1073741824/1 are one rational, so they divide alike. */
    public static boolean equivalentDivisors(int a, int b) {
        return divide(numerator(a), denominator(b), MIN, 2) == divide(numerator(a), denominator(b), MIN / 2, 1);
    }

    /** The quotient as one word, with a denominator of zero for an ArithmeticException. */
    static long divide(int a, int b, int c, int d) {
        try {
            Fraction r = Fraction.getFraction(a, b).divideBy(Fraction.getFraction(c, d));
            return ((long) r.getNumerator() << 32) | r.getDenominator();
        } catch (ArithmeticException e) {
            return 0L;
        }
    }

    /**
     * One numerator over every int, with b and |c| small. The product b*c is then 1 to 6, so the common divisor is
     * the largest of its few divisors that divides the numerator too.
     */
    public static boolean freeOverSmall(int n, int b, int c, int d) {
        int below = denominator(b), top = numerator(c), under = denominator(d);
        long num = (long) n * under, den = (long) below * top;
        if (den < 0) { num = -num; den = -den; }
        long g = den;
        while (den % g != 0 || num % g != 0) g--;
        num /= g;
        den /= g;
        if (n == 0) { num = 0; den = 1; }
        long expected = num < MIN || num > MAX ? 0L : (num << 32) | den;
        return divide(n, below, top, under) == expected;
    }

    /** One numerator over every int, divided by MIN/1: only an even one has a denominator that fits. */
    public static boolean freeOverMin(int n) {
        long expected;
        if (n == 0) {
            expected = 1L;
        } else {
            int zeros = Integer.numberOfTrailingZeros(n);
            long num = -((long) n >> zeros), den = 1L << (31 - zeros);
            expected = den > MAX ? 0L : (num << 32) | den;
        }
        return divide(n, 1, MIN, 1) == expected;
    }

    /** A checker that always returned a value would accept this. */
    public static boolean neverThrows(int a, int c) {
        return divide(numerator(a), 1, numerator(c), 1) != 0L;
    }
}
