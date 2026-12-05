import com.fasterxml.jackson.core.ErrorReportConfiguration;
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonFactoryBuilder;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import java.io.ByteArrayInputStream;
import java.io.DataInput;
import java.io.DataInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.StringJoiner;

public final class P03 {
    private static String readArray(JsonParser parser) throws IOException {
        StringJoiner trace = new StringJoiner("|");
        for (int i = 0; i < 3; i++) {
            JsonToken token = parser.nextToken();
            trace.add(token == JsonToken.VALUE_NUMBER_INT
                    ? token + "=" + parser.getIntValue() : String.valueOf(token));
        }
        return trace.toString();
    }

    public static void main(String[] args) throws Exception {
        byte[] json = "[7]".getBytes(StandardCharsets.UTF_8);
        ErrorReportConfiguration policy = ErrorReportConfiguration.builder().maxErrorTokenLength(8).build();
        JsonFactory factory = new JsonFactoryBuilder().errorReportConfiguration(policy).build();
        try (DataInputStream data = new DataInputStream(new ByteArrayInputStream(json));
             JsonParser parser = factory.createParser((DataInput) data)) {
            System.out.println("data_input_parser=" + parser.getClass().getName());
            System.out.println("data_input_valid=" + readArray(parser));
        }
        try (JsonParser parser = factory.createParser(new ByteArrayInputStream(json))) {
            System.out.println("stream_valid=" + readArray(parser));
        }
    }
}
