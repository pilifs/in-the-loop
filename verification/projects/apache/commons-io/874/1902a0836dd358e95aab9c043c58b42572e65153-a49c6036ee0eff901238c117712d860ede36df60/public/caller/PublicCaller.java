import java.io.*;
import java.nio.charset.*;
import java.util.*;
import org.apache.commons.io.input.ReaderInputStream;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        char high = (char) 0xd800;
        String input = q == 3 ? new String(new char[]{high, (char) 0xdc00})
                : q == 2 ? "" + high + 'A' : "A" + high;
        CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder().onMalformedInput(CodingErrorAction.REPORT);
        try (ReaderInputStream stream = new ReaderInputStream(new StringReader(input), encoder)) {
            List<String> reads = new ArrayList<>();
            byte[] buffer = {7, 7, 7};
            for (int i = 0; i < (q == 3 ? 5 : q == 5 ? 3 : q == 2 ? 1 : 2); i++) {
                try {
                    int n = q == 4 ? stream.read(buffer, 1, 1) : stream.read();
                    reads.add(Integer.toString(n));
                } catch (IOException failure) {
                    reads.add(failure.getClass().getSimpleName());
                }
                if (q == 4) reads.add(Arrays.toString(buffer));
            }
            return String.join("|", reads);
        }
    }
}
