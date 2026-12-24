import java.io.BufferedInputStream;
import java.io.ByteArrayInputStream;
import java.io.CharArrayReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.apache.commons.io.input.BoundedInputStream;
import org.apache.commons.io.input.CharSequenceInputStream;
import org.apache.commons.io.input.NullInputStream;
import org.apache.commons.io.input.NullReader;
import org.apache.commons.io.input.SequenceReader;
import org.apache.commons.io.input.UnsynchronizedBufferedInputStream;
import org.apache.commons.io.input.UnsynchronizedBufferedReader;
import org.apache.commons.io.input.UnsynchronizedByteArrayInputStream;
import org.apache.commons.io.input.buffer.CircularBufferInputStream;

/** L1 · The law of java.io, asked of streams and readers of Commons IO. Buffers are two units long, so that a text of four refills them. */
public class Streams {
    /** The JDK's own buffered stream, which the documentation was written beside. */
    private static Law jdk(byte[] text) {
        return Law.of(new BufferedInputStream(new ByteArrayInputStream(text), 2), text);
    }

    private static Law array(byte[] text) {
        return Law.of(new UnsynchronizedByteArrayInputStream(text), text);
    }

    private static Law buffered(byte[] text) throws IOException {
        return Law.of(new UnsynchronizedBufferedInputStream.Builder().setInputStream(new ByteArrayInputStream(text)).setBufferSize(2).get(), text);
    }

    private static Law lines(char[] text) {
        return Law.of(new UnsynchronizedBufferedReader(new CharArrayReader(text), 2), text);
    }

    private static Law circular(byte[] text) {
        return Law.of(new CircularBufferInputStream(new ByteArrayInputStream(text), 2), text);
    }

    private static Law bounded(byte[] text, int most) throws IOException {
        return Law.of(BoundedInputStream.builder().setInputStream(new ByteArrayInputStream(text)).setMaxCount(most).get(), text, Math.min(most, text.length));
    }

    /** Zeros as far as `size`, of which nothing is held. */
    private static Law zeros(int size) {
        return Law.of(new NullInputStream(size), new byte[size]);
    }

    private static Law nulls(int size) {
        return Law.of(new NullReader(size), new char[size]);
    }

    /** ASCII units, so that a unit is a byte. */
    private static Law encoded(char[] text) {
        byte[] bytes = new byte[text.length];
        for (int i = 0; i < text.length; i++) bytes[i] = (byte) (text[i] &= 127);
        return Law.of(new CharSequenceInputStream(new String(text), StandardCharsets.UTF_8, 16), bytes);
    }

    /** One reader after another: the text up to `cut`, and the rest. */
    private static Law joined(char[] text, int cut) {
        return Law.of(new SequenceReader(new CharArrayReader(text, 0, cut), new CharArrayReader(text, cut, text.length - cut)), text);
    }

    public static boolean jdkSkips(byte[] text, int p, long n) throws IOException { return jdk(text).skips(p, n); }
    public static boolean jdkEmpties(byte[] text, int p) throws IOException { return jdk(text).empties(p); }
    public static boolean jdkResets(byte[] text, int p, int limit, int q, long n) throws IOException { return jdk(text).resets(p, limit, q, n); }
    public static boolean jdkUnmarked(byte[] text, int p) throws IOException { return jdk(text).unmarked(p); }

    public static boolean arraySkips(byte[] text, int p, long n) throws IOException { return array(text).skips(p, n); }
    public static boolean arrayEmpties(byte[] text, int p) throws IOException { return array(text).empties(p); }
    public static boolean arrayResets(byte[] text, int p, int limit, int q, long n) throws IOException { return array(text).resets(p, limit, q, n); }
    public static boolean arrayUnmarked(byte[] text, int p) throws IOException { return array(text).unmarked(p); }
    public static boolean arrayHistory(byte[] text, int steps, int script, long asked) throws IOException { return array(text).history(steps, script, asked, true); }

    public static boolean bufferedSkips(byte[] text, int p, long n) throws IOException { return buffered(text).skips(p, n); }
    public static boolean bufferedEmpties(byte[] text, int p) throws IOException { return buffered(text).empties(p); }
    public static boolean bufferedResets(byte[] text, int p, int limit, int q, long n) throws IOException { return buffered(text).resets(p, limit, q, n); }
    public static boolean bufferedUnmarked(byte[] text, int p) throws IOException { return buffered(text).unmarked(p); }
    public static boolean bufferedHistory(byte[] text, int steps, int script, long asked) throws IOException { return buffered(text).history(steps, script, asked, true); }

    public static boolean linesSkips(char[] text, int p, long n) throws IOException { return lines(text).skips(p, n); }
    public static boolean linesEmpties(char[] text, int p) throws IOException { return lines(text).empties(p); }
    public static boolean linesResets(char[] text, int p, int limit, int q, long n) throws IOException { return lines(text).resets(p, limit, q, n); }
    public static boolean linesUnmarked(char[] text, int p) throws IOException { return lines(text).unmarked(p); }

    public static boolean circularSkips(byte[] text, int p, long n) throws IOException { return circular(text).skips(p, n); }
    public static boolean circularEmpties(byte[] text, int p) throws IOException { return circular(text).empties(p); }
    public static boolean circularResets(byte[] text, int p, int limit, int q, long n) throws IOException { return circular(text).resets(p, limit, q, n); }
    public static boolean circularUnmarked(byte[] text, int p) throws IOException { return circular(text).unmarked(p); }

    public static boolean boundedSkips(byte[] text, int most, int p, long n) throws IOException { return bounded(text, most).skips(p, n); }
    public static boolean boundedEmpties(byte[] text, int most, int p) throws IOException { return bounded(text, most).empties(p); }
    public static boolean boundedResets(byte[] text, int most, int p, int limit, int q, long n) throws IOException { return bounded(text, most).resets(p, limit, q, n); }
    public static boolean boundedUnmarked(byte[] text, int most, int p) throws IOException { return bounded(text, most).unmarked(p); }
    public static boolean boundedHistory(byte[] text, int most, int steps, int script, long asked) throws IOException { return bounded(text, most).history(steps, script, asked, false); }

    public static boolean zerosSkips(int size, int p, long n) throws IOException { return zeros(size).skips(p, n); }
    public static boolean zerosEmpties(int size, int p) throws IOException { return zeros(size).empties(p); }
    public static boolean zerosResets(int size, int p, int limit, int q, long n) throws IOException { return zeros(size).resets(p, limit, q, n); }
    public static boolean zerosUnmarked(int size, int p) throws IOException { return zeros(size).unmarked(p); }

    public static boolean nullsSkips(int size, int p, long n) throws IOException { return nulls(size).skips(p, n); }
    public static boolean nullsEmpties(int size, int p) throws IOException { return nulls(size).empties(p); }

    public static boolean encodedSkips(char[] text, int p, long n) throws IOException { return encoded(text).skips(p, n); }
    public static boolean encodedEmpties(char[] text, int p) throws IOException { return encoded(text).empties(p); }
    public static boolean encodedResets(char[] text, int p, int limit, int q, long n) throws IOException { return encoded(text).resets(p, limit, q, n); }
    public static boolean encodedUnmarked(char[] text, int p) throws IOException { return encoded(text).unmarked(p); }

    public static boolean joinedSkips(char[] text, int cut, int p, long n) throws IOException { return joined(text, cut).skips(p, n); }
    public static boolean joinedEmpties(char[] text, int cut, int p) throws IOException { return joined(text, cut).empties(p); }

    /** Positive control: a skip of two of four bytes after one was read. */
    public static boolean control(int asked) throws IOException {
        return array(new byte[] {1, 2, 3, 4}).skips(1, asked);
    }

    /** False control: a skip that goes as far as it is asked to. */
    public static boolean goesAllTheWay(int asked) {
        return new UnsynchronizedByteArrayInputStream(new byte[] {1, 2, 3, 4}).skip(asked) == asked;
    }
}
