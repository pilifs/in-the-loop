import java.io.ByteArrayOutputStream;
import java.io.OutputStream;
import java.net.URI;
import java.util.List;
import java.util.Locale;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.FileObject;
import javax.tools.ForwardingJavaFileManager;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileManager;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.ToolProvider;
import org.springframework.aot.generate.ValueCodeGenerator;

public class PublicCaller {
    private static class Expression extends SimpleJavaFileObject {
        private final String expression;

        Expression(String expression) {
            super(URI.create("string:///probe/Generated.java"), Kind.SOURCE);
            this.expression = expression;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return "package probe; public class Generated { public static Object read() { return "
                    + expression + "; } }";
        }
    }

    private static class Output extends ForwardingJavaFileManager<JavaFileManager> {
        private final ByteArrayOutputStream bytes = new ByteArrayOutputStream();

        Output(JavaFileManager manager) {
            super(manager);
        }

        @Override
        public JavaFileObject getJavaFileForOutput(Location location, String name,
                JavaFileObject.Kind kind, FileObject sibling) {
            return new SimpleJavaFileObject(URI.create("mem:///probe/Generated.class"), kind) {
                @Override
                public OutputStream openOutputStream() {
                    return bytes;
                }
            };
        }

        Class<?> load() {
            return new ClassLoader(ClassLoader.getPlatformClassLoader()) {
                Class<?> generated() {
                    return defineClass("probe.Generated", bytes.toByteArray(), 0, bytes.size());
                }
            }.generated();
        }
    }

    private static String compile(Object value) throws Exception {
        String expression = ValueCodeGenerator.withDefaults().generateCode(value).toString();
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("jdk.compiler is required");
        }
        var diagnostics = new DiagnosticCollector<JavaFileObject>();
        try (var output = new Output(compiler.getStandardFileManager(diagnostics, Locale.ROOT, null))) {
            boolean ok = compiler.getTask(null, output, diagnostics, List.of("-proc:none"), null,
                    List.of(new Expression(expression))).call();
            String status = "expression=[" + expression + "] compiled=" + ok;
            if (!ok) {
                var errors = diagnostics.getDiagnostics().stream()
                        .filter(d -> d.getKind() == Diagnostic.Kind.ERROR)
                        .map(Diagnostic::getCode).toList();
                return status + " errors=" + errors;
            }
            Object result = output.load().getMethod("read").invoke(null);
            boolean nan = (result instanceof Float f && Float.isNaN(f))
                    || (result instanceof Double d && Double.isNaN(d));
            return status + " type=" + result.getClass().getName() + " value=" + result + " nan=" + nan;
        }
    }

    public static String observe(String[] args) throws Exception {
        return switch (args[0]) {
            case "1" -> compile(Float.POSITIVE_INFINITY);
            case "2" -> compile(Float.NEGATIVE_INFINITY);
            case "3" -> compile(0.5f);
            case "4" -> compile(Double.NaN) + " / " + compile(Float.NaN);
            default -> throw new IllegalArgumentException(args[0]);
        };
    }
}
