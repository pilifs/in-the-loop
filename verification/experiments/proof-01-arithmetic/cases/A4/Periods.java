import java.time.LocalDate;
import java.time.temporal.Temporal;
import org.apache.avro.data.TimeConversions;
import org.apache.avro.util.TimePeriod;

/**
 * Durations of whole months, added to dates by {@link TimePeriod#addTo}: the class that the pull request adds. How long a year is
 * comes from the remainders of its number by 4, 100 and 400, and from no date class.
 */
public class Periods {
    static boolean leap(long year) { return (year & 3) == 0 && (year % 100 != 0 || year % 400 == 0); }

    /** The leap years before a year. */
    static long before(long year) { return Math.floorDiv(year - 1, 4L) - Math.floorDiv(year - 1, 100L) + Math.floorDiv(year - 1, 400L); }

    static LocalDate dateOf(int day) { return new TimeConversions.DateConversion().fromInt(day, null, null); }

    static long daysOf(long months, LocalDate from) {
        Temporal to = TimePeriod.of(months, 0, 0).addTo(from);
        return ((LocalDate) to).toEpochDay() - from.toEpochDay();
    }

    /** Twelve months from the first of March are a year, which has a day more if the next February has. */
    public static boolean fromMarch(int year) { return daysOf(12, LocalDate.of(year, 3, 1)) == (leap(year + 1L) ? 366 : 365); }

    /** The same by whether the year itself is leap, which is right from the first of January. */
    public static boolean fromMarchByThisYear(int year) { return daysOf(12, LocalDate.of(year, 3, 1)) == (leap(year) ? 366 : 365); }

    /** Twelve months from any date. The day after them is in the next March if the date is a leap day or later in its year. */
    public static boolean aYear(int day) {
        LocalDate from = dateOf(day);
        boolean late = from.getMonthValue() > 2 || from.getMonthValue() == 2 && from.getDayOfMonth() == 29;
        return daysOf(12, from) == (leap(from.getYear() + (late ? 1L : 0L)) ? 366 : 365);
    }

    /** The leap day itself is forgotten, on which twelve months are a day less. */
    public static boolean aYearButOnLeapDays(int day) {
        LocalDate from = dateOf(day);
        return daysOf(12, from) == (leap(from.getYear() + (from.getMonthValue() > 2 ? 1L : 0L)) ? 366 : 365);
    }

    /** 4,800 months are one whole cycle of the calendar from any date. */
    public static boolean aCycle(int day) { return daysOf(4800, dateOf(day)) == 146_097; }

    /** 48 months have one leap day, except about most of the years that end a century. */
    public static boolean fourYears(int day) { return daysOf(48, dateOf(day)) == 1461; }

    /** Any number of months, taken off again, leads back to a date before the 29th. */
    public static boolean backBeforeThe29th(int day, int months) { return dateOf(day).getDayOfMonth() > 28 || back(day, months); }

    /** To any date it does not, since a month may be shorter than the one before it. */
    public static boolean back(int day, int months) {
        TimePeriod period = TimePeriod.of(months & 0xffffffffL, 0, 0);
        return dateOf(day).equals(period.subtractFrom(period.addTo(dateOf(day))));
    }

    /** Any number of years from any new year's day on, by the leap years before the two. */
    public static boolean years(int year, int count) {
        return daysOf(12L * count, LocalDate.of(year, 1, 1)) == 365L * count + before((long) year + count) - before(year);
    }
}
