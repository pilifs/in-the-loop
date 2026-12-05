import java.util.Arrays;
import java.util.List;
import org.apache.commons.collections4.multimap.ArrayListValuedHashMap;
import org.apache.commons.collections4.multimap.TransformedMultiValuedMap;

public final class P05 {
    private static final class Outcome {
        boolean returned;
        boolean npe;
        int size;
        boolean originalKeyAbsent;
        boolean valuesInOrder;
    }

    private static Outcome insert(boolean reverse) {
        ArrayListValuedHashMap<Integer, Integer> base = new ArrayListValuedHashMap<>();
        TransformedMultiValuedMap<Integer, Integer> map =
                TransformedMultiValuedMap.transformingMap(base, key -> key + 1, null);
        List<Integer> values = reverse ? Arrays.asList(7, 4) : Arrays.asList(4, 7);
        Outcome observed = new Outcome();
        try {
            observed.returned = map.putAll(1, values);
        } catch (NullPointerException failure) {
            observed.npe = true;
        }
        observed.size = base.size();
        observed.originalKeyAbsent = !base.containsKey(1);
        observed.valuesInOrder = base.get(2).equals(values);
        return observed;
    }

    public static void property(boolean reverse) {
        Outcome observed = insert(reverse);
        assert !observed.npe && observed.returned && observed.size == 2
                && observed.originalKeyAbsent && observed.valuesInOrder : "P05 bulk values and transformed key";
    }

    public static void falseControl(boolean reverse) {
        Outcome observed = insert(reverse);
        assert observed.size == 9 : "P05 false after bulk attempt";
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
        for (boolean reverse : new boolean[] {false, true}) {
            Outcome observed = insert(reverse);
            System.out.println("reverse=" + reverse + " npe=" + observed.npe + " returned=" + observed.returned
                    + " size=" + observed.size + " original_key_absent=" + observed.originalKeyAbsent
                    + " ordered_at_transformed_key=" + observed.valuesInOrder);
        }
        ArrayListValuedHashMap<Integer, Integer> base = new ArrayListValuedHashMap<>();
        TransformedMultiValuedMap<Integer, Integer> map =
                TransformedMultiValuedMap.transformingMap(base, key -> key + 1, null);
        boolean changed = map.put(1, 4);
        System.out.println("single_put_control=" + (changed && base.size() == 1 && base.containsMapping(2, 4)));
    }
}
