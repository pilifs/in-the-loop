import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.*;
import org.junit.platform.engine.TestExecutionResult;
import org.junit.platform.engine.TestSource;
import org.junit.platform.engine.discovery.DiscoverySelectors;
import org.junit.platform.engine.support.descriptor.*;
import org.junit.platform.launcher.*;
import org.junit.platform.launcher.core.*;

public class PublicCaller {
    static int executions;
    public static class Fixture {
        @TestTemplate @ExtendWith(Provider.class) public void invocation() { executions++; }
    }
    public static class Provider implements TestTemplateInvocationContextProvider {
        public boolean supportsTestTemplate(ExtensionContext context) { return true; }
        public Stream<TestTemplateInvocationContext> provideTestTemplateInvocationContexts(ExtensionContext context) {
            return Stream.of(new TestTemplateInvocationContext() {
                public URI testSourceUri() { return URI.create("classpath:/test.js?line=42&column=21"); }
            }, new TestTemplateInvocationContext() {});
        }
    }
    public static String observe(String[] args) {
        executions = 0;
        List<String> sources = new ArrayList<>();
        List<Boolean> completed = new ArrayList<>();
        Launcher launcher = LauncherFactory.create();
        launcher.registerTestExecutionListeners(new TestExecutionListener() {
            public void dynamicTestRegistered(TestIdentifier item) {
                if (!item.isTest()) return;
                TestSource source = item.getSource().orElseThrow();
                if (source instanceof ClasspathResourceSource r) {
                    var pos = r.getPosition().orElseThrow();
                    sources.add(r.getClasspathResourceName() + "@" + pos.getLine() + "," + pos.getColumn().orElseThrow());
                } else if (source instanceof MethodSource m) {
                    sources.add(m.getClassName() + "#" + m.getMethodName());
                } else sources.add(source.getClass().getName());
            }
            public void executionFinished(TestIdentifier item, TestExecutionResult result) {
                if (item.isTest()) completed.add(result.getStatus() == TestExecutionResult.Status.SUCCESSFUL);
            }
        });
        launcher.execute(LauncherDiscoveryRequestBuilder.request()
            .selectors(DiscoverySelectors.selectMethod(Fixture.class, "invocation")).build());
        if (args[0].equals("execution")) return executions + "|" + completed;
        return sources.get(args[0].equals("custom") ? 0 : 1);
    }
}
