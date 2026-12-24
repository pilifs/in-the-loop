import java.io.StringReader;
import java.time.Instant;
import net.fortuna.ical4j.data.CalendarBuilder;
import net.fortuna.ical4j.model.ComponentGroup;
import net.fortuna.ical4j.model.Period;
import net.fortuna.ical4j.model.component.VEvent;
import net.fortuna.ical4j.model.property.Uid;

public class SwappedOverrides {
    static final String DAILY = event("DTSTART:20210701T000000Z", "DTEND:20210701T003000Z", "RRULE:FREQ=DAILY");
    static final String FIFTEENTH = event("RECURRENCE-ID:20210715T000000Z", "DTSTART:20210716T000000Z", "DTEND:20210716T013000Z");
    static final String SIXTEENTH = event("RECURRENCE-ID:20210716T000000Z", "DTSTART:20210716T030000Z", "DTEND:20210716T040000Z");

    static String event(String... lines) {
        return "BEGIN:VEVENT\r\nUID:daily\r\nDTSTAMP:20210701T000000Z\r\n" + String.join("\r\n", lines) + "\r\nEND:VEVENT\r\n";
    }

    static Object periods(String events) throws Exception {
        String calendar = "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Example//EN\r\n" + events + "END:VCALENDAR\r\n";
        var parsed = new CalendarBuilder().build(new StringReader(calendar)).<VEvent>getComponents("VEVENT");
        return new ComponentGroup<>(parsed, new Uid("daily"))
                .calculateRecurrenceSet(new Period<>(Instant.parse("2021-07-14T12:00:00Z"), Instant.parse("2021-07-16T12:00:00Z")));
    }

    public static void main(String[] args) throws Exception {
        // The meeting of the 15th moves to the 16th at 00:00, and the one of the 16th moves to 03:00.
        System.out.println("the 16th listed first: " + periods(DAILY + SIXTEENTH + FIFTEENTH));
        System.out.println("the 15th listed first: " + periods(DAILY + FIFTEENTH + SIXTEENTH));
    }
}
