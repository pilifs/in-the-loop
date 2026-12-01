import com.google.common.collect.ImmutableListMultimap;

public class PublicCaller {
    public static String observe(String[] args) {
        ImmutableListMultimap.Builder<String,Integer> builder =
            ImmutableListMultimap.builderWithExpectedKeys(args[0].equals("3") ? 0 : 1);
        if (args[0].equals("2")) builder.put("C",4).put("A",3).put("B",2).put("A",1);
        else builder.put("A",1).put("B",2).put("A",3).put("C",4);
        ImmutableListMultimap<String,Integer> first = builder.build();
        if (args[0].equals("4")) {
            ImmutableListMultimap<String,Integer> second = builder.put("B",5).put("A",1).build();
            return first.entries() + "|" + second.entries();
        }
        return first.keySet() + "|" + first.entries();
    }
}
