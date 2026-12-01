import java.util.*;
import org.springframework.util.CollectionUtils;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Map<String,Integer> c = CollectionUtils.compositeMap(new LinkedHashMap<>(Map.of("a",1)),new LinkedHashMap<>(Map.of("b",2)));
        Map<String,Integer> e = new LinkedHashMap<>(Map.of("a",1,"b",q == 3 ? 3 : 2));
        if (q == 4) {
            Set<Map<String,Integer>> set = new HashSet<>();
            boolean first = set.add(e), second = set.add(c);
            return first + "|" + second + "|" + set.size() + (second ? "" : "|" + c.hashCode());
        }
        return String.valueOf(q == 2 ? e.equals(c) : c.equals(e));
    }
}
