import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParseException;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.async.ByteArrayFeeder;
import java.nio.charset.StandardCharsets;

public class GarbledToken {
    public static void main(String[] args) throws Exception {
        byte[] json = "[tru\u00e9]".getBytes(StandardCharsets.UTF_8);
        try (JsonParser parser = new JsonFactory().createParser(json)) {
            show("blocking", parser);
        }
        try (JsonParser parser = new JsonFactory().createNonBlockingByteArrayParser()) {
            ByteArrayFeeder feeder = (ByteArrayFeeder) parser.getNonBlockingInputFeeder();
            feeder.feedInput(json, 0, json.length);
            feeder.endOfInput();
            show("non-blocking", parser);
        }
    }

    private static void show(String kind, JsonParser parser) throws Exception {
        try {
            while (parser.nextToken() != null) {
            }
        } catch (JsonParseException refused) {
            String token = refused.getOriginalMessage().replaceAll("(?s).*?'(.*?)'.*", "$1");
            StringBuilder ascii = new StringBuilder();
            token.chars().forEach(c -> ascii.append(c < 128 ? String.valueOf((char) c) : String.format("\\u%04x", c)));
            System.out.println(kind + ": " + ascii);
        }
    }
}
