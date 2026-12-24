import ch.qos.logback.core.ContextBase;
import ch.qos.logback.core.OutputStreamAppender;
import ch.qos.logback.core.encoder.EchoEncoder;
import java.io.IOException;
import java.io.OutputStream;

public class StreamStaysOpen {
    private static boolean closed;

    public static void main(String[] args) {
        ContextBase context = new ContextBase();
        EchoEncoder<String> encoder = new EchoEncoder<>();
        encoder.setContext(context);
        encoder.start();

        OutputStreamAppender<String> appender = new OutputStreamAppender<>();
        appender.setContext(context);
        appender.setEncoder(encoder);
        appender.setOutputStream(new OutputStream() {
            @Override
            public void write(int b) throws IOException {
                throw new IOException("connection reset");
            }

            @Override
            public void close() {
                closed = true;
            }
        });
        appender.start();
        appender.doAppend("hello");
        appender.stop();
        System.out.println("stream closed: " + closed + ", encoder stopped: " + !encoder.isStarted());
    }
}
