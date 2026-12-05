import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import tools.jackson.core.JsonParser;
import tools.jackson.core.JsonToken;
import tools.jackson.core.ObjectReadContext;
import tools.jackson.core.json.JsonFactory;

public final class P04 {
    private static void observeSuccessfulParse(String entry, JsonParser parser) {
        try {
            JsonToken start = parser.nextToken();
            JsonToken number = parser.nextToken();
            int value = parser.getIntValue();
            JsonToken end = parser.nextToken();
            System.out.println(entry + "_valid=" + start + "|" + number + "=" + value + "|" + end);
        } finally {
            parser.close();
        }
        System.out.println(entry + "_parser_closed=" + parser.isClosed());
    }

    public static void main(String[] args) throws Exception {
        Path input = Files.createTempFile("p04-valid-json-", ".json");
        try {
            Files.write(input, "[7]".getBytes(StandardCharsets.UTF_8));
            JsonFactory factory = JsonFactory.builder().build();
            observeSuccessfulParse("control_path",
                    factory.createParser(ObjectReadContext.empty(), input));
            observeSuccessfulParse("control_file",
                    factory.createParser(ObjectReadContext.empty(), input.toFile()));
        } finally {
            Files.deleteIfExists(input);
        }
    }
}
