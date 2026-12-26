package claims;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.CharBuffer;

/**
 * What a library asks of the JVM it runs on: its memory, its byte order, whether assertions are on. A claim holds for any
 * of them. Beside them, a buffer of characters and the comparison of two texts whatever their case.
 */
public final class Platform {
    public static boolean figures() {
        Runtime jvm = Runtime.getRuntime();
        return jvm == Runtime.getRuntime() && jvm.totalMemory() >= 0 && jvm.maxMemory() >= 0 && jvm.freeMemory() >= 0;
    }

    public static int mem(int x) {
        return Runtime.getRuntime().maxMemory() >= 2097152L ? 1 : 0;
    }

    /** A library's guard before it allocates: every JVM that starts grants a small request. */
    public static boolean modest(int bytes) {
        long asked = Math.min(Math.max(bytes, 0), 1 << 16);
        return asked <= Runtime.getRuntime().totalMemory() && asked <= Runtime.getRuntime().maxMemory();
    }

    /** One byte more is not taken for granted, in total or at most, and none may be free. */
    public static boolean more() {
        return Runtime.getRuntime().totalMemory() > 1 << 16;
    }

    public static boolean most() {
        return Runtime.getRuntime().maxMemory() > 1 << 16;
    }

    public static boolean free() {
        return Runtime.getRuntime().freeMemory() > 0;
    }

    /** A collector need not make all the configured memory available. */
    public static boolean granted(int bytes) {
        Runtime jvm = Runtime.getRuntime();
        long asked = Math.min(Math.max(bytes, 0), 1 << 20);
        return asked <= jvm.totalMemory() && 2 * asked <= jvm.maxMemory() && jvm.freeMemory() >= 0 && jvm == Runtime.getRuntime();
    }

    /** Not for every JVM. */
    public static boolean small() {
        return Runtime.getRuntime().totalMemory() < 1L << 40;
    }

    /** Two readings are two numbers. */
    public static boolean settled() {
        return Runtime.getRuntime().freeMemory() == Runtime.getRuntime().freeMemory();
    }

    /** A buffer keeps the order it is given, whichever the machine has: the machine's is never looked at. */
    public static boolean kept(byte value) {
        ByteBuffer big = ByteBuffer.allocate(2).put(value);
        ByteBuffer little = ByteBuffer.allocate(2).order(ByteOrder.LITTLE_ENDIAN).put(value);
        return big.order() == ByteOrder.BIG_ENDIAN && little.order() == ByteOrder.LITTLE_ENDIAN && big.get(0) == value && little.get(0) == value;
    }

    /** The machine has one of two orders. */
    public static boolean either() {
        ByteOrder own = ByteOrder.nativeOrder();
        return own == ByteOrder.BIG_ENDIAN || own == ByteOrder.LITTLE_ENDIAN;
    }

    /** Not on every machine. */
    public static boolean little() {
        return ByteOrder.nativeOrder() == ByteOrder.LITTLE_ENDIAN;
    }

    static final class Asserting {
        static int halved(int n) {
            assert n % 2 == 0;
            return n / 2;
        }
    }

    /** An assertion that holds is no matter of the setting. */
    public static boolean asserted(int n) {
        return Asserting.halved(n * 2) * 2 == n * 2;
    }

    /** One that does not hold is noticed by some JVMs. */
    public static boolean unnoticed() {
        return Asserting.halved(3) == 1;
    }

    public static boolean chars(char first, char second) {
        CharBuffer buffer = CharBuffer.allocate(4);
        buffer.put('<').put(first).put(second).flip();
        buffer.get();
        return buffer.length() == 2 && buffer.charAt(1) == second && !buffer.isEmpty() && buffer.toString().equals("" + first + second);
    }

    /** One letter in two cases among the first 256 units, by the bit of its case. */
    static boolean letters(int a, int b) {
        int lower = a | 32;
        return a == b || (a ^ b) == 32 && (lower >= 'a' && lower <= 'z' || lower >= 0xE0 && lower <= 0xFE && lower != 0xF7);
    }

    public static boolean ignoresCase(byte a, byte b) {
        String one = "x" + (char) (a & 255), other = "X" + (char) (b & 255);
        return one.equalsIgnoreCase(other) == letters(a & 255, b & 255) && !one.equalsIgnoreCase("x") && !one.equalsIgnoreCase(null);
    }

    /** The Kelvin sign is a k. */
    public static boolean ascii(char c) {
        return !String.valueOf(c).equalsIgnoreCase("k") || c < 128;
    }

    public static void main(String[] args) {
        if (!modest(Integer.MAX_VALUE) || !modest(-1)) throw new AssertionError();
        if (args.length != 0) {
            System.out.println(mem(0));
            return;
        }
        if (!figures()) throw new AssertionError();
        for (int a = -128; a < 128; a++) for (int b = -128; b < 128; b++) if (!ignoresCase((byte) a, (byte) b)) throw new AssertionError(a + " " + b);
        for (int v : new int[] {0, 1, -1, 256, Short.MAX_VALUE, Short.MIN_VALUE, 1 << 20, Integer.MAX_VALUE, Integer.MIN_VALUE})
            if (!kept((byte) v) || !chars((char) v, 'z') || !asserted(v)) throw new AssertionError(v);
        if (!either() || ascii('\u212A') || !ascii('K')) throw new AssertionError();
    }
}
