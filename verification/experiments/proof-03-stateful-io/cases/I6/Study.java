import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.core.ResolvableType;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpInputMessage;
import org.springframework.http.MediaType;
import org.springframework.http.converter.multipart.FilePart;
import org.springframework.http.converter.multipart.MultipartHttpMessageConverter;
import org.springframework.http.converter.multipart.Part;
import org.springframework.util.MultiValueMap;

/** I6 · Two consumers of one multipart upload, through the public converter and a real file system. */
public class Study {
    static final byte[] VALUES = {0, (byte) 255, 'a'};

    static byte[] body(int length, int code) {
        byte[] b = new byte[length];
        for (int i = 0; i < length; i++, code /= 3) b[i] = VALUES[code % 3];
        return b;
    }

    static byte[] wire(byte[] body) {
        byte[] head = ("--boundary\r\nContent-Disposition: form-data; name=\"upload\"; filename=\"f\"\r\n\r\n").getBytes(StandardCharsets.ISO_8859_1);
        byte[] tail = "\r\n--boundary--\r\n".getBytes(StandardCharsets.ISO_8859_1);
        byte[] all = new byte[head.length + body.length + tail.length];
        System.arraycopy(head, 0, all, 0, head.length);
        System.arraycopy(body, 0, all, head.length, body.length);
        System.arraycopy(tail, 0, all, head.length + body.length, tail.length);
        return all;
    }

    @SuppressWarnings("unchecked")
    static FilePart parse(byte[] body, int threshold) throws IOException {
        MultipartHttpMessageConverter converter = new MultipartHttpMessageConverter();
        converter.setMaxInMemorySize(threshold);
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.parseMediaType("multipart/form-data; boundary=boundary"));
        InputStream in = new ByteArrayInputStream(wire(body));
        HttpInputMessage message = new HttpInputMessage() {
            @Override
            public InputStream getBody() {
                return in;
            }

            @Override
            public HttpHeaders getHeaders() {
                return headers;
            }
        };
        ResolvableType type = ResolvableType.forClassWithGenerics(MultiValueMap.class, String.class, Part.class);
        return (FilePart) ((MultiValueMap<String, Part>) (Object) converter.read(type, message, null)).getFirst("upload");
    }

    static boolean same(byte[] actual, byte[] body, int from) {
        if (actual.length != body.length - from) return false;
        for (int i = 0; i < actual.length; i++) if (actual[i] != body[from + i]) return false;
        return true;
    }

    /** I6.1 and I6.2: A reads a prefix, B reads everything, a transfer replaces a longer file, and A then finds its own suffix. */
    public static boolean independent(int length, int code, int prefix, int threshold) throws IOException {
        byte[] body = body(length, code);
        FilePart part = parse(body, threshold);
        Path to = Files.createTempFile("proof-03", ".bin");
        try (InputStream a = part.content()) {
            for (int i = 0; i < prefix; i++) if (a.read() != (body[i] & 255)) return false;
            try (InputStream b = part.content()) {
                if (!same(b.readAllBytes(), body, 0)) return false;
            }
            Files.write(to, new byte[length + 5]);
            part.transferTo(to);
            return same(Files.readAllBytes(to), body, 0) && same(a.readAllBytes(), body, prefix);
        } finally {
            part.delete();
            Files.deleteIfExists(to);
        }
    }

    /** Where the upload was kept, read from the deployed part itself: the content's class. */
    public static String route(int length, int threshold) throws Exception {
        FilePart part = parse(body(length, 0), threshold);
        try {
            Field content = part.getClass().getSuperclass().getDeclaredField("content");
            content.setAccessible(true);
            return content.get(part).getClass().getSimpleName();
        } finally {
            part.delete();
        }
    }

    /** Positive control: the upload on disk. */
    public static boolean control(int prefix) throws IOException {
        return independent(6, 5, prefix, 1);
    }

    /** False control: one shared cursor leaves the second reader the first one's suffix. */
    public static boolean sharesCursor(int prefix) throws IOException {
        byte[] body = body(6, 5);
        FilePart part = parse(body, 262144);
        InputStream a = part.content();
        for (int i = 0; i < prefix; i++) a.read();
        return same(part.content().readAllBytes(), body, prefix);
    }
}
