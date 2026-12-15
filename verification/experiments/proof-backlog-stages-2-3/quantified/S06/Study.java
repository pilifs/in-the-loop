import it.unimi.dsi.fastutil.io.FastByteArrayOutputStream;
import java.util.Arrays;

public class Study {
    static boolean matches(FastByteArrayOutputStream out, int p, int n, byte[] bytes) throws Exception {
        if (out.length() != n || out.position() != p) return false;
        for (int i = 0; i < n; i++) if (bytes[i] != out.array[i]) return false;
        return true;
    }
    public static boolean overlay(int n, int p, int m, int offset, int k, int a, int b, int c, int d, int e,
                                  int f, int g, int h, int i, int extra) throws Exception {
        byte[] seed = Arrays.copyOf(new byte[]{(byte)a,(byte)b,(byte)c,(byte)d,(byte)e},n);
        byte[] src = Arrays.copyOf(new byte[]{(byte)f,(byte)g,(byte)h,(byte)i},m);
        byte[] original = src.clone(), model = Arrays.copyOf(seed,10);
        FastByteArrayOutputStream bulk = new FastByteArrayOutputStream(), one = new FastByteArrayOutputStream();
        bulk.write(seed); one.write(seed); bulk.position(p); one.position(p);
        bulk.write(src, offset, k);
        for (int j = 0; j < k; j++) {
            model[p+j] = original[offset+j];
            one.write(original[offset+j]);
        }
        int pos = p+k, len = pos > n ? pos : n;
        boolean first = matches(bulk,pos,len,model) && matches(one,pos,len,model) && Arrays.equals(src,original);
        bulk.write(extra); one.write(extra);
        model[pos++] = (byte)extra;
        if (len < pos) len = pos;
        return first && matches(bulk,pos,len,model) && matches(one,pos,len,model) && Arrays.equals(src,original);
    }
    public static boolean control(int x) throws Exception { return overlay(5,5,2,0,2,1,2,3,4,5,6,7,0,0,x); }
    public static boolean wrong(int k) throws Exception {
        FastByteArrayOutputStream out = new FastByteArrayOutputStream();
        out.write(new byte[]{1,2,3,4,5}); out.position(0); out.write(new byte[]{7,8,9},0,k);
        return out.length() == 5+k;
    }
}
