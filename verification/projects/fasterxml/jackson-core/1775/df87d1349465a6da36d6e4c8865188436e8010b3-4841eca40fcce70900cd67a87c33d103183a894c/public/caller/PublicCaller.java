import java.io.ByteArrayOutputStream;
import java.util.HexFormat;
import tools.jackson.core.JsonGenerator;
import tools.jackson.core.ObjectWriteContext;
import tools.jackson.core.json.JsonFactory;
import tools.jackson.core.json.JsonWriteFeature;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        String history = args[0];
        String prefix = "a".repeat(32);
        String mixed = prefix + "\"Łz";
        JsonFactory factory = history.equals("q7")
                ? JsonFactory.builder().enable(JsonWriteFeature.ESCAPE_NON_ASCII).build()
                : new JsonFactory();
        ByteArrayOutputStream sink = new ByteArrayOutputStream();
        try (JsonGenerator generator = factory.createGenerator(ObjectWriteContext.empty(), sink)) {
            if (history.equals("q3")) {
                generator.writeBoolean(true);
            } else {
                String input = switch (history) {
                    case "q1", "q7" -> mixed;
                    case "q2" -> new StringBuilder(mixed).reverse().toString();
                    case "q4" -> "green";
                    case "q5" -> "";
                    case "q6" -> prefix;
                    default -> throw new IllegalArgumentException(history);
                };
                generator.writeString(input);
            }
        }
        return HexFormat.of().formatHex(sink.toByteArray());
    }
}
