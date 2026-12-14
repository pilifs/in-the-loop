import java.util.Map;

import org.springframework.boot.json.BasicJsonParser;

public class PublicCaller {
    private static String describe(Object value) {
        if (value == null) return "null";
        if (!(value instanceof String text)) return value.getClass().getName();
        String visible = text.replace("\\", "\\\\").replace("\n", "\\n");
        return "String(" + text.length() + ")=" + visible;
    }

    public static String observe(String[] args) {
        String slash = Character.toString(92);
        String json = switch (args[0]) {
            case "unicode" -> "{\"a\":\"x" + slash + "u0026y\"}";
            case "newline" -> "{\"a\":\"x" + slash + "ny\"}";
            case "literal" -> "{\"a\":\"x&y\"}";
            case "nested" -> "{\"outer\":{\"a\":\"x" + slash + "u005Cny\"}}";
            case "key" -> "{\"a" + slash + "u003Ab\":\"v\"}";
            default -> throw new IllegalArgumentException(args[0]);
        };
        var result = new BasicJsonParser().parseMap(json);
        String keys = "keys=" + result.keySet();
        if (args[0].equals("nested")) {
            if (!(result.get("outer") instanceof Map<?, ?> inner)) {
                return keys + " / outer=" + describe(result.get("outer"));
            }
            return keys + " / outer.keys=" + inner.keySet() + " / outer.a=" + describe(inner.get("a"));
        }
        if (args[0].equals("key")) {
            return keys + " / size=" + result.size() + " / a:b=" + describe(result.get("a:b"))
                    + " / au003Ab=" + describe(result.get("au003Ab"));
        }
        return keys + " / a=" + describe(result.get("a"));
    }
}
