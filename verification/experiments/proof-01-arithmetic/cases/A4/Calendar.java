import java.time.LocalDate;
import java.time.LocalDateTime;
import org.apache.avro.data.TimeConversions;

/**
 * Avro's logical dates and timestamps for every value of their integers. The pull request does not touch these conversions,
 * and both of its versions have them. {@link #civil} is the reference: it counts days from March in eras of 400 years and
 * uses no date class.
 */
public class Calendar {
    /** Year, month and day of a day since 1970, in one number. */
    static long civil(long day) {
        long since = day + 719468, era = Math.floorDiv(since, 146097L), dayOfEra = since - era * 146097;
        long year = (dayOfEra - dayOfEra / 1460 + dayOfEra / 36524 - dayOfEra / 146096) / 365;
        return packed(era, year, dayOfEra);
    }

    /** The same with the days of four years and one more in place of four years: a slip that few days show. */
    static long civilWithASlip(long day) {
        long since = day + 719468, era = Math.floorDiv(since, 146097L), dayOfEra = since - era * 146097;
        long year = (dayOfEra - dayOfEra / 1461 + dayOfEra / 36524 - dayOfEra / 146096) / 365;
        return packed(era, year, dayOfEra);
    }

    static long packed(long era, long year, long dayOfEra) {
        long dayOfYear = dayOfEra - (365 * year + year / 4 - year / 100), march = (5 * dayOfYear + 2) / 153;
        long month = march < 10 ? march + 3 : march - 9;
        return (era * 400 + year + (month <= 2 ? 1 : 0)) * 512 + month * 32 + dayOfYear - (153 * march + 2) / 5 + 1;
    }

    static long packed(LocalDate date) { return date.getYear() * 512L + date.getMonthValue() * 32L + date.getDayOfMonth(); }

    static LocalDate dateOf(int day) { return new TimeConversions.DateConversion().fromInt(day, null, null); }

    static LocalDateTime localOf(long millis) { return new TimeConversions.LocalTimestampMillisConversion().fromLong(millis, null, null); }

    public static boolean dateBack(int day) { return new TimeConversions.DateConversion().toInt(dateOf(day), null, null) == day; }

    public static boolean date(int day) { return packed(dateOf(day)) == civil(day); }

    public static boolean dateWithASlip(int day) { return packed(dateOf(day)) == civilWithASlip(day); }

    public static boolean millisBack(long millis) {
        TimeConversions.TimestampMillisConversion c = new TimeConversions.TimestampMillisConversion();
        return c.toLong(c.fromLong(millis, null, null), null, null) == millis;
    }

    public static boolean microsBack(long micros) {
        TimeConversions.TimestampMicrosConversion c = new TimeConversions.TimestampMicrosConversion();
        return c.toLong(c.fromLong(micros, null, null), null, null) == micros;
    }

    /** A local time goes through a date, an hour, a minute, a second and nanoseconds. */
    public static boolean localBack(long millis) {
        return new TimeConversions.LocalTimestampMillisConversion().toLong(localOf(millis), null, null) == millis;
    }

    public static boolean localMicrosBack(long micros) {
        TimeConversions.LocalTimestampMicrosConversion c = new TimeConversions.LocalTimestampMicrosConversion();
        return c.toLong(c.fromLong(micros, null, null), null, null) == micros;
    }

    public static boolean local(long millis) {
        LocalDateTime time = localOf(millis);
        long left = Math.floorMod(millis, 86400000L);
        return packed(time.toLocalDate()) == civil(Math.floorDiv(millis, 86400000L)) && time.getHour() == left / 3600000
            && time.getMinute() == left / 60000 % 60 && time.getSecond() == left / 1000 % 60 && time.getNano() == left % 1000 * 1000000;
    }

    /** A division cuts the day off, where a time before 1970 belongs to the day before. */
    public static boolean localCutOff(long millis) { return packed(localOf(millis).toLocalDate()) == civil(millis / 86400000L); }
}
