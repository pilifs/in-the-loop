import java.util.List;
import org.apache.commons.collections4.MultiMapUtils;
import org.apache.commons.collections4.MultiValuedMap;
import org.apache.commons.collections4.multimap.ArrayListValuedHashMap;

public class StackedMaps {
    public static void main(String[] args) {
        MultiValuedMap<String, String> lower = MultiMapUtils.transformedMultiValuedMap(
                new ArrayListValuedHashMap<>(), null, value -> value.toLowerCase());
        MultiValuedMap<String, String> map = MultiMapUtils.transformedMultiValuedMap(
                lower, null, value -> value.trim());
        map.put("k", " One ");
        map.putAll("k", List.of(" Two "));
        System.out.println(map);
    }
}
