import java.io.IOException;
import java.util.HashMap;
import java.util.Map;
import java.util.Properties;

import org.springframework.boot.web.server.MimeMappings;

public class PublicCaller {
    private static boolean matchesTable(MimeMappings mappings, Properties table) {
        Map<String, String> actual = new HashMap<>();
        for (var entry : mappings.getAll()) {
            actual.put(entry.getExtension(), entry.getMimeType());
        }
        return actual.equals(table) && actual.size() == mappings.getAll().size();
    }

    private static String copy(boolean reverse) throws IOException {
        MimeMappings original = MimeMappings.DEFAULT;
        var copy = new MimeMappings(original);
        String html = copy.get("html");
        int size = copy.getAll().size();
        int sourceSize = original.getAll().size();
        boolean equal = reverse ? copy.equals(original) : original.equals(copy);
        var table = new Properties();
        try (var input = MimeMappings.class.getResourceAsStream("mime-mappings.properties")) {
            if (input == null) throw new IOException("Missing packaged MIME table");
            table.load(input);
        }
        return "html=" + html + " copySize=" + size + " sourceSize=" + sourceSize
                + " equal=" + equal + " copyMatchesTable=" + matchesTable(copy, table)
                + " sourceMatchesTable=" + matchesTable(original, table);
    }

    public static String observe(String[] args) throws IOException {
        return switch (args[0]) {
            case "forward" -> copy(false);
            case "reverse" -> copy(true);
            case "eager" -> {
                var original = new MimeMappings(Map.of("html", "text/html"));
                var copy = new MimeMappings(original);
                yield "html=" + copy.get("html") + " copySize=" + copy.getAll().size()
                        + " sourceSize=" + original.getAll().size()
                        + " forward=" + original.equals(copy) + " reverse=" + copy.equals(original);
            }
            case "replace" -> {
                var original = MimeMappings.DEFAULT;
                var copy = new MimeMappings(original);
                String previous = copy.add("html", "text/x-demo");
                yield "previous=" + previous + " copy=" + copy.get("html") + " original=" + original.get("html");
            }
            case "view" -> {
                var original = MimeMappings.DEFAULT;
                var owner = MimeMappings.lazyCopy(original);
                var view = MimeMappings.unmodifiableMappings(owner);
                String first = view.get("html");
                String ownerFirst = owner.get("html");
                String previous = owner.add("html", "text/x-demo");
                String second = view.get("html");
                yield "view=" + first + " -> " + second + " / owner=" + ownerFirst + " -> " + owner.get("html")
                        + " / previous=" + previous + " original=" + original.get("html");
            }
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
