package claims;

import java.util.Arrays;

/** Small observations that a replay must either reproduce or leave to the JVM. */
public class ReplayChecks {
    public static boolean range() {
        return Arrays.equals(new int[]{0, 1}, 1, 2, new int[]{1}, 0, 1);
    }

    static final class ByLength implements java.util.Comparator<String> {
        public int compare(String left, String right) { return left.length() - right.length(); }
    }

    public static boolean comparator() {
        return Arrays.equals(new String[]{"a"}, new String[]{"A"}, new ByLength());
    }

    public static boolean copiedClass() {
        Object[] result = Arrays.copyOf(new String[]{"a"}, 1, Object[].class);
        return result.getClass() == Object[].class;
    }

    public static boolean slicedClass() {
        Object[] result = Arrays.copyOfRange(new String[]{"a"}, 0, 1, Object[].class);
        return result.getClass() == Object[].class;
    }

    public static void main(String[] args) {
        if (!range() || !comparator() || !copiedClass() || !slicedClass()) throw new AssertionError();
    }
}
