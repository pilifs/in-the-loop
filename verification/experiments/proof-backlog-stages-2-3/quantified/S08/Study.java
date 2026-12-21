import org.apache.commons.lang3.math.NumberUtils;

public class Study {
    static int length(int code) { return code < 4 ? 1 : code < 20 ? 2 : 3; }
    static int digit(int code, int i) {
        int base = code < 4 ? 0 : code < 20 ? 4 : 20;
        return ((code-base) >> (2*i)) & 3;
    }
    static int extreme(int code, boolean max) {
        int rank = digit(code,0);
        for (int i=1; i<length(code); i++) {
            int next = digit(code,i);
            if (max ? next > rank : next < rank) rank = next;
        }
        return rank;
    }
    static double value(int i) { return i == 0 ? -1d : i == 1 ? -0d : i == 2 ? +0d : 1d; }
    static long doubles(int code, boolean max) {
        double[] x = new double[length(code)];
        for (int i=0; i<x.length; i++) x[i] = value(digit(code,i));
        return Double.doubleToRawLongBits(max ? NumberUtils.max(x) : NumberUtils.min(x));
    }
    static int floats(int code, boolean max) {
        float[] x = new float[length(code)];
        for (int i=0; i<x.length; i++) x[i] = (float)value(digit(code,i));
        return Float.floatToRawIntBits(max ? NumberUtils.max(x) : NumberUtils.min(x));
    }
    public static boolean maxD(int code) { return doubles(code,true) == Double.doubleToRawLongBits(value(extreme(code,true))); }
    public static boolean minD(int code) { return doubles(code,false) == Double.doubleToRawLongBits(value(extreme(code,false))); }
    public static boolean maxF(int code) { return floats(code,true) == Float.floatToRawIntBits((float)value(extreme(code,true))); }
    public static boolean minF(int code) { return floats(code,false) == Float.floatToRawIntBits((float)value(extreme(code,false))); }
    public static boolean control(int code) { return maxD(code) && minD(code) && maxF(code) && minF(code); }
    public static boolean wrong(int code) { return doubles(code,true) == Double.doubleToRawLongBits(value(digit(code,0))); }
}
