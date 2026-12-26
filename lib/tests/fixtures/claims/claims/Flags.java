package claims;

public class Flags {
    public static boolean boolIsByte() { Object o = new boolean[1]; return o instanceof byte[]; }
    public static boolean castOk() { Object o = new boolean[1]; byte[] b = (byte[]) o; return b.length == 1; }
    public static boolean boolIsBool() { Object o = new boolean[1]; return o instanceof boolean[]; }
    public static boolean byteIsBool() { Object o = new byte[1]; return o instanceof boolean[]; }

    public static boolean slice(int n) {
        if (n < 1 || n > 100000) return true;
        boolean[] flags = new boolean[n];
        java.util.Arrays.fill(flags, true);
        Object copy = java.util.Arrays.copyOfRange(flags, n - 1, n);
        return copy instanceof boolean[] && ((boolean[]) copy)[0];
    }

    public static void main(String[] args) {
        if (boolIsByte() || !boolIsBool() || byteIsBool() || !slice(1) || !slice(100000)) throw new AssertionError();
        try { castOk(); throw new AssertionError(); } catch (ClassCastException expected) {}
    }
}
