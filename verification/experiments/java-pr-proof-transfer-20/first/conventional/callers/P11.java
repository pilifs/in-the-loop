import java.util.ArrayList;
import org.apache.commons.imaging.common.Allocator;

public final class P11 {
    public static void main(String[] args) {
        String[] array = Allocator.array(3, String[]::new, 8);
        array[1] = "moss";
        System.out.println("ordinary_array=" + array.length + "," + array[1]);

        ArrayList<String> list = Allocator.arrayList(3);
        list.add("fern");
        System.out.println("ordinary_list=" + list.size() + "," + list.get(0));
    }
}
