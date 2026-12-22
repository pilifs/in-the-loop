import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Collections;

import ch.qos.logback.classic.Level;
import ch.qos.logback.classic.LoggerContext;
import ch.qos.logback.classic.spi.LoggingEvent;
import ch.qos.logback.classic.spi.ThrowableProxy;

import org.springframework.boot.logging.logback.StructuredLogEncoder;
import org.springframework.core.env.Environment;

/**
 * One Logback event through Spring Boot's structured encoder, shared by the U23 and U24 callers. Every field the
 * rows do not ask about has a fixed value, and each encoding has a Logback context of its own.
 */
final class EncodedEvent {
    static final Instant AT = Instant.parse("2026-01-02T03:04:05.678Z");

    private EncodedEvent() {
    }

    static LoggingEvent event(String message, Throwable thrown) {
        LoggingEvent event = new LoggingEvent();
        event.setInstant(AT);
        event.setLevel(Level.INFO);
        event.setThreadName("main");
        event.setLoggerName("example.Cart");
        event.setMDCPropertyMap(Collections.emptyMap());
        event.setMessage(message);
        if (thrown != null) {
            event.setThrowableProxy(new ThrowableProxy(thrown));
        }
        return event;
    }

    /**
     * The JSON text of one encoded event. The bytes must be UTF-8 and one line that ends in a line feed, or this
     * throws. The encoder and its context are stopped before it returns.
     */
    static String encode(String format, Environment environment, LoggingEvent event) {
        LoggerContext context = new LoggerContext();
        StructuredLogEncoder encoder = new StructuredLogEncoder();
        try {
            context.putObject(Environment.class.getName(), environment);
            encoder.setContext(context);
            encoder.setFormat(format);
            encoder.start();
            String text = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(encoder.encode(event)))
                .toString();
            if (!text.endsWith("\n") || text.indexOf('\n') != text.length() - 1) {
                throw new IllegalStateException("the encoded event is not one line that ends in a line feed");
            }
            return text.substring(0, text.length() - 1);
        }
        catch (CharacterCodingException ex) {
            throw new IllegalStateException("the encoded event is not UTF-8", ex);
        }
        finally {
            encoder.stop();
            context.stop();
        }
    }
}
