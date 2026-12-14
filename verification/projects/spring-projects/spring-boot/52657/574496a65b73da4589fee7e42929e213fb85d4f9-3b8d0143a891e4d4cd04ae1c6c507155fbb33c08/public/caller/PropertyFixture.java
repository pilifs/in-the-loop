import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;

import org.springframework.boot.env.PropertiesPropertySourceLoader;
import org.springframework.core.env.PropertySource;
import org.springframework.core.io.ByteArrayResource;

final class PropertyFixture {
    static byte[] bytes(String text) {
        return text.getBytes(StandardCharsets.ISO_8859_1);
    }

    static List<PropertySource<?>> load(String name, byte[] data) throws IOException {
        return new PropertiesPropertySourceLoader().load(name, new ByteArrayResource(data));
    }
}
