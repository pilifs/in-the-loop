import com.fasterxml.jackson.core.io.NumberOutput;

/**
 * The exact text outputInt leaves in a caller's buffer. The digits are read back and weighed, so the oracle holds
 * no division: a decimal text without a leading zero that weighs |n| is the only one there is.
 */
public class Study {
    static final int SIZE = 16;

    static int digits(long m) {
        return m >= 1000000000L ? 10 : m >= 100000000L ? 9 : m >= 10000000L ? 8 : m >= 1000000L ? 7 : m >= 100000L ? 6
             : m >= 10000L ? 5 : m >= 1000L ? 4 : m >= 100L ? 3 : m >= 10L ? 2 : 1;
    }

    static boolean bytesAt(int n, int off) {
        byte[] b = new byte[SIZE];
        for (int i = 0; i < SIZE; i++) b[i] = (byte) (0x80 | i);
        int end = NumberOutput.outputInt(n, b, off);
        long m = n < 0 ? -(long) n : n;
        int start = n < 0 ? off + 1 : off;
        if (end != start + digits(m)) return false;
        if (n < 0 && b[off] != '-') return false;
        long value = 0;
        for (int i = start; i < end; ) {
            int width = (end - i) % 3 == 0 ? 3 : (end - i) % 3;
            int group = 0;
            for (int j = 0; j < width; j++, i++) {
                int d = b[i] - '0';
                if (d < 0 || d > 9) return false;
                group = group * 10 + d;
            }
            value = value * 1000 + group;
        }
        if (value != m) return false;
        for (int i = 0; i < off; i++) if (b[i] != (byte) (0x80 | i)) return false;
        for (int i = end; i < SIZE; i++) if (b[i] != (byte) (0x80 | i)) return false;
        return true;
    }

    static boolean charsAt(int n, int off) {
        char[] b = new char[SIZE];
        for (int i = 0; i < SIZE; i++) b[i] = (char) (0xE000 | i);
        int end = NumberOutput.outputInt(n, b, off);
        long m = n < 0 ? -(long) n : n;
        int start = n < 0 ? off + 1 : off;
        if (end != start + digits(m)) return false;
        if (n < 0 && b[off] != '-') return false;
        long value = 0;
        for (int i = start; i < end; ) {
            int width = (end - i) % 3 == 0 ? 3 : (end - i) % 3;
            int group = 0;
            for (int j = 0; j < width; j++, i++) {
                int d = b[i] - '0';
                if (d < 0 || d > 9) return false;
                group = group * 10 + d;
            }
            value = value * 1000 + group;
        }
        if (value != m) return false;
        for (int i = 0; i < off; i++) if (b[i] != (char) (0xE000 | i)) return false;
        for (int i = end; i < SIZE; i++) if (b[i] != (char) (0xE000 | i)) return false;
        return true;
    }

    /** Offsets 0 to 5 as six disjoint cases, which cover the registered domain. */
    public static boolean bytes(int n, int off) {
        switch (off) {
            case 0: return bytesAt(n, 0);
            case 1: return bytesAt(n, 1);
            case 2: return bytesAt(n, 2);
            case 3: return bytesAt(n, 3);
            case 4: return bytesAt(n, 4);
            default: return bytesAt(n, 5);
        }
    }

    public static boolean chars(int n, int off) {
        switch (off) {
            case 0: return charsAt(n, 0);
            case 1: return charsAt(n, 1);
            case 2: return charsAt(n, 2);
            case 3: return charsAt(n, 3);
            case 4: return charsAt(n, 4);
            default: return charsAt(n, 5);
        }
    }

    /** A checker that ignores the cells after the text would accept this. The JVM never does. */
    public static boolean overwritesTail(int n) {
        byte[] b = new byte[SIZE];
        for (int i = 0; i < SIZE; i++) b[i] = (byte) (0x80 | i);
        int end = NumberOutput.outputInt(n, b, 0);
        return b[end] != (byte) (0x80 | end);
    }
}
