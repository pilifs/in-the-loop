/** Calls whose answer is an exception or a boundary. Recorded on a JVM for lib/tests/recorded_claims.rs. */
public final class Slips {
    interface Left { default int side() { return 1; } }
    // Right acquires a competing default after Both has been compiled.
    static final class Both implements Left, Right {}
    public static int conflict() { return new Both().side(); }

    private Slips() {
    }

    public static int storesAt(int length, int index) {
        int[] cells = new int[length];
        cells[index] = 7;
        return cells.length;
    }

    public static int storesReferenceAt(int length, int index) {
        Object[] cells = new Object[length];
        cells[index] = "";
        return cells.length;
    }

    public static int storesType(int type) {
        Object[] cells = type == 0 ? new String[1] : new Object[1];
        cells[0] = new int[1];
        return cells.length;
    }

    public static int sized(int length) {
        return new int[length].length;
    }

    public static int sizedReferences(int length) {
        return new String[length].length;
    }

    public static int product(int a, int b) {
        return Math.multiplyExact(a, b);
    }

    public static int longProduct(int a, int b) {
        long product = Math.multiplyExact((long) a << 32, (long) b);
        return (int) (product >>> 32);
    }
}

interface Right {}
