import java.io.ByteArrayInputStream;
import java.io.CharArrayReader;
import java.io.IOException;
import org.apache.commons.io.input.BoundedInputStream;
import org.apache.commons.io.input.NullInputStream;
import org.apache.commons.io.input.NullReader;
import org.apache.commons.io.input.UnsynchronizedBufferedInputStream;
import org.apache.commons.io.input.UnsynchronizedByteArrayInputStream;

/**
 * L1 · What java.io promises, asked of streams of Commons IO and of two of the JDK's own beside them. The questions of Streams copy the
 * text into numbers first, which takes a bound on its length. Promise reads the caller's own array and asks for more.
 */
public class Promised {
    private static Promise<byte[]> plain(byte[] text) {
        return Promise.of(new ByteArrayInputStream(text), text);
    }

    private static Promise<char[]> letters(char[] text) {
        return Promise.of(new CharArrayReader(text), text);
    }

    private static Promise<byte[]> array(byte[] text) {
        return Promise.of(new UnsynchronizedByteArrayInputStream(text), text);
    }

    private static Promise<byte[]> buffered(byte[] text) throws IOException {
        return Promise.of(new UnsynchronizedBufferedInputStream.Builder().setInputStream(new ByteArrayInputStream(text)).setBufferSize(2).get(), text);
    }

    private static Promise<byte[]> bounded(byte[] text, int most) throws IOException {
        return Promise.of(BoundedInputStream.builder().setInputStream(new ByteArrayInputStream(text)).setMaxCount(most).get(), text, Math.min(most, text.length));
    }

    /** Zeros as far as `size`, of which nothing is held. */
    private static Promise<byte[]> zeros(int size) {
        return Promise.of(new NullInputStream(size), new byte[size]);
    }

    private static Promise<char[]> nulls(int size) {
        return Promise.of(new NullReader(size), new char[size]);
    }

    public static boolean plainSkips(byte[] text, int p, long n) throws IOException { return plain(text).skips(p, n); }
    public static boolean plainEmpties(byte[] text, int p) throws IOException { return plain(text).empties(p); }
    public static boolean plainSlices(byte[] text, int p, byte[] into, int off, int len, int cell) throws IOException { return plain(text).slices(p, into, off, len, cell); }
    public static boolean plainResets(byte[] text, int p, int limit, int q, int n) throws IOException { return plain(text).resets(p, limit, q, n); }
    public static boolean plainUnmarked(byte[] text, int p) throws IOException { return plain(text).unmarked(p); }
    public static boolean plainHistory(byte[] text, int steps, int script, long asked) throws IOException { return plain(text).history(steps, script, asked); }

    public static boolean lettersSkips(char[] text, int p, long n) throws IOException { return letters(text).skips(p, n); }
    public static boolean lettersEmpties(char[] text, int p) throws IOException { return letters(text).empties(p); }
    public static boolean lettersSlices(char[] text, int p, char[] into, int off, int len, int cell) throws IOException { return letters(text).slices(p, into, off, len, cell); }
    public static boolean lettersResets(char[] text, int p, int limit, int q, int n) throws IOException { return letters(text).resets(p, limit, q, n); }
    public static boolean lettersHistory(char[] text, int steps, int script, long asked) throws IOException { return letters(text).history(steps, script, asked); }

    public static boolean arraySkips(byte[] text, int p, long n) throws IOException { return array(text).skips(p, n); }
    public static boolean arrayEmpties(byte[] text, int p) throws IOException { return array(text).empties(p); }
    public static boolean arraySlices(byte[] text, int p, byte[] into, int off, int len, int cell) throws IOException { return array(text).slices(p, into, off, len, cell); }
    public static boolean arrayResets(byte[] text, int p, int limit, int q, int n) throws IOException { return array(text).resets(p, limit, q, n); }
    public static boolean arrayUnmarked(byte[] text, int p) throws IOException { return array(text).unmarked(p); }
    public static boolean arrayHistory(byte[] text, int steps, int script, long asked) throws IOException { return array(text).history(steps, script, asked); }

    public static boolean bufferedSkips(byte[] text, int p, long n) throws IOException { return buffered(text).skips(p, n); }

    public static boolean boundedSkips(byte[] text, int most, int p, long n) throws IOException { return bounded(text, most).skips(p, n); }
    public static boolean boundedEmpties(byte[] text, int most, int p) throws IOException { return bounded(text, most).empties(p); }
    public static boolean boundedSlices(byte[] text, int most, int p, byte[] into, int off, int len, int cell) throws IOException { return bounded(text, most).slices(p, into, off, len, cell); }
    public static boolean boundedResets(byte[] text, int most, int p, int limit, int q, int n) throws IOException { return bounded(text, most).resets(p, limit, q, n); }
    public static boolean boundedUnmarked(byte[] text, int most, int p) throws IOException { return bounded(text, most).unmarked(p); }
    public static boolean boundedHistory(byte[] text, int most, int steps, int script, long asked) throws IOException { return bounded(text, most).history(steps, script, asked); }

    public static boolean zerosSkips(int size, int p, long n) throws IOException { return zeros(size).skips(p, n); }
    public static boolean zerosEmpties(int size, int p) throws IOException { return zeros(size).empties(p); }
    public static boolean zerosResets(int size, int p, int limit, int q, int n) throws IOException { return zeros(size).resets(p, limit, q, n); }
    public static boolean zerosUnmarked(int size, int p) throws IOException { return zeros(size).unmarked(p); }

    public static boolean nullsSkips(int size, int p, long n) throws IOException { return nulls(size).skips(p, n); }
    public static boolean nullsEmpties(int size, int p) throws IOException { return nulls(size).empties(p); }
}
