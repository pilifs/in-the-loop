package claims;

public class Flags {
    public static boolean boolIsByte() { Object o = new boolean[1]; return o instanceof byte[]; }
    public static boolean castOk() { Object o = new boolean[1]; byte[] b = (byte[]) o; return b.length == 1; }
    public static boolean boolIsBool() { Object o = new boolean[1]; return o instanceof boolean[]; }
    public static boolean byteIsBool() { Object o = new byte[1]; return o instanceof boolean[]; }
    public static boolean byteIsByte() { Object o = new byte[1]; return o instanceof byte[]; }

    // The conformance corpus' flags: a boolean[] that is cloned and copied. 4 says that it is a boolean[], 8 that it is a byte[].
    static int flags(int n) {
        boolean[] copy = new boolean[] {n > 0, true}.clone();
        boolean[] longer = new boolean[3];
        System.arraycopy(copy, 0, longer, 1, 2);
        Object o = longer;
        return (longer[1] ? 1 : 0) + (longer[2] ? 2 : 0) + (o instanceof boolean[] ? 4 : 0) + (o instanceof byte[] ? 8 : 0);
    }

    // Its twin over a byte[]: the same clone and the same copy, and the two type tests the other way round.
    static int octets(int n) {
        byte[] copy = new byte[] {(byte) (n > 0 ? 1 : 0), 1}.clone();
        byte[] longer = new byte[3];
        System.arraycopy(copy, 0, longer, 1, 2);
        Object o = longer;
        return (longer[1] != 0 ? 1 : 0) + (longer[2] != 0 ? 2 : 0) + (o instanceof boolean[] ? 4 : 0) + (o instanceof byte[] ? 8 : 0);
    }

    public static boolean flagsHold(int n) { return flags(n) == (n > 0 ? 7 : 6); }
    public static boolean octetsHold(int n) { return octets(n) == (n > 0 ? 11 : 10); }
    public static boolean oneClass(int n) { return flags(n) == octets(n); }

    public static boolean slice(int n) {
        if (n < 1 || n > 100000) return true;
        boolean[] flags = new boolean[n];
        java.util.Arrays.fill(flags, true);
        Object copy = java.util.Arrays.copyOfRange(flags, n - 1, n);
        return copy instanceof boolean[] && ((boolean[]) copy)[0];
    }

    public static void main(String[] args) {
        if (boolIsByte() || !boolIsBool() || byteIsBool() || !byteIsByte() || !slice(1) || !slice(100000)) throw new AssertionError();
        for (int n : new int[] {Integer.MIN_VALUE, -1, 0, 1, Integer.MAX_VALUE}) {
            if (!flagsHold(n) || !octetsHold(n) || oneClass(n)) throw new AssertionError("array class at " + n);
        }
        try { castOk(); throw new AssertionError(); } catch (ClassCastException expected) {}
    }
}
