import java.io.IOException;

import org.springframework.boot.logging.StandardStackTracePrinter;

public class PublicCaller {
    private static String visible(String text) {
        return text.length() + " chars [" + text.replace("\\", "\\\\").replace("\n", "\\n")
                .replace("\t", "\\t").replace("\r", "\\r") + "]";
    }

    public static String observe(String[] args) throws IOException {
        var error = new Exception();
        error.setStackTrace(new StackTraceElement[] { new StackTraceElement("Demo", "run", "Demo.java", 1) });
        var base = StandardStackTracePrinter.rootLast().withLineSeparator("\n")
                .withFormatter(t -> "head").withFrameFormatter(f -> "frame");
        int limit = Integer.parseInt(args[0]);
        StandardStackTracePrinter printer;
        try {
            printer = base.withMaximumLength(limit);
        }
        catch (IllegalArgumentException failure) {
            return "configuration threw " + failure.getClass().getName() + " cause=" + failure.getCause();
        }
        String printed = visible(printer.printStackTraceToString(error));
        if (limit != 8) return printed;
        var out = new StringBuilder();
        printer.printStackTrace(error, out);
        return "string=" + printed + " / builder=" + visible(out.toString());
    }
}
