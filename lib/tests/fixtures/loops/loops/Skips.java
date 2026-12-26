package loops;

import java.util.Random;

/**
 * Skips over a text of any length. What the source has given, what the buffer has left and what is still to be skipped come to one
 * number that no two of them say. And a loop that asks whether the last skip gave nothing, and whether something is left to skip,
 * has states with either answer but not with both.
 *
 * <p>Each flaw is of one number out of all, which no sample meets by chance.
 */
public final class Skips {
    private Skips() {}

    static final int ODD = 977;

    /** Skips as much as it is asked for, or as the pace says for this call. */
    static final class Source {
        final int length;
        final char[] pace;
        int at;
        int call;

        Source(int length, char[] pace) {
            this.length = length;
            this.pace = pace;
        }

        int skip(long most) {
            int n = (int) Math.min(most, length - at);
            if (call < pace.length) {
                n = Math.min(n, pace[call++]);
            }
            at += n;
            return n;
        }

        boolean read() {
            if (at >= length) {
                return false;
            }
            at++;
            return true;
        }
    }

    /** A buffer of any room before the source. */
    static final class Buffer {
        final Source source;
        final int room;
        final boolean flawed;
        int next;
        int end;

        Buffer(Source source, int room, boolean flawed) {
            this.source = source;
            this.room = room;
            this.flawed = flawed;
        }

        /** Skips what the buffer has left, and fills it again as long as that is not enough. */
        long skip(long n) {
            long left = n;
            while (left > 0) {
                if (next >= end) {
                    next = 0;
                    end = source.skip(room);
                    if (end == 0 && source.read()) {
                        end = 1;
                    }
                }
                if (next >= end) {
                    break;
                }
                long has = end - next;
                if (left <= has) {
                    next += (int) left;
                    left = 0;
                    break;
                }
                left -= flawed && has == ODD ? has - 1 : has;
                next = end;
            }
            return n - left;
        }
    }

    /** Two skips through a buffer give where its reader is, and less than was asked for only at the end. */
    public static boolean through(int length, char[] pace, int room, long first, long n, boolean flawed) {
        Source source = new Source(length, pace);
        Buffer in = new Buffer(source, room, flawed);
        long one = in.skip(first);
        long two = in.skip(n);
        long at = source.at - (in.end - in.next);
        return one + two == at && two <= n && (two == n || at == length);
    }

    /** Asks the source to skip, and reads one unit where it skips none. A flawed one takes that unit for one the source has skipped. */
    static long past(Source source, long n, boolean flawed) {
        long left = n;
        long last = 0;
        while (left != 0) {
            last = source.skip(left);
            if (last >= left) {
                break;
            }
            if (last == 0) {
                if (!source.read()) {
                    break;
                }
                left--;
                last = flawed ? 1 : 0;
            } else {
                left -= last;
            }
        }
        return n - (left - last);
    }

    /** What is skipped is what was asked for, or all there was. */
    public static boolean passes(int length, char[] pace, long n, boolean flawed) {
        return past(new Source(length, pace), n, flawed) == Math.min(n, length);
    }

    private static void advance(Source source, char[] steps) {
        for (char by : steps) {
            source.skip(by);
        }
    }

    /** A place that only goes on is never before where it was, which the loop that moves it has no number for. */
    public static boolean advances(int length, char[] pace, long first, char[] steps) {
        Source source = new Source(length, pace);
        source.skip(first);
        int was = source.at;
        advance(source, steps);
        return source.at >= was;
    }

    /** Goes round once, and twice for one length out of all: then the loop's head is met again. */
    public static boolean once(int length, int odd) {
        int rounds = 0;
        int n = 0;
        while (n < length) {
            rounds++;
            if (length - n != odd) {
                break;
            }
            n++;
        }
        return rounds <= 1;
    }

    public static void main(String[] args) {
        Random random = new Random(7);
        int[] flawed = new int[2];
        for (int round = 0; round < 40000; round++) {
            boolean flaw = round % 2 == 1;
            int length = random.nextInt(round % 3 == 0 ? 2000 : 12);
            char[] pace = new char[random.nextInt(5)];
            for (int i = 0; i < pace.length; i++) {
                pace[i] = (char) (random.nextInt(6) == 0 ? ODD : random.nextInt(5));
            }
            int room = random.nextInt(8) == 0 ? ODD : 1 + random.nextInt(9);
            long n = random.nextInt(length + 3);
            boolean through = through(length, pace, room, random.nextInt(6), n, flaw);
            boolean passes = passes(length, pace, n, flaw);
            if (!flaw && !(through && passes) || !advances(length, pace, n, pace) || !once(length, 0)) {
                throw new AssertionError("round " + round);
            }
            flawed[0] += through ? 0 : 1;
            flawed[1] += passes ? 0 : 1;
        }
        System.out.println("ok " + (flawed[0] > 0) + " " + (flawed[1] > 0) + " " + once(ODD, ODD));
    }
}
