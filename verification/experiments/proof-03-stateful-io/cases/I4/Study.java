import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import org.apache.commons.compress.archivers.ArchiveException;
import org.apache.commons.compress.archivers.cpio.CpioArchiveInputStream;

/** I4 · Checksum the bytes actually delivered. The archive is laid out here, field by field, and never by the library. */
public class Study {
    static final class Archive {
        final byte[] bytes = new byte[400];
        int size;

        void text(String s) {
            for (int i = 0; i < s.length(); i++) bytes[size++] = (byte) s.charAt(i);
        }

        void hex(int value) {
            for (int shift = 28; shift >= 0; shift -= 4) {
                int digit = value >>> shift & 15;
                bytes[size++] = (byte) (digit < 10 ? '0' + digit : 'a' + digit - 10);
            }
        }

        void pad() {
            while ((size & 3) != 0) size++;
        }

        /** The new CRC format: magic, inode, mode, uid, gid, links, time, size, four device fields, name size, checksum. */
        void entry(int inode, int mode, String name, byte[] data, int checksum) {
            text("070702");
            int[] fields = {inode, mode, 0, 0, 1, 0, data.length, 0, 0, 0, 0, name.length() + 1, checksum};
            for (int field : fields) hex(field);
            text(name);
            size++;
            pad();
            for (byte b : data) bytes[size++] = b;
            pad();
        }

        InputStream open() {
            return new ByteArrayInputStream(bytes, 0, size);
        }
    }

    static int sum(byte[] data) {
        int s = 0;
        for (byte b : data) s += b & 255;
        return s;
    }

    static Archive archive(byte[] data, int checksum) {
        Archive a = new Archive();
        a.entry(1, 0100644, "a", data, checksum);
        a.entry(2, 0100644, "b", new byte[] {7}, 7);
        a.entry(0, 0, "TRAILER!!!", new byte[0], 0);
        return a;
    }

    /** I4.1: any payload, offset, sentinel and chunk pair: exact data, intact neighbours, a quiet end and a readable second entry. */
    public static boolean slice(byte[] data, int off, int c1, int c2, int sentinel) throws IOException {
        CpioArchiveInputStream in = new CpioArchiveInputStream(archive(data, sum(data)).open());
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

    /** I4.2: a declared checksum that is off by one is rejected once the entry's end is read, whatever the caller's array held. */
    public static boolean corrupt(byte[] data, int off, int sentinel) throws IOException {
        CpioArchiveInputStream in = new CpioArchiveInputStream(archive(data, sum(data) + 1).open());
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

    /** I4.3: what the parent accepts is decided by bytes the caller owned: the sum of the cells before the slice. */
    public static boolean callerBytesDecide(byte[] data, int off, int sentinel) throws IOException {
        CpioArchiveInputStream in = new CpioArchiveInputStream(archive(data, sum(data)).open());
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
        return accepted == (first == sum(data));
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
