import java.time.DateTimeException;
import java.util.SplittableRandom;

/** Prints for each claim of Months how many calls were made, how many were wrong, and the first of these. */
public class Table {
    static final long FIRST = -365_243_219_162L, LAST = 365_241_780_471L;

    interface Claim { boolean of(long a, long b); }

    static void ofDates(String key, long last, Claim claim) {
        SplittableRandom random = new SplittableRandom(433);
        long calls = 0, wrong = 0;
        String first = "-";
        for (int i = 0; i < 3_000_000; i++) {
            // A third lies about 1970, a third at either end of the calendar, and a third anywhere. Half of the second dates are within ten years.
            long a = i % 3 == 0 ? random.nextInt(400_000) - 200_000 : i % 3 == 1 ? (i % 2 == 0 ? FIRST + random.nextInt(4_000) : last - random.nextInt(4_000)) : random.nextLong(FIRST, last + 1);
            long b = random.nextBoolean() ? a + random.nextInt(4_000) - 350 : random.nextLong(FIRST, last + 1);
            if (b < FIRST || b > last) continue;
            calls++;
            boolean holds;
            try { holds = claim.of(a, b); } catch (DateTimeException e) { holds = false; }
            if (!holds && wrong++ == 0) first = a + "," + b;
        }
        System.out.println(key + " " + calls + " " + wrong + " " + first);
    }

    public static void main(String[] args) {
        ofDates("count", LAST, Months::count);
        ofDates("fit", LAST, Months::fit);
        ofDates("full", LAST - 31, Months::full);
        ofDates("fullFromAny", LAST - 31, Months::fullFromAny);
        ofDates("fullToTheEnd", LAST, Months::full);
        ofDates("order", LAST, Months::order);
    }
}
