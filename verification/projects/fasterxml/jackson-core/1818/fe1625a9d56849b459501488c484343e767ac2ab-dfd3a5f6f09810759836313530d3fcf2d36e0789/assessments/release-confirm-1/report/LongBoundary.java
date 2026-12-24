import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import java.io.IOException;

public class LongBoundary {
    public static void main(String[] args) throws IOException {
        for (String number : new String[] {"9223372036854775808", "9223372036854775808.0", "9223372036854777856.0"}) {
            try (JsonParser parser = new JsonFactory().createParser(number)) {
                parser.nextToken();
                System.out.println(number + " read as " + parser.getLongValue());
            } catch (IOException refused) {
                System.out.println(number + " refused");
            }
        }
    }
}
