import java.io.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.util.*;
import org.apache.commons.io.output.FileWriterWithEncoding;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        FileWriterWithEncoding.Builder builder = FileWriterWithEncoding.builder();
        org.apache.commons.io.build.AbstractStreamBuilder<?,?> common = builder;
        if (q == 3) {
            return Boolean.toString(common.setCharset(Charset.defaultCharset()).getCharset().equals(Charset.defaultCharset()));
        }
        if (q == 2) {
            builder.setCharsetEncoder(StandardCharsets.UTF_16LE.newEncoder());
            common.setCharset(StandardCharsets.ISO_8859_1);
        } else {
            common.setCharset(StandardCharsets.ISO_8859_1);
            builder.setCharsetEncoder(StandardCharsets.UTF_16LE.newEncoder());
        }
        if (q != 4) return builder.getCharset().name();
        Path file = Files.createTempFile("writer-", ".txt");
        try {
            try (Writer writer = builder.setFile(file.toFile()).get()) { writer.write(0xe9); }
            return Arrays.toString(Files.readAllBytes(file));
        } catch (IllegalStateException e) {
            return e.getClass().getSimpleName() + "|" + Files.size(file);
        } finally { Files.delete(file); }
    }
}
