import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.util.Arrays;
import org.apache.commons.compress.archivers.tar.TarArchiveEntry;
import org.apache.commons.compress.archivers.tar.TarArchiveInputStream;
import org.springframework.boot.buildpack.platform.io.Content;
import org.springframework.boot.buildpack.platform.io.InspectedContent;
import org.springframework.boot.buildpack.platform.io.Owner;
import org.springframework.boot.buildpack.platform.io.TarArchive;

/** I5.3 · An archive observation, apart from the size proof: what an independent reader finds in the layer. On the JVM only. */
public class Tar {
    /** The first `first` bytes in one write and the rest in a second one, which starts at that offset. */
    public static boolean readable(int first, int total) throws Exception {
        byte[] source = new byte[total];
        for (int i = 0; i < total; i++) source[i] = (byte) (i % 127);
        InspectedContent content = InspectedContent.of(out -> {
            out.write(source, 0, first);
            out.write(source, first, total - first);
        });
        TarArchive archive = TarArchive.of(layout -> {
            layout.file("payload", Owner.ROOT, content);
            layout.file("marker", Owner.ROOT, Content.of(new byte[] {42}));
        });
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        archive.writeTo(bytes);
        try (TarArchiveInputStream in = new TarArchiveInputStream(new ByteArrayInputStream(bytes.toByteArray()))) {
            TarArchiveEntry one = in.getNextEntry();
            if (one == null || !one.getName().equals("payload") || one.getSize() != total) return false;
            if (!Arrays.equals(source, in.readAllBytes())) return false;
            TarArchiveEntry two = in.getNextEntry();
            return two != null && two.getName().equals("marker") && Arrays.equals(new byte[] {42}, in.readAllBytes())
                    && in.getNextEntry() == null;
        }
    }
}
