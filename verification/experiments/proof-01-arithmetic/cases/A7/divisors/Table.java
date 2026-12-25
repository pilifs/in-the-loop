import java.util.SplittableRandom;

/** The claims of {@link Divisors} on numbers of every size, near the ends and near zero, beside every small number of the guard. */
public class Table {
    interface Claim { boolean holds(long n, int d); }

    static void sampled(String key, int width, int least, int greatest, Claim claim) {
        SplittableRandom random = new SplittableRandom(223);
        long calls = 0, wrong = 0;
        String first = "-";
        for (int i = 0; i < 200_000; i++) {
            long n = i < 2_000 ? i - 1_000 : i < 4_000 ? (width == 32 ? Integer.MIN_VALUE : Long.MIN_VALUE) + i - 2_000 - (i < 3_000 ? 1_000 : 0) : random.nextLong() >> random.nextInt(63);
            if (width == 32) n = (int) n;
            for (int d = least; d <= greatest; d++) {
                if (d == 0) continue;
                calls++;
                if (!claim.holds(n, d) && wrong++ == 0) first = n + "," + d;
            }
        }
        System.out.println(key + " " + calls + " " + wrong + " " + first);
    }

    public static void main(String[] args) {
        sampled("ofInt", 32, -7, 7, (n, d) -> Divisors.ofInt((int) n, d));
        sampled("ofLong", 64, 1, 16, (n, d) -> Divisors.ofLong(n, d));
        sampled("ofLeast", 32, 1, 1, (n, d) -> Divisors.ofLeast((int) n));
        sampled("multiple", 32, 1, 12, (n, d) -> Divisors.multiple((int) n, d));
        sampled("lowest", 32, 1, 12, (n, d) -> Divisors.lowest((int) n, d));
        sampled("oneMore", 32, 1, 12, (n, d) -> n > Integer.MAX_VALUE - 12 || Divisors.oneMore((int) n, d));
        sampled("wraps", 32, 1, 12, (n, d) -> Divisors.oneMore((int) n, d));
        sampled("ofAny", 32, -40, 40, (n, d) -> Divisors.ofAny((int) n, d * 53_687_091));
    }
}
