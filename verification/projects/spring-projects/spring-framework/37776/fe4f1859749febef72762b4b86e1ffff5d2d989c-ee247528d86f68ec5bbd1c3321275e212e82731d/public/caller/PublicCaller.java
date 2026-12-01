import org.springframework.aop.*;
import org.springframework.aop.support.*;
import java.lang.reflect.Method;
import java.util.*;

public class PublicCaller {
    public static class Subject {public void hit(){} public void two(){} public void three(){} public void four(){}}
    static Pointcut point(String name,boolean eligible,boolean hit,List<String> trace,int[] calls,int index){
        StaticMethodMatcherPointcut p=new StaticMethodMatcherPointcut(){
            public boolean matches(Method m,Class<?> c){calls[index]++;return hit&&m.getName().equals("hit");}
        };
        p.setClassFilter(c->{trace.add(name);return eligible&&c==Subject.class;});return p;
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        if(q==4){
            List<String> trace=new ArrayList<>(); int[] counts={0,0};
            boolean off=AopUtils.canApply(Pointcuts.union(point("A",false,true,trace,counts,0),point("B",true,false,trace,counts,1)),Subject.class);
            boolean on=AopUtils.canApply(Pointcuts.union(point("A",true,true,trace,counts,0),point("B",true,false,trace,counts,1)),Subject.class);
            return off+","+on;
        }
        List<String> log=new ArrayList<>();int[] calls={0,0};
        Pointcut a=point("A",true,false,log,calls,0),b=point("B",true,false,log,calls,1);
        boolean matched=AopUtils.canApply(q==3?a:q==1?Pointcuts.union(a,b):Pointcuts.union(b,a),Subject.class);
        if(q==3)return matched+","+log;
        String first=q==1?"A":"B", second=q==1?"B":"A";
        List<String> repeated=new ArrayList<>();repeated.add(first);
        for(int i=0;i<calls[q==1?0:1];i++){repeated.add(first);repeated.add(second);}
        return matched+","+(log.equals(repeated)&&calls[0]>=4?"per-method":log.toString());
    }
}
