import java.io.InputStream;
import java.net.JarURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.apache.tika.Tika;
import org.apache.tika.mime.MimeTypes;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        String first = switch (args[0]) {
            case "python" -> "#!/usr/bin/env python3";
            case "bash" -> "#!/usr/bin/env bash";
            case "offset" -> "\n#!/usr/bin/env python3";
            default -> throw new IllegalArgumentException(args[0]);
        };
        String content = first + "\n" + (args[0].equals("bash") ? "echo hello" : "print('hello')") + "\n";
        String value = new Tika().detect(content.getBytes(StandardCharsets.UTF_8));
        String resource = "org/apache/tika/mime/tika-mimetypes.xml";
        ClassLoader loader = MimeTypes.class.getClassLoader();
        URL selected = loader.getResource(resource);
        if (selected == null || java.util.Collections.list(loader.getResources(resource)).size() != 1)
            throw new IllegalStateException("expected one core registry");
        JarURLConnection connection = (JarURLConnection) selected.openConnection();
        if (!connection.getJarFileURL().toURI().equals(MimeTypes.class.getProtectionDomain().getCodeSource().getLocation().toURI()))
            throw new IllegalStateException("the registry is outside the original core JAR");
        try (InputStream in = selected.openStream()) {
            return value + "|" + connection.getEntryName() + "|" +
                HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(in.readAllBytes()));
        }
    }
}
