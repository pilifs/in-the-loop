import ch.qos.logback.core.*;
import ch.qos.logback.core.encoder.EncoderBase;
import ch.qos.logback.core.status.Status;
import java.io.*;
import java.util.*;
import java.nio.charset.StandardCharsets;

public class PublicCaller {
    static class Enc extends EncoderBase<String> {
        final List<String> log;final int q;
        Enc(List<String> log,int q){this.log=log;this.q=q;}
        public byte[] headerBytes(){return new byte[]{'H'};} public byte[] encode(String s){return new byte[]{'X'};}
        public byte[] footerBytes(){log.add("footer");if(q==6)throw new IllegalStateException("fixture");return new byte[]{'F'};}
        public void stop(){log.add("stop:"+isStarted());super.stop();}
    }
    static class Sink extends OutputStream {
        final ByteArrayOutputStream bytes=new ByteArrayOutputStream();final List<String> log;final int q;int closes;
        Sink(List<String> log,int q){this.log=log;this.q=q;}
        public void write(int v)throws IOException{if(q==5&&v=='X')throw new IOException("fixture event");bytes.write(v);}
        public void close()throws IOException{log.add("close");if(q==7&&++closes==1)throw new IOException("fixture close");}
    }
    static String state(OutputStreamAppender<String> a,Enc e,Sink s,List<String> log){
        return s.bytes.toString(StandardCharsets.US_ASCII)+","+a.isStarted()+","+e.isStarted()+","+log;
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        List<String> log=new ArrayList<>(); ContextBase ctx=new ContextBase();
        Sink sink=new Sink(log,q); Enc enc=new Enc(log,q); enc.setContext(ctx);enc.start();
        OutputStreamAppender<String> app=new OutputStreamAppender<>(); app.setContext(ctx);app.setEncoder(enc);app.setOutputStream(sink);app.start();app.doAppend("x");
        if(q==3)return state(app,enc,sink,log);
        if(q==2)enc.stop();
        try{app.stop();}catch(IllegalStateException e){return e.getClass().getSimpleName()+"|"+state(app,enc,sink,log);}
        String first=state(app,enc,sink,log);
        if(q==1)enc.stop();
        if(q==4 || q==7)app.stop();
        if(q==7){boolean error=ctx.getStatusManager().getCopyOfStatusList().stream().anyMatch(s->s.getLevel()==Status.ERROR);
            return state(app,enc,sink,log)+"|"+(app.getOutputStream()==sink)+","+error;}
        return q==1?first+"|"+state(app,enc,sink,log):state(app,enc,sink,log);
    }
}
