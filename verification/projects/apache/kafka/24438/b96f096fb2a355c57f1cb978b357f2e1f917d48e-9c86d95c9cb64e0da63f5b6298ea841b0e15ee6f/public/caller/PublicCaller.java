import intake.workflow.WorkflowDocuments;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.regex.*;
import org.yaml.snakeyaml.*;
import org.yaml.snakeyaml.constructor.SafeConstructor;

public class PublicCaller {
    static Map<?,?> map(Object value) { return (Map<?,?>) Objects.requireNonNull(value); }
    static Map<?,?> child(Map<?,?> m, String key) { return map(m.get(key)); }
    static List<?> list(Map<?,?> m, String key) { return (List<?>) Objects.requireNonNull(m.get(key)); }
    static Map<?,?> jobs(String file) throws IOException {
        try (InputStream source = WorkflowDocuments.open(file)) {
            return child(map(new Yaml(new SafeConstructor(new LoaderOptions())).load(source)), "jobs");
        }
    }
    static Map<?,?> step(Map<?,?> job, String field, String expected) {
        List<?> found = list(job, "steps").stream().map(PublicCaller::map).filter(s -> expected.equals(s.get(field))).toList();
        if (found.size() != 1) throw new IllegalStateException("ambiguous or absent step " + expected);
        return map(found.get(0));
    }
    static Map<?,?> setup(Map<?,?> job) {
        Map<?,?> invocation = step(job, "name", "Setup Gradle");
        if (!"./.github/actions/setup-gradle".equals(invocation.get("uses"))) throw new IllegalArgumentException("action");
        return child(invocation, "with");
    }
    static String key(Map<?,?> with) {
        if (!with.containsKey("develocity-access-key")) return "absent";
        String expression = String.valueOf(with.get("develocity-access-key"));
        Matcher source = Pattern.compile("\\$\\{\\{\\s*secrets\\.([A-Z_]+)\\s*}}").matcher(expression);
        return source.matches() ? source.group(1) : "other-binding";
    }
    static String expr(String name) { return "$" + "{{ " + name + " }}"; }
    static String resolve(String text, int java) {
        Pattern expressions = Pattern.compile("\\$\\{\\{\\s*(.*?)\\s*}}");
        return expressions.matcher(text).replaceAll(hit -> {
            String e = hit.group(1);
            if (e.equals("matrix.java")) return Integer.toString(java);
            Matcher flag = Pattern.compile("matrix\\.(run-new|run-flaky) == true && '([^']+)' \\|\\| '([^']+)'").matcher(e);
            if (flag.matches()) return flag.group(3); // Both flags are false in the registered domain.
            throw new IllegalArgumentException("unsupported matrix expression " + e);
        });
    }
    static String scan(Map<?,?> job, int java) {
        Map<?,?> matrix = child(child(job, "strategy"), "matrix");
        if (!list(matrix, "java").contains(java) || !list(matrix,"run-flaky").contains(false) ||
            !list(matrix,"run-new").contains(false)) throw new AssertionError("matrix row");
        for (Object o : list(matrix,"exclude")) {
            Map<?,?> exclusion = map(o);
            if (Map.of("java",java, "run-new",false, "run-flaky",false).entrySet().containsAll(exclusion.entrySet()))
                throw new AssertionError("excluded row");
        }
        String variation = resolve(String.valueOf(child(job,"env").get("job-variation")),java);
        Map<?,?> junit = step(job,"id","junit-test");
        if (!"./.github/actions/run-gradle".equals(junit.get("uses"))) throw new AssertionError("producer");
        String template = String.valueOf(child(junit,"with").get("build-scan-artifact-name"));
        return template.replace(expr("env.job-variation"), variation);
    }
    static List<String> select(String jq, List<String> page) throws IOException, InterruptedException {
        String input = "{\"artifacts\":[" + String.join(",",page.stream().map(n -> "{\"name\":\"" + n + "\"}").toList()) + "]}";
        Process p = new ProcessBuilder("jq","-c",jq).start();
        try (var stdin = p.getOutputStream()) { stdin.write(input.getBytes(StandardCharsets.UTF_8)); }
        String output = new String(p.getInputStream().readAllBytes(),StandardCharsets.UTF_8);
        if (p.waitFor() != 0) throw new IOException("original artifact selector failed");
        List<?> parsed = new Yaml(new SafeConstructor(new LoaderOptions())).load(output);
        return parsed.stream().map(String::valueOf).toList();
    }
    public static String observe(String[] args) throws Exception {
        Map<?,?> main = jobs("build.yml"), test = child(main,"test");
        String q = args[0];
        int java = q.equals("2") ? 17 : 25;
        String scan25 = scan(test,25), scan17 = scan(test,17);
        if (Set.of("1","2","3").contains(q)) {
            Map<?,?> inputs = setup(q.equals("3") ? child(main,"validate") : test);
            return key(inputs) + "|" + resolve(String.valueOf(inputs.get("java-version")),java);
        }
        Map<?,?> finish = jobs("ci-complete.yml"), listing = child(finish,"get-build-scan-names"), upload = child(finish,"upload-build-scan");
        Map<?,?> selector = step(listing,"id","build-scan-names");
        String script = (String) selector.get("run");
        String command = script.replace("\\\n"," ").replaceAll("\\s+"," ").trim();
        Matcher call = Pattern.compile("names=\\$\\(gh api (.*?) --jq '([^']+)'\\) (.*)").matcher(command);
        if (!call.matches() || !call.group(1).contains("/actions/runs/$RUN_ID/artifacts") ||
            !call.group(3).equals("echo \"Found: $names\" echo \"build-scan-names=$names\" >> $GITHUB_OUTPUT") ||
            !expr("github.event.workflow_run.id").equals(child(selector,"env").get("RUN_ID")))
            throw new AssertionError("unrecognized artifact list request or output");
        if (!expr("steps.build-scan-names.outputs.build-scan-names").equals(child(listing,"outputs").get("build-scan-names"))
            || !"get-build-scan-names".equals(upload.get("needs"))
            || !expr("fromJson(needs.get-build-scan-names.outputs.build-scan-names)").equals(child(child(upload,"strategy"),"matrix").get("build-scan-name")))
            throw new AssertionError("matrix input");
        boolean paginate = List.of(call.group(1).split(" ")).contains("--paginate");
        List<List<String>> pages = q.equals("5") ? List.of(List.of(scan25), List.of(scan17)) :
            List.of(List.of("junit-xml",scan25,scan17));
        List<String> selected = new ArrayList<>();
        for (int i = 0; i < (paginate ? pages.size() : 1); ++i) selected.addAll(select(call.group(2),pages.get(i)));
        if (q.equals("5")) return "pages=" + (paginate ? pages.size() : 1) + "|" + selected;
        Map<?,?> download = step(upload,"id","download-build-scan"), publish = step(upload,"id","publish-build-scan");
        Map<?,?> inputs = child(download,"with");
        if (!String.valueOf(download.get("uses")).startsWith("actions/download-artifact@") ||
            list(upload,"steps").indexOf(download) >= list(upload,"steps").indexOf(publish)) throw new AssertionError("download order");
        String downloaded = String.valueOf(inputs.get("name")).replace(expr("matrix.build-scan-name"),selected.get(0));
        String run = String.valueOf(inputs.get("run-id")).replace(expr("github.event.workflow_run.id"),"314");
        boolean enabled = expr("steps.download-build-scan.outcome == 'success'").equals(publish.get("if"));
        return scan25 + "|" + selected + "|" + downloaded + "@" + run + "|" + enabled + "|" + key(setup(upload));
    }
}
