import org.springframework.batch.infrastructure.item.file.mapping.RecordFieldSetMapper;
import org.springframework.batch.infrastructure.item.file.transform.DefaultFieldSet;

public class PublicCaller {
    public record User(Integer id, String name) {}

    private static DefaultFieldSet row(String id, boolean reverse) {
        return reverse
                ? new DefaultFieldSet(new String[]{"foo", id}, new String[]{"name", "id"})
                : new DefaultFieldSet(new String[]{id, "foo"}, new String[]{"id", "name"});
    }

    private static String fields(User user) {
        return "User(" + user.id() + "," + user.name() + ")";
    }

    public static String observe(String[] args) throws Exception {
        RecordFieldSetMapper<User> mapper = new RecordFieldSetMapper<>(User.class);
        User first = args[0].equals("reuse") ? mapper.mapFieldSet(row("7", false)) : null;
        String before = first == null ? "" : "first=" + fields(first) + " / second=";
        String mapped;
        try {
            User next = mapper.mapFieldSet(row(args[0].equals("zero") ? "0" : "", args[0].equals("reverse")));
            mapped = fields(next) + (first == null ? "" : ", distinct=" + (first != next));
        } catch (IllegalArgumentException failure) {
            mapped = failure.getClass().getName() + "(" + failure.getMessage() + "), cause=" + failure.getCause();
        }
        return before + mapped + (first == null ? "" : " / retained=" + fields(first));
    }
}
