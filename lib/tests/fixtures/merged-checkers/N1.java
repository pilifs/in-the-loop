public class N1 {
    static final long D = 86400000L;
    // the question "can t be -1" asked at different places of the same three divisions
    public static int n1(long t) { if (Long.bitCount(t) == 64) return 1; long day = Math.floorDiv(t, D); long q = Math.floorMod(day, 146097L) / 1460; return (int) (q - q); }
    public static int n2(long t) { long day = Math.floorDiv(t, D); if (Long.bitCount(t) == 64) return 1; long q = Math.floorMod(day, 146097L) / 1460; return (int) (q - q); }
    public static int n3(long t) { long day = Math.floorDiv(t, D); long r = Math.floorMod(day, 146097L); if (Long.bitCount(t) == 64) return 1; long q = r / 1460; return (int) (q - q); }
    public static int n4(long t) { long day = Math.floorDiv(t, D); long r = Math.floorMod(day, 146097L); long q = r / 1460; if (Long.bitCount(t) == 64) return 1; return (int) (q - q); }
    // the plainest claim about it: the quotient is never negative, the remainder is below 146097
    public static long n5(long t) { long day = Math.floorDiv(t, D); long r = Math.floorMod(day, 146097L); return r / 1460; }
    // and a wrong one: it is never 5
    public static long n6(long t) { long day = Math.floorDiv(t, D); long r = Math.floorMod(day, 146097L); return r / 1460; }
    public static long n7(long s) { long day = Math.floorDiv(s, 86400L); long r = Math.floorMod(day, 146097L); return r / 1460; }
    public static long n8(long t) { long day = Math.floorDiv(t, D); long r = Math.floorMod(day, 146097L); return r / 1461; }
    public static long n9(long day) { long r = Math.floorMod(day, 146097L); return r / 1460; }
    public static long n10(long t) { long day = t / D; long r = day % 146097L; return r / 1460; }
    public static void main(String[] a) { System.out.println(n1(-1) + " " + n2(-1) + " " + n3(-1) + " " + n4(-1) + " " + n5(5 * 1460 * D)); }
}
