import com.google.common.jimfs.Configuration;
import com.google.common.jimfs.Jimfs;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.FileSystem;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

/** I3 · A zero-length read after EOF, through the public file system. Bytes are 1, 2, 3 and so on. */
public class Study {
    static byte[] bytes(int from, int count) {
        byte[] b = new byte[count];
        for (int i = 0; i < count; i++) b[i] = (byte) (from + i + 1);
        return b;
    }

    static boolean kept(byte[] to) {
        for (byte b : to) if (b != 77) return false;
        return true;
    }

    /** Two streams on one file, both moved by `reads` single reads. Past the end, the end has been reported. */
    interface Probe {
        boolean check(Path file, InputStream in, InputStream twin) throws IOException;
    }

    static boolean twins(int size, int reads, Probe probe) throws IOException {
        try (FileSystem fs = Jimfs.newFileSystem(Configuration.unix())) {
            Path file = fs.getPath("/data");
            Files.write(file, bytes(0, size));
            try (InputStream in = Files.newInputStream(file); InputStream twin = Files.newInputStream(file)) {
                for (int i = 0; i < reads; i++) {
                    int expected = i < size ? i + 1 : -1;
                    if (in.read() != expected || twin.read() != expected) return false;
                }
                return probe.check(file, in, twin);
            }
        }
    }

    /** I3.1: an empty read gives zero, keeps the destination, and the reads after it are the twin's. */
    public static boolean empty(int size, int reads, int off) throws IOException {
        return twins(size, reads, (file, in, twin) -> {
            byte[] to = new byte[8];
            java.util.Arrays.fill(to, (byte) 77);
            if (in.read(to, off, 0) != 0 || !kept(to)) return false;
            for (int i = 0; i <= size; i++) if (in.read() != twin.read()) return false;
            return true;
        });
    }

    /** I3.3: whatever an empty read returns, a stream that made one sees bytes appended later exactly as its twin does. */
    public static boolean grown(int size, int reads, int off, int grow) throws IOException {
        return twins(size, reads, (file, in, twin) -> {
            in.read(new byte[8], off, 0);
            Files.write(file, bytes(size, grow), StandardOpenOption.APPEND);
            for (int i = 0; i <= size + grow; i++) if (in.read() != twin.read()) return false;
            return true;
        });
    }

    /** Positive control: an empty read away from the end. */
    public static boolean control(int off) throws IOException {
        return empty(3, 1, off);
    }

    /** False control: a rule that reports the end before it looks at the request. */
    public static boolean endFirst(int off) throws IOException {
        return twins(1, 2, (file, in, twin) -> in.read(new byte[8], off, 0) == -1);
    }
}
