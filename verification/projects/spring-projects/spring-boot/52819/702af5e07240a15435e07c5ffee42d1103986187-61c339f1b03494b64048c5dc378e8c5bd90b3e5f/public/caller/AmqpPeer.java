import java.io.DataInputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

/**
 * The far end of one AMQP 1.0 connection on loopback, for as long as it takes to read what the client asks for. It is
 * no broker: it accepts any SASL mechanism the client picks, reads the client's {@code open} frame, keeps the frame's
 * {@code hostname} and hangs up. It uses the JDK alone and prints no credentials.
 */
public final class AmqpPeer implements AutoCloseable {

    private static final byte[] SASL = { 'A', 'M', 'Q', 'P', 3, 1, 0, 0 };

    private static final byte[] AMQP = { 'A', 'M', 'Q', 'P', 0, 1, 0, 0 };

    private final ServerSocket server;

    private final List<String> hostnames = new ArrayList<>();

    private final CountDownLatch opened = new CountDownLatch(1);

    private volatile String failure;

    AmqpPeer() throws IOException {
        this.server = new ServerSocket(0, 8, InetAddress.getLoopbackAddress());
        Thread thread = new Thread(this::serve, "amqp-peer");
        thread.setDaemon(true);
        thread.start();
    }

    int port() {
        return this.server.getLocalPort();
    }

    /** The host names of the open frames read, in order, once the first one has come. */
    String opened() throws InterruptedException {
        boolean came = this.opened.await(20, TimeUnit.SECONDS);
        synchronized (this.hostnames) {
            return came ? this.hostnames.toString() : "none; " + this.failure;
        }
    }

    private void serve() {
        while (!this.server.isClosed()) {
            try (Socket socket = this.server.accept()) {
                socket.setSoTimeout(15000);
                String hostname = greet(new DataInputStream(socket.getInputStream()), socket.getOutputStream());
                synchronized (this.hostnames) {
                    this.hostnames.add(hostname);
                }
                this.opened.countDown();
            }
            catch (IOException | RuntimeException ex) {
                this.failure = ex.toString();
            }
        }
    }

    private static String greet(DataInputStream in, OutputStream out) throws IOException {
        byte[] header = in.readNBytes(8);
        if (header[4] == 3) {
            out.write(SASL);
            // sasl-mechanisms: a list of one field, an array of two symbols
            byte[] plain = "PLAIN".getBytes(StandardCharsets.US_ASCII);
            byte[] anonymous = "ANONYMOUS".getBytes(StandardCharsets.US_ASCII);
            ByteBuffer names = ByteBuffer.allocate(64);
            names.put((byte) 0xe0).put((byte) (2 + 1 + plain.length + 1 + anonymous.length)).put((byte) 2).put((byte) 0xa3);
            names.put((byte) plain.length).put(plain).put((byte) anonymous.length).put(anonymous);
            out.write(frame(1, 0x40, names));
            frame(in);
            ByteBuffer ok = ByteBuffer.allocate(8);
            ok.put((byte) 0x50).put((byte) 0);
            out.write(frame(1, 0x44, ok));
            in.readNBytes(8);
        }
        out.write(AMQP);
        out.flush();
        ByteBuffer open = frame(in);
        fields(open);
        text(open);
        return text(open);
    }

    /** A frame whose performative is a short list of one field. */
    private static byte[] frame(int type, int descriptor, ByteBuffer field) {
        int length = field.position();
        ByteBuffer out = ByteBuffer.allocate(8 + 3 + 3 + length);
        out.putInt(out.capacity()).put((byte) 2).put((byte) type).putShort((short) 0);
        out.put((byte) 0).put((byte) 0x53).put((byte) descriptor);
        out.put((byte) 0xc0).put((byte) (1 + length)).put((byte) 1).put(field.array(), 0, length);
        return out.array();
    }

    /** The body of the next frame that has one. */
    private static ByteBuffer frame(DataInputStream in) throws IOException {
        while (true) {
            int size = in.readInt();
            byte[] rest = in.readNBytes(size - 4);
            int start = (rest[0] & 0xff) * 4 - 4;
            if (rest.length > start) {
                return ByteBuffer.wrap(rest, start, rest.length - start);
            }
        }
    }

    /** Steps over the descriptor and the head of the list. */
    private static void fields(ByteBuffer body) {
        body.get();
        body.get();
        int descriptor = body.get() & 0xff;
        if (descriptor != 0x10) {
            throw new IllegalStateException("not an open frame: " + descriptor);
        }
        int list = body.get() & 0xff;
        body.position(body.position() + ((list == 0xd0) ? 8 : 2));
    }

    private static String text(ByteBuffer body) {
        int code = body.get() & 0xff;
        if (code == 0x40) {
            return null;
        }
        if (code != 0xa1 && code != 0xb1) {
            throw new IllegalStateException("not a string: " + code);
        }
        byte[] value = new byte[(code == 0xa1) ? body.get() & 0xff : body.getInt()];
        body.get(value);
        return new String(value, StandardCharsets.UTF_8);
    }

    @Override
    public void close() throws IOException {
        this.server.close();
    }

}
