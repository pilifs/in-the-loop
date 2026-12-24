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

    /** The same over a source that may end first: the wrapper goes on counting, so its count is the position or the source has ended. */
    public static boolean pastTheEnd(int limit, int length, int most, int steps, int script) {
        Source source = new Source(length, most);
        Limited in = new Limited(source, limit);
        for (int i = 0; i < steps; i++) {
            script = script >>> 3 ^ script << 7;
            int before = source.at;
            if ((script & 1) == 0) {
                if (in.read() != (before < Math.min(limit, length) ? before : -1)) {
                    return false;
                }
            } else {
                in.skip(script >>> 1);
            }
        }
        return in.count == source.at || source.at == length;
    }

    /** Remembers that its source has ended, and then answers without asking it. */
    static final class Latched {
        final Source in;
        boolean ended;

        Latched(Source in) {
            this.in = in;
        }

        int read() {
            if (ended) {
                return -1;
            }
            int unit = in.read();
            ended = unit < 0;
            return unit;
        }
    }

    /** Any number of reads through a flag that says the source has ended: it is set only once that is so. */
    public static boolean latched(int length, int steps) {
        Source source = new Source(length, 1);
        Latched in = new Latched(source);
        for (int i = 0; i < steps; i++) {
            int before = source.at;
            if (in.read() != (before < length ? before : -1)) {
                return false;
            }
        }
        return true;
    }

    /** Room that grows piece by piece, as a stream's list of buffers does: what is written next stands in the last piece. */
    static final class Pieces {
        int start;
        int room;
        int count;

        Pieces(int room) {
            this.room = room;
        }

        void write() {
            int at = count - start;
            if (at == room) {
                start += room;
                room = Math.max(room << 1, 1);
                at = 0;
            }
            if (at < 0 || at >= room) {
                throw new IndexOutOfBoundsException();
            }
            count++;
        }
    }

    /** Any number of units into pieces of growing size. That each finds room is a relation of three numbers. */
    public static boolean inPieces(int room, int steps) {
        Pieces out = new Pieces(room);
        for (int i = 0; i < steps; i++) {
            out.write();
        }
        return out.count == steps;
    }

    /** A copy made first of what a source has, beside the source, through any number of reads. It is one where the mask is 255. */
    public static boolean copied(byte[] units, int mask, int steps) {
        int[] copy = new int[units.length];
        for (int i = 0; i < copy.length; i++) {
            copy[i] = units[i] & mask;
        }
        java.io.ByteArrayInputStream in = new java.io.ByteArrayInputStream(units);
        int at = 0;
        for (int i = 0; i < steps; i++) {
            int want = at < copy.length ? copy[at] : -1;
            if (in.read() != want) {
                return false;
            }
            if (want >= 0) {
                at++;
            }
        }
        return true;
    }

    /** Gives the first units of an array that it holds, then what a source has. It lets go with the last of them, or later. */
    static final class Handed {
        final Source rest;
        final int end;
        final int late;
        int[] held;
        int at;

        Handed(int room, int end, int late, Source rest) {
            this.rest = rest;
            this.end = end;
            this.late = late;
            held = new int[room];
        }

        int read() {
            if (held == null) {
                return rest.read();
            }
            int unit = held[at++];
            if (at >= end + late) {
                held = null;
            }
            return unit;
        }
    }

    /** As long as the array is held a unit is left to give. That its place is at most the end does not say it. */
    public static boolean handed(int room, int end, int late, int steps) {
        Handed in = new Handed(room, end, late, new Source(end, 1));
        for (int i = 0; i < steps; i++) {
            in.read();
        }
        return in.held == null || in.at < in.end;
    }

    /** Has nothing to initialize. */
    static final class Quiet {
        static int one(int n) {
            return n / n;
        }
    }

    /** A class first met in a late iteration, whose initialization is nothing that iteration did. */
    public static boolean metLate(int steps) {
        int count = 0;
        for (int i = 0; i < steps; i++) {
            count += i > 5 ? Quiet.one(i) : 1;
        }
        return count == Math.max(steps, 0);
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
