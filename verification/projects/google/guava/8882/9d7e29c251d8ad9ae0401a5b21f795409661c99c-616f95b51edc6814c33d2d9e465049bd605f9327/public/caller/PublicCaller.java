import com.google.common.collect.ImmutableMap;
import java.util.*;
import java.util.regex.*;

public class PublicCaller {
    private static String conflict(ImmutableMap.Builder<String,Integer> builder) {
        try {
            return "returned " + builder.buildOrThrow().entrySet();
        } catch (IllegalArgumentException error) {
            Matcher entries = Pattern.compile("[ab]=[1-4]").matcher(error.getMessage());
            List<String> pairs = new ArrayList<>();
            while (entries.find()) pairs.add(entries.group());
            return error.getClass().getSimpleName() + "|" + pairs;
        }
    }

    public static String observe(String[] args) {
        ImmutableMap.Builder<String,Integer> builder = ImmutableMap.builder();
        if (args[0].equals("3")) {
            ImmutableMap<String,Integer> map = builder.put("b",3).put("a",1).buildOrThrow();
            return map.entrySet() + "|" + map.get("a");
        }
        if (args[0].equals("5")) {
            int[] calls = {0};
            Iterable<Map.Entry<String,Integer>> entries = new AbstractCollection<>() {
                public int size() { return 0; }
                public Iterator<Map.Entry<String,Integer>> iterator() {
                    ++calls[0];
                    return List.of(Map.entry("a",1), Map.entry("b",2)).iterator();
                }
            };
            return ImmutableMap.copyOf(entries).entrySet() + "|iterated=" + (calls[0] != 0);
        }
        if (args[0].equals("2")) builder.put("b",4).put("b",3).put("a",2).put("a",1);
        else builder.put("a",1).put("a",2).put("b",3).put("b",4);
        if (args[0].equals("4") || args[0].equals("6")) {
            ImmutableMap<String,Integer> kept = builder.buildKeepingLast();
            if (args[0].equals("4")) return kept.entrySet() + "|" + kept.get("b") + "," + kept.get("a");
        }
        return conflict(builder);
    }
}
