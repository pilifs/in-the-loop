import org.apache.commons.lang3.ArrayUtils;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        double n = Double.NaN;
        double[] values = q == 2 ? new double[]{9,n,4,n} : new double[]{n,4,n,9};
        if (q == 4) return ArrayUtils.lastIndexOf(values, n, 1, 0d) + "," +
                ArrayUtils.lastIndexOf(new float[]{Float.NaN,4,Float.NaN,9}, Float.NaN, 1);
        int i = ArrayUtils.lastIndexOf(values, q == 3 ? 4d : n, 3);
        return i + "," + (i >= 0 && Double.isNaN(values[i]));
    }
}
