import com.google.common.primitives.Ints;
import java.util.Arrays;

public class P20 {
    static int[] word(int n, int bits) {
        int[] result = new int[n];
        for (int i = 0; i < n; i++) result[i] = (bits >>> i) & 1;
        return result;
    }

    static int expected(int[] hay, int[] needle, int from, int end) {
        for (int i = from; i + needle.length <= end; i++)
            if (Arrays.equals(Arrays.copyOfRange(hay, i, i + needle.length), needle)) return i;
        return -1;
    }

    public static void main(String[] args) {
        boolean ranged;
        try { Ints.class.getMethod("indexOf", int[].class, int[].class, int.class, int.class); ranged = true; }
        catch (NoSuchMethodException e) { ranged = false; }
        int legacy = 0, slices = 0, errors = 0, alias = 0;
        for (int n = 0; n <= 4; n++) for (int h = 0; h < 1 << n; h++) {
            int[] hay = word(n, h);
            for (int m = n <= 3 ? -1 : 0; m <= 3; m++) for (int w = 0; w < (m == -1 ? 1 : 1 << m); w++) {
                int[] needle = m == -1 ? hay : word(m, w);
                int[] keepHay = hay.clone(), keepNeedle = needle.clone();
                legacy++;
                if (m == -1) alias++;
                if (Ints.indexOf(hay, needle) != expected(hay, needle, 0, n)) errors++;
                if (ranged) for (int from = 0; from <= n; from++) for (int end = from; end <= n; end++) {
                    slices++;
                    if (Ints.indexOf(hay, needle, from, end) != expected(hay, needle, from, end)) errors++;
                }
                if (!Arrays.equals(hay, keepHay) || !Arrays.equals(needle, keepNeedle)) errors++;
            }
        }
        System.out.println("ranged=" + ranged);
        System.out.println("legacy=" + legacy);
        System.out.println("slices=" + slices);
        System.out.println("aliases=" + alias);
        System.out.println("mismatches=" + errors);
    }
}
