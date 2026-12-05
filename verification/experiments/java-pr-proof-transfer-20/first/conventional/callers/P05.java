import java.util.Arrays;
import java.util.Locale;
import org.apache.commons.collections4.MultiValuedMap;
import org.apache.commons.collections4.multimap.ArrayListValuedHashMap;
import org.apache.commons.collections4.multimap.TransformedMultiValuedMap;

public final class P05 {
    private static MultiValuedMap<String, String> decorate(ArrayListValuedHashMap<String, String> backing) {
        return TransformedMultiValuedMap.transformingMap(backing, key -> key.toUpperCase(Locale.ROOT), null);
    }

    public static void main(String[] args) {
        ArrayListValuedHashMap<String, String> bulk = new ArrayListValuedHashMap<>();
        try {
            boolean changed = decorate(bulk).putAll("crew", Arrays.asList("cedar", "fir"));
            System.out.println("bulk_result=changed=" + changed);
        } catch (RuntimeException failure) {
            System.out.println("bulk_result=error=" + failure.getClass().getName());
        }
        System.out.println("bulk_backing=" + bulk.get("CREW") + ",lowercase_present=" + bulk.containsKey("crew"));

        ArrayListValuedHashMap<String, String> single = new ArrayListValuedHashMap<>();
        boolean changed = decorate(single).put("crew", "pine");
        System.out.println("control_single=" + changed + "," + single.get("CREW")
                + ",lowercase_present=" + single.containsKey("crew"));
    }
}
