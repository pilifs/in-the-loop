import java.io.StringWriter;
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.filter.FilteringParserDelegate;
import com.fasterxml.jackson.core.filter.JsonPointerBasedFilter;
import com.fasterxml.jackson.core.filter.TokenFilter;

public class FilteredName {
    public static void main(String[] args) throws Exception {
        JsonParser parser = new FilteringParserDelegate(new JsonFactory().createParser("{\"a\":{\"b\":2}}"),
                new JsonPointerBasedFilter("/a/b"), TokenFilter.Inclusion.INCLUDE_ALL_AND_PATH, true);
        while (parser.nextToken() != null) {
            if (parser.currentToken() == JsonToken.FIELD_NAME) {
                StringWriter written = new StringWriter();
                parser.getText(written);
                System.out.println("getText() returns " + parser.getText() + ", getText(Writer) writes " + written);
            }
        }
    }
}
