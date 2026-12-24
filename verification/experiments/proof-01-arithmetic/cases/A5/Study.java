import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import org.threeten.extra.OffsetDate;

/** Whole units between two offset dates, against the seconds elapsed between their midnights. */
public class Study {
    /** 2000-01-01, the fixed start. */
    static final int DAY = 10957;

    static int hours(int s) {
        switch (s) {
            case 0: return -18;
            case 1: return -5;
            case 2: return 0;
            case 3: return 5;
            default: return 18;
        }
    }

    static OffsetDate date(long epochDay, int offsetSeconds) {
        return OffsetDate.of(LocalDate.ofEpochDay(epochDay), ZoneOffset.ofTotalSeconds(offsetSeconds));
    }

    /** Local midnight is the epoch day less the offset. The difference never forms a date. */
    static long elapsed(long days, int from, int to) { return days * 86400L - ((long) to - from); }

    /** Deltas -8 to 8 and the five registered offsets on both dates. */
    public static boolean days(int delta, int from, int to) {
        int f = hours(from) * 3600, t = hours(to) * 3600;
        return date(DAY, f).until(date(DAY + delta, t), ChronoUnit.DAYS) == elapsed(delta, f, t) / 86400L;
    }

    public static boolean weeks(int delta, int from, int to) {
        int f = hours(from) * 3600, t = hours(to) * 3600;
        return date(DAY, f).until(date(DAY + delta, t), ChronoUnit.WEEKS) == elapsed(delta, f, t) / 604800L;
    }

    /** Any two offsets to the second, for the one-second difference near a whole day. */
    public static boolean anyOffset(int delta, int from, int to) {
        return date(DAY, from).until(date(DAY + delta, to), ChronoUnit.DAYS) == elapsed(delta, from, to) / 86400L;
    }

    /** Any two dates of the supported range and any two offsets. */
    public static boolean anyDays(long a, long b, int from, int to) {
        return date(a, from).until(date(b, to), ChronoUnit.DAYS) == elapsed(b - a, from, to) / 86400L;
    }

    /** Counting the other way negates the count. */
    public static boolean reversal(int delta, int from, int to) {
        int f = hours(from) * 3600, t = hours(to) * 3600;
        OffsetDate a = date(DAY, f), b = date(DAY + delta, t);
        return a.until(b, ChronoUnit.DAYS) == -b.until(a, ChronoUnit.DAYS)
            && a.until(b, ChronoUnit.WEEKS) == -b.until(a, ChronoUnit.WEEKS);
    }

    /** Both supported extremes, where an adjusted end can leave the range of LocalDate. */
    public static boolean extremes(int s) {
        long n = LocalDate.MAX.toEpochDay() - LocalDate.MIN.toEpochDay() + 1;
        OffsetDate a = s < 2 ? OffsetDate.MIN : OffsetDate.MAX, b = s < 2 ? OffsetDate.MAX : OffsetDate.MIN;
        long sign = s < 2 ? 1 : -1;
        return s % 2 == 0 ? a.until(b, ChronoUnit.DAYS) == sign * n : a.until(b, ChronoUnit.WEEKS) == sign * (n / 7);
    }

    /** Rounding down instead of toward zero disagrees on a negative fractional day. */
    public static boolean floorDivision(int delta, int from, int to) {
        int f = hours(from) * 3600, t = hours(to) * 3600;
        return date(DAY, f).until(date(DAY + delta, t), ChronoUnit.DAYS) == Math.floorDiv(elapsed(delta, f, t), 86400L);
    }
}
