import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;

/**
 * What java.nio.channels promises of a SeekableByteChannel, asked of one that is opened over bytes the caller knows: where it stands and
 * how much it holds after reads, seeks, cuts and a write. Every place that is not negative is legal, and behind the end it reads as the
 * end. It is written from the documentation of SeekableByteChannel and ReadableByteChannel and names no class under test. What that leaves
 * open is left open here: how much a read gives, what stands in a gap that a write leaves, and an IOException for a place behind the end.
 */
final class Placed {
    private final SeekableByteChannel channel;
    private final byte[] text;
    private long at, size;

    /** The channel must not write into `text`, which is what it held at first. */
    Placed(SeekableByteChannel channel, byte[] text) {
        this.channel = channel;
        this.text = text;
        this.size = text.length;
    }

    private boolean told() throws IOException {
        return channel.position() == at && channel.size() == size;
    }

    /** A read into a buffer of `room`, which is one or more. `cell` is any place of the buffer. */
    private boolean read(int room, int cell) throws IOException {
        ByteBuffer into = ByteBuffer.allocate(room);
        int got = channel.read(into);
        if (at >= size) return got == -1 && into.position() == 0 && told();
        if (got < 0 || got > room || got > size - at || into.position() != got) return false;
        if (cell < got && into.get(cell) != text[(int) at + cell]) return false;
        at += got;
        return told();
    }

    private boolean seek(long to) throws IOException {
        try {
            channel.position(to);
        } catch (IOException refused) {
            return to > size && told();
        }
        at = to;
        return told();
    }

    private boolean cut(long to) throws IOException {
        channel.truncate(to);
        size = Math.min(size, to);
        at = Math.min(at, to);
        return told();
    }

    /** From any place, a read gives what is there and moves on by what it gave. */
    boolean seeks(long to, int room, int cell) throws IOException {
        return seek(to) && read(room, cell) && read(1, 0);
    }

    /** A negative place is an IllegalArgumentException, and the channel stays where it was. */
    boolean refuses(int p, long to) throws IOException {
        if (!seek(p)) return false;
        try {
            channel.position(to);
        } catch (IllegalArgumentException refused) {
            return told() && read(1, 0);
        }
        return false;
    }

    /** A cut takes away what is behind it, leaves a shorter text alone, and brings a place behind it back to it. */
    boolean cuts(int p, long to) throws IOException {
        return seek(p) && cut(to) && read(1, 0) && seek(0) && read(4, 0);
    }

    /** A write at a place puts its bytes there and grows the text if it reaches further. `cell` is any place that has a value afterwards. */
    boolean writes(int p, byte[] piece, int cell) throws IOException {
        if (!seek(p) || channel.write(ByteBuffer.wrap(piece)) != piece.length) return false;
        at = p + piece.length;
        if (piece.length > 0) size = Math.max(size, at);
        if (!told()) return false;
        boolean written = cell >= p && cell < p + piece.length;
        if (!written && cell >= text.length) return true;
        ByteBuffer into = ByteBuffer.allocate(1);
        channel.position(cell);
        return channel.read(into) == 1 && into.get(0) == (written ? piece[cell - p] : text[cell]);
    }

    /** Any number of reads, seeks and cuts in any order. */
    boolean history(int steps, int script, int asked) throws IOException {
        for (int i = 0; i < steps; i++) {
            script ^= script << 13;
            script ^= script >>> 17;
            script ^= script << 5;
            int what = script & 7;
            boolean held = what == 0 ? seek(asked) : what == 1 ? seek(script >>> 3 & 7) : what == 2 ? cut(asked)
                    : what == 3 ? cut(script >>> 3 & 7) : read(1 + (script >>> 3 & 1), script >>> 4 & 1);
            if (!held) return false;
        }
        return true;
    }
}
