import org.apache.commons.io.input.CharSequenceReader;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        StringBuilder input = new StringBuilder("abc");
        CharSequenceReader reader = new CharSequenceReader(q == 4 ? input : "abc");
        reader.read();
        reader.read();
        reader.mark(0);
        if (q == 4) {
            input.setLength(1);
            long skipped = reader.skip(Long.MAX_VALUE);
            input.append("bc");
            return skipped + "," + reader.read();
        }
        long skipped = reader.skip(q == 3 ? 1 : Long.MAX_VALUE - (q - 1));
        int next = reader.read();
        reader.reset();
        return skipped + "," + next + "," + reader.read();
    }
}
