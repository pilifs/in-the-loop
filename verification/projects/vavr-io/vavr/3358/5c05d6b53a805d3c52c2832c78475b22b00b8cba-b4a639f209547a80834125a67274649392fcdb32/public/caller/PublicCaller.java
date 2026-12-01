import io.vavr.collection.PriorityQueue;
import java.util.Comparator;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Comparator<Integer> order = q == 2 ? Comparator.reverseOrder() : Comparator.naturalOrder();
        PriorityQueue<Integer> original = q == 4 ? PriorityQueue.of(order,1) : PriorityQueue.of(order,1,2,3,4);
        Comparator<Integer> distinct = q == 4 ? Comparator.reverseOrder() : q == 3 ? Comparator.naturalOrder() :
                Comparator.comparingInt(i -> i % 2);
        PriorityQueue<Integer> set = original.distinctBy(distinct);
        return q == 4 ? set.enqueue(2).toJavaList() + "|" + original.toJavaList() : set.toJavaList().toString();
    }
}
