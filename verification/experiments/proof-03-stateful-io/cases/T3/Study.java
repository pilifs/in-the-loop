import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import org.apache.commons.io.input.BOMInputStream;

/** T3 · What the stream tells its hook of bytes read adds up to what its delegate gave. The probe for a mark is told too. */
public class Study extends BOMInputStream {
    // The hook is called while the superclass is made, so neither field may have an initializer.
    private long told;
    private boolean odd;

    private Study(InputStream in) throws IOException {
        super(in);
    }

    @Override
    protected void afterRead(int n) throws IOException {
        if (n > 0) told += n;
        else if (n < -1) odd = true;
    }

    /** T3.1: any number of reads of one byte or of up to three, over a source of any length and progress. */
    public static boolean reads(int length, int most, int steps, int script) throws IOException {
        Bytes base = new Bytes(length, most);
        Study in = new Study(base);
        byte[] to = new byte[3];
        for (int i = 0; i < steps; i++) {
            script = script >>> 3 ^ script << 7;
            if ((script & 1) == 0) in.read();
            else in.read(to, 0, script >>> 1 & 3);
            if (in.told != base.at || in.odd) return false;
        }
        return in.told == base.at;
    }

    /** T3.2: two bulk reads and then single ones to the end, over any bytes, a hidden mark among them. */
    public static boolean told(byte[] data, int first, int second) throws IOException {
        ByteArrayInputStream base = new ByteArrayInputStream(data);
        Study in = new Study(base);
        byte[] to = new byte[3];
        for (int asked : new int[] {first, second}) {
            in.read(to, 0, asked);
            if (in.told != data.length - base.available() || in.odd) return false;
        }
        while (in.read() != -1) if (in.told != data.length - base.available()) return false;
        return in.told == data.length && !in.odd;
    }

    /** Positive control: bytes of value one are told alike as values and as counts. */
    public static boolean control(int asked) throws IOException {
        ByteArrayInputStream base = new ByteArrayInputStream(new byte[] {1, 1, 1, 7, 8});
        Study in = new Study(base);
        return in.read(new byte[5], 0, asked) == 5 && in.told == 5 && base.available() == 0;
    }

    /** False control: the hook is told a byte's value. */
    public static boolean toldValue(int value) throws IOException {
        return new Study(new ByteArrayInputStream(new byte[] {(byte) value})).told == value;
    }
}
