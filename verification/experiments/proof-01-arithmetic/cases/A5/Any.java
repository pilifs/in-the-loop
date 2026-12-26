import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import org.threeten.extra.OffsetDate;

/** Every two offset dates that LocalDate has, against the seconds elapsed between their midnights. */
public class Any {
    static OffsetDate date(long epochDay, int offsetSeconds) {
        return OffsetDate.of(LocalDate.ofEpochDay(epochDay), ZoneOffset.ofTotalSeconds(offsetSeconds));
    }

    /** Local midnight is the epoch day less the offset. No date is formed. */
    static long elapsed(long days, int from, int to) { return days * 86400L - ((long) to - from); }

    public static boolean weeks(long a, long b, int from, int to) {
        return date(a, from).until(date(b, to), ChronoUnit.WEEKS) == elapsed(b - a, from, to) / 604800L;
    }

    /** Days rounded down in place of toward zero. */
    public static boolean daysDown(long a, long b, int from, int to) {
        return date(a, from).until(date(b, to), ChronoUnit.DAYS) == Math.floorDiv(elapsed(b - a, from, to), 86400L);
    }

    /**
     * So many whole months after an earlier date is not after the later one. Each date is at a day of its own cycle, and this
     * depends on both at once.
     */
    public static boolean months(long a, long b) {
        OffsetDate first = date(a, 0), second = date(b, 0);
        return !first.plusMonths(first.until(second, ChronoUnit.MONTHS)).isAfter(second);
    }
}
