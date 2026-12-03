import java.io.InputStream;
import java.net.JarURLConnection;
import java.net.URL;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.jar.*;
import org.apache.logging.log4j.util.StackLocator;

public class PublicCaller {
    static class Frame {
        static Class<?> read() { return StackLocator.getInstance().getCallerClass(1); }
    }
    static String hash(InputStream stream) throws Exception {
        try (InputStream in = stream) {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] b = new byte[4096];
            int n;
            while ((n = in.read(b)) != -1) digest.update(b, 0, n);
            StringBuilder out = new StringBuilder();
            for (byte v : digest.digest()) out.append(String.format("%02x", v & 255));
            return out.toString();
        }
    }
    public static String observe(String[] args) throws Exception {
        String type = "org/apache/logging/log4j/util/StackLocator.class";
        URL selected = StackLocator.class.getResource("StackLocator.class");
        JarURLConnection loc = (JarURLConnection) selected.openConnection();
        String name = loc.getEntryName();
        try (JarFile jar = new JarFile(new java.io.File(loc.getJarFileURL().toURI()))) {
            String base = hash(jar.getInputStream(jar.getJarEntry(type)));
            String v9 = hash(jar.getInputStream(jar.getJarEntry("META-INF/versions/9/" + type)));
            if (args[0].equals("base")) {
                Path jdk = Path.of(System.getProperty("java.home")).getParent().resolve("8.0.512.0+9-tem");
                if (!hash(Files.newInputStream(jdk.resolve("release"))).equals("b965ee876a40eb8b76e7146403b3efc54e309ebd573064a18c7b87665ce4d89e"))
                    throw new IllegalStateException("base release differs from the registered setup");
                String api = Path.of(loc.getJarFileURL().toURI()).toString();
                Path dest = Files.createDirectory(Path.of("base-caller"));
                Process compile = new ProcessBuilder(jdk.resolve("bin/javac").toString(), "-proc:none", "-cp", api,
                    "-d", dest.toString(), "fixtures/LegacyFrame.java").redirectError(ProcessBuilder.Redirect.INHERIT).start();
                if (compile.waitFor() != 0) throw new IllegalStateException("base caller did not compile");
                Process run = new ProcessBuilder(jdk.resolve("bin/java").toString(), "-cp", dest + java.io.File.pathSeparator + api,
                    "LegacyFrame").redirectError(ProcessBuilder.Redirect.INHERIT).start();
                String result = new String(run.getInputStream().readAllBytes(), java.nio.charset.StandardCharsets.UTF_8);
                if (run.waitFor() != 0) throw new IllegalStateException("base caller did not return");
                if (!result.endsWith("|baseSha256=" + base)) throw new IllegalStateException("unexpected base member bytes");
                return result;
            }
            if (args[0].equals("layout")) {
                URL coreUrl = org.apache.logging.log4j.core.LoggerContext.class.getProtectionDomain().getCodeSource().getLocation();
                try (JarFile core = new JarFile(Path.of(coreUrl.toURI()).toFile())) {
                    int pairs = 0;
                    for (String member : new String[]{"impl/ExtendedStackTraceElement", "jackson/ExtendedStackTraceElementMixIn",
                            "jackson/Log4jStackTraceElementDeserializer", "jackson/StackTraceElementMixIn", "util/internal/UnsafeUtil"}) {
                        String path = "org/apache/logging/log4j/core/" + member + ".class";
                        if (core.getJarEntry(path) != null && core.getJarEntry("META-INF/versions/9/" + path) != null) pairs++;
                    }
                    return "multi=" + jar.getManifest().getMainAttributes().getValue("Multi-Release") + "|distinct=" + !base.equals(v9)
                        + "|coreMulti=" + core.getManifest().getMainAttributes().getValue("Multi-Release") + "|corePairs=" + pairs;
                }
            }
            Class<?> actual = Frame.read();
            return "frame=" + (actual == Frame.class) + "|entry=" + name + "|sha256=" + hash(selected.openStream());
        }
    }
}
