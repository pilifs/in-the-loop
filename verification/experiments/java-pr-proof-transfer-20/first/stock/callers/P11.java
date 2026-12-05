import java.util.ArrayList;
import org.apache.commons.imaging.common.Allocator;

public final class P11 {
    private static String[] tinyArray(int size) {
        return Allocator.array(size, String[]::new, 4);
    }

    public static void property(boolean three) {
        int size = three ? 3 : 2;
        String[] observed = tinyArray(size);
        assert observed.length == size : "P11 ordinary small array length";
    }

    public static void falseControl(boolean three) {
        String[] observed = tinyArray(three ? 3 : 2);
        assert observed.length == 8 : "P11 false after ordinary small allocation";
    }

    public static void main(String[] args) {
        if (args.length != 0) {
            if (args.length != 2 || !("true".equals(args[1]) || "false".equals(args[1]))) {
                throw new IllegalArgumentException("Expected property or falseControl and a Boolean");
            }
            boolean input = Boolean.parseBoolean(args[1]);
            if ("property".equals(args[0])) {
                property(input);
            } else if ("falseControl".equals(args[0])) {
                falseControl(input);
            } else {
                throw new IllegalArgumentException("Expected property or falseControl");
            }
            System.out.println("replayed=" + args[0]);
            return;
        }
        System.out.println("array_two=" + tinyArray(2).length);
        System.out.println("array_three=" + tinyArray(3).length);
        ArrayList<String> list = Allocator.arrayList(3);
        System.out.println("fresh_list_size=" + list.size());
        list.add("ok");
        System.out.println("list_first=" + list.get(0));
        System.out.println("byte_array_control=" + Allocator.byteArray(2).length);
    }
}
