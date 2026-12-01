import org.apache.commons.lang3.StringUtils;
import java.util.Arrays;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        String face = new String(Character.toChars(0x1f600));
        String[] inputs = {"a"+face+"bc", "cb"+face+"a", "abcde", face+"abc"+face, "abc"+face};
        String result = StringUtils.abbreviateMiddle(inputs[q-1], q==4 ? ".." : ".", q==4 ? 5 : 4);
        return Arrays.toString(result.codePoints().toArray());
    }
}
