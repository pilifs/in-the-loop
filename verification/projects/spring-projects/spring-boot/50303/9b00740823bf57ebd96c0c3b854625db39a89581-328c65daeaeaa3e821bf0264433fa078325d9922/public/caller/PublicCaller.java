import java.io.IOException;
import java.util.Objects;

import org.springframework.boot.logging.StackTracePrinter;
import org.springframework.boot.logging.StandardStackTracePrinter;
import org.springframework.boot.logging.structured.StructuredLogFormatter;
import org.springframework.boot.logging.structured.StructuredLogFormatterFactory;
import org.springframework.core.env.Environment;
import org.springframework.mock.env.MockEnvironment;

public class PublicCaller {
    static final String PRINTER = "logging.structured.json.stacktrace.printer";

    /** The environment the factory under observation was given, for the identity reading of U22.5. */
    static Environment given;

    /** The brief's printer: one constructor, which needs the standard printer and the environment. */
    public static final class EnvPrinter implements StackTracePrinter {
        private final Environment environment;

        public EnvPrinter(StandardStackTracePrinter standard, Environment environment) {
            Objects.requireNonNull(standard, "standard printer");
            this.environment = Objects.requireNonNull(environment, "environment");
        }

        @Override
        public void printStackTrace(Throwable throwable, Appendable out) throws IOException {
            out.append(this.environment.getRequiredProperty("demo.tag")).append("/").append(throwable.getMessage());
        }
    }

    /** The control's printer: the constructor both revisions can satisfy. */
    public static final class PlainPrinter implements StackTracePrinter {
        public PlainPrinter(StandardStackTracePrinter standard) {
            Objects.requireNonNull(standard, "standard printer");
        }

        @Override
        public void printStackTrace(Throwable throwable, Appendable out) throws IOException {
            out.append("plain/").append(throwable.getMessage());
        }
    }

    /** A printer that asks for the environment alone. */
    public static final class EnvOnlyPrinter implements StackTracePrinter {
        private final Environment environment;

        public EnvOnlyPrinter(Environment environment) {
            this.environment = Objects.requireNonNull(environment, "environment");
        }

        @Override
        public void printStackTrace(Throwable throwable, Appendable out) throws IOException {
            out.append("env-only ").append((this.environment == given) ? "same" : "another").append(" environment ")
                .append(this.environment.getRequiredProperty("demo.tag")).append("/").append(throwable.getMessage());
        }
    }

    /** A printer that offers both constructors, as one written for both revisions would. */
    public static final class BothPrinter implements StackTracePrinter {
        private final String label;

        public BothPrinter(StandardStackTracePrinter standard) {
            Objects.requireNonNull(standard, "standard printer");
            this.label = "one-argument";
        }

        public BothPrinter(StandardStackTracePrinter standard, Environment environment) {
            Objects.requireNonNull(standard, "standard printer");
            this.label = "two-argument " + environment.getRequiredProperty("demo.tag");
        }

        @Override
        public void printStackTrace(Throwable throwable, Appendable out) throws IOException {
            out.append(this.label).append("/").append(throwable.getMessage());
        }
    }

    /** The brief's formatter: its sole constructor takes the printer the factory resolved. */
    public static final class PrinterFormatter implements StructuredLogFormatter<String> {
        private final StackTracePrinter printer;

        public PrinterFormatter(StackTracePrinter printer) {
            this.printer = printer;
        }

        @Override
        public String format(String event) {
            return this.printer.printStackTraceToString(new IllegalStateException(event));
        }
    }

    /** A formatter that needs no printer, for the state of a factory after a failed lookup. */
    public static final class BareFormatter implements StructuredLogFormatter<String> {
        public BareFormatter() {
        }

        @Override
        public String format(String event) {
            return "bare/" + event;
        }
    }

    static String printerName(String kind) {
        switch (kind) {
            case "env":
                return EnvPrinter.class.getName();
            case "plain":
                return PlainPrinter.class.getName();
            case "env-only":
                return EnvOnlyPrinter.class.getName();
            case "both":
                return BothPrinter.class.getName();
            default:
                throw new IllegalArgumentException(kind);
        }
    }

    static StructuredLogFormatterFactory<String> factory(String tag, String kind) {
        MockEnvironment environment = new MockEnvironment().withProperty(PRINTER, printerName(kind))
            .withProperty("demo.tag", tag);
        given = environment;
        return new StructuredLogFormatterFactory<>(String.class, environment, null, (formats) -> {
        });
    }

    /** The exception that escaped, then each cause, each as its class and message. */
    static String chain(Throwable thrown) {
        StringBuilder out = new StringBuilder();
        int depth = 0;
        for (Throwable cause = thrown; cause != null && depth < 8; cause = cause.getCause(), depth++) {
            out.append((depth == 0) ? "" : " <- ").append(cause.getClass().getName()).append(": ")
                .append(Recorder.text(String.valueOf(cause.getMessage())));
        }
        return out.toString();
    }

    /** The lookup of the brief's formatter: what it returned, or what it threw and what the factory does next. */
    static Object lookup(StructuredLogFormatterFactory<String> factory) {
        try {
            return factory.get(PrinterFormatter.class.getName());
        }
        catch (RuntimeException ex) {
            return "get threw " + chain(ex) + " / then the same factory formats "
                    + factory.get(BareFormatter.class.getName()).format("hold");
        }
    }

    @SuppressWarnings("unchecked")
    public static String observe(String[] args) {
        switch (args[0]) {
            case "single": {
                Object found = lookup(factory(args[1], args[2]));
                return (found instanceof String) ? (String) found
                        : "get returned / format=" + Recorder.text(((StructuredLogFormatter<String>) found).format("hold"));
            }
            case "paired": {
                Object east = lookup(factory("east", "env"));
                Object west = lookup(factory("west", "env"));
                if (east instanceof String || west instanceof String) {
                    return "east: " + ((east instanceof String) ? east : "get returned") + " / west: "
                            + ((west instanceof String) ? west : "get returned");
                }
                StructuredLogFormatter<String> first = (StructuredLogFormatter<String>) east;
                StructuredLogFormatter<String> second = (StructuredLogFormatter<String>) west;
                return "first=" + first.format("hold") + " / second=" + second.format("hold") + " / first again="
                        + first.format("hold");
            }
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }
}
