import org.apache.commons.lang3.math.NumberUtils;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        if (q == 4) {
            float[] values = {-0.0f, +0.0f};
            return (1.0f / NumberUtils.max(values)) + "," + (1.0f / NumberUtils.min(values));
        }
        double[] values = q == 1 ? new double[]{-0d, +0d} : q == 2 ? new double[]{+0d, -0d} : new double[]{-1d, 1d};
        return Long.toHexString(Double.doubleToRawLongBits(NumberUtils.max(values))) + "," +
               Long.toHexString(Double.doubleToRawLongBits(NumberUtils.min(values)));
    }
}
