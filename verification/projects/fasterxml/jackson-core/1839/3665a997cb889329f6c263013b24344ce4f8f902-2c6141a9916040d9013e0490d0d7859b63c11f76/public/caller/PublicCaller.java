import tools.jackson.core.*;
import tools.jackson.core.filter.*;
import tools.jackson.core.json.JsonFactory;
import java.io.*;
import java.util.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        JsonFactory f=new JsonFactory();StringWriter w=new StringWriter();
        TokenFilter filter=q==3?TokenFilter.INCLUDE_ALL:new JsonPointerBasedFilter(q==4?"/a/x":"/1");
        FilteringGeneratorDelegate g=new FilteringGeneratorDelegate(f.createGenerator(ObjectWriteContext.empty(),w),filter,
            q==4?TokenFilter.Inclusion.INCLUDE_NON_NULL:TokenFilter.Inclusion.INCLUDE_ALL_AND_PATH,true);
        List<String> states=new ArrayList<>();
        if(q==4){g.writeStartObject();g.writeName("a");g.writeStartObject(new Object(),0);g.writeEndObject();g.writeEndObject();}
        else{
            g.writeStartArray();
            for(String id:q==2?new String[]{"B","A"}:new String[]{"A","B"}){
                g.writeStartObject(id);
                TokenFilter active=((TokenFilterContext)g.getFilterContext()).getFilter();
                states.add(id+"="+(active==null?"none":active==TokenFilter.INCLUDE_ALL?"all":"inherited"));
                g.writeEndObject();
            }
            g.writeEndArray();
        }
        g.close();
        JsonParser p=f.createParser(ObjectReadContext.empty(),w.toString());List<String> tokens=new ArrayList<>();JsonToken t;
        while((t=p.nextToken())!=null)tokens.add(t==JsonToken.PROPERTY_NAME?p.currentName():t.name());
        p.close();
        return states+"|"+tokens;
    }
}
