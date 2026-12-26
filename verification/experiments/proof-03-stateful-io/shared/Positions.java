import java.io.Reader;

/**
 * A source whose unit at position i is i itself, cut to a char. It has any length, so a history over it needs no
 * contents, and it moves at most {@code most} units in one bulk call. It stands in for a delegate: a result over it is
 * about the wrapper and never about a deployed reader.
 */
final class Positions extends Reader {
    final int length;
    final int most;
    int at;

    Positions(int length, int most) {
        this.length = length;
        this.most = most;
    }

    @Override
    public int read() {
        if (at >= length) return -1;
        return (char) at++;
    }

    @Override
    public int read(char[] to, int off, int len) {
        if (len == 0) return 0;
        if (at >= length) return -1;
        int k = Math.min(Math.min(len, most), length - at);
        for (int i = 0; i < k; i++) to[off + i] = (char) at++;
        return k;
    }

    @Override
    public long skip(long n) {
        int k = (int) Math.min(Math.min(n, most), length - at);
        at += k;
        return k;
    }

    @Override
    public void close() {}
}
