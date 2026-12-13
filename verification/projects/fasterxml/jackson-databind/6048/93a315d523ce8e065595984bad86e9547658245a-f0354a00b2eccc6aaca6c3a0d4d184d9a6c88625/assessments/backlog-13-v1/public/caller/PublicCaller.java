import java.util.*;
import tools.jackson.core.JsonParser;
import tools.jackson.databind.*;
import tools.jackson.databind.annotation.JsonDeserialize;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.util.StdConverter;

public class PublicCaller {
    static final List<String> events=new ArrayList<>();
    public static class Decorate extends ValueDeserializer<String>{
        public String deserialize(JsonParser p,DeserializationContext c){String v=p.getString();events.add("D("+v+")");return v.toUpperCase(Locale.ROOT)+"!";}
    }
    public static class Lower extends StdConverter<String,String>{
        public String convert(String v){events.add("C("+v+")");return v.toLowerCase(Locale.ROOT);}
    }
    public static class Bean { @JsonDeserialize(contentUsing=Decorate.class,contentConverter=Lower.class) public List<String> texts; }
    public static class Control { @JsonDeserialize(contentConverter=Lower.class) public List<String> texts; }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        ObjectMapper m=JsonMapper.builder().build(); events.clear();
        String json=q==2?"{\"texts\":[\"cd\",\"ab\"]}":q==3?"{\"texts\":[\"AB\",\"CD\"]}":"{\"texts\":[\"ab\",\"cd\"]}";
        List<String> output=q==3?((Control)m.readerFor(Control.class).readValue(json)).texts:((Bean)m.readerFor(Bean.class).readValue(json)).texts;
        return output+(q==4?"|"+events:"");
    }
}
