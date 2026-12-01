import tools.jackson.core.*;
import tools.jackson.core.io.SerializedString;
import tools.jackson.core.json.JsonFactory;
import java.io.*;
import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

public class PublicCaller {
    static SerializableString record(List<String> log){
        SerializedString delegate=new SerializedString("green");
        return (SerializableString) Proxy.newProxyInstance(SerializableString.class.getClassLoader(),new Class<?>[]{SerializableString.class},
            (proxy,method,args)->{log.add(method.getName());return method.invoke(delegate,args);});
    }
    static String kind(List<String> methods){
        boolean raw=methods.contains("getValue"),quoted=methods.stream().anyMatch(s->s.toLowerCase(Locale.ROOT).contains("quoted") && !s.toLowerCase(Locale.ROOT).contains("unquoted"));
        return raw && quoted?"both":raw?"raw":quoted?"quoted":"none";
    }

    public static String observe(String[] args) throws Exception {
        int input = Integer.parseInt(args[0]);
        int q = input == 5 ? 4 : input;
        JsonFactory f=JsonFactory.builder().quoteChar(q==2?'"':'\'').build();
        List<String> name=new ArrayList<>(),value=new ArrayList<>();
        StringWriter w=new StringWriter(); ByteArrayOutputStream b=new ByteArrayOutputStream();
        try(JsonGenerator g=q==4?f.createGenerator(ObjectWriteContext.empty(),b):f.createGenerator(ObjectWriteContext.empty(),w)){
            if(q==4){g.writeStartObject();g.writeName(record(name));g.writeString(record(value));g.writeEndObject();}
            else if(q==3)g.writeString("green");else g.writeString(record(value));
        }
        String actual=q==4?b.toString(StandardCharsets.UTF_8):w.toString();
        StringWriter plain=new StringWriter();
        try(JsonGenerator g=f.createGenerator(ObjectWriteContext.empty(),plain)){
            if(q==4){g.writeStartObject();g.writeName("green");g.writeString("green");g.writeEndObject();}else g.writeString("green");
        }
        String left=kind(name), right=kind(value);
        if(input==5) {
            left=left.equals("both")?"quoted":left;
            right=right.equals("both")?"quoted":right;
        }
        return actual+"|"+actual.equals(plain.toString())+"|"+left+","+right;
    }
}
