import java.nio.ByteBuffer;
import org.agrona.AbstractMutableDirectBuffer;
import org.agrona.DirectBuffer;
import org.agrona.ExpandableArrayBuffer;

public class Study {
    public static boolean check(int kind, int n, int m, int off, int pos, int k,
                         int a, int b, int c, int d, int e, int f,
                         int g, int h, int i, int j, int l, int t) {
        if (!AbstractMutableDirectBuffer.SHOULD_BOUNDS_CHECK) throw new IllegalStateException("checks disabled");
        byte[] dst = {(byte)a,(byte)b,(byte)c,(byte)d,(byte)e,(byte)f};
        byte[] src = {(byte)g,(byte)h,(byte)i,(byte)j,(byte)l,(byte)t};
        byte[] bytes = new byte[m];
        for (int x=0; x<m; x++) bytes[x] = src[x];
        ExpandableArrayBuffer target = new ExpandableArrayBuffer(n);
        for (int x=0; x<n; x++) target.putByte(x,dst[x]);
        ByteBuffer nio = ByteBuffer.wrap(bytes);
        if (kind == 1) nio.position(off);
        ExpandableArrayBuffer buf = new ExpandableArrayBuffer(m);
        for (int x=0; x<m; x++) buf.putByte(x,src[x]);
        boolean rejected = false;
        try {
            if (kind == 0) target.putBytes(pos,bytes,off,k);
            if (kind == 1) target.putBytes(pos,nio,k);
            if (kind == 2) target.putBytes(pos,nio,off,k);
            if (kind == 3) target.putBytes(pos,(DirectBuffer)buf,off,k);
        } catch (IndexOutOfBoundsException ex) { rejected = true; }
        int cap = target.capacity();
        boolean invalid = off+k > m;
        if (rejected != invalid || (invalid ? cap != n : cap < n || cap < pos+k)) return false;
        if (buf.capacity()!=m || nio.limit()!=m || nio.position()!=(kind==1 ? off+(invalid?0:k) : 0)) return false;
        for (int x=0; x<m; x++) if (bytes[x]!=src[x] || buf.getByte(x)!=src[x]) return false;
        for (int x=0; x<cap; x++) {
            byte expected = !invalid && x>=pos && x<pos+k ? src[off+x-pos] : x<n ? dst[x] : 0;
            if (target.getByte(x) != expected) return false;
        }
        return true;
    }
    public static boolean control(int off) { return check(0,4,3,off,3,3,1,2,3,4,0,0,31,32,33,0,0,0); }
    public static boolean wrong(int off) {
        ExpandableArrayBuffer dst = new ExpandableArrayBuffer(4);
        dst.putBytes(0,new byte[]{1,2,3,4});
        try { dst.putBytes(3,new byte[]{31,32,33},off,3); }
        catch (IndexOutOfBoundsException ex) { return dst.capacity()==6; }
        return false;
    }
}
