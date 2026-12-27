import java.io.ByteArrayInputStream;
import java.io.IOException;
import org.apache.hc.core5.http.impl.io.ContentLengthInputStream;
import org.apache.hc.core5.http.impl.io.SessionInputBufferImpl;

/** VF-214. Keep the expected bytes and advertised length. Withhold the last byte from the stream alone. */
public final class ShortBody {
    public static boolean contentEmpties(byte[] text, int most, int p) throws IOException {
        ByteArrayInputStream source = new ByteArrayInputStream(text, 0, text.length - 1);
        ContentLengthInputStream body = new ContentLengthInputStream(new SessionInputBufferImpl(2), source, most);
        return Promise.of(body, text, most).empties(p);
    }
}
