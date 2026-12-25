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
            if (!reads(text, 1 + random.nextInt(5), random.nextInt(16))) {
                throw new AssertionError("round " + round);
            }
        }
        System.out.println("ok");
    }
}
