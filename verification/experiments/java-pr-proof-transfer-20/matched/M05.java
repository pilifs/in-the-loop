import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import org.apache.commons.collections4.multimap.ArrayListValuedHashMap;
import org.apache.commons.collections4.multimap.TransformedMultiValuedMap;

public final class M05 {
    private static TransformedMultiValuedMap<String, String> view(
            int mode, ArrayListValuedHashMap<String, String> backing) {
        if (mode == 0) {
            return TransformedMultiValuedMap.transformingMap(backing, null, null);
        }
        if (mode == 2) {
            return new TransformedMultiValuedMap<String, String>(
                    backing, key -> "T" + key, value -> "v" + value) {
                @Override
                protected String transformValue(String value) {
                    return "o" + value;
                }
            };
        }
        return TransformedMultiValuedMap.transformingMap(
                backing, key -> "T" + key, value -> "v" + value);
    }

    public static boolean property(int mode) {
        if (mode < 0 || mode > 3) {
            return true; // Outside the registered input domain.
        }
        ArrayListValuedHashMap<String, String> bulkBacking = new ArrayListValuedHashMap<>();
        TransformedMultiValuedMap<String, String> bulk = view(mode, bulkBacking);
        if (mode == 3) {
            boolean changed = bulk.putAll("k", Collections.<String>emptyList());
            return !changed && bulkBacking.isEmpty();
        }
        ArrayListValuedHashMap<String, String> singleBacking = new ArrayListValuedHashMap<>();
        TransformedMultiValuedMap<String, String> single = view(mode, singleBacking);
        single.put("k", "a");
        single.put("k", "b");
        boolean changed;
        try {
            changed = bulk.putAll("k", Arrays.asList("a", "b"));
        } catch (NullPointerException rejectedBulkInput) {
            return false;
        }
        String key = mode == 0 ? "k" : "Tk";
        String prefix = mode == 0 ? "" : (mode == 1 ? "v" : "o");
        List<String> expected = Arrays.asList(prefix + "a", prefix + "b");
        return changed && bulkBacking.keySet().equals(Collections.singleton(key))
                && singleBacking.keySet().equals(bulkBacking.keySet())
                && bulkBacking.get(key).equals(expected) && singleBacking.get(key).equals(expected);
    }

    public static void check(int mode) {
        if (!(mode >= 0 && mode <= 3)) {
            return;
        }
        boolean result = property(mode);
        assert result;
    }

    public static void falseControl(int mode) {
        if (!(mode >= 0 && mode <= 3)) {
            return;
        }
        property(mode);
        assert false;
    }

    public static void main(String[] args) {
        for (int mode : new int[] {0, 1, 2, 3}) {
            System.out.println("mode=" + mode + " bulkMatchesRepeatedPut=" + property(mode));
        }
    }
}
