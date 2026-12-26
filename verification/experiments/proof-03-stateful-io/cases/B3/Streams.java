import com.ctc.wstx.io.ISOLatinReader;
import com.google.protobuf.CodedInputStream;
import java.io.IOException;
import java.io.Reader;

/**
 * B3 · protobuf's decoder and Woodstox's reader of ISO 8859-1, each with a buffer of any size over a source that goes as little ahead as
 * the caller likes. The decoder promises to skip and to read exactly as much as it is asked for, or to refuse. The reader is a java.io.Reader.
 */
public class Streams {
    static final class Coded extends Whole {
        final CodedInputStream in;

        Coded(byte[] text, int room, char[] pace, int least) {
            super(text);
            in = CodedInputStream.newInstance(new Paced.Bytes(text, pace, least), room);
        }

        int one() throws IOException { return in.isAtEnd() ? -1 : in.readRawByte() & 255; }

        void pass(int n) throws IOException { in.skipRawBytes(n); }

        byte[] take(int n) throws IOException { return in.readRawBytes(n); }

        boolean told() { return in.getTotalBytesRead() == at; }
    }

    /** ISO 8859-1 has a letter for each byte. The arrays of this account hold bytes, those of the reader characters. */
    static final class Letters extends Promise<byte[]> {
        final Reader in;

        Letters(byte[] text, int room, char[] pace) {
            super(text, text.length);
            in = latin(text, room, pace);
        }

        int one() throws IOException { return in.read(); }

        int some(byte[] into, int off, int len) throws IOException {
            char[] letters = new char[into.length];
            int got = in.read(letters, off, len);
            for (int i = 0; i < got; i++) into[off + i] = (byte) letters[off + i];
            return got;
        }

        long pass(long n) throws IOException { return in.skip(n); }

        boolean marks() { return in.markSupported(); }

        void mark(int limit) throws IOException { in.mark(limit); }

        void reset() throws IOException { in.reset(); }

        int unit(byte[] array, int place) { return array[place] & 255; }

        byte[] array(int length) { return new byte[length]; }

        boolean sparing() { return false; }

        boolean spent(long asked, int limit) { return asked >= limit; }
    }

    private static Reader latin(byte[] text, int room, char[] pace) {
        return new ISOLatinReader(null, new Paced.Bytes(text, pace), new byte[room], 0, 0, false);
    }

    public static boolean codedSkips(byte[] text, int room, char[] pace, int p, int n) throws IOException { return new Coded(text, room, pace, 0).skips(p, n); }

    /** Over a source whose skip moves before the end, however little. */
    public static boolean codedSkipsSteady(byte[] text, int room, char[] pace, int p, int n) throws IOException { return new Coded(text, room, pace, 1).skips(p, n); }

    public static boolean codedTakes(byte[] text, int room, char[] pace, int p, int n, int cell) throws IOException { return new Coded(text, room, pace, 0).takes(p, n, cell); }

    public static boolean codedHistory(byte[] text, int room, char[] pace, int steps, int script, int asked) throws IOException { return new Coded(text, room, pace, 1).history(steps, script, asked); }

    /** A limit of `most` behind p reads is an end for q reads, and goes away again. */
    public static boolean codedLimits(byte[] text, int room, char[] pace, int p, int most, int q) throws IOException {
        Coded law = new Coded(text, room, pace, 0);
        if (!law.reads(p)) return false;
        int before = law.at, old = law.in.pushLimit(most);
        law.end = Math.min(text.length, before + most);
        if (!law.reads(q) || law.in.getBytesUntilLimit() != before + most - law.at) return false;
        law.in.popLimit(old);
        law.end = text.length;
        return law.read();
    }

    public static boolean latinEmpties(byte[] text, int room, char[] pace, int p) throws IOException { return new Letters(text, room, pace).empties(p); }
    public static boolean latinSkips(byte[] text, int room, char[] pace, int p, long n) throws IOException { return new Letters(text, room, pace).skips(p, n); }
    public static boolean latinHistory(byte[] text, int room, char[] pace, int steps, int script, long asked) throws IOException { return new Letters(text, room, pace).history(steps, script, asked); }

    /** What Promise asks of a read of some, here into the caller's own characters. */
    public static boolean latinSlices(byte[] text, int room, char[] pace, int p, char[] into, int off, int len, int cell) throws IOException {
        Reader in = latin(text, room, pace);
        int at = 0;
        for (int i = 0; i < p; i++) if (in.read() != (at < text.length ? text[at++] & 255 : -1)) return false;
        char was = into[cell];
        int got = in.read(into, off, len), i = cell - off;
        if (at == text.length ? got != -1 : got < 1 || got > len || got > text.length - at) return false;
        if (i >= 0 && i < got) {
            if (into[cell] != (text[at + i] & 255)) return false;
        } else if ((i < 0 || i >= len) && into[cell] != was) {
            return false;
        }
        if (got > 0) at += got;
        return in.read() == (at < text.length ? text[at] & 255 : -1);
    }

    /** Positive control: a skip of two of four units after one was read, over a source that gives one at a time. */
    public static boolean control(int asked) throws IOException { return new Coded(new byte[] {1, 2, 3, 4}, 3, new char[] {1, 1, 1, 1}, 1).skips(1, asked); }

    /** False on purpose: a skip goes as far as it is asked to. */
    public static boolean goesAllTheWay(int asked) {
        try {
            new Coded(new byte[] {1, 2, 3, 4}, 3, new char[0], 1).pass(asked);
            return true;
        } catch (IOException refused) {
            return false;
        }
    }
}
