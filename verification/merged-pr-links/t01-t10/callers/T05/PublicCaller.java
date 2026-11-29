package campaign;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.PrintStream;
import java.lang.reflect.InvocationTargetException;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.jar.*;
import org.springframework.boot.jarmode.tools.ToolsJarMode;

public class PublicCaller {
    static final String A = "META-INF/build/a.cdx.json", B = "WEB-INF/classes/META-INF/build/b.cdx.json";

    static void entry(JarOutputStream target, String name, byte[] bytes) throws Exception {
        target.putNextEntry(new JarEntry(name));
        target.write(bytes);
        target.closeEntry();
    }

    public static void observe(int id) throws Exception {
        Path original = Path.of(ToolsJarMode.class.getProtectionDomain().getCodeSource().getLocation().toURI());
        Path archive = Path.of("fixture.jar").toAbsolutePath(), destination = Path.of("result.json").toAbsolutePath();
        String location = id == 2 ? B : A;
        try (var source = new JarFile(original.toFile())) {
            Manifest manifest = new Manifest(source.getManifest());
            manifest.getMainAttributes().putValue("Sbom-Location", location);
            try (var target = new JarOutputStream(Files.newOutputStream(archive), manifest)) {
                var entries = source.entries();
                while (entries.hasMoreElements()) {
                    var item = entries.nextElement();
                    if (item.isDirectory() || item.getName().equalsIgnoreCase(JarFile.MANIFEST_NAME)) continue;
                    try (var bytes = source.getInputStream(item)) { entry(target, item.getName(), bytes.readAllBytes()); }
                }
                entry(target, A, "{\"id\":\"A\",\r\n\"version\":1}\r\n".getBytes(StandardCharsets.UTF_8));
                entry(target, B, "{\"version\":2,\"id\":\"B\"}".getBytes(StandardCharsets.UTF_8));
            }
        }
        var urls = new ArrayList<URL>();
        urls.add(archive.toUri().toURL());
        for (String p : System.getProperty("java.class.path").split(File.pathSeparator)) urls.add(Path.of(p).toUri().toURL());
        byte[] beforeA, beforeB;
        try (var reader = new JarFile(archive.toFile()); var a = reader.getInputStream(reader.getJarEntry(A));
             var b = reader.getInputStream(reader.getJarEntry(B))) {
            beforeA = a.readAllBytes();
            beforeB = b.readAllBytes();
        }
        byte[] expected = location.equals(A) ? beforeA : beforeB;
        var bytes = new ByteArrayOutputStream();
        var digest = MessageDigest.getInstance("SHA-256");
        byte[] originalBytes = digest.digest(Files.readAllBytes(archive));
        try (var loader = new URLClassLoader(urls.toArray(URL[]::new), ClassLoader.getPlatformClassLoader());
             var capture = new PrintStream(bytes, true, StandardCharsets.UTF_8)) {
            var type = loader.loadClass(ToolsJarMode.class.getName());
            if (!Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI()).equals(archive))
                throw new IllegalStateException("Tools did not load from the fixture archive");
            Evidence.bind(type);
            var mode = type.getConstructor(loader.loadClass("org.springframework.boot.jarmode.tools.Context"), PrintStream.class)
                    .newInstance(null, capture);
            String[] args = switch (id) {
                case 3 -> new String[]{"help"};
                case 4, 5 -> new String[]{"sbom", "--destination", destination.toString()};
                default -> new String[]{"sbom"};
            };
            try {
                type.getMethod("run", String.class, String[].class).invoke(mode, "tools", args);
                Evidence.field("exit", "returned");
            }
            catch (InvocationTargetException invocation) {
                Throwable failure = invocation.getCause();
                Evidence.field("exit", failure.getClass().getName());
                while (failure.getCause() != null) failure = failure.getCause();
                Evidence.field("rootCause", failure.getClass().getName());
            }
        }
        var output = bytes.toString(StandardCharsets.UTF_8);
        Evidence.field("stdoutBytes", Base64.getEncoder().encodeToString(bytes.toByteArray()));
        Evidence.field("unknown", output.startsWith("Error: Unknown command \"sbom\""));
        Evidence.field("help", output.contains("Available commands:"));
        if (id == 3) Evidence.field("commands", String.join(",", output.lines().dropWhile(s -> !s.equals("Available commands:"))
                .skip(1).filter(s -> s.startsWith("  ")).map(s -> s.trim().split("\\s+", 2)[0]).toList()));
        else {
            Evidence.field("fileExists", Files.isRegularFile(destination));
            byte[] actual = id >= 4 && Files.exists(destination) ? Files.readAllBytes(destination) : bytes.toByteArray();
            if (id >= 4 && Files.exists(destination)) Evidence.field("fileBytes", Base64.getEncoder().encodeToString(actual));
            Evidence.field("matchesArchive", Arrays.equals(expected, actual));
            if (id == 5) {
                Evidence.field("sourceBytesPreserved", Arrays.equals(originalBytes, digest.digest(Files.readAllBytes(archive))));
                try (var after = new JarFile(archive.toFile()); var a = after.getInputStream(after.getJarEntry(A));
                     var b = after.getInputStream(after.getJarEntry(B))) {
                    Evidence.field("bothEntriesReadable", Arrays.equals(beforeA, a.readAllBytes())
                            && Arrays.equals(beforeB, b.readAllBytes()));
                }
            }
        }
    }
}
