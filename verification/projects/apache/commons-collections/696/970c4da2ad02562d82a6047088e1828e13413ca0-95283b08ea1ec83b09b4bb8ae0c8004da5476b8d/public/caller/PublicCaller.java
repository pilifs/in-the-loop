import org.apache.commons.collections4.Predicate;
import org.apache.commons.collections4.Transformer;
import org.apache.commons.collections4.functors.SwitchTransformer;
import java.util.*;

public class PublicCaller {
    static class Key implements Predicate<String> {
        final int id;
        Key(int id) { this.id=id; }
        public boolean evaluate(String x) { return x.equals("x"); }
        public boolean equals(Object x) { return x instanceof Key; }
        public int hashCode() { return 1; }
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        if (q == 5) {
            Map<Key,Transformer<String,String>> sorted = new TreeMap<>(Comparator.nullsFirst(Comparator.comparingInt(k -> k.id)));
            sorted.put(new Key(1), s -> "first");
            sorted.put(new Key(2), s -> "second");
            return SwitchTransformer.<String,String>switchTransformer(sorted).transform("x");
        }
        Map<Predicate<String>,Transformer<String,String>> values = new LinkedHashMap<>();
        Predicate<String> a = s -> s.equals("x"), b = s -> "x".equals(s);
        Transformer<String,String> def = s -> "D";
        if (q != 3) {
            if (q == 2) { values.put(b,s -> "B"); values.put(a,s -> "A"); }
            else { values.put(a,s -> "A"); values.put(b,s -> "B"); }
            values.put(null,def);
        }
        try {
            Transformer<String,String> t = SwitchTransformer.switchTransformer(q == 4 ? Collections.unmodifiableMap(values) : values);
            String keys="";
            for (Predicate<String> k:values.keySet()) keys += k == a ? "A" : k == b ? "B" : "D";
            return t.transform("x")+","+t.transform("z")+","+keys+","+(values.get(null)==def);
        } catch (UnsupportedOperationException e) { return "UnsupportedOperationException"; }
    }
}
