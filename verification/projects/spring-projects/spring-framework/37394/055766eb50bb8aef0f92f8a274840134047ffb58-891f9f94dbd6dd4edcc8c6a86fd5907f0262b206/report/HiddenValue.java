import java.util.HashMap;
import java.util.Map;
import org.springframework.util.CollectionUtils;

public class HiddenValue {
    public static void main(String[] args) {
        Map<String, String> first = new HashMap<>(Map.of("key", "visible"));
        Map<String, String> second = new HashMap<>(Map.of("key", "hidden"));
        Map<String, String> both = CollectionUtils.compositeMap(first, second);
        System.out.println("removed: " + both.entrySet().remove(Map.entry("key", "visible")));
        System.out.println("key is now: " + both.get("key"));
    }
}
