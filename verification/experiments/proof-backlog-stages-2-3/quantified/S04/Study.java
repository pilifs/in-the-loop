import it.unimi.dsi.fastutil.ints.IntImmutableList;
import java.util.Arrays;

public class Study {
    public static boolean copy(int n, int m, int at, int replacement, int a, int b, int c, int d, int e,
                               int s, int t, int u, int v, int w, int x, int y) {
        int[] values = Arrays.copyOf(new int[]{a,b,c,d,e}, n);
        int[] dest = Arrays.copyOf(new int[]{s,t,u,v,w,x,y}, m);
        int[] input = values.clone(), prior = dest.clone();
        IntImmutableList list = IntImmutableList.of(values);
        int[] out = list.toArray(dest);
        if ((out == dest) != (m >= n) || out.length != (m < n ? n : m)) return false;
        for (int i = 0; i < n; i++) if (out[i] != input[i] || values[i] != input[i]) return false;
        for (int i = m < n ? 0 : n; i < m; i++) if (dest[i] != prior[i]) return false;
        if (out.length == 0) return n == 0 && m == 0 && list.size() == 0;
        out[at] = replacement == out[at] ? ~replacement : replacement;
        for (int i = 0; i < n; i++) if (list.getInt(i) != input[i]) return false;
        return list.size() == n;
    }
    public static boolean control(int pad) {
        return copy(4,2,0,99,0,1,2,3,0,pad,pad,0,0,0,0,0);
    }
    public static boolean wrong(int pad) {
        try {
            return IntImmutableList.of(0,1,2,3).toArray(new int[]{pad,pad,pad,pad,pad})[4] == 0;
        } catch (ArrayIndexOutOfBoundsException ex) {
            return false;
        }
    }
}
