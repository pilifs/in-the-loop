import com.fasterxml.jackson.core.io.NumberOutput;
import java.util.Random;

/** The deployed text against Integer.toString, with every cell of the buffer compared. */
public class Table {
    static int calls, wrong;
    static String first = "-";

    static void check(boolean ok, String at) {
        calls++;
        if (!ok && wrong++ == 0) first = at;
    }

    static void report(String name) {
        System.out.println(name + " " + calls + " " + wrong + " " + first);
        calls = wrong = 0;
        first = "-";
    }

    static boolean same(int n, int off, boolean bytes) {
        String text = Integer.toString(n);
        byte[] b = new byte[16];
        char[] c = new char[16];
        for (int i = 0; i < 16; i++) { b[i] = (byte) (0x80 | i); c[i] = (char) (0xE000 | i); }
        int end = bytes ? NumberOutput.outputInt(n, b, off) : NumberOutput.outputInt(n, c, off);
        if (end != off + text.length()) return false;
        for (int i = 0; i < 16; i++) {
            boolean inside = i >= off && i < end;
            if (bytes ? b[i] != (inside ? (byte) text.charAt(i - off) : (byte) (0x80 | i))
                      : c[i] != (inside ? text.charAt(i - off) : (char) (0xE000 | i))) return false;
        }
        return true;
    }

    public static void main(String[] args) {
        int[] values = new int[60000];
        int n = 0;
        values[n++] = 0;
        values[n++] = Integer.MIN_VALUE;
        values[n++] = Integer.MIN_VALUE + 1;
        values[n++] = Integer.MAX_VALUE;
        for (long p = 1; p <= Integer.MAX_VALUE; p *= 10) {
            for (long d = -2; d <= 2; d++) { values[n++] = (int) (p + d); values[n++] = (int) -(p + d); }
        }
        for (int k = 1; k <= 1000; k++) { values[n++] = k * 1000 - 1; values[n++] = k * 1000; values[n++] = -k * 1000; }
        Random random = new Random(1203);
        while (n < values.length) values[n++] = random.nextInt() >> random.nextInt(31);
        for (int v : values) for (int off = 0; off < 6; off++) check(same(v, off, true), v + "@" + off);
        report("bytes");
        for (int v : values) for (int off = 0; off < 6; off++) check(same(v, off, false), v + "@" + off);
        report("chars");
    }
}
