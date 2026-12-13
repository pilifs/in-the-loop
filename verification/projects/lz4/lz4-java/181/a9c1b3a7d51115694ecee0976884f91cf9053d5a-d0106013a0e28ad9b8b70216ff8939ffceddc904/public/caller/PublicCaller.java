import java.io.*;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;
import java.util.Locale;
import java.util.zip.Checksum;
import net.jpountz.lz4.*;
import net.jpountz.xxhash.*;

/** The independent file matrix also uses these public operations. */
public final class PublicCaller {
    static final int SEED = 0x9747b28c;

    static String hex(long n) {
        return String.format(Locale.ROOT, "%08x", n);
    }

    static String pair(StreamingXXHash32 stream, Checksum view) {
        return hex(Integer.toUnsignedLong(stream.getValue())) + "/" + hex(view.getValue());
    }

    static String view(XXHashFactory factory, int first) throws IOException {
        byte[] slice = {99, (byte) first, 1, 2, 99};
        try (StreamingXXHash32 stream = factory.newStreamingHash32(0)) {
            Checksum v = stream.asChecksum();
            v.update(0x100 | first);    // only the low byte counts
            String one = pair(stream, v);
            stream.update(slice, 2, 1);
            String both = pair(stream, v);
            v.reset();
            String emptyView = pair(stream, v);
            stream.update(slice, 1, 1);
            String reverse = pair(stream, v);
            v.update(slice, 2, 2);
            String three = pair(stream, v);
            stream.reset();
            String emptyStream = pair(stream, v);
            v.update(slice, 1, 1);
            return String.join(",", one, both, emptyView, reverse, three, emptyStream, pair(stream, v));
        }
    }

    static byte[] write(byte[] bytes, boolean twice) throws IOException {
        ByteArrayOutputStream sink = new ByteArrayOutputStream();
        LZ4BlockOutputStream out = new LZ4BlockOutputStream(sink);
        out.write(bytes);
        out.close();
        if (twice) out.close();
        return sink.toByteArray();
    }

    static int header(byte[] file) {
        ByteBuffer in = ByteBuffer.wrap(file).order(ByteOrder.LITTLE_ENDIAN);
        if (in.getLong() != 0x6b636f6c42345a4cL || in.getInt(9) <= 0 || in.getInt(13) <= 0)
            throw new IllegalArgumentException("expected one nonempty LZ4Block");
        return in.getInt(17);
    }

    static String read(byte[] file, String mode, byte[] expected) throws IOException {
        InputStream source = new ByteArrayInputStream(file);
        try (LZ4BlockInputStream in = switch (mode) {
            case "default" -> new LZ4BlockInputStream(source);
            case "first" -> new LZ4BlockInputStream(source, true);
            case "all" -> new LZ4BlockInputStream(source, false);
            case "decompressor" -> new LZ4BlockInputStream(source, LZ4Factory.safeInstance().fastDecompressor());
            case "view" -> new LZ4BlockInputStream(source, LZ4Factory.safeInstance().fastDecompressor(),
                XXHashFactory.safeInstance().newStreamingHash32(SEED).asChecksum());
            default -> throw new IllegalArgumentException(mode);
        }) {
            byte[] actual = in.readAllBytes();
            if (!Arrays.equals(actual, expected) || in.read() != -1) throw new AssertionError("wrong bytes or EOF");
            return "equal:" + actual.length;
        } catch (IOException e) {
            StackTraceElement site = e.getStackTrace()[0];
            if (!site.getClassName().equals(LZ4BlockInputStream.class.getName())
                    || !site.getMethodName().equals("refill") || !"Stream is corrupted".equals(e.getMessage())) throw e;
            return e.getMessage() + "@" + site.getLineNumber();
        }
    }

    public static String observe(String[] args) throws Exception {
        if (args[0].equals("zero")) {
            try (StreamingXXHash32 stream = XXHashFactory.safeInstance().newStreamingHash32(0)) {
                Checksum v = stream.asChecksum();
                v.update(7);
                String one = pair(stream, v);
                stream.reset();
                v.update(new byte[]{99, 7, 99}, 1, 1);
                return one + "," + pair(stream, v);
            }
        }
        if (args[0].equals("view")) return view(XXHashFactory.safeInstance(), Integer.parseInt(args[1]));
        byte[] payload = {(byte) Integer.parseInt(args[1])};
        byte[] file = write(payload, args[0].equals("double-close"));
        if (args[0].equals("concatenate")) {
            ByteArrayOutputStream joined = new ByteArrayOutputStream();
            joined.write(file);
            joined.write(write(new byte[]{1}, false));
            file = joined.toByteArray();
            if (args[2].equals("all")) payload = new byte[]{payload[0], 1};
        }
        if (args[0].equals("wrong")) file[17] ^= 1;
        return hex(Integer.toUnsignedLong(header(file))) + "," + read(file, args[2], payload);
    }
}
