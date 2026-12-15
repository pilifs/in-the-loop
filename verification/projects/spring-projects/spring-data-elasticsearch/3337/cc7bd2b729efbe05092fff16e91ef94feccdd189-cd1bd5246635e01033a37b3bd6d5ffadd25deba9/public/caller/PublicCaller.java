import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;
import java.util.TimeZone;
import org.springframework.data.elasticsearch.annotations.DateFormat;
import org.springframework.data.elasticsearch.core.convert.ElasticsearchDateConverter;

public class PublicCaller {
    private static String instant(Instant value) {
        return "second=" + value.getEpochSecond() + ", nano=" + value.getNano();
    }

    private static String run(String[] args) {
        var format = DateFormat.valueOf(args[1]);
        var converter = ElasticsearchDateConverter.of(format);
        if (args[0].equals("saved")) {
            // The input is a registered literal, independent of this revision's formatter.
            String outcome;
            try {
                outcome = instant(converter.parse(args[2], Instant.class));
            } catch (DateTimeParseException failure) {
                outcome = failure.getClass().getName() + ", cause=" + failure.getCause();
            }
            return args[2] + " -> " + outcome + ", next=" + converter.format(Instant.parse(args[2]));
        }
        var first = Instant.parse(args[2]);
        String text = converter.format(first);
        if (args[0].equals("jdk")) {
            String next = converter.format(first.plusNanos(1));
            var a = Instant.parse(text);
            var b = Instant.parse(next);
            return text + " / " + next + ", seconds=" + a.getEpochSecond() + "/" + b.getEpochSecond()
                    + ", deltaNs=" + Duration.between(a, b).toNanos();
        }
        return text + " -> " + instant(converter.parse(text, Instant.class));
    }

    public static String observe(String[] args) {
        TimeZone saved = TimeZone.getDefault();
        try {
            TimeZone.setDefault(TimeZone.getTimeZone(ZoneOffset.UTC));
            return run(args);
        } finally {
            TimeZone.setDefault(saved);
        }
    }
}
