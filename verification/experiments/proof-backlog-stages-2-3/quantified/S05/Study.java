import com.google.common.primitives.Ints;
import java.util.Arrays;

public class Study {
    static boolean rotate(int length, int lo, int hi, int distance, int[] a, boolean whole) {
        int[] before = Arrays.copyOf(a, length);
        int[] after = before.clone();
        if (whole) Ints.rotate(after, distance);
        else Ints.rotate(after, distance, lo, hi);
        int n = hi - lo;
        int r = (int)(((long)distance % n + n) % n);
        for (int i = 0; i < length; i++) {
            int to = i < lo || i >= hi ? i : lo + ((i - lo + r) % n);
            if (after[to] != before[i]) return false;
        }
        return true;
    }
    public static boolean whole(int n, int distance, int a, int b, int c, int d, int e, int f, int g) {
        return rotate(n,0,n,distance,new int[]{a,b,c,d,e,f,g},true);
    }
    public static boolean range(int n, int lo, int hi, int distance, int a, int b, int c, int d, int e, int f, int g) {
        return rotate(n,lo,hi,distance,new int[]{a,b,c,d,e,f,g},false);
    }
    public static boolean control(int d) { return whole(3,d,1,2,3,0,0,0,0); }
    public static boolean wrong(int left) {
        int[] x = {left,1,2,3,4,5,8};
        Ints.rotate(x, Integer.MIN_VALUE, 1, 6);
        // A whole rotation moves the left sentinel (MIN_VALUE is not a multiple of seven).
        return x[0] != left;
    }
}
