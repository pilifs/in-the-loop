import java.util.ArrayList;
import java.util.List;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;

public class PublicCaller {
    private static String read(String text, String option) throws Exception {
        List<String> trace = new ArrayList<>();
        FlatFileItemReaderBuilder<String> builder = LineHistory.<String>named(text)
                .lineMapper((line, number) -> {
                    trace.add("map(" + line + "," + number + ")");
                    return line;
                });
        if ("empty".equals(option)) builder.comments(new String[0]);
        else if ("hash".equals(option)) builder.comments("#");
        else if (!"omitted".equals(option)) throw new IllegalArgumentException(option);
        return LineHistory.run(builder, trace);
    }

    public static String observe(String[] args) throws Exception {
        String text = "#A\nB\n";
        if ("reverse".equals(args[0])) return read("B\n#A\n", "empty");
        if ("both".equals(args[0])) {
            return "omitted=" + read(text, "omitted") + " / empty=" + read(text, "empty");
        }
        return read(text, args[0]);
    }
}
