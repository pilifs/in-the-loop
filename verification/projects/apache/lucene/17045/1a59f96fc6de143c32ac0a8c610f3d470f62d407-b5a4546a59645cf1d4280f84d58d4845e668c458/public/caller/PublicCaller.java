import java.util.*;
import org.apache.lucene.util.LSBRadixSorter;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        LSBRadixSorter sorter = new LSBRadixSorter();
        if (q == 3 || q == 5) {
            int[] a = new int[q == 5 ? 2 : 32];
            for (int i = 1; i < a.length; i += 2) a[i] = -1;
            sorter.sort(32, a, a.length);
            return Arrays.toString(a);
        }
        int[] a = new int[66];
        for (int i = 0; i < 65; i++) a[i] = 1_000_000 + (q == 2 ? i : 64-i);
        a[65] = 17;
        int[] conservative = a.clone();
        sorter.sort(20, a, 65);
        if (q == 4) sorter.sort(32, conservative, 65);
        return Arrays.toString(a) + (q == 4 ? "|" + Arrays.equals(a,conservative) : "");
    }
}
