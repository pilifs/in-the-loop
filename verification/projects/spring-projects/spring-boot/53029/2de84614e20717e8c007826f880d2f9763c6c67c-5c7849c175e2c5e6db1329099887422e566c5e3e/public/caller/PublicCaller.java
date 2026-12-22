import java.io.IOException;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileSystemException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.logging.FileHandler;
import java.util.logging.Formatter;
import java.util.logging.Level;
import java.util.logging.LogManager;
import java.util.logging.LogRecord;
import java.util.logging.Logger;
import java.util.stream.Stream;

import org.springframework.boot.logging.LogFile;
import org.springframework.boot.logging.LoggingInitializationContext;
import org.springframework.boot.logging.java.JavaLoggingSystem;
import org.springframework.mock.env.MockEnvironment;

public class PublicCaller {
    static final String KEY = "java.util.logging.FileHandler.pattern";

    /** The two characters the directory of U19.2 is made of, written by code point so that this source stays ASCII. */
    static final String CJK = new String(new int[] { 0x65E5, 0x5FD7 }, 0, 2);

    static final String CAFE = "caf" + (char) 0xE9;

    /**
     * An ASCII root under the JVM's temporary folder, with the two-line template of the brief in it. The scenario
     * needs a UTF-8 JVM and a root without JUL pattern tokens: both are checked here, inside the observation process.
     */
    static Path root() throws IOException {
        String jnu = System.getProperty("sun.jnu.encoding");
        if (!Charset.defaultCharset().equals(StandardCharsets.UTF_8) || !"UTF-8".equals(jnu)) {
            throw new IllegalStateException("precondition: not a UTF-8 JVM (" + Charset.defaultCharset() + ", " + jnu + ")");
        }
        Path root = Path.of(System.getProperty("java.io.tmpdir")).toAbsolutePath().normalize().resolve("u19");
        String text = root.toString();
        if (!text.chars().allMatch((unit) -> unit > 0x20 && unit < 0x7f) || text.indexOf('%') >= 0 || text.indexOf('\\') >= 0
                || text.indexOf('$') >= 0 || text.indexOf(':') >= 0) {
            throw new IllegalStateException("precondition: the temporary root is not plain ASCII without pattern tokens");
        }
        Files.createDirectory(root);
        Files.writeString(root.resolve("jul.properties"), "handlers=\n" + KEY + "=${LOG_FILE}\n", StandardCharsets.US_ASCII);
        return root;
    }

    /** Create the directory and read its name back from the file system, which must have kept every character. */
    static Path directory(Path root, String name) throws IOException {
        Path made = Files.createDirectory(root.resolve(name));
        try (Stream<Path> listed = Files.list(root)) {
            if (listed.noneMatch((path) -> path.getFileName().toString().equals(name))) {
                throw new IllegalStateException("precondition: the file system did not keep the directory's name");
            }
        }
        return made;
    }

    /** What reading the path's UTF-8 bytes as ISO-8859-1 gives: computed by the JDK, with no class under review. */
    static String misread(String path) {
        return new String(path.getBytes(StandardCharsets.UTF_8), StandardCharsets.ISO_8859_1);
    }

    /** Start a new JavaLoggingSystem on the template (or on Boot's packaged defaults) with this directory as logging.file.path. */
    static JavaLoggingSystem start(Path root, String directory, boolean template) {
        MockEnvironment env = new MockEnvironment().withProperty("logging.file.path", directory);
        JavaLoggingSystem system = new JavaLoggingSystem(PublicCaller.class.getClassLoader());
        system.beforeInitialize();
        String location = template ? root.resolve("jul.properties").toUri().toString() : null;
        system.initialize(new LoggingInitializationContext(env), location, LogFile.get(env));
        return system;
    }

    static void stop(JavaLoggingSystem system) {
        system.getShutdownHandler().run();
        system.cleanUp();
    }

    /** A path below the root as {@code <root>/...}, every character outside printable ASCII as its code unit. */
    static String shown(Path root, String path) {
        if (path == null) {
            return "null";
        }
        String prefix = root + "/";
        return path.startsWith(prefix) ? "<root>/" + Recorder.text(path.substring(prefix.length())) : "elsewhere:" + Recorder.text(path);
    }

    static String pattern(Path root, String name, String file) {
        String found = LogManager.getLogManager().getProperty(KEY);
        String intended = root + "/" + name + "/" + file;
        return "pattern=" + shown(root, found) + " / intended=" + intended.equals(found) + " / latin1Misreading="
                + misread(intended).equals(found);
    }

    static String absentOrPresent(Path path) {
        return Files.exists(path) ? "present" : "absent";
    }

    static String read(Path root, String name) throws IOException {
        JavaLoggingSystem system = start(root, directory(root, name).toString(), true);
        try {
            return pattern(root, name, "spring.log");
        }
        finally {
            stop(system);
        }
    }

    /** U19.4: a default FileHandler consumes the installed pattern. Its one-line formatter makes the file's bytes known. */
    static String handler(Path root) throws IOException {
        JavaLoggingSystem system = start(root, directory(root, CAFE).toString(), true);
        try {
            String installed = pattern(root, CAFE, "spring.log");
            String opened;
            try {
                FileHandler handler = new FileHandler();
                try {
                    handler.setFormatter(new Formatter() {
                        @Override
                        public String format(LogRecord record) {
                            return record.getMessage() + "\n";
                        }
                    });
                    handler.publish(new LogRecord(Level.INFO, "probe-31"));
                }
                finally {
                    handler.close();
                }
                opened = "opened, published 1 record, closed";
            }
            catch (IOException ex) {
                Throwable cause = ex.getCause();
                String file = (ex instanceof FileSystemException failed) ? shown(root, failed.getFile()) : "n/a";
                opened = "open threw " + ex.getClass().getName() + " cause=" + ((cause == null) ? "null" : cause.getClass().getName())
                        + " file=" + file;
            }
            Path intended = root.resolve(CAFE).resolve("spring.log");
            String file = Files.exists(intended) ? "present text=" + Recorder.text(Files.readString(intended)) : "absent";
            return installed + " / " + opened + " / intendedFile=" + file + " / misdecodedDirectory="
                    + absentOrPresent(Path.of(misread(root.resolve(CAFE).toString())));
        }
        finally {
            stop(system);
        }
    }

    /** Boot's packaged logging-file.properties, as an application that sets only logging.file.path gets it. */
    static String packaged(Path root) throws IOException {
        Path directory = directory(root, CAFE);
        JavaLoggingSystem system = start(root, directory.toString(), false);
        boolean stopped = false;
        try {
            String installed = pattern(root, CAFE, "spring.log");
            Logger.getLogger("brief.u19").info("probe-32");
            List<String> handlers = Arrays.stream(LogManager.getLogManager().getLogger("").getHandlers())
                .map((handler) -> handler.getClass().getName()).toList();
            // The shutdown handler resets the JDK's manager, which closes the file before it is read.
            stop(system);
            stopped = true;
            List<String> files;
            try (Stream<Path> listed = Files.list(directory)) {
                files = listed.map((path) -> path.getFileName().toString()).sorted().toList();
            }
            long lines = 0;
            for (String name : files) {
                lines += Files.readAllLines(directory.resolve(name)).stream().filter((line) -> line.contains("probe-32")).count();
            }
            return installed + " / rootHandlers=" + handlers + " / filesInIntendedDirectory=" + files + " probeLines=" + lines
                    + " / misdecodedDirectory=" + absentOrPresent(Path.of(misread(directory.toString())));
        }
        finally {
            if (!stopped) {
                stop(system);
            }
        }
    }

    /**
     * Every Unicode scalar value from U+0080 up, 1,024 to a directory name, each name on a new JavaLoggingSystem.
     * No directory is created: the pattern is read, never opened.
     */
    static String sweep(Path root) {
        int names = 0;
        int asIntended = 0;
        int asMisread = 0;
        int other = 0;
        long points = 0;
        long kept = 0;
        int firstLost = -1;
        StringBuilder name = new StringBuilder();
        int first = -1;
        int held = 0;
        for (int point = 0x80; point <= Character.MAX_CODE_POINT; point++) {
            if (point >= Character.MIN_SURROGATE && point <= Character.MAX_SURROGATE) {
                continue;
            }
            if (held == 0) {
                first = point;
            }
            name.appendCodePoint(point);
            held++;
            if (held < 1024 && point != 0xFFFF && point != Character.MAX_CODE_POINT) {
                continue;
            }
            JavaLoggingSystem system = start(root, root + "/" + name, true);
            try {
                String found = LogManager.getLogManager().getProperty(KEY);
                String intended = root + "/" + name + "/spring.log";
                names++;
                points += held;
                if (intended.equals(found)) {
                    asIntended++;
                    kept += held;
                }
                else {
                    firstLost = (firstLost < 0) ? first : firstLost;
                    if (misread(intended).equals(found)) {
                        asMisread++;
                    }
                    else {
                        other++;
                    }
                }
            }
            finally {
                stop(system);
            }
            name.setLength(0);
            held = 0;
        }
        return "names=" + names + " codePoints=" + points + " / asIntended=" + asIntended + " codePointsKept=" + kept
                + " / asLatin1Misreading=" + asMisread + " / other=" + other + " / firstLost="
                + ((firstLost < 0) ? "none" : String.format("U+%04X", firstLost));
    }

    public static String observe(String[] args) throws IOException {
        try (JulState jul = JulState.capture()) {
            Path root = root();
            return switch (args[0]) {
                case "cafe-accent" -> read(root, CAFE);
                case "cjk" -> read(root, CJK);
                case "ascii" -> read(root, "cafe");
                case "handler" -> handler(root);
                case "packaged" -> packaged(root);
                case "sweep" -> sweep(root);
                default -> throw new IllegalArgumentException(args[0]);
            };
        }
    }
}
