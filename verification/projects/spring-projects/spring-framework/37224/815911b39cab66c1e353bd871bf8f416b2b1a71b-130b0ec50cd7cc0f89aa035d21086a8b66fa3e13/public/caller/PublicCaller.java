import java.time.Instant;
import java.util.List;

import org.springframework.http.HttpHeaders;

public class PublicCaller {
    private static final String NAME = "Deprecation";

    private static String failure(IllegalArgumentException e) {
        return e.getClass().getName() + " cause=" + e.getCause();
    }

    public static String observe(String[] args) {
        var headers = new HttpHeaders();
        List<String> values = switch (args[0]) {
            case "1" -> List.of("@1", "@-1");
            case "2" -> List.of("@-1", "@1");
            case "3" -> List.of("Thu, 1 Jan 1970 00:00:01 GMT");
            case "4" -> List.of("@", "@1");
            default -> throw new IllegalArgumentException();
        };
        for (String value : values) headers.add(NAME, value);
        Instant reference = Instant.ofEpochSecond(args[0].equals("2") ? -1 : 1);

        String millis;
        try {
            long actual = headers.getFirstDate(NAME);
            millis = actual + " matched=" + (actual == reference.toEpochMilli());
        } catch (IllegalArgumentException e) {
            millis = failure(e);
        }
        String instant;
        try {
            var date = headers.getFirstZonedDateTime(NAME);
            instant = date == null ? "null" : date.toInstant() + " matched=" + reference.equals(date.toInstant());
        } catch (IllegalArgumentException e) {
            instant = failure(e);
        }
        return "millis=" + millis + " / instant=" + instant + " / retained=" + headers.get(NAME);
    }
}
