import java.io.IOException;
import org.springframework.boot.buildpack.platform.io.InspectedContent;

/** I5, any number of operations. Empty writes add nothing to the contents, so their number needs no memory. */
public class History {
    /** I5.6: any number of empty writes at an offset, and then one real write from there. */
    public static boolean empties(byte[] b, int off, int len, int steps) throws IOException {
        return InspectedContent.of(out -> {
            for (int i = 0; i < steps; i++) out.write(b, off, 0);
            out.write(b, off, len);
        }).size() == len;
    }
}
