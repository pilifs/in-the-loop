import java.util.*;
import java.io.*;
import tools.jackson.core.*;
import tools.jackson.core.io.*;
import tools.jackson.core.util.BufferRecycler;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        List<String> events=new ArrayList<>();
        IOException writeFail=new IOException("write"),closeFail=q==6?writeFail:new IOException("close");
        RuntimeException releaseFail=new RuntimeException("release");
        BufferRecycler recycler=new BufferRecycler() {
            public void releaseByteBuffer(int ix,byte[] buf) {
                if(ix==BYTE_WRITE_ENCODING_BUFFER){events.add("release");if(q==5)throw releaseFail;}
                super.releaseByteBuffer(ix,buf);
            }
        };
        OutputStream out=new OutputStream(){
            public void write(int n) throws IOException { write(new byte[]{(byte)n},0,1); }
            public void write(byte[] b,int off,int len) throws IOException {
                events.add("write"+HexFormat.of().formatHex(b,off,off+len));if(q!=3)throw writeFail;
            }
            public void close() throws IOException {events.add("close");if(q==4||q==6)throw closeFail;}
        };
        UTF8Writer writer=new UTF8Writer(new IOContext(StreamReadConstraints.defaults(),StreamWriteConstraints.defaults(),
                ErrorReportConfiguration.defaults(),recycler,ContentReference.unknown(),false,JsonEncoding.UTF8),out);
        writer.write(q==2?"ba":"ab");
        List<String> results=new ArrayList<>();
        for(int i=0;i<(q<=3?2:1);i++) {
            try {writer.close();results.add("ok");}
            catch(Exception e) {
                List<String> supp=new ArrayList<>();
                for(Throwable t:e.getSuppressed())supp.add(t==writeFail?"W":t==closeFail?"K":"other");
                results.add((e==writeFail?"W":e==releaseFail?"R":e.getClass().getSimpleName())+supp);
            }
        }
        return events+"|"+results;
    }
}
