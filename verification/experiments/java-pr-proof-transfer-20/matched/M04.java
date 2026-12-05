import java.io.ByteArrayInputStream;
import java.io.StringReader;
import tools.jackson.core.JacksonException;
import tools.jackson.core.JsonParser;
import tools.jackson.core.JsonToken;
import tools.jackson.core.ObjectReadContext;
import tools.jackson.core.json.JsonFactory;

public final class M04 {
    public static boolean property(boolean bytes) {
        JsonFactory factory = new JsonFactory();
        ObjectReadContext context = ObjectReadContext.empty();
        try {
            JsonParser parser = bytes
                    ? factory.createParser(context, new ByteArrayInputStream(new byte[] {'[', '1', ']'}))
                    : factory.createParser(context, new StringReader("[1]"));
            boolean tokens;
            boolean open;
            try {
                JsonToken start = parser.nextToken();
                JsonToken number = parser.nextToken();
                int value = number == JsonToken.VALUE_NUMBER_INT ? parser.getIntValue() : -1;
                JsonToken end = parser.nextToken();
                tokens = start == JsonToken.START_ARRAY && number == JsonToken.VALUE_NUMBER_INT
                        && value == 1 && end == JsonToken.END_ARRAY;
                open = !parser.isClosed();
            } finally {
                parser.close();
            }
            return tokens && open && parser.isClosed();
        } catch (JacksonException invalidOrdinaryParse) {
            return false;
        }
    }

    public static void check(boolean bytes) {
        boolean result = property(bytes);
        assert result;
    }

    public static void falseControl(boolean bytes) {
        property(bytes);
        assert false;
    }

    public static void main(String[] args) {
        for (boolean bytes : new boolean[] {false, true}) {
            System.out.println("bytes=" + bytes + " validArrayAndExplicitClose=" + property(bytes));
        }
    }
}
