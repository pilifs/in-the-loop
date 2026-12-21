import java.util.List;
import java.util.Map;

import org.springframework.boot.json.BasicJsonParser;

public class PublicCaller {
    /** One backslash, made at run time: the Java compiler never sees an escape in these inputs. */
    static final String SLASH = Character.toString(92);

    static String list(String json) {
        List<Object> parsed = new BasicJsonParser().parseList(json);
        return Recorder.list(parsed);
    }

    static String look(Map<?, ?> map, String key) {
        return map.containsKey(key) ? Recorder.scalar(map.get(key)) : "absent";
    }

    static String map(String json) {
        Map<String, Object> outer = new BasicJsonParser().parseMap(json);
        StringBuilder out = new StringBuilder("outer=" + outer.keySet() + " / a=" + look(outer, "a"));
        if (outer.get("b") instanceof Map<?, ?> inner) {
            out.append(" / b=Map").append(inner.keySet()).append(" / b.c=").append(look(inner, "c")).append(" / b.e=")
                    .append(look(inner, "e"));
        } else {
            out.append(" / b=").append(look(outer, "b"));
        }
        return out.append(" / outer.e=").append(look(outer, "e")).toString();
    }

    static String escaped(String json) {
        List<Object> parsed = new BasicJsonParser().parseList(json);
        boolean brace = !parsed.isEmpty() && "{".equals(parsed.get(0));
        return "inputLength=" + json.length() + " slashIndex=" + json.indexOf(92) + " / " + Recorder.list(parsed)
                + " / firstIsBrace=" + brace;
    }

    public static String observe(String[] args) {
        return switch (args[0]) {
            case "list" -> list(args[1]);
            case "map" -> map(args[1]);
            case "escaped-brace" -> escaped("[\"" + SLASH + "u007b\",\"baz\"]");
            case "escaped-quote" -> escaped("[\"a" + SLASH + "\"{\",\"baz\"]");
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
