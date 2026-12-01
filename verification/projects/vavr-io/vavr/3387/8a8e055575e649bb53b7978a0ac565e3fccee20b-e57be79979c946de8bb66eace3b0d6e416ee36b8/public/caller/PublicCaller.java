import io.vavr.collection.Iterator;
import io.vavr.collection.List;

public class PublicCaller {
    static String drain(Iterator<Integer> it) {
        java.util.List<Integer> out = new java.util.ArrayList<>();
        while (it.hasNext() && out.size()<8) out.add(it.next());
        return out + "," + it.hasNext();
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Iterator<Integer> inner = Iterator.concat(List.of(1,2));
        if (q == 5) {
            while (inner.hasNext()) inner.next();
            return drain(inner.concat(List.of(3).iterator()));
        }
        if (q == 4) { if (inner.next() != 1) return "wrong first"; }
        else if (q != 3 && !inner.hasNext()) return "missing first";
        Iterator<Integer> joined = q == 2 ? Iterator.concat(List.of(3,4),inner) : Iterator.concat(inner,List.of(3,4));
        return drain(joined);
    }
}
