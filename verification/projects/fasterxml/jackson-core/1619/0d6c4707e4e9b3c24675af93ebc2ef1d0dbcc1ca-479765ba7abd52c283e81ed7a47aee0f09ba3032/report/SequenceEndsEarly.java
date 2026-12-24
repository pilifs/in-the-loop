import java.util.ArrayList;
import java.util.List;
import tools.jackson.core.JsonParser;
import tools.jackson.core.ObjectReadContext;
import tools.jackson.core.json.JsonFactory;
import tools.jackson.core.util.JsonParserSequence;

public class SequenceEndsEarly {
    static JsonParser joined() {
        JsonFactory factory = new JsonFactory();
        ObjectReadContext context = ObjectReadContext.empty();
        return JsonParserSequence.createFlattened(false, factory.createParser(context, "1 2"), factory.createParser(context, "3 4"));
    }

    public static void main(String[] args) {
        List<Integer> tokens = new ArrayList<>(), values = new ArrayList<>();
        for (JsonParser parser = joined(); parser.nextToken() != null; ) {
            tokens.add(parser.getIntValue());
        }
        for (JsonParser parser = joined(); parser.nextValue() != null; ) {
            values.add(parser.getIntValue());
        }
        System.out.println("nextToken: " + tokens);
        System.out.println("nextValue: " + values);
    }
}
