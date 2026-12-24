import org.apache.commons.lang3.ArrayUtils;

/** S09's predicates, unchanged: the last NaN at or before the start, with the input bits left as they were. */
public class Study {
    static boolean nan(long v) {
        return (v & 0x7ff0000000000000L) == 0x7ff0000000000000L && (v & 0x000fffffffffffffL) != 0;
    }
    static boolean nan32(int v) {
        return (v & 0x7f800000) == 0x7f800000 && (v & 0x007fffff) != 0;
    }
    // Project signaling encodings to quiet ones. All allowed bit patterns are fixed points.
    static boolean check(int n, int start, long[] raw, boolean tolerance) {
        double[] a = new double[n];
        int expected = -1;
        for (int i=0; i<n; i++) {
            if (nan(raw[i])) {
                raw[i] |= 0x0008000000000000L;
                if (i <= start) expected = i;
            }
            a[i] = Double.longBitsToDouble(raw[i]);
        }
        int got = tolerance ? ArrayUtils.lastIndexOf(a,Double.NaN,start,0d) : ArrayUtils.lastIndexOf(a,Double.NaN,start);
        for (int i=0; i<n; i++) if (Double.doubleToRawLongBits(a[i]) != raw[i]) return false;
        return got == expected;
    }
    public static boolean exact(int n, int start, long a, long b, long c, long d, long e, long f) {
        return check(n,start,new long[]{a,b,c,d,e,f},false);
    }
    public static boolean tolerance(int n, int start, long a, long b, long c, long d, long e, long f) {
        return check(n,start,new long[]{a,b,c,d,e,f},true);
    }
    public static boolean floats(int n, int start, int a, int b, int c, int d, int e, int f) {
        int[] raw = {a,b,c,d,e,f};
        float[] x = new float[n];
        int expected = -1;
        for (int i=0; i<n; i++) {
            if (nan32(raw[i])) {
                raw[i] |= 0x00400000;
                if (i <= start) expected = i;
            }
            x[i] = Float.intBitsToFloat(raw[i]);
        }
        int got = ArrayUtils.lastIndexOf(x,Float.NaN,start);
        for (int i=0; i<n; i++) if (Float.floatToRawIntBits(x[i]) != raw[i]) return false;
        return got == expected;
    }
    public static boolean control(int start) {
        double[] a = {Double.NaN,4,Double.NaN,9};
        return ArrayUtils.lastIndexOf(a,4d,start) == 1 && a[1] == 4 && a[3] == 9 &&
               Double.doubleToRawLongBits(a[0]) == 0x7ff8000000000000L && Double.doubleToRawLongBits(a[2]) == 0x7ff8000000000000L;
    }
    public static boolean wrong(int start) {
        double[] a = {Double.longBitsToDouble(0x7ff8000000000001L),Double.longBitsToDouble(0xfff8000000000002L)};
        return ArrayUtils.lastIndexOf(a,Double.NaN,start) == 0;
    }
}
