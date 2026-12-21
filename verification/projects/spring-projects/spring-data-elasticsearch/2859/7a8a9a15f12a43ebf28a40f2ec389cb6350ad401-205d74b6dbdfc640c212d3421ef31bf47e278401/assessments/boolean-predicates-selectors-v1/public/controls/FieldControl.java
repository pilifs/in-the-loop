import java.util.HashMap;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.core.query.SimpleField;

// Compare the equality predicate with actual use as a key on a fresh pair.
public class FieldControl {
    private static SimpleField key(String path) {
        var field = new SimpleField("name");
        field.setFieldType(FieldType.Keyword);
        field.setPath(path);
        return field;
    }

    public static void main(String[] args) {
        for (int choice = 0; choice <= 1; choice++) {
            var first = key("authors");
            var probe = key(choice == 0 ? "authors" : "editors");
            var cache = new HashMap<SimpleField, Integer>();
            cache.put(first, 7);
            if (!first.equals(first) || first.equals(null) || cache.get(first) != 7) {
                throw new AssertionError("self control");
            }
            boolean property = FieldLaw.reciprocal(choice);
            boolean hit = Integer.valueOf(7).equals(cache.get(probe));
            if (property != (hit == (choice == 0))) throw new AssertionError("lookup disagrees");
            System.out.println("choice=" + choice + " property=" + property);
        }
    }
}
