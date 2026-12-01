import java.util.concurrent.atomic.*;
import com.fasterxml.jackson.databind.*;
import com.fasterxml.jackson.databind.deser.std.StringDeserializer;
import com.fasterxml.jackson.databind.module.SimpleModule;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Boolean opinion = q == 2 ? Boolean.TRUE : q == 3 ? Boolean.FALSE : null;
        StringDeserializer value = new StringDeserializer() {
            public Boolean supportsUpdate(DeserializationConfig config) { return opinion; }
        };
        ObjectMapper mapper = new ObjectMapper().registerModule(new SimpleModule().addDeserializer(String.class,value));
        AtomicReference<String> holder = new AtomicReference<>(q == 5 ? null : "a");
        AtomicReference<String> alias = holder;
        try {
            AtomicReference<?> result=mapper.readerForUpdating(holder).readValue("\"b\"");
            return (result==holder)+"|"+result.get()+"|"+alias.get();
        } catch (Exception e) {
            Throwable cause=e;
            while(cause.getCause()!=null && cause.getCause()!=cause) cause=cause.getCause();
            return cause.getClass().getSimpleName()+"|"+alias.get();
        }
    }
}
