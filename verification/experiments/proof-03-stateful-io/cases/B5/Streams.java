import java.io.Reader;
import org.antlr.v4.runtime.IntStream;
import org.antlr.v4.runtime.UnbufferedCharStream;

/**
 * B5 · ANTLR's stream of characters that keeps no more than it has to, over the ISO 8859-1 letters of any bytes, so that no two of them
 * make one character. IntStream says what it promises: a cursor, the k-th unit from there or the end, the unit that came last, a way back
 * to any place that a mark holds, and a way ahead that stops at the end.
 */
public class Streams {
    static final class Letters extends Reader {
        private final byte[] text;
        private int at;

        Letters(byte[] text) { this.text = text; }

        public int read() { return at < text.length ? text[at++] & 255 : -1; }

        public int read(char[] into, int off, int len) {
            if (len == 0) return 0;
            if (at == text.length) return -1;
            into[off] = (char) read();
            return 1;
        }

        public void close() { }
    }

    private final UnbufferedCharStream in;
    private final byte[] text;
    private int at;

    private Streams(byte[] text, int room) {
        this.text = text;
        in = new UnbufferedCharStream(new Letters(text), room);
    }

    /** The k-th unit from the cursor, or the end. */
    private boolean ahead(int k) { return in.LA(k) == (k <= text.length - at ? text[at + k - 1] & 255 : IntStream.EOF); }

    /** Where the stream is, what comes next there and what came last. */
    private boolean here() { return in.index() == at && ahead(1) && (at == 0 || in.LA(-1) == (text[at - 1] & 255)); }

    /** That many units are consumed, of which there are enough. */
    private boolean moves(int n) {
        for (int i = 0; i < n; i++) {
            in.consume();
            at++;
            if (!here()) return false;
        }
        return true;
    }

    /** After p units the k-th from there is what the text has there, and to look at it moves nothing. */
    public static boolean charsLooks(byte[] text, int room, int p, int k) {
        Streams law = new Streams(text, room);
        return law.here() && law.moves(p) && law.ahead(k) && law.here();
    }

    /** A mark after p units brings back what q more consumed, and what was looked at behind them. */
    public static boolean charsReturns(byte[] text, int room, int p, int q, int k) {
        Streams law = new Streams(text, room);
        if (!law.moves(p)) return false;
        int mark = law.in.mark();
        if (!law.moves(q) || !law.ahead(k)) return false;
        law.in.seek(p);
        law.at = p;
        law.in.release(mark);
        return law.here() && law.moves(text.length - p);
    }

    /** After p units the stream is put at any place from there on, or at the end if the text does not reach so far. */
    public static boolean charsSeeks(byte[] text, int room, int p, int to) {
        Streams law = new Streams(text, room);
        if (!law.moves(p)) return false;
        int mark = law.in.mark();
        law.in.seek(to);
        law.at = Math.min(to, text.length);
        boolean there = law.here();
        law.in.release(mark);
        return there && law.here();
    }

    /** The same where what is there was looked at first. */
    public static boolean charsSeeksSeen(byte[] text, int room, int p, int to) {
        Streams law = new Streams(text, room);
        if (!law.moves(p)) return false;
        int mark = law.in.mark();
        law.in.LA(to - p + 1);
        law.in.seek(to);
        law.at = Math.min(to, text.length);
        boolean there = law.here();
        law.in.release(mark);
        return there && law.here();
    }

    /** Any number of units consumed, looks of up to k ahead, marks and ways back to them, one mark at a time. */
    public static boolean charsHistory(byte[] text, int room, int steps, int script, int k) {
        Streams law = new Streams(text, room);
        int marked = -1, mark = 0;
        for (int i = 0; i < steps; i++) {
            script ^= script << 13;
            script ^= script >>> 17;
            script ^= script << 5;
            int what = script & 3;
            if (what == 0) {
                if (!law.ahead(k)) return false;
            } else if (what == 1 && marked < 0) {
                marked = law.at;
                mark = law.in.mark();
            } else if (what == 1) {
                law.in.seek(marked);
                law.at = marked;
                law.in.release(mark);
                marked = -1;
            } else if (law.at < text.length && !law.moves(1)) {
                return false;
            }
            if (!law.here()) return false;
        }
        return true;
    }

    /** Positive control: the third of four units is two ahead of the first. */
    public static boolean control(int asked) { return charsLooks(new byte[] {1, 2, 3, 4}, 1, 1, asked); }

    /** False on purpose: the stream can be put anywhere, also where its text does not reach. */
    public static boolean goesAllTheWay(int asked) {
        UnbufferedCharStream in = new UnbufferedCharStream(new Letters(new byte[] {1, 2, 3, 4}), 1);
        in.seek(asked);
        return in.index() == asked;
    }
}
