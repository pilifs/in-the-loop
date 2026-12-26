import java.time.LocalDate;

/** Calendars that repeat, over every day they can count. {@link #main} tries each claim on a JVM. */
public class Cycles {
    /** The Julian calendar repeats after 1,461 days, which are four years. The year begins in March, with the leap day last. */
    static final int CYCLE = 1461;

    /** A day's year, the way java.time finds it: whole cycles are first added to a day before the first one. */
    static long year(long day, int round) {
        long adjust = 0;
        if (day < 0) {
            long cycles = (day + 1) / CYCLE - 1;
            adjust = cycles * 4;
            day -= cycles * CYCLE;
        }
        return (4 * day + round) / CYCLE + adjust;
    }

    static long first(long year) { return 365 * year + Math.floorDiv(year, 4L); }

    static boolean within(long day, long year) { return first(year) <= day && day < first(year + 1); }

    /** Each day is in its year. Four times a day has to fit a long. */
    public static boolean inItsYear(long day) { return within(day, year(day, 3)); }

    /** Wrong on the first day of the fourth year of each cycle, and there alone. */
    public static boolean roundedLess(long day) { return within(day, year(day, 2)); }

    /** The same, for a guard that says of another input that it is the day of the cycle. */
    public static boolean roundedLessOn(long day, int inCycle) { return roundedLess(day); }

    public static boolean allButOne(long day) { return inItsYear(day) && day != 123456789012345L; }

    /** Zero is the least that is left of a day from zero on, once {@link #year} has added cycles to those before it. */
    public static boolean allButZero(long day) { return inItsYear(day) && day != 0; }

    /** The year as an int, which it is up to the last day of 2,147,483,647. */
    public static boolean yearFitsAnInt(long day) { return (int) year(day, 3) == year(day, 3); }

    /** Some hours on, a day or two before or after. */
    public static boolean hoursOn(long day, int hours) {
        long then = Math.floorDiv(day * 24 + hours, 24L);
        return inItsYear(then) && then - day == Math.floorDiv(hours, 24) && Math.floorMod(day * 24 + hours, 24L) == Math.floorMod(hours, 24);
    }

    /** The days between two are counted over their years. */
    public static boolean between(long a, long b) {
        long x = year(a, 3), y = year(b, 3);
        return (first(y) - first(x)) + ((b - first(y)) - (a - first(x))) == b - a && (a < b) == (b - a > 0);
    }

    /** Whether two boxes are one object is up to the JVM. That each cycle has a hundredth day is not. */
    public static boolean boxed(long day, int n) {
        Integer x = n, y = n;
        return (x == y || x.equals(y)) && day != first(year(day, 3) / 4 * 4) + 99;
    }

    /** Five and another number are boxed, in one order and the other, and then both of these numbers twice again. A small one
     * has one box, which is the one of the path that was taken. */
    public static boolean boxedAgain(long day, int n, int m) {
        Integer five, before = null, after = null;
        if (day < 0) {
            five = 5;
            before = n;
        } else {
            after = m;
            five = 5;
        }
        Integer again = n, more = n, other = m, same = m, either = day < 0 ? before : after;
        boolean small = n >= -128 && n <= 127;
        return inItsYear(day) && either.hashCode() == (day < 0 ? n : m) && (m < -128 || m > 127 || other == same)
            && (!small || again == more && (again == five) == (n == 5) && (again == either) == (day < 0 || n == m));
    }

    /** Two numbers that depend on the day of the calendar's cycle, divided, and minus one on the one day that has nothing to divide by. */
    static long parted(long day) {
        long left = Math.floorMod(day, 146_097L), by = left - 70_001;
        return by != 0 ? -(7 * left + 900) / by : -1;
    }

    /** That day has minus one. The number beside it keeps the claim from being tried, and the year has the divider built. */
    public static boolean undivided(long day, long n) {
        long year = Math.floorDiv(400 * day + 591, 146_097L), parted = parted(day);
        return parted == -27 && n * 3 == year || Math.floorMod(day, 146_097L) != 70_001 || (parted ^ n) == (-1 ^ n);
    }

    /** A divider gives one for a negative number by zero, and the day does not have that. */
    public static boolean undividedIsOne(long day, long n) {
        long year = Math.floorDiv(400 * day + 591, 146_097L), parted = parted(day);
        return parted == -27 && n * 3 == year || Math.floorMod(day, 146_097L) != 70_001 || (parted ^ n) == (1 ^ n);
    }

    /** The JDK's date of a day and back, and the day after. */
    public static boolean dateAndBack(long day) { return LocalDate.ofEpochDay(day).toEpochDay() == day; }

    public static boolean dayAfter(long day) { return LocalDate.ofEpochDay(day).plusDays(1).toEpochDay() == day + 1; }

    static void check(boolean holds, String claim, long at) {
        if (!holds) throw new AssertionError(claim + " at " + at);
    }

    public static void main(String[] args) {
        for (long near : new long[] {0, -4611686018427387904L + 3000, 2305843009213693951L - 3000, 1L << 40, 784368402431L - 3000}) {
            for (long day = near - 3000; day <= near + 3000; day++) {
                check(inItsYear(day) && allButOne(day) && allButZero(day) == (day != 0), "inItsYear", day);
                check(roundedLess(day) == (Math.floorMod(day, 1461) != 1095), "roundedLess", day);
                check(between(day, near) && between(near, day), "between", day);
                check(yearFitsAnInt(day) == (day <= 784368402431L && day >= -784368402432L), "yearFitsAnInt", day);
                check(boxed(day, 1000) == (Math.floorMod(day, 1461) != 99), "boxed", day);
                check(boxedAgain(day, 5, 5) && boxedAgain(day, -128, 5) && boxedAgain(day, 1000, 7), "boxedAgain", day);
                for (long of : new long[] {day, day / 1_461_000 * 146_097 + 70_001}) {
                    check(undivided(of, near) && undividedIsOne(of, near) == (Math.floorMod(of, 146_097) != 70_001), "undivided", of);
                }
            }
            for (int hours = -48; hours <= 48; hours++) check(hoursOn(near / 100, hours), "hoursOn", hours);
        }
        check(!inItsYear(2305843009213693952L), "inItsYear", 2305843009213693952L);
        for (long near : new long[] {0, -365243219162L + 200000, 365241780470L - 200000}) {
            for (long day = near - 200000; day <= near + 200000; day++) check(dateAndBack(day) && dayAfter(day), "dateAndBack", day);
        }
    }
}
