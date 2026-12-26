import java.io.ByteArrayOutputStream;
import java.io.IOException;
import org.springframework.boot.buildpack.platform.io.InspectedContent;

/** I5 · Count a write's length independently of its offset. */
public class Study {
    static boolean holds(InspectedContent content, byte[] expected, int size) throws IOException {
        if (content.size() != size) return false;
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        content.writeTo(out);
        byte[] actual = out.toByteArray();
        if (actual.length != size) return false;
        for (int i = 0; i < size; i++) if (actual[i] != expected[i]) return false;
        return true;
    }

    static int copy(byte[] from, int off, int len, byte[] to, int at) {
        for (int i = 0; i < len; i++) to[at++] = from[off + i];
        return at;
    }

    /** I5.1: up to three legal slices, empty ones among them. */
    public static boolean writes(byte[] b, int o1, int n1, int o2, int n2, int o3, int n3) throws IOException {
        byte[] expected = new byte[n1 + n2 + n3];
        copy(b, o3, n3, expected, copy(b, o2, n2, expected, copy(b, o1, n1, expected, 0)));
        InspectedContent content = InspectedContent.of(out -> {
            out.write(b, o1, n1);
            out.write(b, o2, n2);
            out.write(b, o3, n3);
        });
        return holds(content, expected, n1 + n2 + n3);
    }

    /** I5.2: one write, the same bytes cut in two, and the same bytes from another place in a larger array agree. */
    public static boolean relayout(byte[] b, int cut, int shift, int around) throws IOException {
        byte[] wide = new byte[b.length + shift + 1];
        for (int i = 0; i < wide.length; i++) wide[i] = (byte) around;
        copy(b, 0, b.length, wide, shift);
        InspectedContent whole = InspectedContent.of(out -> out.write(b, 0, b.length));
        InspectedContent split = InspectedContent.of(out -> {
            out.write(b, 0, cut);
            out.write(b, cut, b.length - cut);
        });
        InspectedContent moved = InspectedContent.of(out -> out.write(wide, shift, b.length));
        return holds(whole, b, b.length) && holds(split, b, b.length) && holds(moved, b, b.length);
    }

    /** Positive control: a write from offset zero. */
    public static boolean control(int off) throws IOException {
        return writes(new byte[] {'t', 'e', 's', 't'}, off, 4, 0, 0, 0, 0);
    }

    /** False control: a size that takes the offset from the length. */
    public static boolean chargesOffset(int off) throws IOException {
        byte[] b = {'x', 'x', 'x', 'x', 'x', 't', 'e', 's', 't'};
        return InspectedContent.of(out -> out.write(b, off, 4)).size() == 4 - off;
    }
}
