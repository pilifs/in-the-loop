import com.fasterxml.jackson.core.ErrorReportConfiguration;
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import java.io.ByteArrayInputStream;
import java.io.DataInput;
import java.io.DataInputStream;
import java.io.IOException;
import java.io.StringReader;

public final class P03 {
    private static JsonFactory factory() {
        return JsonFactory.builder().errorReportConfiguration(
                ErrorReportConfiguration.builder().maxErrorTokenLength(8).build()).build();
    }

    private static JsonToken validDataInput(JsonFactory factory) throws IOException {
        byte[] bytes = {'t', 'r', 'u', 'e', ' '};
        DataInput input = new DataInputStream(new ByteArrayInputStream(bytes));
        try (JsonParser parser = factory.createParser(input)) {
            return parser.nextToken();
        }
    }

    public static void property() throws IOException {
        JsonToken observed = validDataInput(factory());
        assert observed == JsonToken.VALUE_TRUE : "P03 ordinary DataInput";
    }

    public static void falseControl() throws IOException {
        JsonToken observed = validDataInput(factory());
        assert observed == JsonToken.VALUE_NULL : "P03 false after ordinary DataInput";
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 0) {
            if ("property".equals(args[0])) {
                property();
            } else if ("falseControl".equals(args[0])) {
                falseControl();
            } else {
                throw new IllegalArgumentException("Expected property or falseControl");
            }
            System.out.println("replayed=" + args[0]);
            return;
        }
        JsonFactory factory = factory();
        System.out.println("valid_data_input_token=" + validDataInput(factory));
        try (JsonParser parser = factory.createParser(new StringReader("false "))) {
            System.out.println("reader_control_token=" + parser.nextToken());
        }
    }
}
