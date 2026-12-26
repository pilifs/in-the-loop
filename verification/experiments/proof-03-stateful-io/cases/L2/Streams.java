import it.unimi.dsi.fastutil.io.FastBufferedInputStream;
import it.unimi.dsi.fastutil.io.FastByteArrayInputStream;
import java.io.IOException;

/** L2 · The law of java.io, asked of two input streams of fastutil, and what the library itself promises of a stream that can be repositioned. */
public class Streams {
    private static Law array(byte[] text) {
        return Law.of(new FastByteArrayInputStream(text), text);
    }

    /** A buffer of two bytes over a stream that can be repositioned. */
    private static Law buffered(byte[] text) {
        return Law.of(new FastBufferedInputStream(new FastByteArrayInputStream(text), 2), text);
    }

    public static boolean arraySkips(byte[] text, int p, long n) throws IOException { return array(text).skips(p, n); }
    public static boolean arrayEmpties(byte[] text, int p) throws IOException { return array(text).empties(p); }
    public static boolean arrayResets(byte[] text, int p, int limit, int q, long n) throws IOException { return array(text).resets(p, limit, q, n); }
    public static boolean arrayUnmarked(byte[] text, int p) throws IOException { return array(text).unmarked(p); }
    public static boolean arrayHistory(byte[] text, int steps, int script, long asked) throws IOException { return array(text).history(steps, script, asked, true); }

    public static boolean bufferedSkips(byte[] text, int p, long n) throws IOException { return buffered(text).skips(p, n); }
    public static boolean bufferedEmpties(byte[] text, int p) throws IOException { return buffered(text).empties(p); }

    /** After p reads and a skip, the stream is put at any place of the text and goes on from there. */
    public static boolean bufferedPositions(byte[] text, int p, long n, int to) throws IOException {
        FastBufferedInputStream in = new FastBufferedInputStream(new FastByteArrayInputStream(text), 2);
        Law law = Law.of(in, text);
        if (!law.reads(p) || !law.skip(n)) return false;
        in.position(to);
        return law.from(to);
    }

    /** Positive control: a skip of two of four bytes after one was read. */
    public static boolean control(int asked) throws IOException {
        return array(new byte[] {1, 2, 3, 4}).skips(1, asked);
    }

    /** False control: a skip that goes as far as it is asked to. */
    public static boolean goesAllTheWay(int asked) {
        return new FastByteArrayInputStream(new byte[] {1, 2, 3, 4}).skip(asked) == asked;
    }
}
