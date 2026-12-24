package values;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

/** What a collection of two numbers lists first, and what does not depend on that. */
final class Listed {
    private Listed() {
    }

    private static int first(Collection<Integer> all, int a, int b) {
        all.add(a);
        all.add(b);
        return all.iterator().next();
    }

    static int hashed(int a, int b) {
        return first(new HashSet<>(), a, b);
    }

    static int linked(int a, int b) {
        return first(new LinkedHashSet<>(), a, b);
    }

    static int sorted(int a, int b) {
        return first(new TreeSet<>(), a, b);
    }

    static int falling(int a, int b) {
        return first(new TreeSet<>((x, y) -> y.compareTo(x)), a, b);
    }

    static int made(int a, int b) {
        return Set.of(a, b).iterator().next();
    }

    static int copied(int a, int b) {
        return new ArrayList<>(new HashSet<>(Arrays.asList(a, b))).get(0);
    }

    static String text(int a, int b) {
        return new HashSet<>(Arrays.asList(a, b)).toString();
    }

    static int visited(int a, int b) {
        int[] seen = new int[1];
        new HashSet<>(Arrays.asList(a, b)).forEach(each -> seen[0] = seen[0] * 31 + each);
        return seen[0];
    }

    private static int firstValue(Map<Integer, Integer> all, int a, int b) {
        all.put(a, a + 1);
        all.put(b, b + 1);
        return all.values().iterator().next();
    }

    static int linkedMap(int a, int b) {
        return firstValue(new LinkedHashMap<>(), a, b);
    }

    static int sortedMap(int a, int b) {
        return firstValue(new TreeMap<>(), a, b);
    }

    static int hashedMap(int a, int b) {
        Map<Integer, Integer> all = new HashMap<>();
        all.put(a, a);
        all.put(b, b);
        return all.keySet().iterator().next();
    }

    static String madeMap(int a, int b) {
        return Map.of(a, 1, b, 2).toString();
    }

    /** A sorted set and a sorted map, as other collections take them over. */
    static String takenOver(int a, int b) {
        TreeSet<Integer> set = new TreeSet<>(Arrays.asList(a, b));
        Map<Integer, Integer> map = new TreeMap<>();
        map.put(a, a);
        map.put(b, b);
        return new ArrayList<>(set).get(0) + " " + new ArrayList<>(map.keySet()).get(1) + " " + new ArrayList<>(map.values()).get(0)
            + " " + new LinkedHashMap<>(map).keySet().iterator().next();
    }

    static Set<Integer> hashedSet(int a, int b) {
        Set<Integer> all = new HashSet<>();
        all.add(a);
        all.add(b);
        return all;
    }

    static Set<Integer> sortedSet(int a, int b) {
        Set<Integer> all = new TreeSet<>();
        all.add(a);
        all.add(b);
        return all;
    }

    /** Nothing here depends on an order. */
    static boolean unordered(int a, int b) {
        Set<Integer> all = new HashSet<>(Arrays.asList(a, b));
        Set<Integer> again = new HashSet<>();
        again.add(b);
        again.addAll(all);
        return all.equals(again) && all.hashCode() == again.hashCode() && all.containsAll(Set.of(a, b)) && all.size() == 2
            && new HashSet<>(all).remove(a) && Set.copyOf(all).contains(b);
    }

    /** One element has one order. */
    static int single(int a) {
        return new HashSet<>(Arrays.asList(a, a)).iterator().next() + Set.of(a).iterator().next();
    }
}
