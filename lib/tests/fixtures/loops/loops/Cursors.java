package loops;

/**
 * A reader's wrapper that counts what it takes from its source, beside the source's own position and an account kept
 * apart from both: three numbers that say one thing, through any number of operations. What an invariant of single
 * numbers keeps of them is that each is not negative, which proves nothing of what the wrapper hands out next.
 */
public final class Cursors {
    private Cursors() {}

    /** Holds its own positions, and gives at most so many at a time. */
    static final class Source {
        final int length;
        final int most;
        int at;

        Source(int length, int most) {
            this.length = length;
            this.most = most;
        }

        int read() {
            return at < length ? at++ : -1;
        }

        int skip(int n) {
            int k = Math.min(Math.min(n, most), length - at);
            at += k;
            return k;
        }
    }

    /** The first of a source's positions, up to a limit. */
    static final class Limited {
        final Source in;
        final int limit;
        /** No constructor sets it. */
        int count;

        Limited(Source in, int limit) {
            this.in = in;
            this.limit = limit;
        }

        int read() {
            if (count >= limit) {
                return -1;
            }
            count++;
            return in.read();
        }

        int skip(int n) {
            int k = in.skip(Math.min(n, limit - count));
            count += k;
            return k;
        }

        /** Takes what was asked for what was given. */
        int skipAsked(int n) {
            int k = Math.min(n, limit - count);
            in.skip(k);
            count += k;
            return k;
        }
    }

    /** Any number of reads and skips, which one the script says: the wrapper never leaves its source. */
    public static boolean together(int limit, int length, int most, int steps, int script) {
        Source source = new Source(length, most);
        Limited in = new Limited(source, limit);
        for (int i = 0; i < steps; i++) {
            script = script >>> 3 ^ script << 7;
            int before = source.at;
            if ((script & 1) == 0) {
                if (in.read() != (before < limit ? before : -1)) {
                    return false;
                }
            } else {
                in.skip(script >>> 1);
            }
        }
        return in.count == source.at;
    }

    /** The same with one skip that counts what was asked, after any number of reads. */
    public static boolean parted(int limit, int length, int most, int steps, int n) {
        Source source = new Source(length, most);
        Limited in = new Limited(source, limit);
        for (int i = 0; i < steps; i++) {
            in.read();
        }
        in.skipAsked(n);
        return in.count == source.at;
    }
}
