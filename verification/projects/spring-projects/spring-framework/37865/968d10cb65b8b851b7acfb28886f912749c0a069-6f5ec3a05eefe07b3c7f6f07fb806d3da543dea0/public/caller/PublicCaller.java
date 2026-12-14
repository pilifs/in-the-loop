import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import org.springframework.util.LinkedCaseInsensitiveMap;

public class PublicCaller {
    public static String observe(String[] args) {
        var map = new LinkedCaseInsensitiveMap<String>(Locale.ROOT);
        map.put("Key", "x");
        map.put("Keep", "y");
        Set<String> keys = map.keySet();
        String outcome;
        try {
            boolean changed = switch (args[0]) {
                case "1" -> keys.removeAll(List.of("KEY", "Other"));
                case "2" -> keys.removeAll(List.of("KEY"));
                case "3" -> keys.removeAll(List.of("Key", "Other"));
                case "4" -> map.entrySet().removeAll(List.of(
                        Map.entry("KEY", "x"), Map.entry("KEEP", "wrong")));
                case "5" -> keys.removeAll(keys);
                default -> throw new IllegalArgumentException(args[0]);
            };
            outcome = "return=" + changed;
        } catch (RuntimeException error) {
            Throwable cause = error.getCause();
            outcome = "throws=" + error.getClass().getName()
                    + " cause=" + (cause == null ? "none" : cause.getClass().getName());
        }
        // Read the retained view even after a partial removal.
        return outcome + " keys=" + keys + " present=" + map.containsKey("key")
                + " size=" + map.size() + " KEY=" + map.get("KEY") + " KEEP=" + map.get("KEEP");
    }
}
