import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.concurrent.Callable;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;
import java.util.jar.JarOutputStream;
import java.util.zip.CRC32;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

import org.springframework.boot.loader.jar.NestedJarFile;
import org.springframework.boot.loader.zip.ZipContent;

/**
 * Reads the comment of an archive through Boot's ZIP view, through Boot's JAR view and through the JDK's JarFile.
 * Every archive is written here with the JDK alone. The one-entry archive with independently opened readers follows
 * examples/629-boot-nested-jar-stream-cursor; what is read is the comment, where that example read a stream.
 */
public class PublicCaller {

    /** One fixed entry time, so the same input gives the same bytes in every JVM. */
    private static final long TIME = 1_600_000_000_000L;

    private static final String ENTRY = "1.dat";

    /** The brief's archive: a JarOutputStream without a manifest that writes 1.dat with one data byte. */
    static byte[] archive(String entryComment, String archiveComment) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (JarOutputStream jar = new JarOutputStream(bytes)) {
            if (archiveComment != null) {
                jar.setComment(archiveComment);
            }
            ZipEntry entry = new ZipEntry(ENTRY);
            entry.setTime(TIME);
            if (entryComment != null) {
                entry.setComment(entryComment);
            }
            jar.putNextEntry(entry);
            jar.write(1);
            jar.closeEntry();
        }
        return bytes.toByteArray();
    }

    /** A container that stores the given archive unchanged under a name, as an executable archive stores a library. */
    static byte[] containerOfArchive(String name, byte[] nested, String archiveComment) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (ZipOutputStream zip = new ZipOutputStream(bytes)) {
            if (archiveComment != null) {
                zip.setComment(archiveComment);
            }
            CRC32 crc = new CRC32();
            crc.update(nested);
            ZipEntry entry = new ZipEntry(name);
            entry.setTime(TIME);
            entry.setMethod(ZipEntry.STORED);
            entry.setSize(nested.length);
            entry.setCompressedSize(nested.length);
            entry.setCrc(crc.getValue());
            zip.putNextEntry(entry);
            zip.write(nested);
            zip.closeEntry();
        }
        return bytes.toByteArray();
    }

    /** A container with a directory entry and 1.dat inside it, as an executable archive holds its classes. */
    static byte[] containerOfDirectory(String directory) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (ZipOutputStream zip = new ZipOutputStream(bytes)) {
            ZipEntry folder = new ZipEntry(directory);
            folder.setTime(TIME);
            zip.putNextEntry(folder);
            zip.closeEntry();
            ZipEntry entry = new ZipEntry(directory + ENTRY);
            entry.setTime(TIME);
            zip.putNextEntry(entry);
            zip.write(1);
            zip.closeEntry();
        }
        return bytes.toByteArray();
    }

    /**
     * The length the archive's end record gives for its comment, read from the bytes with no reader of either library:
     * the two bytes at offset 20 of the last record that starts with PK\5\6.
     */
    static int declaredCommentLength(byte[] zip) {
        for (int at = zip.length - 22; at >= 0; at--) {
            if (zip[at] == 0x50 && zip[at + 1] == 0x4b && zip[at + 2] == 5 && zip[at + 3] == 6) {
                int length = (zip[at + 20] & 0xff) | ((zip[at + 21] & 0xff) << 8);
                if (at + 22 + length == zip.length) {
                    return length;
                }
            }
        }
        throw new IllegalStateException("no end record");
    }

    static Path write(String name, byte[] bytes) throws IOException {
        Path folder = Files.createTempDirectory("archives");
        return Files.write(folder.resolve(name), bytes);
    }

    /** One read: the value, or the exception with every cause and message. The read itself decides which. */
    static String read(Callable<String> comment) {
        try {
            return text(comment.call());
        }
        catch (Throwable ex) {
            StringBuilder out = new StringBuilder("throws ");
            int depth = 0;
            for (Throwable at = ex; at != null && depth < 8; at = at.getCause(), depth++) {
                out.append(depth == 0 ? "" : " caused by ").append(at.getClass().getName()).append('(')
                    .append(at.getMessage() == null ? "no message" : Recorder.text(at.getMessage())).append(')');
            }
            return out.toString();
        }
    }

    static String text(String value) {
        return value == null ? "null" : "String(" + value.length() + ")=" + Recorder.text(value);
    }

    static String hex(byte[] bytes) {
        return Recorder.bytes(bytes);
    }

    /** What the JDK reads from the same file: the archive comment, the entry's comment and the entry's data. */
    static String jdk(Path file, String entryName) throws IOException {
        try (JarFile jar = new JarFile(file.toFile())) {
            return jdk(jar, entryName);
        }
    }

    static String jdk(JarFile jar, String entryName) throws IOException {
        JarEntry entry = jar.getJarEntry(entryName);
        String data;
        try (InputStream in = jar.getInputStream(entry)) {
            data = hex(in.readAllBytes());
        }
        return "comment " + text(jar.getComment()) + ", " + entryName + " comment " + text(entry.getComment()) + " data " + data;
    }

    /** The entry through Boot's ZIP view after the comment was read: found or not, its size, and its own comment. */
    static String bootEntry(ZipContent zip) {
        ZipContent.Entry entry = zip.getEntry(ENTRY);
        if (entry == null) {
            return ENTRY + " not found";
        }
        ZipEntry copy = entry.as((String name) -> new ZipEntry(name));
        return ENTRY + " found, size " + entry.getUncompressedSize() + ", comment " + text(copy.getComment());
    }

    /** The entry through Boot's JAR view after the comment was read. */
    static String bootEntry(JarFile jar) throws IOException {
        JarEntry entry = jar.getJarEntry(ENTRY);
        if (entry == null) {
            return ENTRY + " not found";
        }
        try (InputStream in = jar.getInputStream(entry)) {
            return ENTRY + " found, data " + hex(in.readAllBytes());
        }
    }

    public static String observe(String[] args) throws Exception {
        String history = args[0];
        switch (history) {
            case "no comment":
                return direct(archive(null, null));
            case "entry comment only":
                return direct(archive("entry-note", null));
            case "archive comment outer":
                return direct(archive(null, "outer"));
            case "JAR view of the stored original":
                return nestedArchive();
            case "JAR view of a directory":
                return nestedDirectory();
            case "closed":
                return closed();
            default:
                throw new IllegalArgumentException(history);
        }
    }

    /** Boot's ZIP view on the file itself, with the JDK's reader open on the same file at the same time. */
    private static String direct(byte[] bytes) throws Exception {
        Path file = write("original.jar", bytes);
        String boot;
        String jdk;
        try (ZipContent zip = ZipContent.open(file); JarFile reader = new JarFile(file.toFile())) {
            boot = "kind " + zip.getKind() + ", comment " + read(zip::getComment) + ", then " + bootEntry(zip);
            jdk = jdk(reader, ENTRY);
        }
        return "end record declares a comment of " + declaredCommentLength(bytes) + " bytes; Boot ZipContent: " + boot + "; JDK JarFile: " + jdk;
    }

    /**
     * The original archive, byte for byte, stored in a container whose own comment is `container`, and read through
     * the public constructor NestedJarFile(File, String). The JDK reads the original file itself at the same time.
     */
    private static String nestedArchive() throws Exception {
        byte[] original = archive(null, null);
        byte[] outer = containerOfArchive("lib/original.jar", original, "container");
        Path file = write("original.jar", original);
        Path container = write("container.jar", outer);
        boolean same;
        try (JarFile reader = new JarFile(container.toFile()); InputStream in = reader.getInputStream(reader.getEntry("lib/original.jar"))) {
            same = Arrays.equals(in.readAllBytes(), original);
        }
        String kind;
        try (ZipContent zip = ZipContent.open(container, "lib/original.jar")) {
            kind = String.valueOf(zip.getKind());
        }
        String boot;
        String jdk;
        try (NestedJarFile nested = new NestedJarFile(container.toFile(), "lib/original.jar"); JarFile reader = new JarFile(file.toFile())) {
            boot = "kind " + kind + ", comment " + read(nested::getComment) + ", then " + bootEntry(nested);
            jdk = jdk(reader, ENTRY);
        }
        return "the stored entry equals the original file: " + same + "; original end record declares " + declaredCommentLength(original)
                + " bytes, container end record declares " + declaredCommentLength(outer) + "; Boot NestedJarFile(container, lib/original.jar): " + boot
                + "; JDK JarFile(original): " + jdk + "; JDK JarFile(container): comment " + containerComment(container);
    }

    private static String containerComment(Path container) throws IOException {
        try (JarFile reader = new JarFile(container.toFile())) {
            return text(reader.getComment());
        }
    }

    /** A directory of a container without a comment, read as a JAR: how an executable archive's classes are read. */
    private static String nestedDirectory() throws Exception {
        byte[] outer = containerOfDirectory("classes/");
        Path container = write("container.jar", outer);
        String kind;
        try (ZipContent zip = ZipContent.open(container, "classes/")) {
            kind = String.valueOf(zip.getKind());
        }
        String boot;
        try (NestedJarFile nested = new NestedJarFile(container.toFile(), "classes/")) {
            boot = "kind " + kind + ", comment " + read(nested::getComment) + ", then " + bootEntry(nested);
        }
        return "container end record declares " + declaredCommentLength(outer) + " bytes; Boot NestedJarFile(container, classes/): " + boot
                + "; JDK JarFile(container): " + jdk(container, "classes/" + ENTRY);
    }

    /** The comment of content that was closed, and of the same path opened again. */
    private static String closed() throws Exception {
        byte[] bytes = archive(null, null);
        Path file = write("original.jar", bytes);
        ZipContent zip = ZipContent.open(file);
        zip.close();
        String afterClose = read(zip::getComment);
        String reopened;
        try (ZipContent again = ZipContent.open(file)) {
            reopened = read(again::getComment) + ", then " + bootEntry(again);
        }
        return "end record declares a comment of " + declaredCommentLength(bytes) + " bytes; Boot ZipContent after close(): " + afterClose
                + "; opened again: comment " + reopened + "; JDK JarFile: " + jdk(file, ENTRY);
    }

}
