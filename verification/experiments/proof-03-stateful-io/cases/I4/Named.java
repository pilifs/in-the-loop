import java.io.IOException;
import org.apache.commons.compress.archivers.ArchiveException;
import org.apache.commons.compress.archivers.cpio.CpioArchiveInputStream;

/**
 * I4 with the names' encoding given by the caller. The reader's own default, US-ASCII, is looked for among the aliases
 * of UTF-8 through a stream, which is where the checker stopped. The entries and what is asked of them are Study's, and
 * the lengths and offsets are counted, so that a path of the checker knows where in the archive it is.
 */
public class Named {
    /** The same number, which each path of the checker has counted: what is computed from it is a number too. */
    static int counted(int most) {
        int n = 0;
        while (n < most) n++;
        return n;
    }

    static byte[] counted(byte[] data) {
        int n = counted(data.length);
        byte[] copy = new byte[n];
        for (int i = 0; i < n; i++) copy[i] = data[i];
        return copy;
    }

    static CpioArchiveInputStream open(byte[] data, int checksum) {
        return new CpioArchiveInputStream(Study.archive(data, checksum).open(), "UTF-8");
    }

    /** I4.6: Study#slice. */
    public static boolean slice(byte[] given, int off, int first, int second, int sentinel) throws IOException {
        byte[] data = counted(given);
        int c1 = counted(first), c2 = counted(second);
        CpioArchiveInputStream in = open(data, Study.sum(data));
        if (in.getNextEntry() == null) return false;
        int at = 0;
        try {
            for (int call = 0; call <= data.length; call++) {
                byte[] to = new byte[8];
                for (int i = 0; i < 8; i++) to[i] = (byte) sentinel;
                int n = in.read(to, off, (call & 1) == 0 ? c1 : c2);
                if (n == -1) break;
                if (n < 1) return false;
                for (int i = 0; i < 8; i++) {
                    boolean delivered = i >= off && i < off + n;
                    if (to[i] != (delivered ? data[at + i - off] : (byte) sentinel)) return false;
                }
                at += n;
            }
            return at == data.length && in.getNextEntry() != null && in.read() == 7 && in.read() == -1 && in.getNextEntry() == null;
        } catch (ArchiveException rejected) {
            return false;
        }
    }

    /** I4.7: Study#corrupt. */
    public static boolean corrupt(byte[] given, int off, int sentinel) throws IOException {
        byte[] data = counted(given);
        CpioArchiveInputStream in = open(data, Study.sum(data) + 1);
        in.getNextEntry();
        byte[] to = new byte[8];
        for (int i = 0; i < 8; i++) to[i] = (byte) sentinel;
        if (in.read(to, off, data.length) != data.length) return false;
        for (int i = 0; i < data.length; i++) if (to[off + i] != data[i]) return false;
        try {
            in.read(to, off, 1);
            return false;
        } catch (ArchiveException rejected) {
            return true;
        }
    }

    /** I4.8: Study#callerBytesDecide. */
    public static boolean callerBytesDecide(byte[] given, int off, int sentinel) throws IOException {
        byte[] data = counted(given);
        CpioArchiveInputStream in = open(data, Study.sum(data));
        in.getNextEntry();
        byte[] to = new byte[8];
        for (int i = 0; i < 8; i++) to[i] = (byte) sentinel;
        in.read(to, off, data.length);
        int first = 0;
        for (int i = 0; i < data.length; i++) first += to[i] & 255;
        boolean accepted;
        try {
            accepted = in.read(to, 0, 1) == -1;
        } catch (ArchiveException rejected) {
            accepted = false;
        }
        return accepted == (first == Study.sum(data));
    }

    /** Positive control: the recorded payload at offset zero. */
    public static boolean control(int off) throws IOException {
        return slice(new byte[] {1, (byte) 128, 3}, off, 3, 3, 9);
    }

    /** False control: the right bytes say nothing about validation, so an archive that is off by one is not accepted. */
    public static boolean acceptsCorrupt(int off) throws IOException {
        return !corrupt(new byte[] {1, (byte) 128, 3}, off, 0);
    }
}
