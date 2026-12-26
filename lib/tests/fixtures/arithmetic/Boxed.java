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
    static boolean intsTo128(int x, int y) { Integer a = x, b = y; return (a == b) == (x == y && x >= -128 && x <= 128); }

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

    interface OfInt { Object of(int n); }
    interface OfLong { Object of(long n); }
    interface OfShort { Object of(short n); }
    interface OfByte { Object of(byte n); }
    interface OfChar { Comparable<?> of(char c); }
    interface OfBoolean { Object of(boolean b); }
    interface Next { Long of(long n); }
    interface Odd { Boolean of(int n); }
    static Object itself(Object o) { return o; }
    static Comparable<?> letter(Character c) { return c; }
    static long next(long n) { return n + 1; }
    static boolean odd(int n) { return (n & 1) != 0; }
    /** A method reference boxes what it is given, and what its method returns, as `valueOf` does. */
    static boolean referred(int x, long y, char c, boolean b) {
        OfInt ofInt = Boxed::itself;
        OfLong ofLong = Boxed::itself;
        OfShort ofShort = Boxed::itself;
        OfByte ofByte = Boxed::itself;
        OfChar ofChar = Boxed::letter;
        OfBoolean ofBoolean = Boxed::itself;
        Next next = Boxed::next;
        Odd odd = Boxed::odd;
        return ofInt.of(x).equals(x) && ofInt.of(x) != ofLong.of(x) && (ofInt.of(x) == ofInt.of(x) || x < -128 || x > 127)
            && ofLong.of(y).equals(y) && (ofLong.of(y) == ofLong.of(y)) == (y >= -128 && y <= 127) && ofChar.of(c).equals(c)
            && ofBoolean.of(b) == Boolean.valueOf(b) && next.of(y).equals(y + 1) && (next.of(y) == ofLong.of(y + 1)) == (y >= -129 && y < 127)
            && ofShort.of((short) x).equals((short) x) && !ofShort.of((short) x).equals(x) && ofByte.of((byte) x) == (Object) Byte.valueOf((byte) x)
            && odd.of(x) == ((x & 1) != 0);
    }
    /** Here the box goes to a method of the JDK. */
    static boolean referredToAMap(long y) { Map<Object, Long> m = new HashMap<>(); m.put(5L, 5L); OfLong of = m::get; return (of.of(y) != null) == (y == 5); }
    /** Wrong for the first number that has a new box every time. */
    static boolean referredTwice(long y) { OfLong of = Boxed::itself; return y < 0 || of.of(y) == of.of(y); }

    static void check(boolean claim, String name, long x, long y) {
        if (!claim) throw new AssertionError(name + " " + x + " " + y);
    }

    public static void main(String[] args) {
        long[] some = {0, 1, 5, 126, 127, 128, 129, 500, 65535, -1, -127, -128, -129, -130, 1L << 32, Long.MIN_VALUE, Long.MAX_VALUE};
        for (long x : some) for (long y : some) {
            check(referred((int) x, y, (char) x, y > 0) && referredTwice(x) == (x < 128) && referredToAMap(x), "a method reference", x, y);
            check(longs(x, y) && ints((int) x, (int) y) && shorts((short) x, (short) y) && bytes((byte) x, (byte) y) && chars((char) x, (char) y), "one object", x, y);
            check(longsTo128(x, y) == (x != 128 || y != 128) && shortsFrom129((short) x, (short) y) == ((short) x != -129 || (short) y != -129), "off by one", x, y);
            check(charsTo128((char) x, (char) y) == ((char) x != 128 || (char) y != 128) && intsTo128((int) x, (int) y) == ((int) x != 128 || (int) y != 128), "off by one", x, y);
            check(before(x) && paths(x, y, true) && paths(x, y, false) && held(x) && heldAlone(x) && either((int) x, (short) y, 0) && either((int) x, (short) y, 1) && mixed(x, (int) y) && keys(x, y), "boxes", x, y);
        }
    }
}
