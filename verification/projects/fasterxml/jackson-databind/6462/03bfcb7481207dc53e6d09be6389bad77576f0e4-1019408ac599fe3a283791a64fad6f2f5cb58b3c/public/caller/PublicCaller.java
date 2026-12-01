import java.util.concurrent.atomic.*;
import com.fasterxml.jackson.databind.*;
import com.fasterxml.jackson.databind.deser.std.StringDeserializer;
import com.fasterxml.jackson.databind.module.SimpleModule;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Boolean opinion = q == 2 || q == 7 ? Boolean.TRUE : q == 3 || q >= 8 ? Boolean.FALSE : null;
        java.util.List<String> opinions=new java.util.ArrayList<>();
        StringDeserializer value = new StringDeserializer() {
            public Boolean supportsUpdate(DeserializationConfig config) { opinions.add(String.valueOf(opinion)); return opinion; }
        };
        ObjectMapper mapper = new ObjectMapper().registerModule(new SimpleModule().addDeserializer(String.class,value));
        AtomicReference<String> holder = new AtomicReference<>(q == 5 ? null : "a");
        AtomicReference<String> alias = holder;
        JavaType typed=mapper.getTypeFactory().constructParametricType(AtomicReference.class,String.class);
        if(q==6) {
            AtomicReference<?> ordinary=mapper.readerFor(typed).readValue("\"b\"");
            return ordinary.get()+"|"+alias.get()+"|"+(ordinary!=holder);
        }
        try {
            ObjectReader reader=q==7||q==8?mapper.readerFor(typed).withValueToUpdate(holder):mapper.readerForUpdating(holder);
            AtomicReference<?> result=reader.readValue("\"b\"");
            return (result==holder)+"|"+result.get()+"|"+alias.get()+(q>=7?"|"+opinions:"");
        } catch (Exception e) {
            Throwable cause=e;
            while(cause.getCause()!=null && cause.getCause()!=cause) cause=cause.getCause();
            return cause.getClass().getSimpleName()+"|"+alias.get()+(q>=7?"|"+opinions:"");
        }
    }
}
