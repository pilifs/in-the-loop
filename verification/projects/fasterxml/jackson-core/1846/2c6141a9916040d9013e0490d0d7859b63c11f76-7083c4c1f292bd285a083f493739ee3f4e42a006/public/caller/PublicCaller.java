import tools.jackson.core.*;
import tools.jackson.core.filter.*;
import tools.jackson.core.json.JsonFactory;
import java.io.*;
import java.util.*;

public class PublicCaller {
    static String read(JsonParser p){
        List<String> events=new ArrayList<>();JsonToken t;
        while((t=p.nextToken())!=null)events.add(t==JsonToken.PROPERTY_NAME?p.currentName():t==JsonToken.VALUE_NUMBER_INT?""+p.getIntValue():t.name());
        events.add("EOF");return events.toString();
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        JsonFactory f=new JsonFactory();
        JsonParser raw=f.createParser(ObjectReadContext.empty(),q==2?"{\"b\":2,\"a\":1}":"{\"a\":1,\"b\":2}");
        TokenFilter filter=new TokenFilter(){public TokenFilter includeProperty(String name){return name.equals("b")?INCLUDE_ALL:null;}};
        FilteringParserDelegate p=new FilteringParserDelegate(raw,filter,q==3?TokenFilter.Inclusion.INCLUDE_ALL_AND_PATH:TokenFilter.Inclusion.INCLUDE_NON_NULL,true);
        if(q==4){StringWriter w=new StringWriter();try(JsonGenerator g=f.createGenerator(ObjectWriteContext.empty(),w)){
            while(p.nextToken()!=null)g.copyCurrentEvent(p);
        }catch(tools.jackson.core.JacksonException e){return "writer rejected";}
        p.close();try(JsonParser restored=f.createParser(ObjectReadContext.empty(),w.toString())){return read(restored);}}
        try{return read(p);}finally{p.close();}
    }
}
