import java.time.chrono.IsoChronology;
import org.threeten.extra.chrono.DiscordianChronology;
import org.threeten.extra.chrono.InternationalFixedChronology;
import org.threeten.extra.chrono.PaxChronology;
import org.threeten.extra.chrono.Symmetry454Chronology;

/** The calendars of ThreeTen-Extra against what their documentation says of a year and a day. The pull request does not touch them. */
public class Calendars {
    /** Leap years of the common calendar, by what the year leaves by 400 alone. */
    static boolean common(long year) {
        long left = year % 400;
        return left % 4 == 0 && (left % 100 != 0 || left == 0);
    }

    /** A Pax year is leap where its last two digits are 99 or a multiple of six, but not every fourth century. */
    public static boolean pax(long year) {
        long left = Math.abs(year % 400), digits = left % 100;
        return PaxChronology.INSTANCE.isLeapYear(year) == (left != 0 && (digits == 99 || digits % 6 == 0));
    }

    /** With every second century left out in place of every fourth. */
    public static boolean paxByTwoHundred(long year) {
        long left = Math.abs(year % 400), digits = left % 100;
        return PaxChronology.INSTANCE.isLeapYear(year) == (left % 200 != 0 && (digits == 99 || digits % 6 == 0));
    }

    public static boolean fixed(long year) { return InternationalFixedChronology.INSTANCE.isLeapYear(year) == common(year); }

    /** Its years count from 1166 years before the common ones. The least of them wrap. */
    public static boolean discordian(long year) { return DiscordianChronology.INSTANCE.isLeapYear(year) == common(year - 1166); }

    static boolean inBoth(long year) { return PaxChronology.INSTANCE.isLeapYear(year) && IsoChronology.INSTANCE.isLeapYear(year); }

    /** A year is leap in the Pax calendar and in the common one where its last two digits are 12, 24 and so on to 96. */
    public static boolean both(long year) {
        long digits = Math.abs(year % 100);
        return inBoth(year) == (digits != 0 && digits % 12 == 0);
    }

    /** Wrong for one in some twelve thousand years after zero. */
    public static boolean never(long year) { return !(inBoth(year) && year % 7 == 3 && year % 11 == 5 && year % 13 == 1); }

    static long paxLength(int year) { return PaxChronology.INSTANCE.date(year + 1, 1, 1).toEpochDay() - PaxChronology.INSTANCE.date(year, 1, 1).toEpochDay(); }

    /** From one new year to the next there are 52 weeks, and one more in a leap year. */
    public static boolean paxYear(int year) { return paxLength(year) == (PaxChronology.INSTANCE.isLeapYear(year) ? 371 : 364); }

    /** By the leap years of the next year. */
    public static boolean paxNext(int year) { return paxLength(year) == (PaxChronology.INSTANCE.isLeapYear(year + 1) ? 371 : 364); }

    public static boolean fixedYear(int year) {
        InternationalFixedChronology fixed = InternationalFixedChronology.INSTANCE;
        return fixed.date(year + 1, 1, 1).toEpochDay() - fixed.date(year, 1, 1).toEpochDay() == (fixed.isLeapYear(year) ? 366 : 365);
    }

    /** One more leap year before the next year than before this one, if this is one. */
    public static boolean symmetryStep(long year) {
        return Symmetry454Chronology.getLeapYearsBefore(year + 1) - Symmetry454Chronology.getLeapYearsBefore(year) == (Symmetry454Chronology.INSTANCE.isLeapYear(year) ? 1 : 0);
    }

    public static boolean paxDay(long day) { return PaxChronology.INSTANCE.dateEpochDay(day).toEpochDay() == day; }

    public static boolean fixedDay(long day) { return InternationalFixedChronology.INSTANCE.dateEpochDay(day).toEpochDay() == day; }

    public static boolean symmetryDay(long day) { return Symmetry454Chronology.INSTANCE.dateEpochDay(day).toEpochDay() == day; }

    /** What a year leaves by a cycle of any two lengths says what it leaves by the first of them. */
    public static boolean nested(long year, int first, int second) { return year % ((long) first * second) % first == year % first; }
}
