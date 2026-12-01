import org.apache.commons.collections4.Bag;
import org.apache.commons.collections4.bag.HashBag;
import java.util.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Bag<String> receiver = new HashBag<>(), other = new HashBag<>();
        receiver.add("p", q == 2 ? 5 : 2);
        if (q != 3) other.add("p", q == 2 ? 2 : 5);
        Collection<String> argument = q == 4 ? new ArrayList<>(Collections.nCopies(5, "p")) : other;
        boolean changed = receiver.retainAll(argument);
        return changed + "," + receiver.getCount("p") + "," + receiver.size() + "," + argument.size();
    }
}
