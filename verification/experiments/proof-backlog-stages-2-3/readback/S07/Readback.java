import java.io.*;
import org.apache.commons.io.input.BoundedReader;

class Readback {
    static String inspect(String name,long[] v) throws Exception {
        boolean marked=name.equals("marked");
        boolean capped=!(marked || name.equals("full"));
        if (v.length==1) v=new long[]{3,0,v[0]};
        int g=(int)v[0],p=(int)v[1];
        long request=v[v.length-1];
        String log="";
        for (int i=0; i<2; i++) {
            StringReader base=new StringReader("012345");
            BoundedReader in=new BoundedReader(capped?new Study.Capped(base):base,g);
            for(int j=0;j<p;j++) in.read();
            if (marked) in.mark((int)v[2]);
            if (marked && i==0) {
                int count=0;
                while(count<g-p && count<request && in.read()!=-1) count++;
                log+="reads="+count;
            } else log+=" skip="+in.skip(request);
            if (!marked && i==0) {
                for(int j=0;j<=6;j++) { int c=in.read(); log+=" "+c; if(c==-1) break; }
            } else log+=" delegate="+base.read();
        }
        return log;
    }
}
