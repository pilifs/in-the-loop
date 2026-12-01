import org.apache.commons.lang3.StringUtils;
import java.util.Arrays;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        String digit = new String(Character.toChars(0x1d7cf));
        String input = q == 1 ? "a" + digit + "9" : q == 2 ? "a9" + digit :
                q == 3 ? "a\u09679" : "a\ud835x" + digit + "9";
        String result = StringUtils.getDigits(input);
        return Arrays.toString(result.codePoints().toArray()) + "," + result.length();
    }
}
