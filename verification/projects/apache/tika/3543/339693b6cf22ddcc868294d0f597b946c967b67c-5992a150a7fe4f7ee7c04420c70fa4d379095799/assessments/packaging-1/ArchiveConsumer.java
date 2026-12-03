import java.lang.annotation.Annotation;
import java.lang.reflect.Method;
import java.nio.file.Path;

// A downstream JVM inspects only the named test archive and its runtime classpath.
public final class ArchiveConsumer {
    public static void main(String[] args) throws Exception {
        Path expected = Path.of(args[0]).toRealPath();
        Class<?> suite = Class.forName(args[1], false, ArchiveConsumer.class.getClassLoader());
        Path provider = Path.of(suite.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath();
        if (!provider.equals(expected)) {
            throw new IllegalStateException("the test class came from another artifact");
        }
        for (int index = 2; index < args.length; index++) {
            String status = "absent";
            try {
                Method method = suite.getDeclaredMethod(args[index]);
                status = "unannotated";
                for (Annotation annotation : method.getDeclaredAnnotations()) {
                    if (annotation.annotationType().getName().equals("org.junit.jupiter.api.Test")) {
                        status = "junit-test";
                    }
                }
            } catch (NoSuchMethodException absent) {
                // Absence is an observable outcome on the original parent artifact.
            }
            System.out.println(args[index] + "=" + status);
        }
    }
}
