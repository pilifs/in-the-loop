import java.io.IOException;
import java.util.StringJoiner;

import org.springframework.boot.origin.OriginLookup;
import org.springframework.boot.origin.TextResourceOrigin;

public class PublicCaller {
    public static String observe(String[] args) throws IOException {
        String input = switch (args[0]) {
            case "padded" -> "a=a\n#--- \n  b=b";
            case "swapped" -> "b=b\n#--- \n  a=a";
            case "plain" -> "a=a\n#---\n  b=b";
            case "location" -> "a=a\n#--- \nb=b";
            default -> throw new IllegalArgumentException(args[0]);
        };
        var sources = PropertyFixture.load("docs", PropertyFixture.bytes(input));
        var documents = new StringJoiner(" / ");
        for (var source : sources) {
            Object a = source.getProperty("a");
            Object b = source.getProperty("b");
            documents.add("a=" + a + " b=" + b);
        }
        if (args[0].equals("location") && sources.size() >= 2) {
            var origin = OriginLookup.getOrigin(sources.get(1), "b");
            documents.add("origin=" + (origin instanceof TextResourceOrigin text
                    ? text.getLocation() : "unexpected " + origin));
        }
        return documents.toString();
    }
}
