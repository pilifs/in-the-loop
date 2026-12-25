/** What a number leaves by several others. {@link #main} tries each claim on a JVM. */
public class Remainders {
    /** Both leave something by 77: the first 3, the second 4. */
    static boolean impossible(long n) { return !(n % 1001 == 80 && n % 1309 == 4); }

    /** Here both leave 3, and one number in 17017 does. */
    static boolean possible(long n) { return !(n % 1001 == 80 && n % 1309 == 3); }

    static long largest(long n, long d) {
        long g = d;
        while (n % g != 0 || d % g != 0) g--;
        return g;
    }

    /** Which numbers divide it decides which others do. */
    static boolean byFifteen(long n) {
        long g = largest(n, 15);
        return g == (n % 3 != 0 ? n % 5 != 0 ? 1 : 5 : n % 5 != 0 ? 3 : 15);
    }

    /** Wrong where four divides it and three does not. */
    static boolean byTwelve(long n) { return largest(n, 12) != 4; }

    /** One of six numbers, from an odd part and some twos. */
    static int common(int n) { return -((n % 3 == 0 ? -3 : -1) << Math.min(Integer.numberOfTrailingZeros(n), 2)); }

    static boolean divides(int n) { return n % common(n) == 0; }

    /** Wrong where the quotient by one of the six is the number. */
    static boolean quotient(int n) { return n / common(n) != 1_000_001; }

    public static void main(String[] args) {
        for (int n = -200_000; n < 200_000; n++) {
            long left = Math.floorMod(n, 17017);
            boolean right = impossible(n) && possible(n) == (n < 0 || left != 13093) && byFifteen(n) && byTwelve(n) == (n % 4 != 0 || n % 3 == 0) && divides(n);
            if (!right) throw new AssertionError(n);
        }
        for (int c : new int[] {1, 2, 3, 4, 6, 12}) if (quotient(1_000_001 * c)) throw new AssertionError(c);
    }
}
