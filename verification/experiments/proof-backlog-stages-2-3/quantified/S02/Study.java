import java.util.HashMap;
import java.util.function.Function;
import org.apache.commons.collections4.MapUtils;

public class Study {
    private static class Log implements Function<String, Integer> {
        int count;
        String key;
        final int value;
        Log(int value) { this.value = value; }
        public Integer apply(String k) { count++; key = k; return value; }
    }
    public static boolean lookup(int present, int stored, int fallback) {
        HashMap<String,Integer> m = new HashMap<>();
        if (present != 0) m.put("k", stored);
        Log log = new Log(fallback);
        int value = MapUtils.getIntValue(m, "k", log);
        if (present == 0)
            return value == fallback && log.count == 1 && "k".equals(log.key) && m.isEmpty();
        return value == stored && log.count == 0 && m.size() == 1 && m.get("k") == stored;
    }
    public static boolean control(int x) { return lookup(1, x, x); }
    public static boolean wrong(int x) {
        HashMap<String,Integer> m = new HashMap<>();
        m.put("k", x);
        Log log = new Log(x);
        return MapUtils.getIntValue(m, "k", log) == x && log.count == 1;
    }
}
