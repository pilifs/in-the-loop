import org.assertj.core.api.*;
import java.net.URI;
import java.lang.reflect.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        if(q==5) {
            try {Field f=AbstractUriAssert.class.getDeclaredField("uris");return Modifier.isProtected(f.getModifiers())+","+f.getType().getName();}
            catch(NoSuchFieldException e){return "absent";}
        }
        AbstractUriAssert<?> check=Assertions.assertThat(URI.create("https://example.org/p"+(q==3?"":q==4?"#%70art":"#part")));
        if(q==3) return "same="+(check.hasNoFragment()==check);
        if(q==4) {
            boolean same=check.hasFragment("part")==check;
            try {check.hasFragment("%70art");return "raw accepted";}
            catch(AssertionError e){return "decoded="+same+",raw rejected";}
        }
        String stage=q==2?"absence":"positive"; boolean same=false;
        try {
            if(q==2) check.hasNoFragment();
            same=check.hasFragment("part")==check; stage="absence"; check.hasNoFragment();
            return "completed";
        } catch(AssertionError e){return stage+","+same;}
    }
}
