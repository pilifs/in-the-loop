package loops;

/**
 * Made up for lib/tests/loops.rs: a table an ordinary helper fills in a loop of 65 iterations, as Commons Codec's
 * QuotedPrintableCodec marks its printable characters (62 through 126), and a method whose way past the table calls
 * what the checker has no model of (a gap). With every iteration unwound the table says each such character is printable
 * and the call is never reached; with the loop cut at a lower bound the table's cells are any value, and the call is.
 */
public final class Table {
    private static final boolean[] PRINTABLE = new boolean[256];

    private static void fill() {
        for (int i = 62; i <= 126; i++) {
            PRINTABLE[i] = true;
        }
    }

    /** More cells than the checker raises the bound for by itself. */
    private static final boolean[] WIDE = new boolean[4096];

    private static void fillWide() {
        for (int i = 0; i < 1500; i++) {
            WIDE[i] = true;
        }
    }

    private Table() {
    }

    /** The character as it is written: itself where it is printable, else a number only the JDK's code gives. */
    public static int written(int b) {
        fill();
        if (PRINTABLE[b]) {
            return b;
        }
        return Integer.numberOfTrailingZeros(b | 0x100);
    }

    /** The same with nothing of the JDK's on the other way: itself where it is printable, else -1. */
    public static int plain(int b) {
        fill();
        if (PRINTABLE[b]) {
            return b;
        }
        return -1;
    }

    /** As written, with the wide table. */
    public static int writtenWide(int b) {
        fillWide();
        if (WIDE[b]) {
            return b;
        }
        return Integer.numberOfTrailingZeros(b | 0x100);
    }

    /** As plain, with the wide table. */
    public static int plainWide(int b) {
        fillWide();
        if (WIDE[b]) {
            return b;
        }
        return -1;
    }

    /** The cells a loop marks whose end is the caller's: its trip count is no constant. */
    public static int marked(int n) {
        fillWide();
        boolean[] cells = new boolean[4096];
        for (int i = 0; i < n; i++) {
            cells[i] = true;
        }
        if (cells[n - 1]) {
            return n;
        }
        return Integer.numberOfTrailingZeros(n | 0x100);
    }

    private static int input;
    private static int count(int n) {
        int total = 0;
        for (int i = 0; i < n; i++) total++;
        return total;
    }

    static class Known {
        static int total = count(128);
    }

    static class Variable {
        static int total = count(input);
    }

    static class Late {
        static int total;
        static {
            for (int i = 0; i < 100; ++i) {
                if (i == 50 && input == 1) break;
                total++;
            }
        }
    }

    /** A number that every iteration has a part in, as no invariant says it. */
    private static int mixed(int n) {
        int mixed = 1;
        for (int i = 0; i < n; i++) mixed = mixed * 31 + i;
        return mixed;
    }

    static class Long {
        static int total = mixed(1025);
    }

    static class Broken {
        static int total = count(128) / zero();
        static int zero() { return 0; }
    }

    public static int known(int n) { return Known.total; }
    public static int variable(int n) { input = n; return Variable.total; }
    public static int late(int n) { input = n; return Late.total; }
    public static int longLoop(int n) { return Long.total; }
    /** What longLoop gives. */
    static final int LONG = -763575777;
    public static int ordinary(int n) { return count(128); }
    public static boolean failed(int n) {
        try {
            return Broken.total == 0;
        } catch (ExceptionInInitializerError first) {
            try {
                return Broken.total == 0;
            } catch (NoClassDefFoundError second) {
                return true;
            }
        }
    }

    public static boolean name(int n) {
        return java.nio.charset.StandardCharsets.UTF_16.name().equals("UTF-16")
            && java.nio.charset.StandardCharsets.UTF_16 != java.nio.charset.StandardCharsets.UTF_16BE;
    }
    public static int encode(int n) {
        return "ok".getBytes(java.nio.charset.StandardCharsets.UTF_16).length;
    }
    public static int decode(int n) {
        return new String(new byte[]{0, 65}, java.nio.charset.StandardCharsets.UTF_16).length();
    }

    public static class Diagnostic extends Exception {
        public Diagnostic(String fmt, Object... args) { super(String.format(fmt, args)); }
    }
    public static boolean reported(int n) {
        try {
            throw new Diagnostic("Bad 0x%02X at %,d", n & 65535, n);
        } catch (Diagnostic e) {
            return true;
        }
    }
    public static String content(int n) {
        return new Diagnostic("Bad 0x%02X at %,d", n & 255, n).getMessage();
    }
    public static boolean invalid(int n) {
        return new Diagnostic("Bad %s %f", n & 255, n) != null;
    }

    public static int afterLoose(int n) {
        int seen = 0;
        for (int i = 0; i < n; i++) seen++;
        return Known.total + seen;
    }

    public static void main(String[] args) {
        if (longLoop(0) != LONG) throw new AssertionError(longLoop(0));
        if (known(0) != 128 || !failed(0) || !name(0) || ordinary(0) != 128 || afterLoose(5) != 133) throw new AssertionError();
        if (!reported(Integer.MIN_VALUE) || !reported(Integer.MAX_VALUE)) throw new AssertionError();
        try {
            invalid(0);
            throw new AssertionError();
        } catch (java.util.IllegalFormatConversionException expected) { }
        System.out.println(known(0));
    }
}
