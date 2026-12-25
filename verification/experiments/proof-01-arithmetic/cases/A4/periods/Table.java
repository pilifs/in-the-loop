import java.util.SplittableRandom;
import java.util.function.IntPredicate;

/** The claims of {@link Periods}: on each day of eight thousand years, on each year of two million, and on numbers of every size. */
public class Table {
    static void print(String key, long calls, long wrong, String first) { System.out.println(key + " " + calls + " " + wrong + " " + first); }

    static void ofInts(String key, int least, int greatest, IntPredicate claim) {
        SplittableRandom random = new SplittableRandom(2520);
        long calls = 0, wrong = 0;
        String first = "-";
        for (int i = 0; i < 4_002_000; i++) {
            int n = i < 1_000 ? least + i : i < 2_000 ? greatest - (i - 1_000) : i < 3_002_000 ? i - 1_502_000 : random.nextInt() >> random.nextInt(31);
            if (n < least || n > greatest) continue;
            calls++;
            if (!claim.test(n) && wrong++ == 0) first = "" + n;
        }
        print(key, calls, wrong, first);
    }

    interface OfTwo { boolean test(int x, int y); }

    static void ofTwo(String key, int least, int greatest, int most, OfTwo claim) {
        SplittableRandom random = new SplittableRandom(3853);
        long calls = 0, wrong = 0;
        String first = "-";
        for (int i = 0; i < 2_000_000; i++) {
            int x = random.nextInt() >> random.nextInt(31), y = random.nextInt() >> random.nextInt(31);
            if (x < least || x > greatest || most > 0 && (y < 0 || y > most)) continue;
            calls++;
            if (!claim.test(x, y) && wrong++ == 0) first = x + "," + y;
        }
        print(key, calls, wrong, first);
    }

    public static void main(String[] args) {
        ofInts("fromMarch", -999_999_999, 999_999_998, Periods::fromMarch);
        ofInts("fromMarchByThisYear", -999_999_999, 999_999_998, Periods::fromMarchByThisYear);
        ofInts("aYear", Integer.MIN_VALUE, Integer.MAX_VALUE, Periods::aYear);
        ofInts("aYearButOnLeapDays", Integer.MIN_VALUE, Integer.MAX_VALUE, Periods::aYearButOnLeapDays);
        ofInts("aCycle", Integer.MIN_VALUE, Integer.MAX_VALUE, Periods::aCycle);
        ofInts("fourYears", Integer.MIN_VALUE, Integer.MAX_VALUE, Periods::fourYears);
        ofTwo("backBeforeThe29th", Integer.MIN_VALUE, Integer.MAX_VALUE, 0, Periods::backBeforeThe29th);
        ofTwo("back", Integer.MIN_VALUE, Integer.MAX_VALUE, 0, Periods::back);
        ofTwo("years", -642_086_058, 642_086_058, 357_913_941, Periods::years);
    }
}
