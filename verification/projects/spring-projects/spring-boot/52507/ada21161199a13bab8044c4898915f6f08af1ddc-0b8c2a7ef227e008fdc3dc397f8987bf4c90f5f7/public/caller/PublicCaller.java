import ch.qos.logback.classic.spi.LoggingEvent;

import org.springframework.mock.env.MockEnvironment;

public class PublicCaller {
    /**
     * The brief's scenario for one event: the formatted message as Logback gives it, read before the event is
     * encoded, and then every path of the GELF record that Boot's encoder wrote.
     */
    static String gelf(String message, Throwable thrown) {
        LoggingEvent event = EncodedEvent.event(message, thrown);
        String formatted = "formatted=" + Recorder.scalar(event.getFormattedMessage());
        MockEnvironment environment = new MockEnvironment().withProperty("spring.application.name", "cart");
        return formatted + " / " + JsonPaths.read(EncodedEvent.encode("gelf", environment, event));
    }

    public static String observe(String[] args) {
        switch (args[0]) {
            case "null":
                return gelf(null, null);
            case "space":
                return gelf(" ", null);
            case "literal-null":
                return gelf("null", null);
            case "null-with-exception":
                return gelf(null, new RuntimeException());
            case "empty-and-tab":
                return "empty: " + gelf("", null) + " || tab and line feed: " + gelf("\t\n", null);
            case "leftover":
                return "null message, exception with a message: " + gelf(null, new RuntimeException("boom"))
                        + " || message, exception without one: " + gelf("hold", new RuntimeException());
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }
}
