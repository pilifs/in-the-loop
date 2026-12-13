import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import net.jpountz.lz4.*;
import net.jpountz.util.Native;
import net.jpountz.xxhash.*;
import streams.Scalar;

public final class Matrix {
    static String hash(byte[] payload, int seed) {
        return PublicCaller.hex(Integer.toUnsignedLong(Scalar.of(payload, seed)));
    }

    static void emit(String... fields) {
        System.out.println(String.join("\t", fields));
    }

    static void views(String name, XXHashFactory factory) throws Exception {
        for (byte b : new byte[]{0, 7}) {
            byte[] one = {b}, empty = {};
            byte[][] inputs = {one, {b, 1}, empty, one, {b, 1, 2}, empty, one};
            String[] trace = PublicCaller.view(factory, b).split(",");
            if (inputs.length != trace.length) throw new AssertionError();
            for (int i = 0; i < inputs.length; i++) {
                String[] values = trace[i].split("/");
                String scalar = hash(inputs[i], 0);
                if (!scalar.equals(values[0])) throw new AssertionError("stream disagrees with scalar");
                emit("view", name, Byte.toString(b), Integer.toString(i), scalar, values[0], values[1]);
            }
        }
    }

    static byte[] payload(String name) {
        return switch (name) {
            case "one", "wrong", "full", "masked", "double", "concat" -> new byte[]{0};
            case "low" -> new byte[]{12};
            case "compressed" -> new byte[128];
            case "upstream" -> "Testing!".getBytes(StandardCharsets.UTF_8);
            default -> throw new IllegalArgumentException(name);
        };
    }

    static void write(Path directory, String writer) throws Exception {
        views("safe", XXHashFactory.safeInstance());
        views("fastest", XXHashFactory.fastestInstance());
        for (String name : List.of("one", "low", "compressed", "double", "upstream", "concat")) {
            byte[] data = payload(name);
            byte[] file = PublicCaller.write(data, name.equals("double") || name.equals("upstream"));
            if (name.equals("concat")) {
                byte[] next = PublicCaller.write(new byte[]{1}, false);
                int end = file.length;
                file = Arrays.copyOf(file, end + next.length);
                System.arraycopy(next, 0, file, end, next.length);
            }
            Files.write(directory.resolve(writer + "." + name), file, StandardOpenOption.CREATE_NEW);
            emit("write", name, hash(data, PublicCaller.SEED),
                 PublicCaller.hex(Integer.toUnsignedLong(PublicCaller.header(file))));
        }
    }

    static void read(Path directory) throws Exception {
        try (var files = Files.list(directory)) {
            for (Path path : files.sorted().toList()) {
                String[] parts = path.getFileName().toString().split("[.]", 2);
                byte[] file = Files.readAllBytes(path);
                for (String mode : List.of("default", "first", "all", "decompressor", "view")) {
                    byte[] expected = parts[1].equals("concat") && mode.equals("all")
                        ? new byte[]{0, 1} : payload(parts[1]);
                    emit("read", parts[0], parts[1], mode, PublicCaller.read(file, mode, expected));
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Path jar = Path.of(args[0]).toRealPath();
        Path directory = Path.of(args[1]);
        if (args[2].equals("write")) write(directory, args[3]);
        else read(directory);
        LZ4Factory lz = LZ4Factory.fastestInstance();
        try (StreamingXXHash32 stream = XXHashFactory.fastestInstance().newStreamingHash32(PublicCaller.SEED);
             StreamingXXHash32 safe = XXHashFactory.safeInstance().newStreamingHash32(0)) {
            for (Class<?> type : List.of(LZ4BlockOutputStream.class, LZ4BlockInputStream.class,
                    Native.class, lz.fastCompressor().getClass(), lz.fastDecompressor().getClass(),
                    stream.getClass(), safe.getClass(), stream.asChecksum().getClass(),
                    LZ4Factory.safeInstance().fastDecompressor().getClass(), LZ4Factory.class, XXHashFactory.class)) {
                Path from = Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI());
                if (!Files.isSameFile(jar, from)) throw new AssertionError(type + " came from " + from);
                emit("provider", type.getName());
            }
            emit("origin", lz.fastCompressor().getClass().getSimpleName(),
                    lz.fastDecompressor().getClass().getSimpleName(), stream.getClass().getSimpleName(),
                    safe.getClass().getSimpleName(), Boolean.toString(Native.isLoaded()));
        }
    }
}
