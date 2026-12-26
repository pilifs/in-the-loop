import java.math.BigInteger;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.Random;
import org.threeten.extra.OffsetDate;

/** The registered grid in full, then random dates and offsets, against BigInteger seconds divided toward zero. */
public class Table {
    static int calls, wrong;
    static String first = "-";

    static void check(long a, long b, int from, int to) {
        BigInteger seconds = BigInteger.valueOf(b).subtract(BigInteger.valueOf(a)).multiply(BigInteger.valueOf(86400))
            .subtract(BigInteger.valueOf((long) to - from));
        OffsetDate x = OffsetDate.of(LocalDate.ofEpochDay(a), ZoneOffset.ofTotalSeconds(from));
        OffsetDate y = OffsetDate.of(LocalDate.ofEpochDay(b), ZoneOffset.ofTotalSeconds(to));
        for (ChronoUnit unit : new ChronoUnit[] {ChronoUnit.DAYS, ChronoUnit.WEEKS}) {
            calls++;
            long expected = seconds.divide(BigInteger.valueOf(unit == ChronoUnit.DAYS ? 86400 : 604800)).longValueExact();
            boolean ok;
            try { ok = x.until(y, unit) == expected; } catch (RuntimeException e) { ok = false; }
            if (!ok && wrong++ == 0) first = a + "," + b + "," + from + "," + to + "," + unit;
        }
    }

    static void report(String name) {
        System.out.println(name + " " + calls + " " + wrong + " " + first);
        calls = wrong = 0;
        first = "-";
    }

    public static void main(String[] args) {
        int[] hours = {-18, -5, 0, 5, 18};
        for (int delta = -8; delta <= 8; delta++) for (int f : hours) for (int t : hours) check(10957, 10957 + delta, f * 3600, t * 3600);
        report("grid");
        long min = LocalDate.MIN.toEpochDay(), max = LocalDate.MAX.toEpochDay();
        for (int f : hours) for (int t : hours) { check(min, max, f * 3600, t * 3600); check(max, min, f * 3600, t * 3600); check(min, min, f * 3600, t * 3600); check(max, max, f * 3600, t * 3600); }
        report("extremes");
        Random random = new Random(433);
        for (int i = 0; i < 50000; i++) {
            long a = min + (long) (random.nextDouble() * (max - min)), b = i % 2 == 0 ? Math.min(max, Math.max(min, a + random.nextInt(33) - 16)) : min + (long) (random.nextDouble() * (max - min));
            check(a, b, random.nextInt(129601) - 64800, random.nextInt(129601) - 64800);
        }
        report("random");
    }
}
