import ch.qos.logback.core.*;
import ch.qos.logback.core.encoder.LayoutWrappingEncoder;
import ch.qos.logback.core.status.Status;
import java.nio.charset.StandardCharsets;

public class PublicCaller {
    static String event(LayoutWrappingEncoder<String> e,String text){
        try {byte[] b=e.encode(text);return b==null?"null":java.util.HexFormat.of().formatHex(b);}
        catch(NullPointerException ex){return "NullPointerException";}
    }
    static int errors(ContextBase c,Object origin){
        int n=0;for(Status s:c.getStatusManager().getCopyOfStatusList())
            if(s.getLevel()==Status.ERROR && s.getOrigin()==origin && s.getMessage().toLowerCase(java.util.Locale.ROOT).contains("layout")) n++;
        return n;
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        ContextBase c=new ContextBase(); LayoutWrappingEncoder<String> e = new LayoutWrappingEncoder<>();
        e.setContext(c);e.setCharset(StandardCharsets.UTF_8);
        if(q==3)e.setLayout(new LayoutBase<String>(){public String doLayout(String s){return s;}});
        if(q==2){String first=event(e,"one")+","+errors(c,e);e.start();return first+","+errors(c,e);}
        e.start();int afterStart=errors(c,e);
        if(q==5)return e.isStarted()+","+afterStart+","+event(e,"one");
        String one=event(e,"one");
        if(q==4)return afterStart+","+one+","+event(e,"two")+","+errors(c,e);
        return afterStart+","+one;
    }
}
