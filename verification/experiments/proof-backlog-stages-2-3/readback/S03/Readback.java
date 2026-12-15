import org.apache.commons.io.input.CharSequenceReader;
import java.util.*;

class Readback {
    static String inspect(String name, long[] v) throws Exception {
        if (v.length==1) v=new long[]{3,2,v[0],97,98,99};
        int n=(int)v[0], p=(int)v[1];
        char[] units=new char[n];
        for (int i=0; i<n; i++) units[i]=(char)v[i+3];
        CharSequenceReader r=new CharSequenceReader(new String(units));
        for (int i=0; i<p; i++) r.read();
        r.mark(0);
        long count=r.skip(v[2]);
        List<Integer> end=new ArrayList<>(), reset=new ArrayList<>();
        for (int i=0;i<=n;i++) {int c=r.read(); end.add(c); if(c==-1) break;}
        r.reset();
        for (int i=0;i<=n;i++) {int c=r.read(); reset.add(c); if(c==-1) break;}
        return "skip="+count+" expected="+Math.min(v[2],n-p)+" suffix="+end+" reset="+reset;
    }
}
