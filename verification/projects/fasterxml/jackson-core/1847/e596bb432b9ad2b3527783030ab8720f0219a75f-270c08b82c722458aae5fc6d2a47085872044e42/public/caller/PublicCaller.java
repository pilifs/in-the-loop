import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerationException;
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.filter.FilteringParserDelegate;
import com.fasterxml.jackson.core.filter.TokenFilter;
import java.io.IOException;
import java.io.StringWriter;
import java.util.ArrayList;
import java.util.List;

public class PublicCaller {
    private static final String ORIGINAL = "{\"a\":1,\"b\":2}";
    private static final String REVERSED = "{\"b\":2,\"a\":1}";

    private static String history(JsonParser parser, boolean compareText) throws IOException {
        List<String> events = new ArrayList<>();
        JsonToken token;
        while ((token = parser.nextToken()) != null) {
            if (token == JsonToken.FIELD_NAME) {
                String name = parser.currentName();
                if (compareText && "b".equals(name)) {
                    String text = parser.getText();
                    StringWriter written = new StringWriter();
                    int count = parser.getText(written);
                    events.add("FIELD_NAME(" + name + ",text=" + text + ",written=" + written + ",count=" + count + ")");
                } else {
                    events.add("FIELD_NAME(" + name + ")");
                }
            } else if (token == JsonToken.VALUE_NUMBER_INT) {
                events.add("VALUE_NUMBER_INT(" + parser.getIntValue() + ")");
            } else {
                events.add(token.name());
            }
        }
        events.add("EOF");
        return String.join(", ", events);
    }

    private static String copyAndReparse(JsonFactory factory, JsonParser parser) throws IOException {
        StringWriter output = new StringWriter();
        try (JsonGenerator generator = factory.createGenerator(output)) {
            JsonToken token;
            while ((token = parser.nextToken()) != null) {
                try {
                    generator.copyCurrentEvent(parser);
                } catch (JsonGenerationException e) {
                    if (token != JsonToken.VALUE_NUMBER_INT || !generator.getOutputContext().inObject()
                            || !e.getOriginalMessage().contains("expecting field name")) {
                        throw e;
                    }
                    return "copyCurrentEvent rejected VALUE_NUMBER_INT(" + parser.getIntValue()
                            + ") in object expecting field name";
                }
            }
        }
        try (JsonParser restored = new JsonFactory().createParser(output.toString())) {
            return history(restored, false);
        }
    }

    public static String observe(String[] args) throws IOException {
        String question = args[0];
        JsonFactory factory = new JsonFactory();
        boolean reversed = question.equals("q2") || question.equals("q5") || question.equals("q6");
        try (JsonParser raw = factory.createParser(reversed ? REVERSED : ORIGINAL)) {
            if (question.equals("q3") || question.equals("q6")) {
                return history(raw, question.equals("q6"));
            }
            TokenFilter selectB = new TokenFilter() {
                @Override
                public TokenFilter includeProperty(String name) {
                    return "b".equals(name) ? INCLUDE_ALL : null;
                }
            };
            try (JsonParser projected = new FilteringParserDelegate(raw, selectB,
                    TokenFilter.Inclusion.INCLUDE_NON_NULL, true)) {
                switch (question) {
                case "q1":
                case "q2":
                    return history(projected, false);
                case "q4":
                    return copyAndReparse(factory, projected);
                case "q5":
                    return history(projected, true);
                default:
                    throw new IllegalArgumentException(question);
                }
            }
        }
    }
}
