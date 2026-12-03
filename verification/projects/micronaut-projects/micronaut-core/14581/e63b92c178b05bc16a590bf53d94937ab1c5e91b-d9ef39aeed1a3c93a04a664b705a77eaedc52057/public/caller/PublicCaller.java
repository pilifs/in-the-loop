import com.fasterxml.jackson.databind.*;
import java.nio.file.*;
import java.util.*;
import javax.tools.*;

public class PublicCaller {
    static Path compile(String folder, boolean reverseFiles, boolean reverseMembers) throws Exception {
        Path out = Files.createDirectory(Path.of(folder));
        Path sources = Files.createDirectory(out.resolve("sources"));
        Path alpha = sources.resolve("Alpha.java");
        Path zeta = sources.resolve("Zeta.java");
        String head = "package sample; import io.micronaut.context.annotation.*;\n";
        String port = "private int port; public int getPort(){return port;} public void setPort(int p){port=p;}\n";
        String host = "private String host; public String getHost(){return host;} public void setHost(String h){host=h;}\n";
        Files.writeString(alpha, head + "@ConfigurationProperties(\"alpha\") public class Alpha {" + port + "}");
        Files.writeString(zeta, head + "@EachProperty(\"zeta\") public class Zeta {" +
            (reverseMembers ? host + port : port + host) + "}");
        JavaCompiler javac = ToolProvider.getSystemJavaCompiler();
        try (StandardJavaFileManager files = javac.getStandardFileManager(null, Locale.ROOT, null)) {
            String cp = System.getProperty("java.class.path");
            var options = List.of("-classpath", cp, "-processorpath", cp, "-proc:full", "-d", out.toString(),
                "-processor", "io.micronaut.annotation.processing.TypeElementVisitorProcessor," +
                "io.micronaut.annotation.processing.AggregatingTypeElementVisitorProcessor," +
                "io.micronaut.annotation.processing.BeanDefinitionInjectProcessor");
            var units = files.getJavaFileObjectsFromPaths(reverseFiles ? List.of(zeta, alpha) : List.of(alpha, zeta));
            if (!javac.getTask(null, files, null, options, null, units).call())
                throw new IllegalStateException("the registered annotation processing failed");
        }
        return out.resolve("META-INF");
    }

    static String values(byte[] bytes, boolean schema) throws Exception {
        JsonNode root = new ObjectMapper().readTree(bytes);
        Map<String,String> result = new TreeMap<>();
        if (schema) {
            JsonNode fields = root.path("$defs").path("Entry").path("properties");
            for (var names = fields.fieldNames(); names.hasNext();) {
                String key = names.next();
                result.put(key, fields.get(key).path("type").asText());
            }
        } else {
            for (var p : root.path("properties"))
                result.put(p.path("name").asText(), p.path("type").asText());
        }
        return result.toString();
    }

    public static String observe(String[] args) throws Exception {
        boolean schema = args[0].equals("schema");
        Path left = compile("left", false, false);
        Path right = compile("right", !schema, schema);
        String member = schema ? "micronaut-configuration-schemas/sample.Zeta.json" : "spring-configuration-metadata.json";
        byte[] a = Files.readAllBytes(left.resolve(member));
        byte[] b = Files.readAllBytes(right.resolve(member));
        if (args[0].equals("control"))
            return values(a, false) + "|" + values(b, false);
        return "equal=" + Arrays.equals(a, b) + "|left=" + values(a, schema) + "|right=" + values(b, schema) +
            "|bytes1=" + Base64.getEncoder().encodeToString(a) + "|bytes2=" + Base64.getEncoder().encodeToString(b);
    }
}
