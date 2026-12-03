import org.apache.commons.numbers.core.DD;

public class PublicCaller {
    // Every literal is an exact binary power. Keep the low part separate from the high part.
    static double low(int k) {
        switch (k) {
            case 55: return 0x1p-55;
            case 56: return 0x1p-56;
            case 57: return 0x1p-57;
            case 58: return 0x1p-58;
            case 59: return 0x1p-59;
            case 60: return 0x1p-60;
            case 61: return 0x1p-61;
            case 62: return 0x1p-62;
            default: throw new IllegalArgumentException("exponent outside registration");
        }
    }

    public static boolean conforms(int k) {
        return DD.ofSum(-1.0, low(k)).longValue() == 0L;
    }

    public static String observe(String[] args) {
        if (args[0].equals("integer")) return Long.toString(DD.of(-1.0).longValue());
        boolean mirror = args[0].equals("mirror");
        StringBuilder values = new StringBuilder();
        for (int k = 55; k <= 62; k++) {
            long value = mirror ? DD.ofSum(1.0, -low(k)).longValue() : DD.ofSum(-1.0, low(k)).longValue();
            if (k > 55) values.append(',');
            values.append(k).append('=').append(value);
        }
        return values.toString();
    }

    public static void main(String[] args) {
        System.out.println(conforms(Integer.parseInt(args[0])));
    }
}
