import org.agrona.ExpandableArrayBuffer;
import java.util.Arrays;

public class P16 {
    public static void main(String[] args) {
        byte[] source = {31, 32, 33};
        ExpandableArrayBuffer dest = new ExpandableArrayBuffer(4);
        dest.putBytes(0, new byte[]{1, 2, 3, 4});
        int before = dest.capacity();
        dest.putBytes(3, source, 0, source.length);
        byte[] read = new byte[6];
        dest.getBytes(0, read);
        System.out.println("expanded=" + (dest.capacity() > before));
        System.out.println("contents=" + Arrays.toString(read));
        System.out.println("source=" + Arrays.toString(source));
        System.out.println("boundsChecks=" + org.agrona.AbstractMutableDirectBuffer.SHOULD_BOUNDS_CHECK);
    }
}
