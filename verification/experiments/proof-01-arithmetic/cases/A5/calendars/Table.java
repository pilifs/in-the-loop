import java.util.SplittableRandom;
import java.util.function.IntPredicate;
import java.util.function.LongPredicate;

/** The claims of {@link Calendars}: on every year of a million, and on numbers of every size and at the ends of each range. */
public class Table {
    static void print(String key, long calls, long wrong, String first) { System.out.println(key + " " + calls + " " + wrong + " " + first); }

    static void ofLongs(String key, long least, long greatest, LongPredicate claim) {
        SplittableRandom random = new SplittableRandom(433);
        long calls = 0, wrong = 0;
        String first = "-";
        for (int i = 0; i < 2_000_000; i++) {
            long n = i < 1_000 ? least + i : i < 2_000 ? greatest - (i - 1_000) : i < 1_002_000 ? i - 502_000 : random.nextLong() >> random.nextInt(63);
            if (n < least || n > greatest) continue;
            calls++;
            if (!claim.test(n) && wrong++ == 0) first = "" + n;
        }
        print(key, calls, wrong, first);
    }

    static void ofInts(String key, int least, int greatest, IntPredicate claim) { ofLongs(key, least, greatest, n -> claim.test((int) n)); }

    public static void main(String[] args) {
        ofLongs("pax", Long.MIN_VALUE, Long.MAX_VALUE, Calendars::pax);
        ofLongs("paxByTwoHundred", Long.MIN_VALUE, Long.MAX_VALUE, Calendars::paxByTwoHundred);
        ofLongs("fixed", Long.MIN_VALUE, Long.MAX_VALUE, Calendars::fixed);
        ofLongs("discordian", Long.MIN_VALUE, Long.MAX_VALUE, Calendars::discordian);
        ofLongs("both", Long.MIN_VALUE, Long.MAX_VALUE, Calendars::both);
        ofLongs("never", Long.MIN_VALUE, Long.MAX_VALUE, Calendars::never);
        ofInts("paxYear", -999_999_999, 999_999_998, Calendars::paxYear);
        ofInts("paxNext", -999_999_999, 999_999_998, Calendars::paxNext);
        ofInts("fixedYear", 1, 999_999, Calendars::fixedYear);
        ofLongs("symmetryStep", -100_000_000_000_000_000L, 100_000_000_000_000_000L, Calendars::symmetryStep);
        ofLongs("paxDay", -365_243_219_162L, 365_241_780_471L, Calendars::paxDay);
        ofLongs("fixedDay", -719_162, 364_522_971, Calendars::fixedDay);
        ofLongs("symmetryDay", -365_961_480, 364_523_153, Calendars::symmetryDay);
        SplittableRandom random = new SplittableRandom(7);
        long calls = 0, wrong = 0;
        String first = "-";
        for (int i = 0; i < 1_000_000; i++) {
            long n = random.nextLong() >> random.nextInt(63);
            int a = random.nextInt(Integer.MAX_VALUE) >> random.nextInt(30), b = random.nextInt(Integer.MAX_VALUE) >> random.nextInt(30);
            if (a == 0 || b == 0) continue;
            calls++;
            if (!Calendars.nested(n, a, b) && wrong++ == 0) first = n + "," + a + "," + b;
        }
        print("nested", calls, wrong, first);
    }
}
