import java.io.IOException;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.Charset;
import java.nio.file.Files;
import java.nio.file.Path;

/**
 * Rendering and resource roots shared by the U11 to U15 callers (EW-1 to EW-3 of the brief).
 * It uses the JDK alone, so no class of the module under review decides what is shown or which bytes are supplied.
 */
public final class Recorder {
    private Recorder() {
    }

    /** Printable ASCII as it is, a backslash doubled, every other UTF-16 unit as its four hex digits. */
    static String text(String value) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < value.length(); i++) {
            char unit = value.charAt(i);
            if (unit == 92) {
                out.append((char) 92).append((char) 92);
            } else if (unit < 0x20 || unit > 0x7e) {
                out.append((char) 92).append('u').append(String.format("%04X", (int) unit));
            } else {
                out.append(unit);
            }
        }
        return out.toString();
    }

    /** A string with its length first, so that an empty string, a fallback and null stay distinct. */
    static String string(String value) {
        return (value == null) ? "null" : "String(" + value.length() + ")=" + text(value);
    }

    /** Bytes as two upper-case hex digits each, with their count first. */
    static String bytes(byte[] data) {
        StringBuilder out = new StringBuilder("(" + data.length + ")=");
        for (int i = 0; i < data.length; i++) {
            out.append(i == 0 ? "" : " ").append(String.format("%02X", data[i] & 0xff));
        }
        return out.toString();
    }

    /** Unicode code points in order, so that one character read as two is visible. */
    static String codePoints(String value) {
        StringBuilder out = new StringBuilder();
        value.codePoints().forEach((point) -> out.append(out.isEmpty() ? "" : " ").append(String.format("U+%04X", point)));
        return out.toString();
    }

    /** The thrown type and the type of its cause, kept apart from any value. */
    static String thrown(Throwable ex) {
        Throwable cause = ex.getCause();
        return "threw " + ex.getClass().getName() + " cause=" + (cause == null ? "null" : cause.getClass().getName());
    }

    /** A new, empty resource root in the working directory of this JVM. It fails if the folder is already there. */
    static Path root(String name) throws IOException {
        return Files.createDirectory(Path.of(name).toAbsolutePath());
    }

    /** Write one resource in the given charset and return its name with the bytes written. */
    static String put(Path root, String name, String content, Charset charset) throws IOException {
        byte[] data = content.getBytes(charset);
        Path file = root.resolve(name);
        Files.createDirectories(file.getParent());
        Files.write(file, data);
        return text(name) + bytes(data);
    }

    /** A class loader of its own over one resource root, with the caller's loader as its parent. */
    static URLClassLoader loader(Path root, ClassLoader parent) throws IOException {
        return new URLClassLoader(new URL[] { root.toUri().toURL() }, parent);
    }
}
