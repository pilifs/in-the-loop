import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.file.StandardOpenOption;
import org.apache.commons.io.channels.ByteArraySeekableByteChannel;

public class AppendOverwrites {
    public static void main(String[] args) throws Exception {
        try (ByteArraySeekableByteChannel channel = ByteArraySeekableByteChannel.builder()
                .setByteArray("first line".getBytes(StandardCharsets.UTF_8))
                .setOpenOptions(StandardOpenOption.APPEND)
                .get()) {
            channel.write(ByteBuffer.wrap(", more".getBytes(StandardCharsets.UTF_8)));
            System.out.println(new String(channel.toByteArray(), StandardCharsets.UTF_8));
        }
    }
}
