import java.util.ArrayList;
import java.util.List;

import org.springframework.batch.infrastructure.item.Chunk;
import org.springframework.batch.infrastructure.item.ExecutionContext;
import org.springframework.batch.infrastructure.item.ItemStream;
import org.springframework.batch.infrastructure.item.ItemStreamWriter;
import org.springframework.batch.infrastructure.item.ItemWriter;
import org.springframework.batch.infrastructure.item.support.MappingItemWriter;

public class PublicCaller {
    private final ExecutionContext c = new ExecutionContext();
    private final ExecutionContext d = new ExecutionContext();
    private final List<String> events = new ArrayList<>();
    private int seen;

    private String context(ExecutionContext actual) {
        return actual == c ? "c" : actual == d ? "d" : "other";
    }

    private void record(Chunk<? extends Integer> chunk) {
        events.add("write" + chunk.getItems());
        seen += chunk.getItems().size();
    }

    private String run(String test) throws Exception {
        boolean separate = test.equals("checkpoint");
        ItemWriter<Integer> delegate = test.equals("plain") ? this::record : new ItemStreamWriter<Integer>() {
            public void open(ExecutionContext arg) {
                events.add("open(" + context(arg) + ")");
            }
            public void write(Chunk<? extends Integer> chunk) {
                record(chunk);
            }
            public void update(ExecutionContext arg) {
                events.add("update(" + context(arg) + ")");
                if (separate) arg.putInt("seen", seen);
            }
            public void close() {
                events.add("close");
            }
        };
        ItemWriter<String> writer = new MappingItemWriter<>(String::length, delegate);
        ItemStream stream = writer instanceof ItemStream s ? s : null;
        if (stream != null) stream.open(c);
        try {
            writer.write(test.equals("reverse") ? Chunk.of("bbb", "a") : Chunk.of("a", "bbb"));
            if (stream != null) stream.update(separate ? d : c);
        } finally {
            if (stream != null) stream.close();
        }
        return events + " / c=" + c.toMap() + " / d=" + d.toMap();
    }

    public static String observe(String[] args) throws Exception {
        return new PublicCaller().run(args[0]);
    }
}
