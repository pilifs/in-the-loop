import java.nio.*;
import java.nio.channels.*;
import java.nio.file.*;
import java.util.*;
import org.apache.commons.io.channels.ByteArraySeekableByteChannel;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        OpenOption[][] options = {{StandardOpenOption.WRITE, LinkOption.NOFOLLOW_LINKS},
                {LinkOption.NOFOLLOW_LINKS, StandardOpenOption.WRITE}, {StandardOpenOption.READ},
                {LinkOption.NOFOLLOW_LINKS, StandardOpenOption.READ}, {StandardOpenOption.APPEND}};
        try (ByteArraySeekableByteChannel channel = ByteArraySeekableByteChannel.builder()
                .setByteArray(new byte[]{10,20}).setOpenOptions(options[q-1]).get()) {
            String written;
            try {
                written = Integer.toString(channel.write(ByteBuffer.wrap(new byte[]{30})));
            } catch (NonWritableChannelException e) {
                written = e.getClass().getSimpleName();
            }
            long pos = channel.position();
            long size = channel.size();
            channel.position(0);
            ByteBuffer result = ByteBuffer.allocate((int) size);
            int count = channel.read(result);
            return written + "|" + pos + "|" + size + "|" + count + "|" + Arrays.toString(result.array());
        } catch (ClassCastException e) {
            return e.getClass().getSimpleName();
        }
    }
}
