import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class PublicCaller {
    private static final String NAME = "X-Trace";

    private static String quoted(String value) {
        return value == null ? "null" : "\"" + value + "\"";
    }

    private static String sequence(Iterable<String> values) {
        List<String> read = new ArrayList<>();
        for (String value : values) read.add(quoted(value));
        return read.toString();
    }

    private static String read(ServletFixture f, Iterable<String> all) {
        String observed = sequence(all);
        String direct = sequence(Collections.list(f.request.getHeaders(NAME)));
        String scalar = f.context.getGetter().get(f.request, NAME);
        String first = f.request.getHeader(NAME);
        return "all=" + observed + " headers=" + direct
                + " scalar=" + quoted(scalar) + " first=" + quoted(first);
    }

    private static String supplied(String... values) {
        var f = new ServletFixture();
        for (String value : values) f.request.addHeader(NAME, value);
        return read(f, f.context.getGetter().getAll(f.request, NAME));
    }

    public static String observe(String[] args) {
        return switch (args[0]) {
            case "1" -> supplied();
            case "2" -> supplied("");
            case "3" -> supplied("A", "B") + " / reversed " + supplied("B", "A");
            case "4" -> {
                var f = new ServletFixture();
                var prior = f.context.getGetter().getAll(f.request, NAME);
                String before = read(f, prior);
                for (String value : List.of("B", "A", "B")) f.request.addHeader(NAME, value);
                String after = read(f, f.context.getGetter().getAll(f.request, NAME));
                yield before + " / " + after + " / retained=" + sequence(prior);
            }
            default -> throw new IllegalArgumentException();
        };
    }
}
