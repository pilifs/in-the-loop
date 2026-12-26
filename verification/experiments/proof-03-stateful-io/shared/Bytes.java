import java.io.InputStream;

/**
 * A source whose byte at position i is the low byte of i. It has any length, so a history over it needs no contents, and it
 * moves at most {@code most} bytes in one bulk call. It stands in for a delegate: a result over it is about the wrapper and
 * never about a deployed stream.
 */
final class Bytes extends InputStream {
    final int length;
    final int most;
    int at;

    Bytes(int length, int most) {
        this.length = length;
        this.most = most;
    }

    @Override
    public int read() {
        if (at >= length) return -1;
        return at++ & 255;
    }

    @Override
    public int read(byte[] to, int off, int len) {
        if (len == 0) return 0;
        if (at >= length) return -1;
        int k = Math.min(Math.min(len, most), length - at);
        for (int i = 0; i < k; i++) to[off + i] = (byte) at++;
        return k;
    }
}
