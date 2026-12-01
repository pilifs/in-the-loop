import com.google.common.collect.testing.*;
import com.google.common.collect.testing.features.*;
import com.google.common.collect.testing.testers.MapRemoveTester;
import java.util.*;
import junit.framework.*;

public class PublicCaller {
    private static final class Generator extends TestStringMapGenerator {
        final List<Map.Entry<String,String>> samples;
        final boolean faulty, sorted;
        Generator(String history) {
            faulty = history.equals("1") || history.equals("2");
            sorted = history.equals("4");
            samples = new ArrayList<>(List.of(Map.entry("C","c"), Map.entry("B","b"), Map.entry("A","a")));
            if (history.equals("2")) Collections.reverse(samples);
        }
        @Override public SampleElements<Map.Entry<String,String>> samples() {
            return new SampleElements<>(samples.get(0), samples.get(1), samples.get(2), Map.entry("D","d"), Map.entry("E","e"));
        }
        @Override public Iterable<Map.Entry<String,String>> order(List<Map.Entry<String,String>> input) {
            List<Map.Entry<String,String>> order = new ArrayList<>(input);
            if (sorted) order.sort(Map.Entry.comparingByKey());
            return order;
        }
        @Override protected Map<String,String> create(Map.Entry<String,String>[] values) {
            Map<String,String> map = sorted ? new TreeMap<>() : new LinkedHashMap<>() {
                @Override public String remove(Object key) {
                    String removed = super.remove(key);
                    if (faulty && "B".equals(key) && removed != null) {
                        Map<String,String> ordered = new TreeMap<>(this);
                        clear();
                        putAll(ordered);
                    }
                    return removed;
                }
            };
            for (Map.Entry<String,String> value : values) map.put(value.getKey(), value.getValue());
            return map;
        }
    }

    private static void pick(Test test, Map<String,Test> leaves) {
        if (test instanceof TestSuite suite) {
            for (int i = 0; i < suite.testCount(); ++i) pick(suite.testAt(i), leaves);
        } else if (test instanceof MapRemoveTester<?,?> leaf) {
            var actual = leaf.getClass().getProtectionDomain().getCodeSource().getLocation();
            var testlib = TestStringMapGenerator.class.getProtectionDomain().getCodeSource().getLocation();
            if (!actual.equals(testlib)) throw new IllegalStateException("a selected test came from another testlib");
            String method = leaf.getTestMethodName();
            if (leaf.getName().equals(method + "[ordered [collection size: several]]") && leaves.put(method, leaf) != null)
                throw new IllegalStateException("duplicate primary test " + method);
        }
    }

    public static String observe(String[] args) {
        Generator generator = new Generator(args[0]);
        if (args[0].equals("5")) {
            Map<String,String> map = generator.create(generator.samples.toArray());
            String removed = map.remove("B");
            return removed + "|" + map.entrySet();
        }
        TestSuite suite = MapTestSuiteBuilder.using(generator).named("ordered")
                .withFeatures(MapFeature.SUPPORTS_REMOVE, CollectionFeature.KNOWN_ORDER, CollectionSize.SEVERAL).createTestSuite();
        Map<String,Test> leaves = new HashMap<>();
        pick(suite, leaves);
        List<String> results = new ArrayList<>();
        for (String suffix : List.of("present","firstPreservesOrder","middlePreservesOrder","lastPreservesOrder")) {
            Test test = leaves.get("testRemove_" + suffix);
            if (test == null) results.add("absent");
            else {
                TestResult result = new TestResult();
                test.run(result);
                results.add(result.errorCount() > 0 ? "error" : result.failureCount() > 0 ? "assertion" : result.runCount() == 1 ? "pass" : "unrun");
            }
        }
        List<String> survivors = new ArrayList<>();
        for (Map.Entry<String,String> entry : generator.order(generator.samples)) {
            Map<String,String> map = generator.create(generator.samples.toArray());
            survivors.add(map.remove(entry.getKey()) + "=" + map.keySet());
        }
        return String.join(",", results) + "|" + String.join("/", survivors);
    }
}
