import org.apache.commons.lang3.ArrayUtils;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        if (args[0].equals("payload")) {
            long x=0x7ff8000000000001L, y=0xfff8000000000002L;
            double[] a={Double.longBitsToDouble(x),Double.longBitsToDouble(y)};
            int pos=ArrayUtils.lastIndexOf(a,Double.NaN,Integer.MAX_VALUE);
            return pos+","+(Double.doubleToRawLongBits(a[0])==x && Double.doubleToRawLongBits(a[1])==y);
        }
        int q = Integer.parseInt(args[0]);
        double n = Double.NaN;
        double[] values = q == 2 ? new double[]{9,n,4,n} : new double[]{n,4,n,9};
        if (q == 4) return ArrayUtils.lastIndexOf(values, n, 1, 0d) + "," +
                ArrayUtils.lastIndexOf(new float[]{Float.NaN,4,Float.NaN,9}, Float.NaN, 1);
        int i = ArrayUtils.lastIndexOf(values, q == 3 ? 4d : n, 3);
        return i + "," + (i >= 0 && Double.isNaN(values[i]));
    }
}
