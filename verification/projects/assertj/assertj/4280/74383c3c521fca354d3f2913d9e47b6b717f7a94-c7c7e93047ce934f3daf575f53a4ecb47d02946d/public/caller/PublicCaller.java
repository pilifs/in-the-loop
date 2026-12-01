import org.assertj.core.api.*;
import java.util.*;

public class PublicCaller {
    static class Forward implements Iterable<String>{public Iterator<String> iterator(){return List.of("good","bad").iterator();}}
    static class Reversed implements Iterable<String>{public Iterator<String> iterator(){return List.of("bad","good").iterator();}}
    static class Holder{final Iterable<String> items; Holder(Iterable<String> items){this.items=items;}}
    static class ListHolder{final List<String> items; ListHolder(List<String> items){this.items=items;}}

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        if(q==5) {
            try {
                Class<?> api=RecursiveAssertionAssert.class;
                Class<?> policy=Class.forName("org.assertj.core.api.recursive.assertion.RecursiveAssertionConfiguration$CollectionAssertionPolicy");
                api.getMethod("withCollectionAssertionPolicy",policy);
                Class.forName("org.assertj.core.api.recursive.assertion.RecursiveAssertionConfiguration$Builder").getMethod("withCollectionAssertionPolicy",policy);
                return "both methods";
            } catch(ReflectiveOperationException e) {return e.getClass().getSimpleName();}
        }
        Object container=q==3?List.of("good","bad"):q==2?new Reversed():new Forward();
        Object holder=q==3?new ListHolder((List<String>)container):new Holder((Iterable<String>)container);
        List<String> visits=new ArrayList<>();
        try {
            Assertions.assertThat(holder).usingRecursiveAssertion().allFieldsSatisfy(value->{
                if(value instanceof String) visits.add((String)value);
                return q==4?value!=container:!"bad".equals(value);
            });
            return "passed,"+visits;
        } catch(AssertionError e){
            String msg=e.getMessage();
            String location=msg.contains("items.[1]")?"items.[1]":msg.contains("items.[0]")?"items.[0]":msg.contains("items")?"items":"unknown";
            return location+","+visits;
        }
    }
}
