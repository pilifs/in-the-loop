package claims;

import java.util.Arrays;

/** Small observations that a replay must either reproduce or leave to the JVM. */
public class ReplayChecks {
    public static boolean range() {
        return Arrays.equals(new int[]{0, 1}, 1, 2, new int[]{1}, 0, 1);
    }

    static final class ByLength implements java.util.Comparator<String> {
        public int compare(String left, String right) { return left.length() - right.length(); }
    }

    public static boolean comparator() {
        return Arrays.equals(new String[]{"a"}, new String[]{"A"}, new ByLength());
    }

    public static boolean copiedClass() {
        Object[] result = Arrays.copyOf(new String[]{"a"}, 1, Object[].class);
        return result.getClass() == Object[].class;
    }

    public static boolean slicedClass() {
        Object[] result = Arrays.copyOfRange(new String[]{"a"}, 0, 1, Object[].class);
        return result.getClass() == Object[].class;
    }

    public static boolean signedZeros() {
        return !Arrays.equals(new float[]{0f}, new float[]{-0f})
                && !Arrays.equals(new double[]{0d}, new double[]{-0d});
    }

    public static boolean nanPayloads() {
        float[] f = {Float.intBitsToFloat(0x7fc00001)};
        double[] d = {Double.longBitsToDouble(0x7ff8000000000001L)};
        float[] f0 = {Float.NaN};
        double[] d0 = {Double.NaN};
        return Arrays.equals(f, f0) && Arrays.equals(d, d0)
                && Arrays.hashCode(f) == Arrays.hashCode(f0) && Arrays.hashCode(d) == Arrays.hashCode(d0);
    }

    public static boolean flagHashes() {
        return Arrays.hashCode(new boolean[]{true, false}) == 31 * (31 + 1231) + 1237
                && Arrays.hashCode(new byte[]{1, 0}) == 31 * (31 + 1);
    }

    public static boolean boxed() {
        for (double d : new double[]{0x1p32, -0x1p32, 0x1p31, 37.5, Double.NaN, Double.POSITIVE_INFINITY}) {
            Double x = d;
            Float y = (float)d;
            if (x.intValue() != (int)d || x.byteValue() != (byte)d || x.shortValue() != (short)d
                    || y.intValue() != (int)(float)d || y.byteValue() != (byte)(float)d
                    || y.shortValue() != (short)(float)d) return false;
        }
        return true;
    }

    public static void main(String[] args) {
        if (!boxed()) throw new AssertionError();
        if (!flagHashes()) throw new AssertionError();
        if (!signedZeros() || !nanPayloads()) throw new AssertionError();
        if (!range() || !comparator() || !copiedClass() || !slicedClass()) throw new AssertionError();
    }
}
