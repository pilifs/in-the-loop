import java.lang.reflect.*;
import java.util.*;
import tools.jackson.core.JsonPointer;

public class PublicCaller {
    static List<String> parts(JsonPointer value) {
        List<String> result=new ArrayList<>();
        while (!value.matches()) { result.add(value.getMatchingProperty()); value=value.tail(); }
        return result;
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        JsonPointer a = JsonPointer.compile(q == 3 ? "/abc" : q == 4 ? "/~0x" : "/a~1b/0");
        JsonPointer b = JsonPointer.compile(q == 3 ? "/ab" : q == 4 ? "/~x" : "/a~1b");
        if (q == 2) { JsonPointer swap=a; a=b; b=swap; }
        List<String> x=parts(a), y=parts(b);
        boolean prefix=x.size()>=y.size() && x.subList(0,y.size()).equals(y);
        String observed;
        try {
            Method begins=JsonPointer.class.getMethod("startsWith",JsonPointer.class);
            observed=String.valueOf(begins.invoke(a,b));
            if(q==4) observed += ","+begins.invoke(b,a);
        } catch(NoSuchMethodException missing) { observed="absent"; }
        return x+"|"+y+"|"+prefix+"|"+observed+(q==4?"|"+a.equals(b):"");
    }
}
