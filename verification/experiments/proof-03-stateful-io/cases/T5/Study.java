import it.unimi.dsi.fastutil.io.FastByteArrayOutputStream;

/** T5 · Writing over old bytes moves the cursor as far as writing behind them. The account is an array, a length and a cursor. */
public class Study {
    private final FastByteArrayOutputStream out;
    private final byte[] all = new byte[8];
    private int at;
    private int length;

    private Study(int capacity) {
        out = new FastByteArrayOutputStream(capacity);
    }

    private void write(byte[] from, int off, int len) {
        out.write(from, off, len);
        for (int i = 0; i < len; i++) all[at++] = from[off + i];
        if (at > length) length = at;
    }

    private boolean agrees() {
        if (out.position() != at || out.length() != length) return false;
        byte[] held = out.toByteArray();
        if (held.length != length) return false;
        for (int i = 0; i < length; i++) if (held[i] != all[i]) return false;
        return true;
    }

    /** T5.1: some bytes, a cursor put back among them, a slice of others from there, and one byte more. */
    public static boolean over(byte[] first, int capacity, int back, byte[] second, int off, int len, int last) {
        Study s = new Study(capacity);
        s.write(first, 0, first.length);
        s.out.position(back);
        s.at = back;
        s.write(second, off, len);
        if (!s.agrees()) return false;
        s.out.write(last);
        s.all[s.at++] = (byte) last;
        if (s.at > s.length) s.length = s.at;
        return s.agrees();
    }

    /** T5.2: any number of single and slice writes and of cursors put back, by cursor and length alone. */
    public static boolean history(int capacity, int steps, int script) {
        FastByteArrayOutputStream out = new FastByteArrayOutputStream(capacity);
        byte[] some = new byte[7];
        int at = 0, length = 0;
        for (int i = 0; i < steps; i++) {
            script = script >>> 5 ^ script << 9;
            int n = script >>> 2;
            switch (script & 3) {
                case 0 -> {
                    out.write(n);
                    at++;
                }
                case 1 -> {
                    at = n < length ? n : length;
                    out.position(at);
                }
                default -> {
                    out.write(some, 0, n & 7);
                    at += n & 7;
                }
            }
            if (at > length) length = at;
            if (out.position() != at || out.length() != length) return false;
        }
        return true;
    }

    /** Positive control: a slice behind the last byte. */
    public static boolean control(int back) {
        return over(new byte[] {1, 2, 3}, 2, back, new byte[] {4, 5}, 0, 2, 6);
    }

    /** False control: the cursor stays where the overwrite began. */
    public static boolean staysBehind(int back) {
        FastByteArrayOutputStream out = new FastByteArrayOutputStream();
        out.write(new byte[] {1, 2, 3, 4, 5}, 0, 5);
        out.position(back);
        out.write(new byte[] {7, 8, 9}, 0, 3);
        return out.position() == back;
    }
}
