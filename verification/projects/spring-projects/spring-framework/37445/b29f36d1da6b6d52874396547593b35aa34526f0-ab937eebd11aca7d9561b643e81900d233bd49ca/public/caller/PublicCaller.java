import java.util.*;
import jakarta.servlet.*;
import org.springframework.web.filter.CompositeFilter;

public class PublicCaller {
    static Filter filter(String id,List<String> trace,Throwable failure){
        return new Filter(){
            public void doFilter(ServletRequest req,ServletResponse res,FilterChain chain){}
            public void destroy(){trace.add(id);if(failure instanceof RuntimeException r)throw r;if(failure instanceof Error e)throw e;}
        };
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        List<String> trace=new ArrayList<>();
        RuntimeException a=new RuntimeException("a"), b=new RuntimeException("b"); Error c=new Error("c");
        Filter A=filter("A",trace,q==3?null:a), B=filter("B",trace,q==4?b:null), C=filter("C",trace,q==3?null:c);
        CompositeFilter composite=new CompositeFilter();
        composite.setFilters(q==2?List.of(C,B,A):List.of(A,B,C));
        try {composite.destroy();return trace+"|ok";}
        catch(Throwable failure){
            List<String> suppressed=new ArrayList<>();
            for(Throwable t:failure.getSuppressed())suppressed.add(t==a?"a":t==b?"b":t==c?"c":"other");
            return trace+"|"+(failure==a?"a":failure==c?"c":"other")+"|"+suppressed;
        }
    }
}
