import java.util.ArrayList;
import java.util.List;
import org.springframework.batch.item.file.mapping.FieldSetMapper;
import org.springframework.batch.item.file.transform.DefaultFieldSet;

public class PublicCaller {
    public record Row(String value) {}

    public static String observe(String[] args) throws Exception {
        List<String> trace = new ArrayList<>();
        var builder = LineHistory.<Row>named("A\n").lineTokenizer(line -> {
            trace.add("token=" + line);
            return new DefaultFieldSet(new String[]{line}, new String[]{"value"});
        });
        FieldSetMapper<Row> custom = fields -> {
            trace.add("custom=" + fields.readString("value"));
            return new Row("custom");
        };
        switch (args[0]) {
            case "targetFirst" -> builder.targetType(Row.class).fieldSetMapper(custom);
            case "customFirst" -> builder.fieldSetMapper(custom).targetType(Row.class);
            case "target" -> builder.targetType(Row.class);
            case "custom" -> builder.fieldSetMapper(custom);
            default -> throw new IllegalArgumentException(args[0]);
        }
        return LineHistory.run(builder, trace);
    }
}
