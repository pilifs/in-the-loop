/** Claims about more longs than anybody can try, some of them wrong on one side of zero or for a few sums alone. {@link #main} tries them on a JVM. */
public class Whole {
    /** Which seventh thousand of its day's seconds a timestamp in milliseconds is in. */
    static long part(long millis) {
        long seconds = Math.floorDiv(millis, 1000L), day = Math.floorDiv(seconds, 86400L);
        return (seconds - day * 86400) / 7000;
    }

    /** A day has 86,400 seconds, before 1970 as well. */
    public static boolean upToTwelve(long millis) {
        long part = part(millis);
        return part >= 0 && part <= 12;
    }

    /** Wrong for the last 2,400 seconds of a day, before 1970 alone. */
    public static boolean twelveIsLater(long millis) {
        return part(millis) != 12 || millis >= 0;
    }

    /** Half of a product that is the least long for an odd sum and zero for an even one. */
    static long half(long a, long b, long c, long d) {
        return (a + b + c + d) * Long.MIN_VALUE / 2;
    }

    public static boolean oddAlone(long a, long b, long c, long d) {
        return half(a, b, c, d) == (a + b + c + d & 1) * (Long.MIN_VALUE / 2);
    }

    /** Wrong where the sum leaves three. */
    public static boolean oneInFour(long a, long b, long c, long d) {
        return half(a, b, c, d) != Long.MIN_VALUE / 2 || (a + b + c + d & 3) == 1;
    }

    static void check(boolean holds, String claim, long at) {
        if (!holds) throw new AssertionError(claim + " at " + at);
    }

    public static void main(String[] args) {
        java.util.Random random = new java.util.Random(7);
        long[] ends = {0, -1, 1, Long.MIN_VALUE, Long.MAX_VALUE, -2_400_000, -2_400_001, 84_000_000, 86_399_999};
        for (int i = 0; i < 40_000; i++) {
            long a = i < ends.length ? ends[i] : random.nextLong() >> random.nextInt(64), b = random.nextLong(), c = random.nextInt(), sum = a + b + c + i;
            check(upToTwelve(a) && twelveIsLater(a) == (a >= 0 || Math.floorMod(a, 86_400_000L) < 84_000_000), "the parts of a day", a);
            check(oddAlone(a, b, c, i) && oneInFour(a, b, c, i) == ((sum & 3) != 3), "half of a product", sum);
        }
        check(!twelveIsLater(-1) && !oneInFour(3, 0, 0, 0), "the claims that are wrong", 0);
    }
}
