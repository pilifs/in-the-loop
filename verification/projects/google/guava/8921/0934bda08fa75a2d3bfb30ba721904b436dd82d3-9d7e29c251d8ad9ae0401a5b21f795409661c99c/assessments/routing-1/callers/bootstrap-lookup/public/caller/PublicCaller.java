import java.lang.module.ModuleFinder;
import java.lang.module.ModuleReference;
import java.lang.reflect.Method;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.TreeSet;
import java.util.concurrent.Callable;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedFrame;
import jdk.jfr.consumer.RecordingFile;

public class PublicCaller {
    private static final String TARGET = "com.google.common.base.Throwables";
    private static final String LEGACY = "sun.misc.SharedSecrets";

    // Record only throws made by the exact legacy lookup on this thread during this public call.
    private static String traced(Callable<String> action, boolean fromGuava) throws Exception {
        long thread = Thread.currentThread().getId();
        Path file = Files.createTempFile("lookup", ".jfr");
        try (Recording recording = new Recording()) {
            recording.enable("jdk.JavaExceptionThrow").withStackTrace();
            recording.start();
            String value = action.call();
            recording.stop();
            recording.dump(file);
            List<String> sites = new ArrayList<>();
            for (RecordedEvent event : RecordingFile.readAllEvents(file)) {
                if (!event.getEventType().getName().equals("jdk.JavaExceptionThrow")
                        || event.getThread().getJavaThreadId() != thread
                        || !event.getClass("thrownClass").getName().equals("java.lang.ClassNotFoundException")
                        || !LEGACY.equals(String.valueOf(event.getString("message")).replace('/', '.'))) continue;
                if (event.getStackTrace() == null) throw new IllegalStateException("missing lookup stack");
                List<RecordedFrame> frames = event.getStackTrace().getFrames();
                for (int i = 1; i < frames.size(); i++) {
                    var invoke = frames.get(i - 1).getMethod();
                    var site = frames.get(i).getMethod();
                    String owner = site.getType().getName();
                    if (!invoke.getType().getName().equals("java.lang.Class") || !invoke.getName().equals("forName")) continue;
                    boolean expectedSite = fromGuava
                        ? (owner.equals(TARGET) || owner.equals(TARGET + "$JlaHolder")) && site.getName().equals("getJla")
                        : owner.equals("PublicCaller") && site.getName().equals("bootstrapControl");
                    if (expectedSite) sites.add(owner + "#" + site.getName());
                }
            }
            return value + "@" + String.join(",", sites);
        } finally {
            Files.deleteIfExists(file);
        }
    }

    private static String calls(URL jar, boolean record) throws Exception {
        try (URLClassLoader loader = new URLClassLoader(new URL[]{jar}, ClassLoader.getPlatformClassLoader())) {
            Class<?> type = Class.forName(TARGET, false, loader);
            if (type.getClassLoader() != loader || !jar.equals(type.getProtectionDomain().getCodeSource().getLocation())) {
                throw new IllegalStateException("Guava provider");
            }
            Method root = type.getMethod("getRootCause", Throwable.class);
            Method lazy = type.getMethod("lazyStackTraceIsLazy");
            Throwable terminal = new Exception("terminal");
            Throwable head = new Exception("outer", terminal);
            Callable<String> first = () -> "root=" + (root.invoke(null, head) == terminal);
            Callable<String> second = () -> "lazy=" + lazy.invoke(null);
            return record ? traced(first, true) + "|" + traced(second, true) : first.call() + "|" + second.call();
        }
    }

    private static String bootstrapControl() throws Exception {
        Class<?> string = Class.forName("java.lang.String", false, null);
        String outcome;
        try {
            Class.forName(LEGACY, false, null);
            outcome = "found";
        } catch (ClassNotFoundException expected) {
            outcome = expected.getClass().getSimpleName();
        }
        TreeSet<String> positive = new TreeSet<>();
        TreeSet<String> legacy = new TreeSet<>();
        for (ModuleReference module : ModuleFinder.ofSystem().findAll()) {
            try (var reader = module.open()) {
                if (reader.find("java/lang/String.class").isPresent()) positive.add(module.descriptor().name());
                if (reader.find("sun/misc/SharedSecrets.class").isPresent()) legacy.add(module.descriptor().name());
            }
        }
        return "bootstrapString=" + (string == String.class && string.getClassLoader() == null)
            + "|legacy=" + outcome + "|modules=" + positive + "/" + legacy;
    }

    public static String observe(String[] args) throws Exception {
        URL jar = Class.forName(TARGET, false, PublicCaller.class.getClassLoader())
            .getProtectionDomain().getCodeSource().getLocation();
        if (args.length == 1 && args[0].equals("jdk-control")) return traced(PublicCaller::bootstrapControl, false);
        if (args.length != 1 || !args[0].equals("public")) throw new IllegalArgumentException("unknown history");
        return calls(jar, false) + "|" + calls(jar, true);
    }
}
