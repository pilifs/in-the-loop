import it.unimi.dsi.fastutil.io.FastBufferedInputStream;
import it.unimi.dsi.fastutil.io.FastByteArrayInputStream;
import java.io.BufferedInputStream;
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.Reader;
import java.io.StringReader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.apache.commons.io.input.CharSequenceInputStream;
import org.apache.commons.io.input.UnsynchronizedBufferedInputStream;
import org.apache.commons.io.input.UnsynchronizedBufferedReader;
import org.apache.commons.io.input.buffer.CircularBufferInputStream;
import org.apache.commons.text.TextStringBuilder;
import org.codehaus.groovy.util.CharSequenceReader;

/**
 * What the laws of L1 to U3 found in other projects, in plain calls beside the JDK's own class of the same kind. Each line says
 * what the documentation allows and marks what is wrong. It needs no checker, only the released jars on one class path:
 * java -cp commons-io-2.22.0.jar:commons-text-1.15.0.jar:commons-lang3-3.22.0.jar:fastutil-8.5.19.jar:groovy-5.1.3.jar PlainCalls.java
 * With a jar of Commons IO's 2.23.0-SNAPSHOT in front the reader's skip is wrong as well.
 */
public class PlainCalls {
    interface Of<S, T> {
        T open(S source) throws IOException;
    }

    interface Calls {
        String run() throws IOException;
    }

    /** One line a class: what it answers, and whether that is one of the answers that its documentation allows. */
    static void compare(String calls, List<String> right, Map<String, Calls> classes) {
        System.out.println(calls + "  (right: " + String.join(" or ", right) + ")");
        for (var one : classes.entrySet()) {
            String is;
            try {
                is = one.getValue().run();
            } catch (IOException | RuntimeException e) {
                is = e.toString();
            }
            System.out.printf("  %-34s %s%s%n", one.getKey(), is, right.contains(is) ? "" : "   <- wrong");
        }
    }

    static Map<String, Calls> streams(byte[] text, Of<InputStream, String> calls) {
        Map<String, Calls> all = new LinkedHashMap<>();
        all.put("BufferedInputStream (JDK)", () -> calls.open(new BufferedInputStream(new ByteArrayInputStream(text))));
        all.put("CircularBufferInputStream", () -> calls.open(new CircularBufferInputStream(new ByteArrayInputStream(text))));
        all.put("UnsynchronizedBufferedInputStream", () -> calls.open(
                new UnsynchronizedBufferedInputStream.Builder().setInputStream(new ByteArrayInputStream(text)).get()));
        return all;
    }

    static Map<String, Calls> readers(String text, Of<Reader, String> calls) {
        Map<String, Calls> all = new LinkedHashMap<>();
        all.put("StringReader (JDK)", () -> calls.open(new StringReader(text)));
        all.put("BufferedReader (JDK)", () -> calls.open(new BufferedReader(new StringReader(text))));
        all.put("UnsynchronizedBufferedReader", () -> calls.open(new UnsynchronizedBufferedReader(new StringReader(text))));
        all.put("TextStringBuilder.asReader()", () -> calls.open(new TextStringBuilder(text).asReader()));
        all.put("Groovy's CharSequenceReader", () -> calls.open(new CharSequenceReader(text)));
        return all;
    }

    static String skipped(InputStream in, long n) throws IOException {
        long k = in.skip(n);
        return "skip(" + n + ") = " + k + ", ";
    }

    static String placed(FastBufferedInputStream in, int reads, long skip, long to) throws IOException {
        for (int i = 0; i < reads; i++) {
            in.read();
        }
        String said = skipped(in, skip);
        in.position(to);
        return said + "position() = " + in.position() + ", then reads '" + (char) in.read() + "'";
    }

    public static void main(String[] args) throws IOException {
        byte[] many = new byte[20000];
        for (int i = 0; i < many.length; i++) {
            many[i] = (byte) (i % 251);
        }
        compare("Of the bytes 0, 1, 2, ... : read, skip(2), read", List.of("skip(2) = 2, then 3"), streams(many, in -> {
            in.read();
            return skipped(in, 2) + "then " + in.read();
        }));
        compare("The same bytes: mark(9), read, read, reset, read", List.of("then 0"), streams(many, in -> {
            in.mark(9);
            in.read();
            in.read();
            in.reset();
            return (in.markSupported() ? "" : "does not support marks, ") + "then " + in.read();
        }));
        compare("20,000 of them: read, mark(100), skip 10,000 in all, reset, then what is left", List.of("refused", "19999 bytes"), streams(many, in -> {
            in.read();
            in.mark(100);
            for (long left = 10000; left > 0; ) {
                left -= in.skip(left);
            }
            try {
                in.reset();
            } catch (IOException e) {
                return "refused";
            }
            return in.readAllBytes().length + " bytes";
        }));
        compare("\"abcdefghij\": read three times, skip(2), read, skip(1), read", List.of("skip(2) = 2, 'f', skip(1) = 1, 'h'"), readers("abcdefghij", in -> {
            in.read();
            in.read();
            in.read();
            return "skip(2) = " + in.skip(2) + ", '" + (char) in.read() + "', skip(1) = " + in.skip(1) + ", '" + (char) in.read() + "'";
        }));
        compare("\"abcdef\": read twice, skip(Long.MAX_VALUE), read", List.of("skip = 4, then -1"), readers("abcdef", in -> {
            in.read();
            in.read();
            return "skip = " + in.skip(Long.MAX_VALUE) + ", then " + in.read();
        }));
        Map<String, Calls> unmarked = new LinkedHashMap<>();
        unmarked.put("ByteArrayInputStream (JDK)", () -> unmarked(new ByteArrayInputStream("abc".getBytes())));
        unmarked.put("CharSequenceInputStream", () -> unmarked(CharSequenceInputStream.builder().setCharSequence("abc").get()));
        compare("\"abc\": read, reset without a mark, read", List.of("'a'", "refused"), unmarked);
        Path file = Files.createTempFile("plain", ".txt");
        try {
            Files.writeString(file, "abcdefghij");
            Map<String, Calls> places = new LinkedHashMap<>();
            places.put("a buffer of 1024", () -> placed(new FastBufferedInputStream(new FileInputStream(file.toFile()), 1024), 1, 5, 5));
            places.put("a buffer of 4", () -> placed(new FastBufferedInputStream(new FileInputStream(file.toFile()), 4), 1, 5, 5));
            places.put("a buffer of 4 over an array", () -> placed(new FastBufferedInputStream(new FastByteArrayInputStream("abcdefghij".getBytes()), 4), 1, 5, 5));
            compare("fastutil's FastBufferedInputStream of \"abcdefghij\": read, skip(5), position(5), read",
                    List.of("skip(5) = 5, position() = 5, then reads 'f'"), places);
        } finally {
            Files.delete(file);
        }
    }

    static String unmarked(InputStream in) throws IOException {
        in.read();
        in.reset();
        return "'" + (char) in.read() + "'";
    }
}
