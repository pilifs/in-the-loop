import java.io.IOException;
import java.io.InputStream;
import org.apache.avro.io.BinaryDecoder;
import org.apache.avro.io.DecoderFactory;

/**
 * B4 · Avro's binary decoder with a buffer of any size over a source that goes as little ahead as the caller likes, and the stream that it
 * hands out for what is not Avro's own. Whoever reads next, from the decoder or from its stream, gets the next byte.
 */
public class Streams {
    static final class Decoded extends Whole {
        final BinaryDecoder in;

        Decoded(byte[] text, int room, char[] pace, int least) {
            super(text);
            in = new DecoderFactory().configureDecoderBufferSize(room).binaryDecoder(new Paced.Bytes(text, pace, least), null);
        }

        int one() throws IOException { return in.isEnd() ? -1 : take(1)[0] & 255; }

        void pass(int n) throws IOException { in.skipFixed(n); }

        byte[] take(int n) throws IOException {
            byte[] got = new byte[n];
            in.readFixed(got, 0, n);
            return got;
        }
    }

    /** The decoder's own stream after d bytes were decoded, and what it promises from there on. */
    private static Promise<byte[]> handed(byte[] text, int room, char[] pace, int d) throws IOException {
        Decoded before = new Decoded(text, room, pace, 0);
        if (!before.reads(d)) throw new IllegalStateException("decoded wrongly");
        Promise<byte[]> law = Promise.of(before.in.inputStream(), text);
        law.at = d;
        return law;
    }

    public static boolean decodedSkips(byte[] text, int room, char[] pace, int p, int n) throws IOException { return new Decoded(text, room, pace, 0).skips(p, n); }

    /** Over a source whose skip moves before the end, however little. */
    public static boolean decodedSkipsSteady(byte[] text, int room, char[] pace, int p, int n) throws IOException { return new Decoded(text, room, pace, 1).skips(p, n); }

    public static boolean decodedTakes(byte[] text, int room, char[] pace, int p, int n, int cell) throws IOException { return new Decoded(text, room, pace, 0).takes(p, n, cell); }

    public static boolean decodedHistory(byte[] text, int room, char[] pace, int steps, int script, int asked) throws IOException { return new Decoded(text, room, pace, 1).history(steps, script, asked); }

    /** Any number of bytes, each decoded or read from the decoder's stream as the script says. */
    public static boolean decodedWoven(byte[] text, int room, char[] pace, int steps, int script) throws IOException {
        Decoded law = new Decoded(text, room, pace, 0);
        InputStream in = law.in.inputStream();
        for (int i = 0; i < steps; i++) {
            script ^= script << 13;
            script ^= script >>> 17;
            script ^= script << 5;
            if ((script & 1) == 0) {
                if (!law.read()) return false;
            } else if (in.read() != (law.at < text.length ? text[law.at++] & 255 : -1)) {
                return false;
            }
        }
        return true;
    }

    public static boolean handedEmpties(byte[] text, int room, char[] pace, int d, int p) throws IOException { return handed(text, room, pace, d).empties(p); }
    public static boolean handedSkips(byte[] text, int room, char[] pace, int d, int p, long n) throws IOException { return handed(text, room, pace, d).skips(p, n); }
    public static boolean handedSlices(byte[] text, int room, char[] pace, int d, int p, byte[] into, int off, int len, int cell) throws IOException { return handed(text, room, pace, d).slices(p, into, off, len, cell); }
    public static boolean handedHistory(byte[] text, int room, char[] pace, int d, int steps, int script, long asked) throws IOException { return handed(text, room, pace, d).history(steps, script, asked); }

    /** Positive control: a skip of two of four units after one was read, over a source that gives one at a time. */
    public static boolean control(int asked) throws IOException { return new Decoded(new byte[] {1, 2, 3, 4}, 32, new char[] {1, 1, 1, 1}, 1).skips(1, asked); }

    /** False on purpose: a skip goes as far as it is asked to. */
    public static boolean goesAllTheWay(int asked) {
        try {
            new Decoded(new byte[] {1, 2, 3, 4}, 32, new char[0], 1).pass(asked);
            return true;
        } catch (IOException refused) {
            return false;
        }
    }
}
