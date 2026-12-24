import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.ToolProvider;
import org.springframework.boot.configurationprocessor.ConfigurationMetadataAnnotationProcessor;

public class StaticField {
    static final String SOURCE = """
            @org.springframework.boot.context.properties.ConfigurationProperties("data")
            public class Data {
                /** How often to try. */
                private %s int attempts = 3;
                public int getAttempts() { return attempts; }
                public void setAttempts(int value) { attempts = value; }
            }
            """;

    public static void main(String[] args) throws Exception {
        for (String modifier : List.of("", "static")) {
            Path out = Files.createTempDirectory("metadata");
            var file = new SimpleJavaFileObject(URI.create("string:///Data.java"), JavaFileObject.Kind.SOURCE) {
                @Override
                public CharSequence getCharContent(boolean ignoreEncodingErrors) {
                    return SOURCE.formatted(modifier);
                }
            };
            var options = List.of("-classpath", System.getProperty("java.class.path"), "-d", out.toString());
            var task = ToolProvider.getSystemJavaCompiler().getTask(null, null, null, options, null, List.of(file));
            task.setProcessors(List.of(new ConfigurationMetadataAnnotationProcessor()));
            task.call();
            String metadata = Files.readString(out.resolve("META-INF/spring-configuration-metadata.json"));
            System.out.println((modifier.isEmpty() ? "instance" : modifier) + " field: description "
                    + metadata.contains("How often to try") + ", default value " + metadata.contains("defaultValue"));
        }
    }
}
