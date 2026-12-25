package loops;

/**
 * A text of any length read through a buffer, which is filled again once it has been read. Each byte read is the text's next one
 * because the buffer holds a piece of the text, and because where that piece begins, how far the reader is in it and how far the
 * source has been read belong together. No bound on single numbers says any of it.
 */
public final class Buffers {
    private Buffers() {}

    static final class Buffered {
        final byte[] text;
        final byte[] buffer;
        int taken;
        int at;
        int held;

        Buffered(byte[] text, int room) {
            this.text = text;
            buffer = new byte[room];
        }

        int read() {
            if (at >= held && !fill()) {
                return -1;
            }
            return buffer[at++] & 255;
        }

        boolean fill() {
            int n = Math.min(buffer.length, text.length - taken);
            if (n <= 0) {
                return false;
            }
            System.arraycopy(text, taken, buffer, 0, n);
            taken += n;
            held = n;
            at = 0;
            return true;
        }
    }

    /** Makes its buffer at the first read, and at the end of the text says that it holds nothing: the bytes are still there. */
    static final class Emptied {
        private static final byte[] NONE = new byte[0];
        final byte[] text;
        final int room;
        byte[] buffer = NONE;
        int taken;
        int at;
        int held;

        Emptied(byte[] text, int room) {
            this.text = text;
            this.room = room;
        }

        int read() {
            if (at >= held) {
                fill();
                if (at >= held) {
                    return -1;
                }
            }
            return buffer[at++] & 255;
        }

        void fill() {
            if (buffer == NONE) {
                buffer = new byte[room];
            }
            at = 0;
            held = 0;
            int n = Math.min(buffer.length, text.length - taken);
            if (n > 0) {
                System.arraycopy(text, taken, buffer, 0, n);
                taken += n;
                held = n;
            }
        }
    }

    /** The same through a buffer that is emptied at the end. */
    public static boolean empties(byte[] text, int room, int steps) {
        Emptied in = new Emptied(text, room);
        int at = 0;
        for (int i = 0; i < steps; i++) {
            int want = at < text.length ? text[at++] & 255 : -1;
            if (in.read() != want) {
                return false;
            }
        }
        return true;
    }

    /** Any number of reads through a buffer with any room give the text, and then its end. */
    public static boolean reads(byte[] text, int room, int steps) {
        Buffered in = new Buffered(text, room);
        int at = 0;
        for (int i = 0; i < steps; i++) {
            int want = at < text.length ? text[at++] & 255 : -1;
            if (in.read() != want) {
                return false;
            }
        }
        return true;
    }

    public static void main(String[] args) {
        java.util.Random random = new java.util.Random(5);
        for (int round = 0; round < 20000; round++) {
            byte[] text = new byte[random.nextInt(12)];
            random.nextBytes(text);
            int room = 1 + random.nextInt(5);
            int steps = random.nextInt(16);
            if (!reads(text, room, steps) || !empties(text, room, steps)) {
                throw new AssertionError("round " + round);
            }
        }
        System.out.println("ok");
    }
}
