import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneOffset;

/** Days, seconds and milliseconds that java.time takes apart and puts together again. {@link #main} tries each on a JVM. */
public class Stamps {
    public static boolean ofInt(int day) { return LocalDate.ofEpochDay(day).toEpochDay() == day; }

    /** The last int has no next one. */
    public static boolean nextInt(int day) { return (int) LocalDate.ofEpochDay(day).plusDays(1).toEpochDay() > day; }

    /** The JDK keeps 256 boxes, so a small day comes out of a table. */
    public static boolean ofBox(long day) {
        Long box = day;
        return LocalDate.ofEpochDay(box).toEpochDay() == day;
    }

    /** The seconds of an int are fewer than those in which the calendar repeats, and more than an int itself can count. */
    public static boolean secondsOfInt(int second) {
        return LocalDateTime.ofEpochSecond(second, 0, ZoneOffset.UTC).toEpochSecond(ZoneOffset.UTC) == second;
    }

    /** A second of a day that begins that much earlier or later. */
    public static boolean atOffset(long second, int offset) {
        ZoneOffset zone = ZoneOffset.ofTotalSeconds(offset);
        return LocalDateTime.ofEpochSecond(second, 0, zone).toEpochSecond(zone) == second;
    }

    public static boolean atAllButOne(long second, int offset) {
        return atOffset(second, offset) && !(second == 1234567890123L && offset == 19800);
    }

    static LocalDateTime time(long millis) { return LocalDateTime.ofInstant(Instant.ofEpochMilli(millis), ZoneOffset.UTC); }

    /** Any long is a time. It goes through a date, an hour, a minute, a second and nanoseconds. */
    public static boolean andBack(long millis) { return time(millis).toInstant(ZoneOffset.UTC).toEpochMilli() == millis; }

    /** Before 1970 a day is rounded down, and a division is not. */
    public static boolean dayByDivision(long millis) { return time(millis).toLocalDate().toEpochDay() == millis / 86400000L; }

    static void check(boolean holds, String claim, long at) {
        if (!holds) throw new AssertionError(claim + " at " + at);
    }

    public static void main(String[] args) {
        for (long near : new long[] {0, Integer.MIN_VALUE + 5000L, Integer.MAX_VALUE - 5000L, 1L << 20, 951782400000L, 1234567890123L, Long.MIN_VALUE + 5000, Long.MAX_VALUE - 5000}) {
            for (int k = -5000; k <= 5000; k++) {
                long at = near + k;
                int day = (int) at;
                check(ofInt(day) && nextInt(day) == (day != Integer.MAX_VALUE) && ofBox(day) && secondsOfInt(day), "a day", day);
                check(andBack(at) && dayByDivision(at) == (at >= 0 || at % 86400000 == 0), "a time", at);
                long second = Math.floorMod(at, 60000000000000000L) - 30000000000000000L;
                int offset = (int) Math.floorMod(at, 129601L) - 64800;
                check(atOffset(second, offset) && atAllButOne(second, offset), "a second", second);
            }
        }
        check(!atAllButOne(1234567890123L, 19800), "a second", 1234567890123L);
    }
}
