import java.util.HashMap;

import org.springframework.boot.origin.Origin;
import org.springframework.boot.origin.OriginTrackedResource;
import org.springframework.core.io.ClassPathResource;

public class PublicCaller {
    enum Source implements Origin { ONE, TWO }

    public static String observe(String[] args) {
        var resource = new ClassPathResource("one.txt");
        var a = OriginTrackedResource.of(resource, Source.ONE);
        var b = OriginTrackedResource.of(resource, args[0].equals("different") ? Source.TWO : Source.ONE);
        String prefix = "distinct=" + (a != b);
        return switch (args[0]) {
            case "forward" -> prefix + " a.equals(b)=" + a.equals(b) + " sameHash=" + (a.hashCode() == b.hashCode());
            case "reverse" -> prefix + " b.equals(a)=" + b.equals(a) + " sameHash=" + (b.hashCode() == a.hashCode());
            case "different" -> prefix + " a.equals(b)=" + a.equals(b) + " b.equals(a)=" + b.equals(a);
            case "replace" -> {
                var map = new HashMap<OriginTrackedResource, String>();
                map.put(a, "old");
                String previous = map.put(b, "new");
                yield prefix + " previous=" + previous + " size=" + map.size() + " a=" + map.get(a) + " b=" + map.get(b);
            }
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
