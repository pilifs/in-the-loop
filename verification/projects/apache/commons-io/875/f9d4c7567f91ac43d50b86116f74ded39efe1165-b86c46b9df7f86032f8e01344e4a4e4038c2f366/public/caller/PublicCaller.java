import java.io.*;
import java.nio.file.*;
import java.util.*;
import org.apache.commons.io.input.MemoryMappedFileInputStream;

public class PublicCaller {
    static InputStream open(Path file) throws IOException {
        return MemoryMappedFileInputStream.builder().setPath(file).setBufferSize(2).get();
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        byte[] input = q == 2 ? new byte[]{-1,-128,127,0} : q == 3 ? new byte[]{0,127} : new byte[]{0,127,-128,-1};
        Path file = Files.createTempFile("mapped-", ".bin");
        try {
            Files.write(file, input);
            List<Integer> singles = new ArrayList<>();
            try (InputStream in = open(file)) {
                for (int i = 0; i <= input.length; i++) singles.add(in.read());
            }
            if (q != 4) return singles.toString();
            List<Integer> bulk = new ArrayList<>();
            try (InputStream in = open(file)) {
                for (byte b : in.readAllBytes()) bulk.add(Byte.toUnsignedInt(b));
            }
            return bulk + "|" + singles;
        } finally { Files.delete(file); }
    }
}
