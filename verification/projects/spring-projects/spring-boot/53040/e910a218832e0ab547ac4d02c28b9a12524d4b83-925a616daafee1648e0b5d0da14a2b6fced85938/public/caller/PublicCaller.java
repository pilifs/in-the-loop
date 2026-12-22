import java.io.InputStream;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

import org.springframework.boot.context.properties.bind.Bindable;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.env.ConfigTreePropertySource;
import org.springframework.core.env.StandardEnvironment;

/**
 * Reads one file of a config tree as text and as bytes. The temporary directory and the direct getProperty read are
 * those of examples/594-boot-config-tree-root-spelling (EW-1 of the brief): the directory is always spelled the same
 * way here, and the text of the file is what varies. Every answer begins with the release and the default charset
 * that this JVM reports about itself, read before the file is written.
 */
public class PublicCaller {

    private static final String NAME = "label";

    private static String jvm() {
        return "JDK " + Runtime.version().feature() + ", default charset " + Charset.defaultCharset().name();
    }

    private static Path tree(byte[] content) throws Exception {
        Path directory = Files.createDirectory(Files.createTempDirectory("tree").resolve("cfg"));
        Files.write(directory.resolve(NAME), content);
        return directory;
    }

    private static String text(String value) {
        return Recorder.scalar(value) + " code points " + Recorder.codePoints(value);
    }

    private static String point(char unit) {
        return String.format("U+%04X", (int) unit);
    }

    public static String observe(String[] args) throws Exception {
        String history = args[0];
        String written = args[1];
        String jvm = jvm();
        byte[] content = history.equals("file in ISO-8859-1") ? written.getBytes(StandardCharsets.ISO_8859_1)
                : written.getBytes(StandardCharsets.UTF_8);
        Path directory = tree(content);
        if (!history.equals("file in ISO-8859-1")) {
            // the brief's writer, on a second file: the same bytes as the explicit encoding above
            Path check = Files.writeString(Files.createTempFile("check", ".txt"), written, StandardCharsets.UTF_8);
            if (!Arrays.equals(Files.readAllBytes(check), content)) {
                throw new IllegalStateException("Files.writeString wrote other bytes");
            }
        }
        byte[] onDisk = Files.readAllBytes(directory.resolve(NAME));
        String fixture = jvm + "; the file holds " + Recorder.bytes(onDisk);
        ConfigTreePropertySource source = new ConfigTreePropertySource("tree", directory);
        switch (history) {
            case "text":
            case "text on a UTF-8 JVM":
            case "file in ISO-8859-1": {
                ConfigTreePropertySource.Value value = source.getProperty(NAME);
                String string = value.toString();
                byte[] stream;
                try (InputStream in = value.getInputStream()) {
                    stream = in.readAllBytes();
                }
                return fixture + "; toString() gives " + text(string) + "; getInputStream() equals the file: " + Arrays.equals(stream, onDisk);
            }
            case "text then characters and stream": {
                ConfigTreePropertySource.Value value = source.getProperty(NAME);
                String string = value.toString();
                int length = value.length();
                char fourth = value.charAt(3);
                byte[] stream;
                try (InputStream in = value.getInputStream()) {
                    stream = in.readAllBytes();
                }
                String independent = new String(Files.readAllBytes(directory.resolve(NAME)), StandardCharsets.UTF_8);
                return fixture + "; toString() gives " + text(string) + "; length() " + length + "; charAt(3) " + point(fourth)
                        + "; getInputStream() reads " + Recorder.bytes(stream) + ", equal to the file: " + Arrays.equals(stream, onDisk)
                        + "; a UTF-8 reader of the file gives " + text(independent);
            }
            case "binder": {
                StandardEnvironment environment = new StandardEnvironment();
                environment.getPropertySources().addFirst(source);
                Binder binder = Binder.get(environment);
                String string = binder.bind(NAME, Bindable.of(String.class)).get();
                byte[] bytes = binder.bind(NAME, Bindable.of(byte[].class)).get();
                return fixture + "; Binder binds " + NAME + " as String: " + text(string) + "; as byte[]: " + Recorder.bytes(bytes)
                        + ", equal to the file: " + Arrays.equals(bytes, onDisk);
            }
            default:
                throw new IllegalArgumentException(history);
        }
    }

}
