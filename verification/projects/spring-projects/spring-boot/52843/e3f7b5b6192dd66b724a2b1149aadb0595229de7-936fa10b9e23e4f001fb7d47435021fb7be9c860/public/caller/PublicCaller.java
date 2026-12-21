import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.boot.json.JsonWriter;

public class PublicCaller {
    static Map<String, Object> ordered(String... pairs) {
        Map<String, Object> map = new LinkedHashMap<>();
        for (int i = 0; i < pairs.length; i += 2) {
            map.put(pairs[i], pairs[i + 1]);
        }
        return map;
    }

    /** A new writer and a new trace for every write. The emitted text is compared as text, never parsed back. */
    static String rename(Map<String, Object> root) {
        List<String> cityPaths = new ArrayList<>();
        JsonWriter<Map<?, ?>> writer = JsonWriter.of((members) -> {
            members.add();
            members.applyingNameProcessor((path, existingName) -> {
                if (existingName.equals("city")) {
                    cityPaths.add(path.toString());
                }
                if (existingName.isEmpty()) {
                    return "label";
                }
                if (path.toString().equals("payload.city")) {
                    return "town";
                }
                return existingName;
            });
        });
        String json = writer.writeToString(root);
        return "cityPaths=" + cityPaths + " / json=" + Recorder.text(json);
    }

    /** The reported symptom itself: a filter on a member that follows the empty key. */
    static String filter(Map<String, Object> root) {
        List<String> seen = new ArrayList<>();
        JsonWriter<Map<?, ?>> writer = JsonWriter.of((members) -> {
            members.add();
            members.applyingPathFilter((path) -> {
                seen.add(path.toString());
                return "payload.note".equals(path.toString());
            });
        });
        String json = writer.writeToString(root);
        return "filterPaths=" + seen + " / json=" + Recorder.text(json);
    }

    static Map<String, Object> under(String name, Map<String, Object> inner) {
        Map<String, Object> outer = new LinkedHashMap<>();
        outer.put(name, inner);
        return outer;
    }

    public static String observe(String[] args) {
        switch (args[0]) {
            case "empty-first":
                return rename(under("payload", ordered("", "first", "city", "Lyon")));
            case "city-first":
                return rename(under("payload", ordered("city", "Lyon", "", "first")));
            case "named-first":
                return rename(under("payload", ordered("label", "first", "city", "Lyon")));
            case "root-city": {
                Map<String, Object> root = under("payload", ordered("", "first", "city", "Lyon"));
                root.put("city", "Nice");
                return rename(root);
            }
            case "filter":
                return filter(under("payload", ordered("", "empty", "note", "hidden")));
            case "deeper":
                return rename(under("outer", under("payload", ordered("", "first", "city", "Lyon"))));
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }
}
