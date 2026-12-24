import java.io.StringWriter;
import java.util.Collections;
import org.apache.commons.collections4.properties.OrderedProperties;

public class RemovedKey {
    public static void main(String[] args) throws Exception {
        OrderedProperties settings = new OrderedProperties();
        settings.put("user", "joe");
        settings.put("token", "abc");
        settings.computeIfPresent("token", (key, value) -> null);
        System.out.println("has token: " + settings.containsKey("token"));
        System.out.println("keys: " + Collections.list(settings.keys()));
        settings.store(new StringWriter(), null);
        System.out.println("stored");
    }
}
