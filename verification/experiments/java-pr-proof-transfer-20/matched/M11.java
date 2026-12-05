import java.util.ArrayList;
import org.apache.commons.imaging.common.Allocator;

public final class M11 {
    public static boolean property(int n) {
        if (n != 1 && n != 2) {
            return true; // Outside the registered input domain.
        }
        int[] calls = {0};
        int[] requested = {-1};
        String[] array = Allocator.array(n, count -> {
            calls[0]++;
            requested[0] = count;
            return new String[count];
        }, 4);
        ArrayList<String> list = Allocator.arrayList(n);
        boolean emptyAtCreation = list.isEmpty();
        list.add("ok");
        return calls[0] == 1 && requested[0] == n && array.length == n
                && emptyAtCreation && list.size() == 1 && "ok".equals(list.get(0));
    }

    public static void check(int n) {
        if (!(n == 1 || n == 2)) {
            return;
        }
        boolean result = property(n);
        assert result;
    }

    public static void falseControl(int n) {
        if (!(n == 1 || n == 2)) {
            return;
        }
        property(n);
        assert false;
    }

    public static void main(String[] args) {
        for (int n : new int[] {1, 2}) {
            System.out.println("n=" + n + " inBudgetAllocationAndList=" + property(n));
        }
    }
}
