import java.util.*;
import com.fasterxml.jackson.annotation.*;
import com.fasterxml.jackson.core.*;
import com.fasterxml.jackson.databind.*;
import com.fasterxml.jackson.databind.exc.InvalidDefinitionException;

public class PublicCaller {
    public static class Inner {
        @JsonKey public final String key;
        @JsonValue public final String value;
        Inner(String key,String value) { this.key=key; this.value=value; }
    }
    public static class Outer {
        private final Inner inner;
        Outer(String key,String value) { inner=new Inner(key,value); }
        @JsonKey @JsonValue public Inner getInner() { return inner; }
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        ObjectMapper mapper = new ObjectMapper();
        Outer a=new Outer("ka","va"), b=new Outer("kb","vb");
        Object input;
        if(q==3) input=Map.of(a,"ok");
        else if(q==4) {
            LinkedHashMap<Outer,Outer> graph=new LinkedHashMap<>();
            graph.put(a,b); graph.put(b,a); input=graph;
        } else input=q==2?List.of(b,a):List.of(a,b);
        try {
            String json=mapper.writeValueAsString(input);
            if(q!=4) return json;
            List<String> tokens=new ArrayList<>();
            try(JsonParser parser=mapper.getFactory().createParser(json)) {
                for(JsonToken t=parser.nextToken(); t!=null; t=parser.nextToken())
                    tokens.add(t==JsonToken.FIELD_NAME || t==JsonToken.VALUE_STRING ? t+"="+parser.getText() : t.name());
            }
            return tokens.toString();
        } catch(InvalidDefinitionException e) {
            return e.getClass().getSimpleName()+"|"+(e.getPath().isEmpty()?"":e.getPath().get(0).getIndex());
        }
    }
}
