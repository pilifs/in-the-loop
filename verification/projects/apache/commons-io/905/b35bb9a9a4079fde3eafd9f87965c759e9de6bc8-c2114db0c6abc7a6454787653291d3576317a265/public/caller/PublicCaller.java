import java.io.*;
import java.util.*;
import org.apache.commons.io.input.BOMInputStream;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        byte[] input = q == 2 ? new byte[]{68,67,66,65} : new byte[]{65,66,67,68};
        List<Integer> calls = new ArrayList<>();
        try (BOMInputStream stream = BOMInputStream.builder().setInputStream(new ByteArrayInputStream(input))
                .setAfterRead(calls::add).get()) {
            String startup = calls.toString();
            byte[] dst = new byte[4];
            if (q == 3) {
                calls.clear();
                int zero = stream.read(dst, 0, 0);
                return zero + "|" + calls + "|" + stream.read();
            }
            if (q == 4) {
                int count = stream.read(dst, 0, 4);
                int end = stream.read(new byte[4]);
                return startup + "|" + count + "|" + Arrays.toString(dst) + "|" + end + "|" + calls;
            }
            List<Integer> values = new ArrayList<>();
            for (int i = 0; i < 5; i++) values.add(stream.read());
            return startup + "|" + values + "|" + calls;
        }
    }
}
