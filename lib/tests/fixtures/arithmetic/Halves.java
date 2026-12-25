/** Common divisors found by subtracting and halving, in the forms that libraries have. {@link #main} tries each claim on a JVM. */
public class Halves {
    /** Kept negative, with one variable for what goes in either place, as in the first Commons Lang. */
    static int negated(int u, int v) {
        if (Math.abs(u) == 1 || Math.abs(v) == 1) return 1;
        if (u > 0) u = -u;
        if (v > 0) v = -v;
        int k = 0;
        while ((u & 1) == 0 && (v & 1) == 0 && k < 31) { u = u / 2; v = v / 2; k++; }
        if (k == 31) throw new ArithmeticException();
        int t = (u & 1) == 1 ? v : -(u / 2);
        do {
            while ((t & 1) == 0) t /= 2;
            if (t > 0) u = -t; else v = t;
            t = (v - u) / 2;
        } while (t != 0);
        return -u * (1 << k);
    }

    /** Without a branch for the smaller one. */
    static long shifted(long a, long b) {
        int as = Long.numberOfTrailingZeros(a), bs = Long.numberOfTrailingZeros(b);
        a >>= as;
        b >>= bs;
        while (a != b) {
            long delta = a - b, least = delta & (delta >> (Long.SIZE - 1));
            a = delta - least - least;
            b += least;
            a >>= Long.numberOfTrailingZeros(a);
        }
        return a << Math.min(as, bs);
    }

    /** Two branches, each with a loop of its own that halves. The first loop counts the twos of both. */
    static int branches(int a, int b) {
        int k = 0;
        for (; ((a | b) & 1) == 0; k++) { a >>= 1; b >>>= 1; }
        while ((a & 1) == 0) a >>>= 1;
        while (b % 2 == 0) b >>= 1;
        while (a != b) {
            if (a > b) { a -= b; while ((a & 1) == 0) a >>= 1; }
            else { b -= a; while (b % 2 == 0) b /= 2; }
        }
        return a << k;
    }

    /** Halves first, then swaps the two. The common twos are taken out by one shift. */
    static long swapped(long a, long b) {
        int k = Math.min(Long.numberOfTrailingZeros(a), Long.numberOfTrailingZeros(b));
        a >>= k;
        b >>= k;
        while ((a & 1) == 0) a = a / 2;
        do {
            while (b % 2 == 0) b = b / 2;
            if (a > b) { long t = b; b = a; a = t; }
            b = b - a;
        } while (b != 0);
        return a * (1L << k);
    }

    /** With two halves at most, so that one of the numbers may be even in the next round. */
    static int twice(int a, int b) {
        while (a != b) {
            if (a > b) { a -= b; for (int i = 0; i < 2 && a % 2 == 0; i++) a /= 2; }
            else { b -= a; for (int i = 0; i < 2 && b % 2 == 0; i++) b /= 2; }
        }
        return a;
    }

    /** Ends at once where a number is not positive, so it finds the divisor of two positive ones alone. */
    static int positive(int a, int b) {
        while (a != b && a > 0) {
            if (a > b) { a -= b; while ((a & 1) == 0) a >>= 1; }
            else { b -= a; while (b % 2 == 0) b /= 2; }
        }
        return a;
    }

    /** Takes one difference for another. */
    static int rare(int a, int b) {
        while ((a & 1) == 0) a /= 2;
        while (a != b) {
            int t = a > b ? a - b : b - a;
            if (t == 202) t = 10;
            while ((t & 1) == 0) t >>= 1;
            if (a > b) a = t; else b = t;
        }
        return a;
    }

    /** Never ends where it meets that difference. */
    static int never(int a, int b) {
        while ((a & 1) == 0) a /= 2;
        while (a != b) {
            int t = a > b ? a - b : b - a;
            if (t == 202) t = 0;
            while ((t & 1) == 0) t >>= 1;
            if (a > b) a = t; else b = t;
        }
        return a;
    }

    /** The same, by counting down from the second number, of which a claim has no large one. */
    static long divisor(long n, long of) { long g = of; while (of % g != 0 || n % g != 0) g--; return g; }

    static boolean kept(int n) { return n == 0 || negated(n, 12) == divisor(n, 12); }
    static boolean keptSecond(int n) { return n == 0 || negated(-15, n) == divisor(n, 15); }
    static boolean ofLongs(long n) { return n <= 0 || shifted(15, n) == divisor(n, 15); }
    static boolean ofBranches(int n) { return n <= 0 || branches(n, 12) == divisor(n, 12); }
    static boolean ofSwapped(long n) { return n <= 0 || swapped(n, 14) == divisor(n, 14); }

    /** The divisor is one of three. */
    static boolean ofThree(int n) { int d = Integer.remainderUnsigned(n, 3) * 3 + 6; return n == 0 || negated(n, d) == divisor(n, d); }

    /** How many twos a number has, and what it is without them, is what the library says. */
    static boolean twos(long n) {
        if (n == 0) return true;
        int k = 0, down = 7;
        long odd = n;
        while ((odd & 1) == 0) { odd /= 2; k++; down -= 3; }
        return k == Long.numberOfTrailingZeros(n) && odd == n >> k && down == 7 - 3 * k;
    }

    /** Each round goes round a loop inside, which counts on. */
    static boolean inside(long n) {
        if (n == 0) return true;
        int k = 0;
        for (long odd = n; (odd & 1) == 0; odd /= 2) for (int y = 12; (y & 1) == 0; y /= 2) k++;
        return k == 2 * Long.numberOfTrailingZeros(n);
    }

    /** Each round adds what it leaves. */
    static boolean summed(int n) {
        int odd = n, sum = 0;
        while ((odd & 1) == 0) { odd /= 2; sum += odd; }
        return sum == n - odd;
    }

    /** Takes three twos out at most. Wrong for a multiple of sixteen. */
    static boolean threeTwos(int n) {
        if (n == 0) return true;
        int k = 0;
        while ((n & 1) == 0) { n /= 2; if (++k == 3) break; }
        return (n & 1) != 0;
    }

    /** A zero is shifted in, so an even negative number becomes a positive one with other divisors. */
    static boolean withoutSign(int n) {
        if (n == 0) return true;
        int odd = n;
        while ((odd & 1) == 0) odd >>>= 1;
        return odd == n >>> Integer.numberOfTrailingZeros(n) && (odd < 0 || branches(odd, 15) == divisor(odd, 15));
    }

    static boolean ofSigns(int n) {
        return (n & 1) == 0 || (n > 0 || positive(n, -15) == n) && positive(n, 15) == (n < 0 ? n : divisor(n, 15));
    }

    /** The second number is even for some of the others, and {@code positive} takes no two from both. */
    static boolean ofEven(int n, int m) { return positive(n, 14 + (m & 1)) == ((n & 1) == 0 ? positive(n, 14 + (m & 1)) : divisor(n, 14 + (m & 1))); }

    /** An odd number has a half that has other divisors. */
    static boolean ofHalf(int n) { return n < 2 || branches(n / 2, 15) == divisor(n / 2, 15); }

    /** Wrong at one number of the guard. */
    static boolean rareStep(int n) { return rare(n, 15) == divisor(n, 15); }

    /** Never ends at that number. */
    static boolean endless(int n) { return never(n, 15) == divisor(n, 15); }

    /** Never ends at zero. */
    static boolean endlessAtZero(long n) { while ((n & 1) == 0) n /= 2; return (n & 1) != 0; }

    /** The second number is 15, but 1001 for one of the others. */
    static boolean rareDivisor(int n, int m) {
        return n <= 0 || branches(n, 15 + 986 * (Integer.numberOfTrailingZeros(m ^ 123456789) >> 5)) <= 15;
    }

    static int times(int x, int y) { long z = (long) x * y; if (z != (int) z) throw new ArithmeticException(); return (int) z; }

    /** A fraction with a denominator of three, times minus two. Where {@code 2 * a} fits, the half of it is {@code a}. */
    static boolean lowest(int n) {
        if (n == 0) return true;
        try {
            int g = negated(n, 3), top = times(n / g, -2), under = 3 / g, k = negated(top, under);
            return top / k == (n % 3 == 0 ? -2 * (n / 3) : -2 * n) && under / k == (n % 3 == 0 ? 1 : 3);
        } catch (ArithmeticException e) {
            return n % 3 == 0 ? n / 3 != (int) (-2L * (n / 3)) / -2 : n != (int) (-2L * n) / -2;
        }
    }

    /** Wrong where four divides the number and three does not. */
    static boolean neverFour(long n) { return n <= 0 || shifted(n, 12) != 4; }

    /** Wrong at one number. */
    static boolean allButOne(long n) { return n <= 0 || swapped(n, 45) != 45 || n != 1234567890L; }

    static boolean halvedTwice(int n) { return twice(2 * n + 1, 9) == divisor(2 * n + 1, 9); }

    /** Two numbers of a few values each. */
    static boolean both(int a, int b) { return branches(a, b) == divisor(a, b); }

    static void check(boolean holds, String claim, long at) {
        if (!holds) throw new AssertionError(claim + " at " + at);
    }

    public static void main(String[] args) {
        java.util.Random random = new java.util.Random(7);
        for (int i = 0; i < 60_000; i++) {
            int n = i < 20_000 ? i - 10_000 : i < 20_100 ? Integer.MIN_VALUE + i - 20_000 : random.nextInt();
            long wide = i < 20_000 ? n : random.nextLong() >> random.nextInt(60);
            check(kept(n) && keptSecond(n) && ofBranches(n) && ofThree(n) && lowest(n), "ints", n);
            check(withoutSign(n) && ofSigns(n) && ofHalf(n) && (n < 1 || n > 200 || ofEven(n, i)) && (n == 0 || endlessAtZero(n)) && rareDivisor(n, wide == 123456789 ? 0 : (int) wide), "signs", n);
            check(threeTwos(n) == (n == 0 || n % 16 != 0) && (n < 1 || n > 4000 || summed(n)), "halves", n);
            check(ofLongs(wide) && ofSwapped(wide) && twos(wide) && twos(n) && inside(wide), "longs", wide);
            check(neverFour(wide) == (wide <= 0 || wide % 4 != 0 || wide % 3 == 0), "neverFour", wide);
            check(allButOne(wide), "allButOne", wide);
        }
        check(!allButOne(1234567890L), "allButOne", 1234567890L);
        check(!rareDivisor(77, 123456789), "rareDivisor", 77);
        for (int n = 201; n < 400; n++) check(rareStep(n) == (n != 217) && (n == 217 || endless(n)), "rareStep", n);
        for (int a = 1; a < 40; a++) for (int b = 1; b < 40; b++) check(both(a, b) && halvedTwice(40 * a + b), "both", a);
    }
}
