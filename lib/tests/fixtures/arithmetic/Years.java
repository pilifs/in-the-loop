/** The years of the common calendar by what they leave by 4, 100 and 400, counted in the ways that libraries have. {@link #main} tries each claim on a JVM. */
public class Years {
    static boolean leap(long year) { return (year & 3) == 0 && (year % 100 != 0 || year % 400 == 0); }

    /** The leap years before a year. */
    static long before(long year) { return Math.floorDiv(year - 1, 4) - Math.floorDiv(year - 1, 100) + Math.floorDiv(year - 1, 400); }

    /** One more leap year before the next year where this is one. */
    static boolean length(int year) { return 365 + before((long) year + 1) - before(year) == (leap(year) ? 366 : 365); }

    /** Rounded toward zero they are right from year one on. */
    static boolean lengthAfter(int year) {
        long from = year - 1L, to = year;
        return to / 4 - to / 100 + to / 400 - (from / 4 - from / 100 + from / 400) == (leap(year) ? 1 : 0);
    }

    static long counted(long year, long from) {
        return year >= from ? (year + 3) / 4 - (year + 99) / 100 + (year + 399) / 400 : -(year / -4 - year / -100 + year / -400);
    }

    /** One formula from year zero on and another before that, as in {@link java.time.LocalDate#toEpochDay}. */
    static boolean twoFormulas(int year) { return counted(year, 0) == before(year) + 1; }

    /** The first of them is right for three years more, and not for a fourth. */
    static boolean fourYearsLate(int year) { return counted(year, -4) == before(year) + 1; }

    /** The leap years in any number of years from any one on, or back from it, by the two formulas and by none of them. */
    static boolean between(int year, int years) { return counted((long) year + years, 0) - counted(year, 0) == before((long) year + years) - before(year); }

    /** With the first formula for a fourth year too many. */
    static boolean betweenLate(int year, int years) { return counted((long) year + years, -4) - counted(year, 0) == before((long) year + years) - before(year); }

    /** The product is an int, and wraps for most of the days. */
    static boolean dayOfCycle(long day) {
        int cycle = (int) Math.floorDiv(day, 146_097L);
        return (int) (day - cycle * 146_097) == Math.floorMod(day, 146_097L);
    }

    /** Whole seconds that hold so many nanoseconds. */
    static boolean roundedUp(long nanos) { return (nanos + 999_999_999) / 1_000_000_000 == nanos / 1_000_000_000 + (nanos % 1_000_000_000 > 0 ? 1 : 0); }

    /** The least year has none before it: the subtraction wraps. */
    static int beforeInt(int year) { return Math.floorDiv(year - 1, 4) - Math.floorDiv(year - 1, 100) + Math.floorDiv(year - 1, 400); }

    static boolean lengthOfInts(int year) { return beforeInt(year + 1) - beforeInt(year) == (leap(year) ? 1 : 0); }

    /** Of a calendar with a leap day every four years the bits of a year say enough. The next year is an int here as well. */
    static long firstDay(int year) { return (year - 1L) * 365 + Math.floorDiv(year - 1L, 4L); }

    static boolean lengthOfFour(int year) { return firstDay(year + 1) - firstDay(year) == ((year & 3) == 0 ? 366 : 365); }

    static void check(boolean right, long at) { if (!right) throw new AssertionError(at); }

    public static void main(String[] args) {
        for (int year = -200_000; year < 200_000; year++) {
            for (int of : new int[] {year, year * 10_007}) {
                check(length(of) && twoFormulas(of) && lengthOfInts(of) && lengthOfFour(of) && (of < 1 || lengthAfter(of)) && fourYearsLate(of) == (of != -4), of);
                check(between(of, of / 2) && between(year, of) && betweenLate(year, of) == (year + (long) of != -4) && !betweenLate(of, -4 - of), of);
            }
            long day = year * 1_826_211L;
            check(dayOfCycle(day) && dayOfCycle(day + 1) && (year < 0 || roundedUp(year * 499_999_999L) && roundedUp(year * 1_000_000_000L)), day);
        }
        check(!lengthAfter(0) && !lengthOfInts(Integer.MIN_VALUE) && !roundedUp(Long.MAX_VALUE - 999_999_998), 0);
    }
}
