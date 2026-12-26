import java.io.*;
public class U {
    public static boolean isrDefault() throws IOException {
        return new InputStreamReader(new ByteArrayInputStream(new byte[]{(byte) 0xc3, (byte) 0xa9})).read() == 0xe9;
    }
    public static void main(String[] a) throws IOException { System.out.println("JVM isrDefault=" + isrDefault() + " (" + java.nio.charset.Charset.defaultCharset() + ")"); }
}
