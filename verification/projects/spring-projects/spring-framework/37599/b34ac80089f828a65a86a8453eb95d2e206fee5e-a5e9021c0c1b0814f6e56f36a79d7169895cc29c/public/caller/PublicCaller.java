import org.springframework.web.method.HandlerTypePredicate;
import org.example.api.Controller;

public class PublicCaller {
    static class Worker implements Runnable { public void run() {} }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        var builder=HandlerTypePredicate.builder().basePackage("org.example.api");
        if(q==2)builder.basePackage("java.lang");
        HandlerTypePredicate first=builder.build();
        if(q!=2)builder.basePackage("java.lang");
        if(q==4)builder.assignableType(Runnable.class);
        HandlerTypePredicate second=builder.build();
        Class<?> target=q==3?Controller.class:q==4?Worker.class:String.class;
        return first.test(target)+"|"+second.test(target);
    }
}
