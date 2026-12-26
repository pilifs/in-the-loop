import java.io.IOException;
import java.nio.ByteBuffer;
import java.util.Arrays;
import org.apache.avro.file.SeekableByteArrayInput;
import org.apache.avro.util.ByteBufferInputStream;
import org.apache.avro.util.ReusableByteBufferInputStream;

/** L3 · The law of java.io, asked of input streams of Avro, and what the library itself promises of a seek. */
public class Streams {
    private static Law reusable(byte[] text) {
        ReusableByteBufferInputStream in = new ReusableByteBufferInputStream();
        in.setByteBuffer(ByteBuffer.wrap(text));
        return Law.of(in, text);
    }

    /** One buffer after another: the text up to `cut`, and the rest. */
    private static Law pieces(byte[] text, int cut) {
        return Law.of(new ByteBufferInputStream(Arrays.asList(ByteBuffer.wrap(text, 0, cut), ByteBuffer.wrap(text, cut, text.length - cut))), text);
    }

    public static boolean reusableSkips(byte[] text, int p, long n) throws IOException { return reusable(text).skips(p, n); }
    public static boolean reusableEmpties(byte[] text, int p) throws IOException { return reusable(text).empties(p); }
    public static boolean reusableResets(byte[] text, int p, int limit, int q, long n) throws IOException { return reusable(text).resets(p, limit, q, n); }
    public static boolean reusableUnmarked(byte[] text, int p) throws IOException { return reusable(text).unmarked(p); }
    public static boolean reusableHistory(byte[] text, int steps, int script, long asked) throws IOException { return reusable(text).history(steps, script, asked, false); }

    public static boolean piecesSkips(byte[] text, int cut, int p, long n) throws IOException { return pieces(text, cut).skips(p, n); }
    public static boolean piecesEmpties(byte[] text, int cut, int p) throws IOException { return pieces(text, cut).empties(p); }

    /** After p reads, with a mark there or without one, a seek to any place of the text goes on from there. */
    public static boolean seeks(byte[] text, int p, int mark, int to) throws IOException {
        SeekableByteArrayInput in = new SeekableByteArrayInput(text);
        Law law = Law.of(in, text);
        if (!law.reads(p)) return false;
        if (mark == 1) in.mark(0);
        in.seek(to);
        return law.from(to);
    }

    /** Positive control: a skip of two of four bytes after one was read. */
    public static boolean control(int asked) throws IOException {
        return reusable(new byte[] {1, 2, 3, 4}).skips(1, asked);
    }

    /** False control: a skip that goes as far as it is asked to. */
    public static boolean goesAllTheWay(int asked) throws IOException {
        ReusableByteBufferInputStream in = new ReusableByteBufferInputStream();
        in.setByteBuffer(ByteBuffer.wrap(new byte[] {1, 2, 3, 4}));
        return in.skip(asked) == asked;
    }
}
