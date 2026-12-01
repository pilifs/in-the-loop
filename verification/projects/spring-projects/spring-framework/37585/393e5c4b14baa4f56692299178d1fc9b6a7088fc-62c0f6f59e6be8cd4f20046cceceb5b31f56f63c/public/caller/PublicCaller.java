import org.springframework.core.SimpleAliasRegistry;
import java.util.*;

public class PublicCaller {
    static class Registry extends SimpleAliasRegistry {
        final List<String> calls=new ArrayList<>();
        final RuntimeException stop=new IllegalArgumentException("fixture veto");
        boolean veto;
        protected void checkForAliasCircle(String name,String alias) {
            calls.add(name+"/"+alias);
            if(veto && name.equals("bean") && alias.equals("a")) throw stop;
            super.checkForAliasCircle(name,alias);
        }
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Registry r=new Registry();
        if(q==3){r.registerAlias("bean","a");return r.calls+","+r.canonicalName("a");}
        if(q==5){
            r.registerAlias("slot","a");
            r.resolveAliases(n->n.equals("slot")?"bean":n);
            Registry ordinary=new Registry(); ordinary.registerAlias("bean","a");
            org.springframework.util.StringValueResolver rewrite=n->n.equals("bean")?"middle":n.equals("middle")?"final":n;
            r.resolveAliases(rewrite); ordinary.resolveAliases(rewrite);
            return r.canonicalName("a")+","+ordinary.canonicalName("a");
        }
        if(q==2){r.registerAlias("a","b");r.registerAlias("slot","a");}
        else{r.registerAlias("slot","a");r.registerAlias("a","b");}
        r.calls.clear(); r.veto=q==4; boolean same=false;
        try{r.resolveAliases(n->n.equals("slot")?"bean":n);} catch(RuntimeException e){if(e!=r.stop)throw e; same=true;}
        return r.calls+","+r.canonicalName("a")+","+r.canonicalName("b")+","+same;
    }
}
