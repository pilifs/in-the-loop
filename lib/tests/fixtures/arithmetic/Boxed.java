import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

/** Which boxes are one object, and what can tell one from another. */
public final class Boxed {
    static boolean longs(long x, long y) { Long a = x, b = y; return (a == b) == (x == y && x >= -128 && x <= 127); }
    static boolean shorts(short x, short y) { Short a = x, b = y; return (a == b) == (x == y && x >= -128 && x <= 127); }
    static boolean bytes(byte x, byte y) { Byte a = x, b = y; return (a == b) == (x == y); }
    static boolean chars(char x, char y) { Character a = x, b = y; return (a == b) == (x == y && x <= 127); }
    static boolean ints(int x, int y) { Integer a = x, b = y; return (a == b) == (x == y && x >= -128 && x <= 127); }
    /** Wrong for one number each. */
    static boolean longsTo128(long x, long y) { Long a = x, b = y; return (a == b) == (x == y && x >= -128 && x <= 128); }
    static boolean shortsFrom129(short x, short y) { Short a = x, b = y; return (a == b) == (x == y && x >= -129 && x <= 127); }
    static boolean charsTo128(char x, char y) { Character a = x, b = y; return (a == b) == (x == y && x <= 128); }

    /** Constants are boxed before and after a number that can be any. */
    static boolean before(long x) {
        Long five = 5L, large = 500L, a = x, again = 5L, larger = 500L;
        return five == again && large != larger && (a == five) == (x == 5) && a != large && a != larger;
    }
    /** One box is made on either of two paths, and then another. */
    static boolean paths(long x, long y, boolean first) {
        Long a;
        if (first) { a = x; } else { a = y; }
        Long b = x;
        boolean same = first || x == y;
        return a.equals(b) == same && a.hashCode() == Long.hashCode(first ? x : y) && (a == b) == (same && x >= -128 && x <= 127);
    }
    /** A box is told from another by who holds one. */
    static final class Holder {
        final Object held;
        Holder(Object held) { this.held = held; }
        @Override public boolean equals(Object o) { return o == held; }
        @Override public int hashCode() { return 0; }
    }
    static boolean held(long x) { Long a = x, b = x; return Objects.equals(new Holder(a), b) == (a == b); }
    static boolean heldAlone(long x) { Long a = x, b = x; return new Holder(a).equals(b) == (a == b); }
    /** One of two boxes that are of different classes. */
    static boolean either(int x, short y, int i) { Object[] both = {x, y}; return both[i & 1].equals(x) == ((i & 1) == 0) && both[i & 1].hashCode() == ((i & 1) == 0 ? x : y); }
    /** Boxes of two classes are never equal, and a hash is that of the number. */
    static boolean mixed(long x, int y) {
        Object a = x, b = y, c = x;
        return !a.equals(b) && !b.equals(a) && !Objects.equals(a, b) && Objects.equals(a, c) && Objects.hashCode(c) == Long.hashCode(x) && !Objects.equals(c, null) && !a.equals(null);
    }
    static boolean keys(long x, long y) {
        Map<Long, Integer> m = new HashMap<>();
        m.put(x, 1);
        m.put(y, 2);
        return m.get(x) == (x == y ? 2 : 1) && m.size() == (x == y ? 1 : 2);
    }

    static void check(boolean claim, String name, long x, long y) {
        if (!claim) throw new AssertionError(name + " " + x + " " + y);
    }

    public static void main(String[] args) {
        long[] some = {0, 1, 5, 126, 127, 128, 129, 500, 65535, -1, -127, -128, -129, -130, 1L << 32, Long.MIN_VALUE, Long.MAX_VALUE};
        for (long x : some) for (long y : some) {
            check(longs(x, y) && ints((int) x, (int) y) && shorts((short) x, (short) y) && bytes((byte) x, (byte) y) && chars((char) x, (char) y), "one object", x, y);
            check(longsTo128(x, y) == (x != 128 || y != 128) && shortsFrom129((short) x, (short) y) == ((short) x != -129 || (short) y != -129), "off by one", x, y);
            check(charsTo128((char) x, (char) y) == ((char) x != 128 || (char) y != 128), "off by one", x, y);
            check(before(x) && paths(x, y, true) && paths(x, y, false) && held(x) && heldAlone(x) && either((int) x, (short) y, 0) && either((int) x, (short) y, 1) && mixed(x, (int) y) && keys(x, y), "boxes", x, y);
        }
    }
}
