import java.util.*;
import org.springframework.util.CollectionUtils;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Map<String,String> a = new LinkedHashMap<>(Map.of("k","A"));
        Map<String,String> b = new LinkedHashMap<>(Map.of("k","B"));
        Map<String,String> map = q == 2 ? CollectionUtils.compositeMap(b,a) : CollectionUtils.compositeMap(a,b);
        Set<String> view = map.keySet();
        String start = map.get("k");
        boolean removed = q == 5 || q == 6 ? map.entrySet().remove(Map.entry("k",q == 5 ? "A":"B"))
                : view.remove(q == 3 ? "z":"k");
        String again = q == 4 ? "|" + view.remove("k") : "";
        return start + "|" + removed + again + "|" + map.get("k") + "|" + a.get("k") + "|" + b.get("k");
    }
}
