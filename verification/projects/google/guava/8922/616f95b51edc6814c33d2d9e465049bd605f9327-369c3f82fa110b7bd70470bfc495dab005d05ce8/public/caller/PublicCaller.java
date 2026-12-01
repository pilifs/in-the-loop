import com.google.common.hash.HashFunction;
import com.google.common.hash.Hashing;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

public class PublicCaller {
    public static String observe(String[] args) {
        HashFunction hash = Hashing.farmHashFingerprint64();
        if (args[0].equals("3")) return Long.toString(hash.hashBytes("test".getBytes(StandardCharsets.UTF_8)).asLong());
        byte[] bytes = {99,1,2,3,4,5,6,7,8};
        if (args[0].equals("2")) {
            for (int i = 1; i < bytes.length; ++i) bytes[i] = (byte)(9 - i);
        }
        if (args[0].equals("4")) {
            ByteBuffer input = ByteBuffer.wrap(bytes);
            input.position(1).limit(9);
            long value = hash.hashBytes(input).asLong();
            return Long.toHexString(value) + "|" + input.position() + "|" + input.limit() + "|" + input.get(0);
        }
        long scalar = 0;
        for (int i = 0; i < 8; ++i) scalar |= (bytes[i + 1] & 0xffL) << (8 * i);
        return Long.toHexString(hash.hashBytes(bytes, 1, 8).asLong()) + "|" + Long.toHexString(hash.hashLong(scalar).asLong());
    }
}
