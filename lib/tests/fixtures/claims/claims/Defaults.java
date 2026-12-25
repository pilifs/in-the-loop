package claims;

import java.nio.charset.Charset;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;

public class Defaults {
    public static boolean charsetUtf8() { return Charset.defaultCharset().name().equals("UTF-8"); }
    public static boolean isrDefault() throws IOException {
        return new InputStreamReader(new ByteArrayInputStream(new byte[]{(byte) 0xc3, (byte) 0xa9})).read() == 0xe9;
    }
    public static void main(String[] args) throws IOException {
        System.out.println(Charset.defaultCharset() + " " + charsetUtf8() + " " + isrDefault());
    }
}
