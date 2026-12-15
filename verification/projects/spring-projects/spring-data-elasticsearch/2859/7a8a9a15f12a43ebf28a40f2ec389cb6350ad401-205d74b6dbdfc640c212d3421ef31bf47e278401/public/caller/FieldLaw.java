import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.core.query.SimpleField;

public class FieldLaw {
    private static SimpleField field(String path) {
        var key = Fields.named("name");
        key.setFieldType(FieldType.Keyword);
        key.setPath(path);
        return key;
    }

    public static boolean reciprocal(int choice) {
        SimpleField a = field("authors");
        SimpleField b = field(choice == 0 ? "authors" : "editors");
        boolean ab = a.equals(b);
        boolean ba = b.equals(a);
        return ab == (choice == 0) && ab == ba && (!ab || a.hashCode() == b.hashCode());
    }

    public static void main(String[] args) {
        System.out.println(reciprocal(Integer.parseInt(args[0])));
    }
}
