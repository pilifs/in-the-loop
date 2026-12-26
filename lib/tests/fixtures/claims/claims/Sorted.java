package claims;

import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.util.Collections;
import java.util.Random;
import java.util.SortedMap;
import java.util.TreeMap;
import java.util.TreeSet;

/**
 * A {@code TreeMap} whose keys are compared without their case, as Commons IO keeps the standard charsets by name, and a
 * {@code TreeSet} over one: the JDK's own code beside what its documentation says. A proof of {@code result} is of every
 * input of the bound, and {@code main} runs the same methods on a JVM over samples. Units above 127, whose case is another
 * matter, are left out.
 */
public class Sorted {
    private static int small(char unit) {
        return unit >= 'A' && unit <= 'Z' ? unit + 32 : unit;
    }

    private static boolean ascii(char[] units) {
        for (int i = 0; i < units.length; i++) {
            if (units[i] > 127) {
                return false;
            }
        }
        return true;
    }

    private static String name(char unit) {
        return new String(new char[] {unit});
    }

    /** The first units that differ in more than case say which String comes first, and by how much. Else the lengths do. */
    public static boolean caseless(char[] one, char[] two) {
        if (!ascii(one) || !ascii(two)) {
            return true;
        }
        int want = one.length - two.length;
        for (int i = Math.min(one.length, two.length) - 1; i >= 0; i--) {
            if (small(one[i]) != small(two[i])) {
                want = small(one[i]) - small(two[i]);
            }
        }
        String a = new String(one);
        String b = new String(two);
        return a.compareToIgnoreCase(b) == want && String.CASE_INSENSITIVE_ORDER.compare(a, b) == want;
    }

    /** A key is found by any name that differs in case alone, has the value put last, and the keys come in order. */
    public static boolean named(char[] units) {
        if (!ascii(units)) {
            return true;
        }
        TreeMap<String, int[]> map = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        for (int i = 0; i < units.length; i++) {
            map.put(name(units[i]), new int[] {i});
        }
        for (int i = 0; i < units.length; i++) {
            int last = i;
            for (int k = i + 1; k < units.length; k++) {
                if (small(units[k]) == small(units[i])) {
                    last = k;
                }
            }
            int[] got = map.get(name((char) small(units[i])));
            if (got == null || got[0] != last) {
                return false;
            }
        }
        int before = -1;
        int count = 0;
        for (String key : map.keySet()) {
            if (small(key.charAt(0)) <= before) {
                return false;
            }
            before = small(key.charAt(0));
            count++;
        }
        return count == map.size();
    }

    /** A sorted set takes a name once, whatever its case, says whether it did, and lists the names in order. */
    public static boolean listed(char[] units) {
        if (!ascii(units)) {
            return true;
        }
        TreeSet<String> set = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
        int left = 0;
        for (int i = 0; i < units.length; i++) {
            boolean seen = false;
            for (int k = 0; k < i; k++) {
                seen |= small(units[k]) == small(units[i]);
            }
            if (set.add(name(units[i])) == seen) {
                return false;
            }
            left += seen ? 0 : 1;
        }
        int before = -1;
        for (String each : set) {
            if (small(each.charAt(0)) <= before) {
                return false;
            }
            before = small(each.charAt(0));
            left--;
        }
        return left == 0;
    }

    /** A view that cannot be modified gives what the map has, and leaves it as it is. */
    public static boolean viewed(char unit) {
        if (unit > 127) {
            return true;
        }
        SortedMap<String, int[]> map = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        int[] value = {1};
        map.put(name(unit), value);
        SortedMap<String, int[]> view = Collections.unmodifiableSortedMap(map);
        if (view.size() != 1 || view.get(name((char) small(unit))) != value) {
            return false;
        }
        try {
            view.put(name(unit), null);
            return false;
        } catch (UnsupportedOperationException refused) {
            return map.get(name(unit)) == value;
        }
    }

    /** False for a letter: a name and the one of the other case are one key. */
    public static boolean apart(char unit) {
        TreeMap<String, int[]> map = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        map.put(name(unit), new int[] {1});
        map.put(name((char) (unit ^ 32)), new int[] {2});
        return unit > 127 || map.size() == 2;
    }

    /** A stream of a run's own is not the JVM's input, and no stream is not either. */
    public static boolean notTheInput(byte[] bytes) {
        InputStream in = bytes.length == 0 ? null : new ByteArrayInputStream(bytes);
        return in != System.in;
    }

    /** Runs the claims that hold over sampled inputs on this JVM. Prints "ok" or the first that fails. */
    public static void main(String[] args) {
        Random random = new Random(33);
        for (int s = 0; s < Integer.parseInt(args[0]); s++) {
            char[] one = units(random);
            char[] two = units(random);
            char unit = (char) random.nextInt(128);
            if (!caseless(one, two) || !named(one) || !listed(one) || !viewed(unit) || !notTheInput(new byte[random.nextInt(2)])) {
                System.out.println("fails: " + java.util.Arrays.toString(one) + java.util.Arrays.toString(two) + (int) unit);
                return;
            }
        }
        System.out.println("ok");
    }

    private static char[] units(Random random) {
        char[] units = new char[random.nextInt(5)];
        for (int i = 0; i < units.length; i++) {
            units[i] = (char) (random.nextBoolean() ? 'A' + random.nextInt(3) + 32 * random.nextInt(2) : random.nextInt(128));
        }
        return units;
    }
}
