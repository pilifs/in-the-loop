import java.io.IOException;
import java.nio.ByteBuffer;
import java.util.Arrays;
import org.apache.avro.file.SeekableByteArrayInput;
import org.apache.avro.util.ByteBufferInputStream;
import org.apache.avro.util.ReusableByteBufferInputStream;

/** L3 · What java.io promises, asked of input streams of Avro. Promise reads the caller's own array, whatever its length. */
public class Promised {
    private static Promise<byte[]> reusable(byte[] text) {
        ReusableByteBufferInputStream in = new ReusableByteBufferInputStream();
        in.setByteBuffer(ByteBuffer.wrap(text));
        return Promise.of(in, text);
    }

    /** One buffer after another: the text up to `cut`, and the rest. */
    private static Promise<byte[]> pieces(byte[] text, int cut) {
        return Promise.of(new ByteBufferInputStream(Arrays.asList(ByteBuffer.wrap(text, 0, cut), ByteBuffer.wrap(text, cut, text.length - cut))), text);
    }

    public static boolean reusableSkips(byte[] text, int p, long n) throws IOException { return reusable(text).skips(p, n); }
    public static boolean reusableEmpties(byte[] text, int p) throws IOException { return reusable(text).empties(p); }
    public static boolean reusableSlices(byte[] text, int p, byte[] into, int off, int len, int cell) throws IOException { return reusable(text).slices(p, into, off, len, cell); }
    public static boolean reusableResets(byte[] text, int p, int limit, int q, int n) throws IOException { return reusable(text).resets(p, limit, q, n); }
    public static boolean reusableUnmarked(byte[] text, int p) throws IOException { return reusable(text).unmarked(p); }
    public static boolean reusableHistory(byte[] text, int steps, int script, long asked) throws IOException { return reusable(text).history(steps, script, asked); }

    public static boolean piecesSkips(byte[] text, int cut, int p, long n) throws IOException { return pieces(text, cut).skips(p, n); }
    public static boolean piecesEmpties(byte[] text, int cut, int p) throws IOException { return pieces(text, cut).empties(p); }
    public static boolean piecesSlices(byte[] text, int cut, int p, byte[] into, int off, int len, int cell) throws IOException { return pieces(text, cut).slices(p, into, off, len, cell); }
    public static boolean piecesHistory(byte[] text, int cut, int steps, int script, long asked) throws IOException { return pieces(text, cut).history(steps, script, asked); }

    /** After p reads and one more, with a mark there or without one, a seek to any place of the text goes on from there. */
    public static boolean seeks(byte[] text, int p, int mark, int to) throws IOException {
        SeekableByteArrayInput in = new SeekableByteArrayInput(text);
        Promise<byte[]> law = Promise.of(in, text);
        if (!law.skips(p, 0)) return false;
        if (mark == 1) in.mark(0);
        in.seek(to);
        return law.from(to);
    }
}
