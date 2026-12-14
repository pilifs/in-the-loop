import java.util.Locale;
import java.util.Set;
import org.springframework.util.LinkedCaseInsensitiveMap;

public class PublicCaller {
    private static String state(LinkedCaseInsensitiveMap<String> map, Set<String> view) {
        boolean present = map.containsKey("key");
        return "present=" + present + " keys=" + view + " size=" + view.size()
                + " KEY=" + map.get("KEY") + " KEEP=" + map.get("KEEP");
    }

    public static String observe(String[] args) {
        String spelling = args[0].equals("2") ? "Key" : "KEY";
        var map = new LinkedCaseInsensitiveMap<String>(Locale.ROOT);
        map.put("Key", args[0].equals("3") ? "x" : null);
        map.put("Keep", "y");
        Set<String> keys = map.keySet();
        boolean before = map.containsKey("KEY");
        boolean first = keys.remove(spelling);
        String after = state(map, keys);
        String next;
        if (args[0].equals("4")) {
            next = "put=" + map.put("key", "z");
        } else {
            next = "second=" + keys.remove(spelling);
        }
        return "before=" + before + " first=" + first + " " + after
                + " / " + next + " " + state(map, keys);
    }
}
