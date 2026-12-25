/** Numbers weighed together from parts and taken apart again by constants. {@link #main} tries each claim on a JVM. */
public class Quotients {
    /** Seconds and milliseconds as one number. It fits a long up to second 9223372036854774, whatever the milliseconds. */
    public static boolean seconds(long s, int ms) {
        long all = s * 1000 + ms;
        return all / 1000 == s && all % 1000 == ms;
    }

    /** Rounded down, it holds before zero as well. */
    public static boolean secondsDown(long s, int ms) {
        long all = s * 1000 + ms;
        return Math.floorDiv(all, 1000L) == s && Math.floorMod(all, 1000L) == ms;
    }

    /** The last day of which every second fits is 106751991167299. The next one ends at 15:30:07. */
    public static boolean clock(long d, int h, int m, int s) {
        long all = ((d * 24 + h) * 60 + m) * 60 + s;
        return all / 86400 == d && all / 3600 % 24 == h && all / 60 % 60 == m && all % 60 == s;
    }

    /** A year and the cycle of 400 it is in. */
    public static boolean cycles(int c, int y) {
        int year = 400 * c + y;
        return year / 4 == 100 * c + y / 4 && year / 100 == 4 * c + y / 100 && year % 400 == y;
    }

    /** Divided in steps or at once, of either sign. */
    public static boolean steps(int n) {
        return n / 10 / 100 == n / 1000 && n / 1000 == n / 100 / 10 && n / 10 % 10 == n % 100 / 10 && n / -7 / 3 == n / 21 * -1;
    }

    /** A size divided on two paths. The first one knows the parts of the number, the second that the small part has room for more than seven. */
    static int sevenths(int a, int b, int u) {
        int size = Math.abs(7 * a + b);
        boolean small = a > -1000 && a < 1000;
        if (small && b >= 0 && b < 7) return size / 7;
        return small && b >= 7 && b < 100 && u >= 0 && u < 1000 ? (7 * u + size) / 7 - u : 0;
    }

    /** Wrong where a is zero and the size 21 to 27, which is on the second path. */
    public static boolean neverThree(int a, int b, int u) {
        return b >= 7 && a == 0 ? sevenths(a, b, u) != 3 : sevenths(a, b, u) >= 0;
    }

    static void check(boolean holds, String claim, long at) {
        if (!holds) throw new AssertionError(claim + " at " + at);
    }

    public static void main(String[] args) {
        java.util.Random random = new java.util.Random(7);
        for (int i = 0; i < 40_000; i++) {
            long s = i == 0 ? 9223372036854774L : random.nextLong() / 1000 >> random.nextInt(60);
            int ms = i == 0 ? 999 : random.nextInt(1000);
            check(secondsDown(s, ms) && seconds(s, ms) == (s >= 0 || ms == 0), "seconds", s);
            check(clock(Math.abs(s) / 100, ms % 24, ms % 60, i % 60), "clock", s);
            check(cycles(Math.abs((int) s % 5_000_000), ms % 400) && steps((int) s), "cycles", s);
        }
        check(!seconds(9223372036854775L, 808) && !seconds(-1, 1) && !clock(106751991167300L, 15, 30, 8), "past the end", 0);
        check(clock(106751991167299L, 23, 59, 59) && clock(106751991167300L, 15, 30, 7), "at the end", 0);
        check(steps(Integer.MIN_VALUE) && steps(Integer.MAX_VALUE), "steps", 0);
        for (int a = -9; a <= 9; a++) for (int b = 0; b < 100; b++) check(neverThree(a, b, b) == (a != 0 || b / 7 != 3), "neverThree", b);
    }
}
