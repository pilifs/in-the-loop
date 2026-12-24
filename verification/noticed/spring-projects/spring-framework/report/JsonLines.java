import com.google.protobuf.Struct;
import com.google.protobuf.Value;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import org.springframework.core.ResolvableType;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import org.springframework.http.MediaType;
import org.springframework.http.codec.protobuf.ProtobufJsonEncoder;
import reactor.core.publisher.Flux;

public class JsonLines {
    public static void main(String[] args) {
        Struct message = Struct.newBuilder().putFields("name", Value.newBuilder().setStringValue("Ada").build()).build();
        var encoded = new ProtobufJsonEncoder().encode(Flux.just(message, message), DefaultDataBufferFactory.sharedInstance,
                ResolvableType.forClass(Struct.class), MediaType.APPLICATION_NDJSON, Map.of());
        String text = DataBufferUtils.join(encoded).map(buffer -> buffer.toString(StandardCharsets.UTF_8)).block();
        System.out.print(text);
        System.out.println("2 messages, " + text.lines().count() + " lines");
    }
}
