import java.util.Arrays;
import java.nio.ByteBuffer;
import org.agrona.*;

class Readback {
    static String state(DirectBuffer b) {
        byte[] a=new byte[b.capacity()];
        b.getBytes(0,a);
        return a.length+"/"+Arrays.toString(a);
    }
    static String inspect(String name,long[] v) {
        if(v.length==1) v=new long[]{0,4,3,v[0],3,3,1,2,3,4,0,0,31,32,33,0,0,0};
        int kind=(int)v[0],n=(int)v[1],m=(int)v[2],off=(int)v[3],pos=(int)v[4],k=(int)v[5];
        if(!AbstractMutableDirectBuffer.SHOULD_BOUNDS_CHECK) throw new AssertionError();
        var dst=new ExpandableArrayBuffer(n);
        var src=new ExpandableArrayBuffer(m);
        byte[] a=new byte[m];
        for(int i=0;i<n;i++) dst.putByte(i,(byte)v[6+i]);
        for(int i=0;i<m;i++) src.putByte(i,a[i]=(byte)v[12+i]);
        ByteBuffer nio=ByteBuffer.wrap(a);
        if(kind==1) nio.position(off);
        String exit="copied";
        try {
            switch(kind) {
                case 0 -> dst.putBytes(pos,a,off,k);
                case 1 -> dst.putBytes(pos,nio,k);
                case 2 -> dst.putBytes(pos,nio,off,k);
                case 3 -> dst.putBytes(pos,(DirectBuffer)src,off,k);
                default -> throw new AssertionError();
            }
        } catch (RuntimeException ex) { exit="putBytes threw "+ex.getClass().getName(); }
        return exit+" dest="+state(dst)+" source="+Arrays.toString(a)+" nio="+nio.position()+"/"+nio.limit()+" direct="+state(src);
    }
}
