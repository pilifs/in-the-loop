import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.util.Properties;

import org.springframework.boot.env.PropertiesPropertySourceLoader;

public class PublicCaller {
    private static byte[] input(String spelling) {
        String first = "plain=first";
        String second = "plain\\ =second";
        return switch (spelling) {
            case "escaped" -> PropertyFixture.bytes(first + "\n" + second);
            case "reversed" -> PropertyFixture.bytes(second + "\n" + first);
            case "separator" -> PropertyFixture.bytes(first + "\nplain =second");
            case "unicode" -> new byte[] {
                'p', 'l', 'a', 'i', 'n', '=', 'f', 'i', 'r', 's', 't', 10,
                'p', 'l', 'a', 'i', 'n', 92, 'u', '0', '0', '2', '0', '=', 's', 'e', 'c', 'o', 'n', 'd'
            };
            default -> throw new IllegalArgumentException(spelling);
        };
    }

    public static String observe(String[] args) throws IOException {
        byte[] data = input(args[0]);
        var sources = PropertyFixture.load("keys", data);
        var result = new StringBuilder("sources=" + sources.size());
        for (var source : sources) {
            result.append(" / plain=").append(source.getProperty("plain"));
            result.append(" space=").append(source.getProperty("plain "));
        }
        var jdk = new Properties();
        jdk.load(new ByteArrayInputStream(data));
        result.append(" / JDK plain=").append(jdk.getProperty("plain"));
        result.append(" space=").append(jdk.getProperty("plain "));
        boolean visible = PropertiesPropertySourceLoader.class.getResource("test-properties.properties") != null;
        return result + " / testResourceVisible=" + visible;
    }
}
