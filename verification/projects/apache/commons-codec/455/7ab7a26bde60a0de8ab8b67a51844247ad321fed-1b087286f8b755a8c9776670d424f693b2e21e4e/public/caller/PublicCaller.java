import java.util.Arrays;
import org.apache.commons.codec.net.QuotedPrintableCodec;

public class PublicCaller {
    private static byte hex(int value) {
        return (byte) (value < 10 ? '0' + value : 'A' + value - 10);
    }

    // Independent byte specification for inputs too short to contain a soft break.
    static byte[] expected(byte[] input) {
        byte[] bytes = new byte[3 * input.length];
        int size = 0;
        for (int i = 0; i < input.length; i++) {
            int v = input[i] & 255;
            boolean space = v == 9 || v == 32;
            if ((space && i + 1 < input.length) || (v >= 33 && v <= 126 && v != '=')) {
                bytes[size++] = (byte) v;
            } else {
                bytes[size++] = '=';
                bytes[size++] = hex(v >>> 4);
                bytes[size++] = hex(v & 15);
            }
        }
        return Arrays.copyOf(bytes, size);
    }

    static byte[] input(int index) {
        if (index == 0) return new byte[0];
        if (index <= 256) return new byte[]{(byte) (index - 1)};
        int pair = index - 257;
        return new byte[]{(byte) (pair >>> 8), (byte) pair};
    }

    public static boolean conforms(int index) {
        byte[] value = input(index);
        return Arrays.equals(expected(value), QuotedPrintableCodec.encodeQuotedPrintable(null, value, true));
    }

    public static String observe(String[] args) {
        if (args[0].equals("uniform")) {
            int matched = 0;
            int first = -1;
            for (int i = 0; i < 65793; i++) {
                if (conforms(i)) matched++;
                else if (first == -1) first = i;
            }
            return "tried=65793|matched=" + matched + "|firstMismatch=" + first;
        }
        if (args[0].equals("empty"))
            return Arrays.toString(QuotedPrintableCodec.encodeQuotedPrintable(null, new byte[0], true));
        byte[] lenient = QuotedPrintableCodec.encodeQuotedPrintable(null, new byte[]{'a', ' '}, false);
        byte[] three = QuotedPrintableCodec.encodeQuotedPrintable(null, new byte[]{'a','b','c'}, true);
        return Arrays.toString(lenient) + "|" + Arrays.toString(three);
    }

    public static void main(String[] args) {
        System.out.println(conforms(Integer.parseInt(args[0])));
    }
}
