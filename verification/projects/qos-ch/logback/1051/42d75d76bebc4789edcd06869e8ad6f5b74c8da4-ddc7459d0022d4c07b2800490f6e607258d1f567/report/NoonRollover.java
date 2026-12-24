import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Locale;
import java.util.TimeZone;

import ch.qos.logback.core.rolling.helper.RollingCalendar;

public class NoonRollover {
    public static void main(String[] args) {
        ZoneId newYork = ZoneId.of("America/New_York");
        RollingCalendar calendar = new RollingCalendar("yyyy-MM-dd-a", TimeZone.getTimeZone(newYork), Locale.US);

        for (String day : new String[] {"2026-03-07", "2026-03-08", "2026-11-01"}) {
            var midnight = LocalDate.parse(day).atStartOfDay(newYork);
            var next = calendar.getNextTriggeringDate(midnight.toInstant()).atZone(newYork);
            System.out.println("after " + midnight + " comes " + next);
        }
    }
}
