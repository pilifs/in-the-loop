import com.fasterxml.jackson.annotation.*;
import tools.jackson.databind.*;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.core.*;
import java.util.*;

public class PublicCaller {
    public static class Bean {public int a=1; @JsonInclude(content=JsonInclude.Include.NON_EMPTY) public List<String> v;}
    @JsonPropertyOrder({"a","v"}) public abstract static class Forward {}
    @JsonPropertyOrder({"v","a"}) public abstract static class Reverse {}
    public static class Bad { public boolean equals(Object x){if("x".equals(x))throw new IllegalArgumentException("fixture");return false;} }
    public static class Fault {@JsonInclude(value=JsonInclude.Include.ALWAYS,content=JsonInclude.Include.CUSTOM,contentFilter=Bad.class) public List<String> v=List.of("x");}
    @JsonPropertyOrder({"a","v"}) public static class OneShot {
        public int a=1;
        @JsonInclude(value=JsonInclude.Include.ALWAYS,content=JsonInclude.Include.NON_EMPTY) public Iterable<String> v;
        public OneShot(){Iterator<String> it=List.of("x").iterator();v=()->it;}
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        JsonMapper m=JsonMapper.builder().enable(SerializationFeature.APPLY_JSON_INCLUDE_FOR_CONTAINERS,SerializationFeature.WRITE_SINGLE_ELEM_ARRAYS_UNWRAPPED)
                .addMixIn(Bean.class,q==2?Reverse.class:Forward.class).build();
        Object bean;
        if(q==5)bean=new Fault();
        else if(q==6)bean=new OneShot();
        else {Bean b=new Bean();b.v=q==3?List.of("x"):q==4?List.of("x",""):List.of("");bean=b;}
        String text;
        try{text=m.writeValueAsString(bean);}catch(tools.jackson.core.JacksonException e){
            if(q!=5)return "write error";
            boolean v=e.getPath().stream().anyMatch(p->"v".equals(p.getPropertyName()));
            boolean index=e.getPath().stream().anyMatch(p->p.getIndex()==0);
            return "path="+v+","+index;
        }
        try(JsonParser p=m.createParser(text)){
            List<String> tokens=new ArrayList<>();JsonToken t;
            while((t=p.nextToken())!=null)tokens.add(t==JsonToken.PROPERTY_NAME?p.currentName():t==JsonToken.VALUE_NUMBER_INT?""+p.getIntValue():t==JsonToken.VALUE_STRING?p.getString():t.name());
            return tokens.toString();
        }catch(tools.jackson.core.JacksonException e){return "read error";}
    }
}
