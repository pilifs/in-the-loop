import java.io.ByteArrayOutputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;

import org.springframework.core.ResolvableType;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpOutputMessage;
import org.springframework.http.MediaType;
import org.springframework.http.converter.FormHttpMessageConverter;
import org.springframework.http.converter.multipart.MultipartHttpMessageConverter;
import org.springframework.util.LinkedMultiValueMap;

public class PublicCaller {
    private static final class Output implements HttpOutputMessage {
        final HttpHeaders headers = new HttpHeaders();
        final ByteArrayOutputStream bytes = new ByteArrayOutputStream();

        public HttpHeaders getHeaders() { return headers; }
        public OutputStream getBody() { return bytes; }
    }

    public static String observe(String[] args) throws Exception {
        int row = Integer.parseInt(args[0]);
        var form = new FormHttpMessageConverter();
        var multipart = new MultipartHttpMessageConverter();
        ResolvableType target = switch (row) {
            case 1, 4 -> ResolvableType.forClass(Object.class);
            case 2 -> ResolvableType.NONE;
            case 3 -> ResolvableType.forClass(LinkedMultiValueMap.class);
            default -> throw new IllegalArgumentException();
        };
        Object body;
        if (row == 4) {
            var plain = new LinkedHashMap<String, String>();
            plain.put("field", "value");
            body = plain;
        } else {
            var multi = new LinkedMultiValueMap<String, String>();
            multi.add("field", "value");
            body = multi;
        }
        var media = MediaType.APPLICATION_FORM_URLENCODED;
        boolean url = form.canWrite(target, body.getClass(), media);
        boolean parts = multipart.canWrite(target, body.getClass(), MediaType.MULTIPART_FORM_DATA);
        String result = "form=" + url + " multipart=" + parts;
        if (row != 4) return result;
        if (!url) return result + " write=skipped";

        var output = new Output();
        form.write(body, target, media, output, null);
        return result + " body=" + output.bytes.toString(StandardCharsets.UTF_8);
    }
}
