import java.util.*;
import tools.jackson.core.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Base64Variant variant = new Base64Variant(Base64Variants.MIME,"four",4);
        byte[] input = q == 2 ? new byte[]{3,2,1} : q == 3 ? new byte[]{1,2} : new byte[]{1,2,3};
        if (q != 4) return variant.encode(input,true,"~");
        String encoded = variant.encode(input,false);
        return encoded + "|" + Arrays.toString(variant.decode(encoded.substring(0,encoded.length()-2)));
    }
}
