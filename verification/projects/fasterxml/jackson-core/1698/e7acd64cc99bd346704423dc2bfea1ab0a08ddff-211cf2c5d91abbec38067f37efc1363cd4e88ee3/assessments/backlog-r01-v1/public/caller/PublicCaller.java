import com.fasterxml.jackson.core.ErrorReportConfiguration;
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonFactoryBuilder;
import com.fasterxml.jackson.core.JsonParseException;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.async.ByteArrayFeeder;

import java.io.ByteArrayInputStream;
import java.io.DataInput;
import java.io.DataInputStream;
import java.io.EOFException;
import java.io.IOException;
import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.StringJoiner;

public final class PublicCaller {
    private static final class CountingConfiguration extends ErrorReportConfiguration {
        int reads;

        CountingConfiguration() {
            super(256, 500);
        }

        @Override
        public int getMaxErrorTokenLength() {
            reads++;
            return super.getMaxErrorTokenLength();
        }
    }

    private static JsonFactory factory(ErrorReportConfiguration configuration) {
        return new JsonFactoryBuilder().errorReportConfiguration(configuration).build();
    }

    private static JsonFactory factory() {
        return factory(ErrorReportConfiguration.builder().maxErrorTokenLength(256).build());
    }

    private static ByteArrayInputStream bytes(String text) {
        return new ByteArrayInputStream(text.getBytes(StandardCharsets.UTF_8));
    }

    private static JsonParser dataInput(JsonFactory factory, String text) throws IOException {
        return factory.createParser((DataInput) new DataInputStream(bytes(text)));
    }

    private static String diagnostic(JsonParseException error, boolean codePoints) {
        String message = error.getOriginalMessage();
        String prefix = "Unrecognized token '";
        int end = message == null ? -1 : message.indexOf("':", prefix.length());
        if (end < 0 || !message.startsWith(prefix)) {
            return error.getClass().getName() + "(" + message + ")";
        }
        String token = message.substring(prefix.length(), end);
        if (codePoints) {
            StringJoiner points = new StringJoiner(" ");
            token.codePoints().forEach(cp -> points.add(String.format(Locale.ROOT, "U+%04X", cp)));
            token = points.toString();
        }
        String type = error.getClass() == JsonParseException.class ? "JsonParseException" : error.getClass().getName();
        return type + "(" + token + ")";
    }

    // An exception from the first call or from close escapes the whole observation.
    // Only the second nextToken() is inside the counter interval.
    private static String twoCalls(JsonParser parser, boolean codePoints,
                                   CountingConfiguration counter, boolean includeReadings) throws IOException {
        JsonToken first = parser.nextToken();
        int before = counter == null ? 0 : counter.reads;
        Object second;
        try {
            second = parser.nextToken();
        } catch (JsonParseException e) {
            second = e;
        }
        int after = counter == null ? 0 : counter.reads;
        String trace = first + "," + (second instanceof JsonParseException error
                ? diagnostic(error, codePoints) : String.valueOf(second));
        if (counter == null) {
            return trace;
        }
        if (includeReadings) {
            trace += ",before=" + before + ",after=" + after;
        }
        return trace + ",getterDelta=" + (after - before);
    }

    private static String spelling(String word) throws IOException {
        try (JsonParser parser = dataInput(factory(), "[" + word + "]")) {
            return twoCalls(parser, false, null, false);
        }
    }

    private static String counted(boolean includeReadings) throws IOException {
        CountingConfiguration counter = new CountingConfiguration();
        try (JsonParser parser = dataInput(factory(counter), "[oak]")) {
            return twoCalls(parser, false, counter, includeReadings);
        }
    }

    // Return the first stop, retaining it in the trace. Extra or missing events change the readback.
    private static JsonToken drain(JsonParser parser, StringJoiner trace) throws IOException {
        for (int i = 0; i < 16; i++) {
            JsonToken token = parser.nextToken();
            trace.add(String.valueOf(token));
            if (token == null || token == JsonToken.NOT_AVAILABLE) {
                return token;
            }
        }
        throw new IllegalStateException("No terminator in the registered short token history: " + trace);
    }

    private static void feed(ByteArrayFeeder feeder, String text) throws IOException {
        byte[] input = text.getBytes(StandardCharsets.UTF_8);
        feeder.feedInput(input, 0, input.length);
    }

    private static String validArray() throws IOException {
        StringJoiner blocking = new StringJoiner(",");
        try (JsonParser parser = dataInput(factory(), "[true]")) {
            drain(parser, blocking);
        }
        StringJoiner async = new StringJoiner(",");
        // Example 365's feed/drain history, using public nextToken() and retaining NOT_AVAILABLE.
        try (JsonParser parser = factory().createNonBlockingByteArrayParser()) {
            ByteArrayFeeder feeder = (ByteArrayFeeder) parser.getNonBlockingInputFeeder();
            feed(feeder, "[tr");
            if (drain(parser, async) == JsonToken.NOT_AVAILABLE) {
                feed(feeder, "ue]");
                feeder.endOfInput();
                drain(parser, async);
            }
        }
        return "DataInput=" + blocking + " / async=" + async;
    }

    private static String rootLiteral(String text) throws IOException {
        try (JsonParser parser = dataInput(factory(), text)) {
            JsonToken first;
            try {
                first = parser.nextToken();
            } catch (EOFException e) {
                return e.getClass().getSimpleName() + "@nextToken1";
            }
            return first + "," + parser.nextToken();
        }
    }

    private static String readerError(String text, boolean codePoints) throws IOException {
        try (JsonParser parser = factory().createParser(new StringReader(text))) {
            return twoCalls(parser, codePoints, null, false);
        }
    }

    private static String asciiBackends() throws IOException {
        String reader = readerError("[oak]", false);
        try (JsonParser parser = factory().createParser(bytes("[oak]"))) {
            return "Reader=" + reader + " / InputStream=" + twoCalls(parser, false, null, false);
        }
    }

    private static String unicodeError() throws IOException {
        String text = "[tru\u00e9]";
        String async;
        try (JsonParser parser = factory().createNonBlockingByteArrayParser()) {
            ByteArrayFeeder feeder = (ByteArrayFeeder) parser.getNonBlockingInputFeeder();
            feed(feeder, text);
            feeder.endOfInput();
            async = twoCalls(parser, true, null, false);
        }
        return "async=" + async + " / Reader=" + readerError(text, true);
    }

    public static String observe(String[] args) throws IOException {
        return switch (args[0]) {
            case "q1" -> spelling("oak");
            case "q2" -> spelling("kao");
            case "q3" -> validArray();
            case "q4" -> asciiBackends();
            case "q5" -> counted(false);
            case "q5-readings" -> counted(true);
            case "q6" -> "true=" + rootLiteral("true") + " / true+space=" + rootLiteral("true ");
            case "q7" -> unicodeError();
            default -> throw new IllegalArgumentException(args[0]);
        };
    }

    // The strict claim compares the complete caller trace with the independently constructed input word.
    public static boolean exactSpelling(int a, int b, int c) throws IOException {
        String word = new String(new char[]{(char) ('a' + a), (char) ('a' + b), (char) ('a' + c)});
        return spelling(word).equals("START_ARRAY,JsonParseException(" + word + ")");
    }

    public static void main(String[] args) throws IOException {
        System.out.println(exactSpelling(Integer.parseInt(args[0]), Integer.parseInt(args[1]),
                Integer.parseInt(args[2])));
    }
}
