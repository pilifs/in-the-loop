import java.util.Arrays;
import java.util.Iterator;
import org.apache.commons.collections4.list.TreeList;

public class P14 {
    static String edit(String action, boolean valid) {
        TreeList<String> values = new TreeList<>(Arrays.asList("first", "second"));
        Iterator<String> before = values.iterator();
        String result = "ok";
        try {
            if (action.equals("add")) values.add(valid ? 1 : 3, "middle");
            else values.remove(valid ? 1 : 2);
        } catch (IndexOutOfBoundsException e) {
            result = e.getClass().getSimpleName();
        }
        String next;
        try { next = before.next(); }
        catch (java.util.ConcurrentModificationException e) { next = e.getClass().getSimpleName(); }
        return result + "|" + String.join(",", values) + "|" + next;
    }

    public static void main(String[] args) {
        for (String operation : new String[]{"add", "remove"}) {
            System.out.println(operation + "-rejected=" + edit(operation, false));
            System.out.println(operation + "-valid=" + edit(operation, true));
        }
    }
}
