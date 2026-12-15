import org.springframework.data.elasticsearch.core.query.UpdateQuery;

public class StoredAction {
    public static boolean named(int choice) {
        String name = choice == 0 ? null : choice == 1 ? "inc" : "decrement";
        var builder = UpdateQuery.builder("doc-7");
        if (name != null) builder.withScriptName(name);
        UpdateQuery query;
        try {
            query = builder.build();
        } catch (IllegalArgumentException failure) {
            return name == null && failure.getCause() == null;
        }
        return name != null && "doc-7".equals(query.getId()) && name.equals(query.getScriptName())
                && query.getScript() == null && query.getDocument() == null;
    }

    public static void main(String[] args) {
        System.out.println(named(Integer.parseInt(args[0])));
    }
}
