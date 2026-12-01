package intake.workflow;

import java.io.InputStream;

public final class WorkflowDocuments {
    private WorkflowDocuments() {}

    public static InputStream open(String name) {
        InputStream input = WorkflowDocuments.class.getResourceAsStream("/.github/workflows/" + name);
        if (input == null) throw new IllegalArgumentException("Unknown workflow " + name);
        return input;
    }
}
