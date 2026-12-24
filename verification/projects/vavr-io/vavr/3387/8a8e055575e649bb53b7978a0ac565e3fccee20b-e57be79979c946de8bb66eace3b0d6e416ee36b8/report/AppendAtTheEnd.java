import io.vavr.collection.Iterator;
import io.vavr.collection.List;

public class AppendAtTheEnd {
    public static void main(String[] args) {
        Iterator<Integer> numbers = Iterator.concat(List.of(1), List.of(2));
        while (numbers.hasNext()) {
            System.out.println(numbers.next());
        }
        System.out.println("then 3: " + numbers.concat(List.of(3).iterator()).toList());
    }
}
