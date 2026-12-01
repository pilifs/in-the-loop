import org.apache.commons.collections4.MapUtils;
import java.util.*;
import java.util.function.Function;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Map<String,Integer> values = new HashMap<>();
        if (q != 4) values.put("k", q == 1 ? 1000 : q == 2 ? -1000 : 127);
        List<String> calls = new ArrayList<>();
        Function<String,Integer> missing = key -> { calls.add(key); return Integer.MAX_VALUE; };
        int result = MapUtils.getIntValue(values, "k", missing);
        return result + "," + calls;
    }
}
