import java.time.DateTimeException;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.Period;
import java.time.Year;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;

/** Dates, times and zone offsets of the JDK against arithmetic of their own. {@link #main} tries each claim on a JVM. */
public class Dates {
    /** The day of the year counted from March, by lengths of months and not by the JDK's division. */
    static int fromMarch(int month, int day) {
        int days = day - 1;
        for (int m = 3; m != month; m = m == 12 ? 1 : m + 1) days += m == 2 ? 28 : m == 4 || m == 6 || m == 9 || m == 11 ? 30 : 31;
        return days;
    }

    /** The epoch days from 1 March 2001 one after the other, for three years to 29 February 2004. The day after has one more. */
    public static boolean fields(int day) {
        LocalDate d = LocalDate.ofEpochDay(day);
        int year = d.getMonthValue() < 3 ? d.getYear() - 1 : d.getYear();
        return (year - 2001) * 365 + fromMarch(d.getMonthValue(), d.getDayOfMonth()) == day - 11382;
    }

    public static boolean noThirtyFirst(int day) { return LocalDate.ofEpochDay(day).getDayOfMonth() <= 30; }

    public static boolean weeks(int day) {
        LocalDate start = LocalDate.of(2024, 2, 26);
        return start.until(start.plusDays(day), ChronoUnit.WEEKS) == day / 7 && start.plusWeeks(1).equals(LocalDate.of(2024, 3, 4));
    }

    public static boolean secondOfDay(int s) {
        LocalTime t = LocalTime.ofSecondOfDay(s);
        return t.toSecondOfDay() == s && t.getHour() * 3600 + t.getMinute() * 60 + t.getSecond() == s;
    }

    /** Minutes from half past eleven at night of the last day of a year. */
    public static boolean midnight(int minutes) {
        LocalDateTime t = LocalDateTime.of(2023, 12, 31, 23, 30).plusMinutes(minutes);
        return minutes < 30 ? t.getYear() == 2023 && t.getMinute() == 30 + minutes : t.getYear() == 2024 && t.getDayOfYear() == 1;
    }

    public static boolean leap(int year) {
        return Year.isLeap(year) == ((year & 3) == 0 && (year % 100 != 0 || year % 400 == 0))
            && Period.ofMonths(14).normalized().equals(Period.of(1, 2, 0));
    }

    static ZoneOffset at(int seconds) { return ZoneOffset.ofTotalSeconds(seconds); }

    /** The JDK keeps one object for each quarter of an hour, and makes a new one for anything between two. */
    public static boolean oneObject(int a, int b) {
        ZoneOffset x = at(a), y = at(b);
        return (x == y) == (a == b && a % 900 == 0) && x.equals(y) == (a == b) && x.compareTo(y) == b - a
            && (x == ZoneOffset.UTC) == (a == 0) && (ZoneOffset.ofHours(1) == x) == (a == 3600);
    }

    public static boolean equalIsOne(int a) { return at(a) == at(a); }

    public static boolean outOfRange(int a) {
        try {
            return at(a).getTotalSeconds() == a && a >= -64800 && a <= 64800;
        } catch (DateTimeException e) {
            return a < -64800 || a > 64800;
        }
    }

    public static boolean text(int a) { return at(a).getId().length() < 10; }

    public static boolean constantText(int a) { return at(5400).getId().equals("+01:30"); }

    public static boolean today(int a) { return LocalDate.now().getYear() > 2000; }

    /** `ZoneId`'s own table, which its initializer builds. */
    public static boolean shortNames(int a) { return java.time.ZoneId.SHORT_IDS.containsKey("EST") || a == a; }

    static void check(boolean holds, String claim, int at) {
        if (!holds) throw new AssertionError(claim + " at " + at);
    }

    public static void main(String[] args) {
        for (int d = 11382; d <= 12842; d++) check(fields(d) == (d <= 12477), "fields", d);
        for (int d = -30; d <= 30; d++) check(weeks(d), "weeks", d);
        for (int s = 0; s < 86400; s++) check(secondOfDay(s), "secondOfDay", s);
        for (int m = 0; m < 1440; m++) check(midnight(m), "midnight", m);
        for (int y = -9999; y <= 9999; y++) check(leap(y), "leap", y);
        for (int a = -64800; a <= 64800; a += 25) {
            for (int b : new int[] {a, 0, 1, 900, 3600, -64800, 64800}) check(oneObject(a, b), "oneObject with " + b, a);
            check(outOfRange(a) && equalIsOne(a) == (a % 900 == 0) && text(a) && constantText(a), "offset", a);
        }
        check(outOfRange(64801) && outOfRange(-64801) && outOfRange(Integer.MIN_VALUE), "outOfRange", 64801);
    }
}
