import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import tools.jackson.core.JsonParser;
import tools.jackson.core.JsonToken;
import tools.jackson.core.ObjectReadContext;
import tools.jackson.core.json.JsonFactory;

public final class P04 {
    private static void report(String source, JsonParser parser) {
        try (JsonParser input = parser) {
            JsonToken first = input.nextToken();
            System.out.println(source + "_token=" + first);
            System.out.println(source + "_value=" + input.getIntValue());
        }
        System.out.println(source + "_parser_explicitly_closed=" + parser.isClosed());
    }

    public static void main(String[] args) throws Exception {
        Path source = Files.createTempFile("jackson-input-", ".json");
        try {
            Files.write(source, "7".getBytes(StandardCharsets.US_ASCII));
            JsonFactory factory = JsonFactory.builder().build();
            report("path", factory.createParser(ObjectReadContext.empty(), source));
            report("file_control", factory.createParser(ObjectReadContext.empty(), source.toFile()));
        } finally {
            Files.deleteIfExists(source);
        }
    }
}
