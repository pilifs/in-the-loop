import java.io.*;
import net.jpountz.lz4.LZ4BlockInputStream;
import net.jpountz.lz4.LZ4BlockOutputStream;

class BlockRead {
    public static void main(String[] args) throws IOException {
        for (String test : new String[]{"single", "double-close", "concat"}) {
            var file = new ByteArrayOutputStream();
            var out = new LZ4BlockOutputStream(file);
            out.write(0);
            out.close();
            if (test.equals("double-close")) out.close();
            if (test.equals("concat")) {
                try (var next = new LZ4BlockOutputStream(file)) { next.write(1); }
            }
            System.out.print(test + " expected 0,-1 got ");
            try (var in = new LZ4BlockInputStream(new ByteArrayInputStream(file.toByteArray()))) {
                System.out.println(in.read() + "," + in.read());
            } catch (IOException e) {
                System.out.println(e + " at " + e.getStackTrace()[0]);
            }
        }
    }
}
