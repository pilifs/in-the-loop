import java.io.ByteArrayInputStream;
import java.io.IOException;
import org.apache.commons.io.input.BOMInputStream;

/** T2 · A stream that hides a UTF-8 mark hides it again after a reset. The account is a position and a marked one. */
public class Study {
    private final BOMInputStream in;
    private final byte[] data;
    private int at;
    private int marked;

    private Study(byte[] data) throws IOException {
        in = new BOMInputStream(new ByteArrayInputStream(data));
        this.data = data;
        at = marked = hidden(data);
    }

    /** How many bytes in front a reader never sees. */
    static int hidden(byte[] data) {
        return data.length >= 3 && data[0] == (byte) 0xEF && data[1] == (byte) 0xBB && data[2] == (byte) 0xBF ? 3 : 0;
    }

    private boolean read() throws IOException {
        if (at >= data.length) return in.read() == -1;
        return in.read() == (data[at++] & 255);
    }

    private boolean toEnd() throws IOException {
        while (at < data.length) if (!read()) return false;
        return read();
    }

    /** T2.1: any number of reads, a reset that no mark preceded, and then everything once more. */
    public static boolean unmarked(byte[] data, int before) throws IOException {
        Study s = new Study(data);
        for (int i = 0; i < before; i++) if (!s.read()) return false;
        s.in.reset();
        s.at = s.marked;
        return s.toEnd();
    }

    /** T2.2: the same with a mark between two runs of reads. */
    public static boolean marked(byte[] data, int before, int behind) throws IOException {
        Study s = new Study(data);
        for (int i = 0; i < before; i++) if (!s.read()) return false;
        s.in.mark(9);
        s.marked = s.at;
        for (int i = 0; i < behind; i++) if (!s.read()) return false;
        s.in.reset();
        s.at = s.marked;
        return s.toEnd();
    }

    /** T2.3: any number of reads, skips, marks and resets in any order. */
    public static boolean history(byte[] data, int steps, int script) throws IOException {
        Study s = new Study(data);
        for (int i = 0; i < steps; i++) {
            script = script >>> 3 ^ script << 7;
            switch (script & 7) {
                case 0 -> {
                    s.in.mark(9);
                    s.marked = s.at;
                }
                case 1 -> {
                    s.in.reset();
                    s.at = s.marked;
                }
                case 2 -> {
                    int asked = script >>> 3 & 3, k = Math.min(asked, s.data.length - s.at);
                    if (s.in.skip(asked) != k) return false;
                    s.at += k;
                }
                default -> {
                    if (!s.read()) return false;
                }
            }
        }
        return true;
    }

    /** Positive control: a mark, one read and a reset behind a hidden mark. */
    public static boolean control(int before) throws IOException {
        return marked(new byte[] {(byte) 0xEF, (byte) 0xBB, (byte) 0xBF, 'a', 'b'}, before, 1);
    }

    /** False control: the hidden mark is the first thing seen after a reset. */
    public static boolean showsMark(int before) throws IOException {
        Study s = new Study(new byte[] {(byte) 0xEF, (byte) 0xBB, (byte) 0xBF, 'a', 'b'});
        for (int i = 0; i < before; i++) if (!s.read()) return false;
        s.in.reset();
        return s.in.read() == 0xEF;
    }
}
