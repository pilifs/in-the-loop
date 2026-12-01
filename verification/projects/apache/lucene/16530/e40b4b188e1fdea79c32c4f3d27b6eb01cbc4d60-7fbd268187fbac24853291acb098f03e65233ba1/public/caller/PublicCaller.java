import java.io.*;
import java.util.*;
import org.apache.lucene.store.*;

public class PublicCaller {
    static int value(Directory d,String name) throws IOException {
        try(IndexInput in=d.openInput(name,IOContext.DEFAULT)){ return Byte.toUnsignedInt(in.readByte()); }
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        try(Directory src=new ByteBuffersDirectory(); Directory dst=new ByteBuffersDirectory()) {
            try(IndexOutput a=src.createOutput("a",IOContext.DEFAULT); IndexOutput b=src.createOutput("b",IOContext.DEFAULT)) {
                a.writeByte((byte)11); b.writeByte((byte)22);
            }
            List<String> names=new ArrayList<>();
            IOException veto=new IOException("veto");
            FilterDirectory wrapping=new FilterDirectory(dst) {
                public IndexOutput createOutput(String name,IOContext context) throws IOException {
                    names.add(name); if(q==4)throw veto;
                    return super.createOutput(name,context);
                }
            };
            if(q==3) {
                try(IndexOutput x=wrapping.createOutput("x",IOContext.DEFAULT)){x.writeByte((byte)11);}
                return names+"|"+value(dst,"x");
            }
            boolean vetoed=false;
            try {
                if(q==2)wrapping.copyFrom(src,"b","y",IOContext.DEFAULT);
                wrapping.copyFrom(src,"a","x",IOContext.DEFAULT);
                if(q==1)wrapping.copyFrom(src,"b","y",IOContext.DEFAULT);
            } catch(IOException e){if(e!=veto)throw e; vetoed=true;}
            if(q==4) return vetoed+"|"+names+"|"+Arrays.toString(dst.listAll())+"|"+value(src,"a")
                    +(dst.listAll().length>0?"|"+value(dst,"x"):"");
            return names+"|"+value(dst,"x")+"|"+value(dst,"y");
        }
    }
}
