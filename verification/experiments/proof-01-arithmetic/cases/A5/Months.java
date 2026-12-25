import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import org.threeten.extra.OffsetDate;

/** The months between any two dates, against the years, months and days of both. */
public class Months {
    static OffsetDate date(long epochDay) { return OffsetDate.of(LocalDate.ofEpochDay(epochDay), ZoneOffset.UTC); }

    static boolean after(OffsetDate one, OffsetDate other) { return one.toLocalDate().isAfter(other.toLocalDate()); }

    /** As many as from the month of one date to that of the other, less one where the day of the month has not come yet. */
    public static boolean count(long a, long b) {
        OffsetDate first = date(a), second = date(b);
        long whole = (second.getYear() - (long) first.getYear()) * 12 + second.getMonthValue() - first.getMonthValue();
        return after(first, second) || first.until(second, ChronoUnit.MONTHS) == (second.getDayOfMonth() < first.getDayOfMonth() ? whole - 1 : whole);
    }

    /** So many months after the first date is not past the second. */
    public static boolean fit(long a, long b) {
        OffsetDate first = date(a), second = date(b);
        return after(first, second) || !after(first.plusMonths(first.until(second, ChronoUnit.MONTHS)), second);
    }

    /** One month more is past it, from a day that every month has. */
    public static boolean full(long a, long b) { return date(a).getDayOfMonth() > 28 || fullFromAny(a, b); }

    /** The same from any day. It is wrong from the 31st of August to the 30th of September, where no month is over and one month leads to that very day. */
    public static boolean fullFromAny(long a, long b) {
        OffsetDate first = date(a), second = date(b);
        return after(first, second) || after(first.plusMonths(first.until(second, ChronoUnit.MONTHS) + 1), second);
    }

    /** Days are in the order of their dates. */
    public static boolean order(long a, long b) { return a > b || !after(date(a), date(b)); }
}
