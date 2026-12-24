import it.unimi.dsi.fastutil.io.FastByteArrayOutputStream;

/**
 * T5 · The history of Study with a script that does put the cursor back among the bytes. The one there turns so that it reaches
 * places from 4096 on only, and a thousand steps write some two thousand bytes. So it asks nothing of an overwrite.
 */
public class Again {
    /** Any number of single writes, of slices, and of cursors put back to any of the first 64 places there are. */
    public static boolean history(int capacity, int steps, int script) {
        FastByteArrayOutputStream out = new FastByteArrayOutputStream(capacity);
        byte[] some = new byte[7];
        int at = 0, length = 0;
        for (int i = 0; i < steps; i++) {
            script ^= script << 13;
            script ^= script >>> 17;
            script ^= script << 5;
            int n = script >>> 2;
            switch (script & 3) {
                case 0 -> {
                    out.write(n);
                    at++;
                }
                case 1 -> {
                    at = Math.min(n & 63, length);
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
}
