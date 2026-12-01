import java.util.*;
import java.io.*;
import tools.jackson.core.*;
import tools.jackson.databind.*;
import tools.jackson.databind.json.JsonMapper;

public class PublicCaller {
    public static class Bean implements AutoCloseable {
        public final String id;
        private final List<String> closes;
        private final Exception fail;
        Bean(String id,List<String> closes,Exception fail) { this.id=id; this.closes=closes; this.fail=fail; }
        public void close() throws Exception { closes.add(id); if(fail!=null)throw fail; }
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        ObjectMapper mapper=JsonMapper.builder().enable(SerializationFeature.CLOSE_CLOSEABLE).build();
        List<String> closes=new ArrayList<>(), calls=new ArrayList<>(), roots=new ArrayList<>();
        StringWriter sink=new StringWriter();
        Exception designated=new Exception("close");
        boolean stillOpen;
        try(JsonGenerator g=mapper.createGenerator(sink)) {
            for(String id:q==2?List.of("B","A"):q==1?List.of("A","B"):List.of("A")) {
                Bean bean=new Bean(id,closes,q==4?designated:null);
                try {
                    if(q==3) mapper.writer().writeValue(g,bean); else mapper.writeValue(g,bean);
                    calls.add("ok");
                } catch(Exception e) {
                    calls.add(e instanceof DatabindException ? "DatabindException:"+(e.getCause()==designated) : e.getClass().getSimpleName());
                }
            }
            stillOpen=!g.isClosed();
            if(q==4) g.writeString("S");
        }
        try(JsonParser p=mapper.createParser(sink.toString())) {
            while(p.nextToken()!=null) if(p.currentToken()==JsonToken.VALUE_STRING) roots.add(p.getString());
        }
        return calls+"|"+roots+"|"+closes+"|"+stillOpen;
    }
}
