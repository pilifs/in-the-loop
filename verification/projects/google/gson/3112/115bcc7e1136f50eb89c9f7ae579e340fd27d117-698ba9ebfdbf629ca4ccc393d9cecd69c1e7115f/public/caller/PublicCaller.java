import com.google.gson.*;
import com.google.gson.reflect.TypeToken;
import com.google.gson.stream.*;
import java.io.*;
import java.util.*;
import java.lang.reflect.Type;

public class PublicCaller {
    static class Base { int base=1; }
    static class Sub extends Base { int extra=2; }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Gson gson = new Gson();
        if (q <= 3) {
            List<CharSequence> v = Arrays.asList("s",new StringBuilder("t"));
            if (q == 2) Collections.reverse(v);
            Type type = q == 3 ? new TypeToken<List<CharSequence>>(){}.getType() : new TypeToken<List<? extends CharSequence>>(){}.getType();
            return JsonParser.parseString(gson.toJson(v,type)).toString();
        }
        if (q == 4) {
            JsonObject node = JsonParser.parseString(gson.toJson(Collections.singletonMap("k",new Sub()),
                    new TypeToken<Map<String,? extends Base>>(){}.getType())).getAsJsonObject().getAsJsonObject("k");
            return node.get("base") + "," + node.get("extra");
        }
        gson = new GsonBuilder().registerTypeAdapter(Base.class,new TypeAdapter<Base>() {
            public void write(JsonWriter w,Base value) throws IOException { w.value("custom"); }
            public Base read(JsonReader rd) { throw new UnsupportedOperationException(); }
        }).create();
        List<Base> list = Collections.singletonList(new Sub());
        JsonElement a = JsonParser.parseString(gson.toJson(list,new TypeToken<List<Base>>(){}.getType())).getAsJsonArray().get(0);
        JsonElement b = JsonParser.parseString(gson.toJson(list,new TypeToken<List<? extends Base>>(){}.getType())).getAsJsonArray().get(0);
        return a.toString() + "," + b.isJsonObject();
    }
}
