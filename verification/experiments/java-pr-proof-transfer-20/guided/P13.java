import org.apache.commons.lang3.StringUtils;

public class P13 {
    public static boolean property(int offset) {
        if (offset > 0) return true;
        return "abcdefg...".equals(StringUtils.abbreviate("abcdefghijklmnop", offset, 10));
    }

    public static void check(int offset) {
        if (offset <= 0) {
            boolean observed = property(offset);
            assert observed : "boundedAbbreviation";
        }
    }

    public static void falseControl(int offset) {
        if (offset <= 0) {
            property(offset);
            assert false : "postCallReachable";
        }
    }

    public static void main(String[] args) {
        for (int offset : new int[]{Integer.MIN_VALUE, Integer.MIN_VALUE + 1, Integer.MIN_VALUE + 16,
                Integer.MIN_VALUE + 17, -17, -1, 0, 1}) {
            String value = StringUtils.abbreviate("abcdefghijklmnop", offset, 10);
            System.out.println(offset + "=" + value);
        }
        System.out.println("short=" + StringUtils.abbreviate("abc", -1, 10));
    }
}
