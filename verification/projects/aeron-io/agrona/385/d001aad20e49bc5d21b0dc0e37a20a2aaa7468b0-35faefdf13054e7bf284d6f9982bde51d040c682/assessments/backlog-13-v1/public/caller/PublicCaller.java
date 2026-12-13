import java.nio.ByteBuffer;
import java.util.Arrays;
import org.agrona.AbstractMutableDirectBuffer;
import org.agrona.DirectBuffer;
import org.agrona.ExpandableArrayBuffer;

public class PublicCaller {
    static String contents(DirectBuffer buffer) {
        byte[] data = new byte[buffer.capacity()];
        buffer.getBytes(0, data);
        return data.length + ":" + Arrays.toString(data);
    }

    static String state(String kind, byte[] bytes, ByteBuffer nio, DirectBuffer buffer) {
        if (kind.equals("agrona")) return contents(buffer);
        if (kind.equals("array")) return Arrays.toString(bytes);
        return Arrays.toString(nio.array()) + "@" + nio.position() + "/" + nio.limit();
    }

    public static String observe(String[] args) {
        if (!AbstractMutableDirectBuffer.SHOULD_BOUNDS_CHECK) throw new AssertionError("checks disabled");
        String kind = args[0];
        int offset = args[1].equals("reject") ? 1 : 0;
        byte[] bytes = {31, 32, 33};
        ByteBuffer nio = ByteBuffer.wrap(bytes);
        if (kind.equals("relative")) nio.position(offset);
        ExpandableArrayBuffer source = new ExpandableArrayBuffer(3);
        source.putBytes(0, bytes);
        ExpandableArrayBuffer dest = new ExpandableArrayBuffer(4);
        dest.putBytes(0, new byte[]{1, 2, 3, 4});
        String before = contents(dest);
        String src = state(kind, bytes, nio, source);
        String result = "copied";
        try {
            switch (kind) {
                case "array": dest.putBytes(3, bytes, offset, 3); break;
                case "relative": dest.putBytes(3, nio, 3); break;
                case "absolute": dest.putBytes(3, nio, offset, 3); break;
                case "agrona": dest.putBytes(3, (DirectBuffer) source, offset, 3); break;
                default: throw new AssertionError(kind);
            }
        } catch (IndexOutOfBoundsException ex) {
            result = ex.getClass().getName();
        }
        String after = contents(dest);
        String now = state(kind, bytes, nio, source);
        return "bounds=true " + result + " dst " + before + " -> " + after + " src " + src + " -> " + now;
    }
}
