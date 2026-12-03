package loops;

/**
 * Made up for lib/tests/loops.rs: a table a static initializer fills in a loop of 65 iterations, as Commons Codec's
 * QuotedPrintableCodec marks its printable characters (62 through 126), and a method whose way past the table calls
 * what the checker has no model of (a gap). With every iteration unwound the table says each such character is printable
 * and the call is never reached; with the loop cut at a lower bound the table's cells are any value, and the call is.
 */
public final class Table {
    private static final boolean[] PRINTABLE = new boolean[256];

    static {
        for (int i = 62; i <= 126; i++) {
            PRINTABLE[i] = true;
        }
    }

    private Table() {
    }

    /** The character as it is written: itself where it is printable, else a number only the JDK's code gives. */
    public static int written(int b) {
        if (PRINTABLE[b]) {
            return b;
        }
        return Integer.numberOfTrailingZeros(b | 0x100);
    }

    /** The same with nothing of the JDK's on the other way: itself where it is printable, else -1. */
    public static int plain(int b) {
        if (PRINTABLE[b]) {
            return b;
        }
        return -1;
    }

    /** The cells a loop marks whose end is the caller's: its trip count is no constant. */
    public static int marked(int n) {
        boolean[] cells = new boolean[256];
        for (int i = 0; i < n; i++) {
            cells[i] = true;
        }
        if (cells[n - 1]) {
            return n;
        }
        return Integer.numberOfTrailingZeros(n | 0x100);
    }
}
