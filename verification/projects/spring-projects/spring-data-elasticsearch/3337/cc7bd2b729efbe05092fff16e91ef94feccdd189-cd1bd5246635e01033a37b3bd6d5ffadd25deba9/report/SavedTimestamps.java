import java.time.Instant;
import org.springframework.data.elasticsearch.annotations.DateFormat;
import org.springframework.data.elasticsearch.core.convert.ElasticsearchDateConverter;

public class SavedTimestamps {
    public static void main(String[] args) {
        ElasticsearchDateConverter converter = ElasticsearchDateConverter.of(DateFormat.strict_date_optional_time_nanos);
        System.out.println("written now:    " + converter.format(Instant.parse("2026-08-28T02:58:45.643933Z")));
        System.out.println("written before: 2026-08-28T02:58:45.643933Z");
        System.out.println("read:           " + converter.parse("2026-08-28T02:58:45.643933Z", Instant.class));
    }
}
