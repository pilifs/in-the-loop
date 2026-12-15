import it.unimi.dsi.fastutil.io.FastByteArrayOutputStream;
import java.util.*;

class Readback {
    static String state(FastByteArrayOutputStream x) throws Exception {
        return x.position()+"/"+x.length()+"/"+Arrays.toString(Arrays.copyOf(x.array,(int)x.length()));
    }
    static String inspect(String name,long[] v) throws Exception {
        if (name.equals("control")) v=new long[]{5,5,2,0,2,1,2,3,4,5,6,7,0,0,v[0]};
        if (name.equals("wrong")) v=new long[]{5,0,3,0,v[0],1,2,3,4,5,7,8,9,0,6};
        byte[] seed=new byte[(int)v[0]],src=new byte[(int)v[2]];
        for(int i=0;i<seed.length;i++) seed[i]=(byte)v[i+5];
        for(int i=0;i<src.length;i++) src[i]=(byte)v[i+10];
        var a=new FastByteArrayOutputStream();
        var b=new FastByteArrayOutputStream();
        a.write(seed); b.write(seed); a.position(v[1]); b.position(v[1]);
        byte[] snapshot=src.clone();
        a.write(src,(int)v[3],(int)v[4]);
        for(int i=0;i<v[4];i++) b.write(snapshot[i+(int)v[3]]);
        String first=state(a)+" vs "+state(b);
        a.write((int)v[14]); b.write((int)v[14]);
        return first+" next="+state(a)+" vs "+state(b)+" source="+Arrays.toString(src);
    }
}
