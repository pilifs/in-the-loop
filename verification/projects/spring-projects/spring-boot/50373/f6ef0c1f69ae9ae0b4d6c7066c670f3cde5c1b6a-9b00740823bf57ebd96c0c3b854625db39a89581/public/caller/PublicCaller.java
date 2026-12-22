import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;
import java.util.function.Function;

import org.junit.platform.launcher.Launcher;
import org.junit.platform.launcher.LauncherDiscoveryRequest;
import org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder;
import org.junit.platform.launcher.core.LauncherFactory;
import org.junit.platform.launcher.listeners.SummaryGeneratingListener;
import org.junit.platform.launcher.listeners.TestExecutionSummary;

import org.springframework.boot.actuate.beans.BeansEndpoint;
import org.springframework.boot.actuate.beans.BeansEndpoint.ContextBeansDescriptor;
import org.springframework.boot.actuate.web.mappings.MappingsEndpoint;
import org.springframework.boot.actuate.web.mappings.MappingsEndpoint.ContextMappingsDescriptor;
import org.springframework.context.ApplicationContext;
import org.springframework.context.support.GenericApplicationContext;

import static org.junit.platform.engine.discovery.DiscoverySelectors.selectClass;

/**
 * Spring Boot #50373: the parent links of the mappings report.
 *
 * Each history builds refreshed {@link GenericApplicationContext} instances with the IDs the brief names, asks a
 * {@code MappingsEndpoint} with no mapping provider on the reporting context, and reads each descriptor by its own ID.
 * The live contexts' own {@code getParent()} chain is printed beside the report, read without the endpoint.
 */
public class PublicCaller {

    public static String observe(String[] args) throws Exception {
        switch (args[0]) {
            case "child":
                return pair("P", "C");
            case "reversed":
                return pair("C", "P");
            case "root":
                return root();
            case "leaf walk":
                return tree(false);
            case "beans walk":
                return tree(true);
            case "landed test":
                return landedTest();
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

    private static GenericApplicationContext context(String id, ApplicationContext parent) {
        GenericApplicationContext context = new GenericApplicationContext();
        context.setId(id);
        if (parent != null) {
            context.setParent(parent);
        }
        context.refresh();
        return context;
    }

    /** The report keyed by context ID, asked on {@code child}, whose parent is {@code parent}. */
    private static String pair(String parentId, String childId) {
        GenericApplicationContext parent = context(parentId, null);
        GenericApplicationContext child = context(childId, parent);
        try {
            Map<String, ContextMappingsDescriptor> report = new MappingsEndpoint(List.of(), child).mappings().getContexts();
            return "asked on " + childId + "; keys " + new TreeSet<>(report.keySet()) + "; under " + childId + ": parentId "
                    + link(report, childId) + "; under " + parentId + ": parentId " + link(report, parentId) + "; live: "
                    + live(child);
        }
        finally {
            child.close();
            parent.close();
        }
    }

    private static String root() {
        GenericApplicationContext root = context("P", null);
        try {
            Map<String, ContextMappingsDescriptor> report = new MappingsEndpoint(List.of(), root).mappings().getContexts();
            return "asked on P; keys " + new TreeSet<>(report.keySet()) + "; descriptors " + report.size() + "; under P: parentId "
                    + link(report, "P") + "; live: " + live(root);
        }
        finally {
            root.close();
        }
    }

    /** Leaf L under C under P. The walk starts at L and follows the returned parent IDs by keyed lookup. */
    private static String tree(boolean beans) {
        GenericApplicationContext top = context("P", null);
        GenericApplicationContext middle = context("C", top);
        GenericApplicationContext leaf = context("L", middle);
        try {
            Map<String, ContextMappingsDescriptor> report = new MappingsEndpoint(List.of(), leaf).mappings().getContexts();
            if (beans) {
                // The beans report of the same module on the same tree: an independent reading of the hierarchy.
                Map<String, ContextBeansDescriptor> other = new BeansEndpoint(leaf).beans().getContexts();
                return "both asked on L; mappings report keys " + new TreeSet<>(report.keySet()) + "; beans report keys "
                        + new TreeSet<>(other.keySet()) + "; beans report walk: "
                        + walk("L", other::containsKey, (id) -> other.get(id).getParentId()) + "; live: " + live(leaf);
            }
            return "mappings report asked on L; keys " + new TreeSet<>(report.keySet()) + "; walk: "
                    + walk("L", report::containsKey, (id) -> report.get(id).getParentId()) + "; live: " + live(leaf);
        }
        finally {
            leaf.close();
            middle.close();
            top.close();
        }
    }

    private static String link(Map<String, ContextMappingsDescriptor> report, String id) {
        ContextMappingsDescriptor descriptor = report.get(id);
        if (descriptor == null) {
            return "(no descriptor)";
        }
        return name(descriptor.getParentId());
    }

    private static String name(String id) {
        return (id != null) ? Recorder.text(id) : "null";
    }

    /** Follows parent IDs from {@code start}; stops at null, at an ID with no descriptor, or at the first repeat. */
    private static String walk(String start, Function<String, Boolean> known, Function<String, String> parentOf) {
        List<String> visited = new ArrayList<>();
        StringBuilder out = new StringBuilder();
        String current = start;
        while (true) {
            if (!known.apply(current)) {
                return out.append(name(current)).append(" (no descriptor)").toString();
            }
            visited.add(current);
            out.append(name(current)).append(" -> ");
            String parent = parentOf.apply(current);
            if (parent == null) {
                return out.append("null").toString();
            }
            if (visited.contains(parent)) {
                return out.append(name(parent)).append(" (repeat)").toString();
            }
            current = parent;
        }
    }

    /** The chain of the contexts themselves, by {@code getParent()}. */
    private static String live(ApplicationContext context) {
        StringBuilder out = new StringBuilder();
        for (ApplicationContext current = context; current != null; current = current.getParent()) {
            out.append(name(current.getId())).append(" -> ");
        }
        return out.append("null").toString();
    }

    /**
     * Runs the regression test of the landing, {@code MappingsEndpointTests} as it is at the landed revision (Git blob
     * 1f1522e62ebec6871ab02fba9cc0067b7620900f), with the JUnit Platform launcher of the module's own test class path.
     * The pinned 3.5.x build has that file under {@code module/}, which it does not compile, so no setup task ran it.
     */
    private static String landedTest() throws Exception {
        Class<?> test = Class.forName("org.springframework.boot.actuate.web.mappings.MappingsEndpointTests");
        LauncherDiscoveryRequest request = LauncherDiscoveryRequestBuilder.request().selectors(selectClass(test)).build();
        Launcher launcher = LauncherFactory.create();
        SummaryGeneratingListener listener = new SummaryGeneratingListener();
        launcher.execute(request, listener);
        TestExecutionSummary summary = listener.getSummary();
        StringBuilder out = new StringBuilder("tests found " + summary.getTestsFoundCount() + ", started " + summary.getTestsStartedCount()
                + ", succeeded " + summary.getTestsSucceededCount() + ", failed " + summary.getTestsFailedCount() + ", aborted "
                + summary.getTestsAbortedCount() + ", skipped " + summary.getTestsSkippedCount());
        for (TestExecutionSummary.Failure failure : summary.getFailures()) {
            out.append("; failure in ").append(Recorder.text(failure.getTestIdentifier().getDisplayName())).append(": an AssertionError ")
                .append(failure.getException() instanceof AssertionError);
        }
        return out.toString();
    }
}
