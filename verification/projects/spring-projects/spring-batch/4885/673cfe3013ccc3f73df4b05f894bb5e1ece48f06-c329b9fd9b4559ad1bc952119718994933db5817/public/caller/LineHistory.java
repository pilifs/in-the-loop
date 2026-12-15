import java.nio.charset.StandardCharsets;
import java.util.List;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.core.io.ByteArrayResource;

// EW-1. The builder options and the callbacks belong to the pin-specific caller.
final class LineHistory {
    static <T> FlatFileItemReaderBuilder<T> named(String lines) {
        return new FlatFileItemReaderBuilder<T>().name("lines")
                .resource(new ByteArrayResource(lines.getBytes(StandardCharsets.UTF_8)));
    }

    static <T> String run(FlatFileItemReaderBuilder<T> builder, List<String> events) throws Exception {
        FlatFileItemReader<T> reader;
        try {
            reader = builder.build();
            events.add("build");
        } catch (IllegalStateException failure) {
            events.add("build threw " + failure.getClass().getName() + "(" + failure.getMessage()
                    + "), cause=" + failure.getCause());
            return events.toString();
        }
        try {
            reader.open(new ExecutionContext());
            events.add("open");
            // Both inputs have at most two lines. An extra record is an observable failure.
            for (int i = 0; i < 3; i++) {
                T item = reader.read();
                events.add(item == null ? "EOF" : "item=" + item);
                if (item == null) break;
            }
        } finally {
            reader.close();
            events.add("close");
        }
        return events.toString();
    }
}
