import it.unimi.dsi.fastutil.ints.IntImmutableList;
import java.util.*;

class Readback {
    static String inspect(String name, long[] v) {
        if (v.length==1) v=new long[]{4,name.equals("control")?2:5,0,99,0,1,2,3,0,v[0],v[0],v[0],v[0],v[0]};
        int[] src=new int[(int)v[0]], dst=new int[(int)v[1]];
        for(int i=0;i<src.length;i++) src[i]=(int)v[i+4];
        for(int i=0;i<dst.length;i++) dst[i]=(int)v[i+9];
        var list=IntImmutableList.of(src);
        String report;
        try {
            int[] got=list.toArray(dst);
            report="same="+(got==dst)+" out="+Arrays.toString(got)+" dst="+Arrays.toString(dst);
            if(got.length>0) {
                int i=(int)v[2], x=(int)v[3];
                got[i]=x==got[i]?~x:x;
            }
        } catch (RuntimeException e) { report="copy threw "+e.getClass().getName(); }
        int[] after=new int[src.length];
        for (int i=0;i<after.length;i++) after[i]=list.getInt(i);
        return report+" finalDest="+Arrays.toString(dst)+" list="+Arrays.toString(after);
    }
}
