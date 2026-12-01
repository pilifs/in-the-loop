import java.io.*;
import java.lang.reflect.*;
import java.util.*;
import org.apache.commons.io.output.UnsynchronizedByteArrayOutputStream;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        UnsynchronizedByteArrayOutputStream target = UnsynchronizedByteArrayOutputStream.builder().setBufferSize(1).get();
        ByteArrayOutputStream reference = new ByteArrayOutputStream();
        Method repeat = null;
        try { repeat = target.getClass().getMethod("writeRepeat", int.class, int.class); }
        catch (NoSuchMethodException absent) { /* The individual-write oracle applies to both pins. */ }
        int[][] requests = q == 2 ? new int[][]{{0x142,1},{0x141,2}} : q == 3
                ? new int[][]{{0x142,0}} : new int[][]{{0x141,2},{0x142,1}};
        if (q == 3) { target.write(65); reference.write(65); }
        boolean self = true;
        for (int[] item : requests) {
            for (int i=0; i<item[1]; i++) reference.write(item[0]);
            if (repeat != null) self &= repeat.invoke(target, item[0], item[1]) == target;
            else for (int i=0; i<item[1]; i++) target.write(item[0]);
        }
        List<Integer> stream = new ArrayList<>();
        if (q == 4) {
            try (InputStream in = target.toInputStream()) {
                int b;
                do { b = in.read(); stream.add(b); } while (b >= 0 && stream.size() <= 4);
            }
        }
        return (repeat == null ? "absent" : String.valueOf(self)) + "|" + target.size() + "|"
                + Arrays.toString(target.toByteArray()) + "|" + Arrays.toString(reference.toByteArray()) + "|" + stream;
    }
}
