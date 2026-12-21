import org.springframework.data.elasticsearch.core.query.SimpleField;

// EW-4. A distinct key for every construction, including lookups.
final class Fields {
    static SimpleField named(String name) {
        return new SimpleField(name);
    }
}
