import java.util.ArrayList;
import java.util.Collection;
import java.util.ConcurrentModificationException;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

/** Sets and maps of six kinds under a few dozen steps each, whose order, size and answers go into one number. */
public final class Orders {
    /** Three hashes for all, so that keys collide. */
    static final class Key implements Comparable<Key> {
        final int n;
        Key(int n) { this.n = n; }
        @Override public boolean equals(Object o) { return o instanceof Key && ((Key) o).n == n; }
        @Override public int hashCode() { return n % 3; }
        @Override public int compareTo(Key other) { return Integer.compare(other.n, n); }
    }
    /** Equal to every other with the same number, which its hash does not say. */
    static final class Loose implements Comparable<Loose> {
        final int n, own;
        Loose(int n, int own) { this.n = n; this.own = own; }
        @Override public boolean equals(Object o) { return o instanceof Loose && ((Loose) o).n == n; }
        @Override public int hashCode() { return own * 7; }
        @Override public int compareTo(Loose other) { return Integer.compare(n, other.n); }
    }

    static int next(int[] state) { return (state[0] = state[0] * 1103515245 + 12345) >>> 16 & 0x7fff; }

    static Object key(int kind, int n, int[] state) {
        switch (kind) {
            case 0: return n;
            case 1: return "k" + n;
            case 2: return new Key(n);
            case 3: return n * 4294967311L - 40;
            case 4: return (char) ('a' + n);
            case 5: return new Loose(n, state[1]++ % 50);
            default: return n % 2 == 0 ? n * 65537 : -n;
        }
    }

    static int number(Object o) {
        if (o == null) return 5;
        if (o instanceof Key) return ((Key) o).n;
        if (o instanceof Loose) return ((Loose) o).n * 3 + 1;
        return o.hashCode();
    }

    static int sets(int kind, int of, int seed) {
        int[] state = {seed, 0};
        int first = next(state) % 40;
        Set<Object> set = of == 0 ? next(state) % 2 == 0 ? new HashSet<>() : new HashSet<>(first) : of == 1 ? new LinkedHashSet<>() : new TreeSet<>(), other = new HashSet<>();
        int range = 3 + next(state) % 30, sum = 17;
        for (int i = 0; i < 45; i++) {
            Object key = key(kind, next(state) % range, state);
            switch (next(state) % 9) {
                case 0: sum = 31 * sum + (set.remove(key) ? 1 : 2); break;
                case 1: sum = 31 * sum + (set.contains(key) ? 3 : 4); break;
                case 2: other.add(key); break;
                case 3: if (i % 5 == 0) set.addAll(other); break;
                case 4:
                    for (Iterator<Object> all = set.iterator(); all.hasNext(); ) if (number(all.next()) % 7 == 0) { all.remove(); break; }
                    break;
                case 5:
                    if (of != 2 && i > 30) try { for (Object one : set) if (number(one) % 5 == 0) set.add(key(kind, range + i, state)); } catch (ConcurrentModificationException e) { sum = 31 * sum + 11; }
                    break;
                default: sum = 31 * sum + (set.add(key) ? 5 : 6);
            }
            sum = 31 * sum + set.size();
        }
        for (Object one : set) sum = 31 * sum + number(one);
        if (of != 2) { set.add(null); for (Object one : set) sum = 31 * sum + number(one); set.remove(null); }
        List<Object> listed = new ArrayList<>(set);
        for (Object one : listed) sum = 31 * sum + number(one);
        Set<Object> copy = new HashSet<>(set);
        sum = 31 * sum + (copy.equals(set) ? 1 : 0) + (kind == 5 ? 0 : copy.hashCode());
        for (Object one : copy) sum = 31 * sum + number(one);
        set.retainAll(other);
        for (Object one : set) sum = 31 * sum + number(one);
        set.clear();
        return 31 * sum + (set.isEmpty() ? 1 : 0) + (kind < 2 ? copy.toString().hashCode() : 0);
    }

    static int maps(int kind, int of, int seed) {
        int[] state = {seed, 0};
        Map<Object, Integer> map = of == 0 ? new HashMap<>() : of == 1 ? new LinkedHashMap<>() : new TreeMap<>(), other = new HashMap<>();
        int range = 3 + next(state) % 30, sum = 17;
        for (int i = 0; i < 45; i++) {
            Object key = key(kind, next(state) % range, state);
            Integer old = null;
            switch (next(state) % 10) {
                case 0: old = map.remove(key); break;
                case 1: old = map.get(key); break;
                case 2: old = map.getOrDefault(key, 77); break;
                case 3: old = map.putIfAbsent(key, i); break;
                case 4: old = map.merge(key, i, Integer::sum); break;
                case 5: old = map.computeIfAbsent(key, k -> number(k) + 1); break;
                case 6: sum = 31 * sum + (map.containsKey(key) ? 1 : 2) + (map.containsValue(i - 3) ? 4 : 0); break;
                case 7: other.put(key, i); if (i % 4 == 0) map.putAll(other); break;
                default: old = map.put(key, i);
            }
            sum = 31 * sum + (old == null ? -1 : old) + map.size();
        }
        sum = 31 * sum + read(map);
        for (Map.Entry<Object, Integer> e : map.entrySet()) if (e.getValue() % 3 == 0) e.setValue(e.getValue() + 1);
        map.keySet().remove(key(kind, 2, state));
        Map<Object, Integer> copy = new LinkedHashMap<>(map);
        sum = 31 * sum + read(copy) + (copy.equals(map) ? 1 : 0) + (map.equals(copy) ? 2 : 0);
        copy = new HashMap<>(map);
        return 31 * sum + read(copy) + (kind < 2 ? copy.toString().hashCode() + map.hashCode() : 0);
    }

    static int read(Map<Object, Integer> map) {
        int sum = 3;
        for (Object key : map.keySet()) sum = 31 * sum + number(key);
        for (int value : map.values()) sum = 31 * sum + value;
        for (Map.Entry<Object, Integer> e : map.entrySet()) sum = 31 * sum + number(e.getKey()) * 7 + e.getValue();
        return sum;
    }

    static int all(int kind, int of, int seed) { return 31 * sets(kind, of, seed) + maps(kind, of, seed); }

    public static void main(String[] args) {
        for (int kind = 0; kind < 7; kind++) for (int of = 0; of < 3; of++) for (int seed = 1; seed <= Integer.parseInt(args[0]); seed++)
            System.out.println(kind + " " + of + " " + seed + " " + sets(kind, of, seed) + " " + maps(kind, of, seed));
    }
}
