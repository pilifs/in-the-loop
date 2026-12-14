import java.net.JarURLConnection;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.stream.Collectors;
import javax.tools.ToolProvider;
import org.springframework.core.type.classreading.MetadataReaderFactory;

public class PublicCaller {
    private static String jarMember(String simpleName) throws Exception {
        var resource = MetadataReaderFactory.class.getResource(simpleName + ".class");
        var connection = (JarURLConnection) resource.openConnection();
        return connection.getJarEntry().getRealName();
    }

    private static String digest(Path file) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(file)));
    }

    public static String observe(String[] args) throws Exception {
        var compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null || Runtime.version().feature() != 25) {
            throw new IllegalStateException("requires a full JDK 25");
        }
        Path classes = Files.createDirectory(Path.of("classes"));
        int exit = compiler.run(null, null, null, "-proc:none", "-d", classes.toString(),
                "fixtures/Tag.java", "fixtures/" + args[0] + "/Probe.java");
        if (exit != 0) {
            throw new IllegalStateException("probe compiler exit " + exit);
        }
        try (var loader = new URLClassLoader(new URL[]{classes.toUri().toURL()}, PublicCaller.class.getClassLoader())) {
            Class<?> probe = loader.loadClass("demo.Probe");
            var factory = MetadataReaderFactory.create(probe.getClassLoader());
            var metadata = factory.getMetadataReader("demo.Probe").getAnnotationMetadata();
            var methods = metadata.getAnnotatedMethods("demo.Tag");
            if (methods.size() != 1) {
                return "count=" + methods.size();
            }
            var method = methods.iterator().next();
            String rendered = method.toString();
            String returnName = method.getReturnTypeName();
            var reflected = probe.getDeclaredMethods();
            if (reflected.length != 1 || !reflected[0].getName().equals(method.getMethodName())
                    || reflected[0].getDeclaredAnnotations().length != 1
                    || reflected[0].getDeclaredAnnotations()[0].annotationType() != loader.loadClass("demo.Tag")) {
                throw new IllegalStateException("wrong reflected method or marker");
            }
            String parameters = Arrays.stream(reflected[0].getParameterTypes())
                    .map(Class::getTypeName).collect(Collectors.joining(",", "(", ")"));
            String signature = "public java.lang.String demo.Probe.sample" + parameters;
            return "count=1 text=" + rendered + " return=" + returnName + " reflection=" + parameters
                    + " agrees=" + rendered.equals(signature) + " factory=" + factory.getClass().getSimpleName()
                    + " method=" + method.getClass().getSimpleName()
                    + " delegate=" + jarMember("MetadataReaderFactoryDelegate")
                    + " provider=" + jarMember("ClassFileMethodMetadata")
                    + " probeSha256=" + digest(classes.resolve("demo/Probe.class"))
                    + " tagSha256=" + digest(classes.resolve("demo/Tag.class"));
        }
    }
}
