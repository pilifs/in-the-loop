import org.apache.commons.collections4.properties.OrderedProperties;
import java.util.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        OrderedProperties p = new OrderedProperties();
        if(q==2) {p.put("b","B");p.put("a","A");} else {p.put("a","A");p.put("b","B");}
        if(q<=2) {
            Object v=p.compute("a",(k,old)->null);
            String s=v+","+p.get("a")+","+p.size()+","+Collections.list(p.keys());
            p.put("a","new");
            return s+","+Collections.list(p.keys());
        }
        if(q==3) return p.compute("a",(k,old)->"new")+","+p.get("a")+","+Collections.list(p.keys());
        if(q==4) {
            Object v=p.merge("a","x",(old,x)->null);
            String rendered;
            try { rendered=p.toString(); } catch(NullPointerException e) {rendered="NullPointerException";}
            return v+","+p.get("a")+","+p.size()+","+Collections.list(p.keys())+","+rendered;
        }
        if(q==5) return p.computeIfPresent("a",(k,v)->null)+","+p.get("a")+","+p.size()+","+Collections.list(p.keys());
        if(q==6) return p.keySet().remove("a")+","+p.get("a")+","+p.size()+","+Collections.list(p.keys());
        if(q==7) {
            Iterator<Map.Entry<Object,Object>> it=p.entrySet().iterator();
            while(it.hasNext()) if(it.next().getKey().equals("a")) it.remove();
            return p.get("a")+","+p.entrySet();
        }
        Map<Object,Object> bad=new LinkedHashMap<>(); bad.put("c",null);
        try { p.putAll(bad); return "accepted"; }
        catch(NullPointerException e){return e.getClass().getSimpleName()+","+p.get("c")+","+Collections.list(p.keys());}
    }
}
