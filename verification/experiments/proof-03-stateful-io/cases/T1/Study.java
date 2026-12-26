import java.io.IOException;
import org.apache.commons.io.input.CharSequenceReader;

/** T1 · A skip gives what is left of the window, however much is asked. The account is a position and a marked one. */
public class Study {
    private final CharSequenceReader in;
    private final char[] text;
    private final int end;
    private int at;
    private int marked;

    private Study(char[] text, int start, int end) {
        in = new CharSequenceReader(new String(text), start, end);
        this.text = text;
        this.end = Math.min(text.length, end);
        at = marked = start;
    }

    private boolean read() throws IOException {
        if (at >= end) return in.read() == -1;
        return in.read() == text[at++];
    }

    private boolean skip(long asked) throws IOException {
        int left = at < end ? end - at : 0, k = asked < left ? (int) asked : left;
        at += k;
        return in.skip(asked) == k;
    }

    /** T1.1: after p reads of the window from start to end, any request, and then the unit behind what was skipped. */
    public static boolean skipped(char[] text, int start, int end, int p, long asked) throws IOException {
        Study s = new Study(text, start, end);
        for (int i = 0; i < p; i++) if (!s.read()) return false;
        return s.skip(asked) && s.read();
    }

    /** T1.2: any number of reads, skips, marks and resets in any order. A skip asks what the script says, or `asked`. */
    public static boolean history(char[] text, int start, int end, int steps, long script, long asked) throws IOException {
        Study s = new Study(text, start, end);
        for (int i = 0; i < steps; i++) {
            script = (script >>> 7 ^ script << 9) + 0x9E3779B97F4A7C15L;
            switch ((int) script & 7) {
                case 0 -> {
                    s.in.mark(0);
                    s.marked = s.at;
                }
                case 1 -> {
                    s.in.reset();
                    s.at = s.marked;
                }
                case 2 -> {
                    if (!s.skip(asked)) return false;
                }
                case 3 -> {
                    if (!s.skip(script >>> 3)) return false;
                }
                default -> {
                    if (!s.read()) return false;
                }
            }
        }
        return true;
    }

    /** Positive control: two of four units, after one was read. */
    public static boolean control(int asked) throws IOException {
        return skipped(new char[] {'a', 'b', 'c', 'd'}, 0, 9, 1, asked);
    }

    /** False control: a skip that gives whatever is asked. */
    public static boolean givesAll(int asked) throws IOException {
        return new CharSequenceReader("abcd").skip(asked) == asked;
    }
}
