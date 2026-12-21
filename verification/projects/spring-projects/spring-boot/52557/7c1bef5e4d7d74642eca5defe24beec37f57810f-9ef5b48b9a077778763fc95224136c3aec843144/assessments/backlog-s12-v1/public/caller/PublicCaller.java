import java.time.Duration;
import java.time.temporal.ChronoUnit;

import org.springframework.boot.convert.DurationStyle;

public class PublicCaller {
    private static final ChronoUnit UNIT = ChronoUnit.MICROS;

    private static String render(Duration duration, Duration parseTarget) {
        String text;
        try {
            text = DurationStyle.SIMPLE.print(duration, UNIT);
        }
        catch (ArithmeticException failure) {
            return "print threw " + failure.getClass().getName() + " cause=" + failure.getCause();
        }
        if (parseTarget == null) return text;
        Duration read = DurationStyle.SIMPLE.parse(text);
        return text + " parsedAsEndpoint=" + read.equals(parseTarget);
    }

    public static String observe(String[] args) {
        if (args[0].equals("negative")) {
            Duration first = Duration.of(Long.MIN_VALUE,UNIT);
            String last = render(first.plusNanos(-999),first);
            Duration fresh = Duration.of(Long.MIN_VALUE,UNIT);
            return "-999ns "+last+" / -1000ns "+render(fresh.plusNanos(-1000),null);
        }
        return switch (args[0]) {
            case "max" -> render(Duration.of(Long.MAX_VALUE, UNIT), null);
            case "min" -> render(Duration.of(Long.MIN_VALUE, UNIT), null);
            case "fraction" -> render(Duration.ofNanos(-1999), null);
            case "bucket" -> {
                Duration endpoint = Duration.of(Long.MAX_VALUE, UNIT);
                String last = render(endpoint.plusNanos(999), endpoint);
                String next = render(endpoint.plusNanos(1000), null);
                yield "+999ns " + last + " / +1000ns " + next;
            }
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
