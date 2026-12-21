import org.springframework.data.elasticsearch.core.query.UpdateQuery;

// Check the stored name in ScriptData independently of the top-level getters.
public class ScriptControl {
    private static boolean carries(String name) {
        var builder = UpdateQuery.builder("doc-7");
        if (name != null) builder.withScriptName(name);
        UpdateQuery update;
        try {
            update = builder.build();
        } catch (IllegalArgumentException rejected) {
            return name == null && rejected.getCause() == null;
        }
        return name != null && update.getScriptData() != null
                && name.equals(update.getScriptData().scriptName()) && update.getScriptData().script() == null;
    }

    public static void main(String[] args) {
        if (!carries(null)) throw new AssertionError("id-only control");
        String[] names = {null, "inc", "decrement"};
        for (int choice = 0; choice < names.length; choice++) {
            boolean property = StoredAction.named(choice);
            if (property != carries(names[choice])) throw new AssertionError("nested action disagrees");
            System.out.println("choice=" + choice + " property=" + property);
        }
    }
}
