import java.util.Arrays;
import org.apache.commons.lang3.ArrayUtils;

public class P15 {
    static int[] word(int length, int mask) {
        int[] result = new int[length];
        for (int i = 0; i < length; i++) result[i] = (mask >>> i) & 1;
        return result;
    }

    static boolean correct(int[] left, int[] right) {
        int[] l = left.clone(), r = right.clone();
        int[] out = ArrayUtils.concat(left, right);
        if (out.length != l.length + r.length || out == left || out == right) return false;
        for (int i = 0; i < out.length; i++) {
            if (out[i] != (i < l.length ? l[i] : r[i-l.length])) return false;
        }
        return Arrays.equals(l, left) && Arrays.equals(r, right);
    }

    public static void main(String[] args) throws Exception {
        try { ArrayUtils.class.getDeclaredMethod("concat", int[][].class); }
        catch (NoSuchMethodException missing) {
            System.out.println("concat=absent");
            System.out.println("legacy=" + Arrays.toString(ArrayUtils.addAll(new int[]{1}, 2)));
            return;
        }
        int count = 0, mismatches = 0;
        for (int l = 0; l <= 3; l++) for (int m = 0; m < 1 << l; m++) {
            int[] left = word(l, m);
            count++;
            if (!correct(left, left)) mismatches++;
            for (int r = 0; r <= 3; r++) for (int n = 0; n < 1 << r; n++) {
                count++;
                if (!correct(left, word(r, n))) mismatches++;
            }
        }
        System.out.println("concat=present");
        System.out.println("histories=" + count);
        System.out.println("mismatches=" + mismatches);
        System.out.println("legacy=" + Arrays.toString(ArrayUtils.addAll(new int[]{1}, 2)));
    }
}
