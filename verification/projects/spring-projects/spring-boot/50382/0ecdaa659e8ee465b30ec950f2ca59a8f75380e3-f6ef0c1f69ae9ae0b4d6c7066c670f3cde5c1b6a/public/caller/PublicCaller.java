import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

import org.apache.commons.compress.archivers.tar.TarArchiveEntry;
import org.apache.commons.compress.archivers.tar.TarArchiveInputStream;

import org.springframework.boot.buildpack.platform.io.Content;
import org.springframework.boot.buildpack.platform.io.Owner;
import org.springframework.boot.buildpack.platform.io.TarArchive;

/**
 * Asks the buildpack module for content of a file whose length is given, and hands what comes back to a consumer.
 * The size read back and the tar layout as consumer follow examples/628-boot-inspected-content-slice; the content
 * here comes from Content.of(File), where that example inspected a stream.
 */
public class PublicCaller {

    /** A file that only answers for its length. Nothing opens it: the factory asks for the length alone. */
    static File declared(long length) throws IOException {
        Path folder = Files.createTempDirectory("declared");
        return new File(folder.toFile(), "payload") {
            private static final long serialVersionUID = 1L;

            @Override
            public long length() {
                return length;
            }
        };
    }

    /** What the factory did with the file: the content's size, or the exception with its message and cause. */
    static String made(File file, Consumer<Content> consumer) {
        Content content;
        try {
            content = Content.of(file);
        }
        catch (RuntimeException ex) {
            return "throws " + thrown(ex);
        }
        consumer.accept(content);
        return "returns content, size() " + content.size();
    }

    static String thrown(Throwable ex) {
        return ex.getClass().getName() + "(" + (ex.getMessage() == null ? "no message" : Recorder.text(ex.getMessage())) + ")"
                + (ex.getCause() == null ? ", no cause" : ", cause " + ex.getCause().getClass().getName());
    }

    static String supplied(long length) {
        return "length() gives the long " + length + ", which narrows to the int " + (int) length;
    }

    public static String observe(String[] args) throws Exception {
        String history = args[0];
        switch (history) {
            case "declared length":
                return supplied(Long.parseLong(args[1])) + "; Content.of(file) " + made(declared(Long.parseLong(args[1])), (content) -> { });
            case "two declared lengths":
                return twoLengths(Long.parseLong(args[1]), Long.parseLong(args[2]));
            case "real file into a tar layout":
                return tar(Long.parseLong(args[1]));
            default:
                throw new IllegalArgumentException(history);
        }
    }

    /** Each content that the factory returns goes to an inventory that keeps its size and nothing else. */
    private static String twoLengths(long first, long second) throws IOException {
        List<Integer> inventory = new ArrayList<>();
        Consumer<Content> consumer = (content) -> inventory.add(content.size());
        String one = made(declared(first), consumer);
        String two = made(declared(second), consumer);
        return "first: " + supplied(first) + "; Content.of(file) " + one + "; second: " + supplied(second) + "; Content.of(file) " + two
                + "; the consumer recorded " + inventory;
    }

    /**
     * A plain File on a real file of the given length: no method is overridden, and the length is the file system's.
     * A length past the int range is a sparse file, so nothing is allocated. The consumer is the module's own tar
     * layout, the writer that the buildpack classes hand their file content to.
     */
    private static String tar(long length) throws IOException {
        Path folder = Files.createTempDirectory("real");
        File file = new File(folder.toFile(), "payload");
        try (RandomAccessFile access = new RandomAccessFile(file, "rw")) {
            if (length <= 16) {
                for (int i = 0; i < length; i++) {
                    access.write(0x41 + i);
                }
            }
            else {
                access.setLength(length);
            }
        }
        catch (IOException ex) {
            return "the file system did not make a file of " + length + " bytes: " + thrown(ex);
        }
        String fixture = "Files.size gives " + Files.size(file.toPath()) + " for a plain java.io.File, which narrows to the int " + (int) length;
        Content content;
        try {
            content = Content.of(file);
        }
        catch (RuntimeException ex) {
            return fixture + "; Content.of(file) throws " + thrown(ex) + "; no layout is written";
        }
        String made = "; Content.of(file) returns content, size() " + content.size();
        ByteArrayOutputStream sink = new ByteArrayOutputStream();
        try {
            TarArchive.of((layout) -> layout.file("payload", Owner.ROOT, content)).writeTo(sink);
        }
        catch (IOException | RuntimeException ex) {
            return fixture + made + "; TarArchive.writeTo throws " + thrown(ex);
        }
        StringBuilder entries = new StringBuilder();
        try (TarArchiveInputStream reader = new TarArchiveInputStream(new ByteArrayInputStream(sink.toByteArray()))) {
            for (TarArchiveEntry entry = reader.getNextEntry(); entry != null; entry = reader.getNextEntry()) {
                entries.append(" entry ").append(entry.getName()).append(" header size ").append(entry.getSize()).append(" data ")
                    .append(Recorder.bytes(reader.readAllBytes()));
            }
        }
        return fixture + made + "; TarArchive.writeTo returns; the archive read back holds" + (entries.length() == 0 ? " no entry" : entries.toString());
    }

}
