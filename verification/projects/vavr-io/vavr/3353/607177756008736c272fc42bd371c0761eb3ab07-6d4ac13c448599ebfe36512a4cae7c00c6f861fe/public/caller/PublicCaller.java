import io.vavr.collection.Vector;
import io.vavr.collection.List;
import java.util.stream.Stream;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Vector<Integer> xs = Vector.of(1,2,3,1,2);
        if (q == 3) return "" + xs.lastIndexOfSlice(List.of(1,2));
        if (q == 5) {
            int[] consumed = {0};
            Iterable<Integer> two = () -> new java.util.Iterator<Integer>() {
                final java.util.Iterator<Integer> values = java.util.List.of(7,8).iterator();
                public boolean hasNext() { return values.hasNext(); }
                public Integer next() { consumed[0]++; return values.next(); }
            };
            return Vector.<Integer>empty().lastIndexOfSlice(two,0) + "," + consumed[0];
        }
        int[] calls = {0};
        Stream<Integer> source = q == 2 ? Stream.of(2,1) : Stream.of(1,2);
        Iterable<Integer> one = () -> { calls[0]++; return source.iterator(); };
        try {
            String value = q == 4 ? List.of(1,2,3,1,2).lastIndexOfSliceOption(one).toString() : "" + xs.lastIndexOfSlice(one);
            return value + "," + calls[0];
        } catch (IllegalStateException ex) { return "IllegalStateException," + calls[0]; }
    }
}
