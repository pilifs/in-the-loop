import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.regex.*;
import org.apache.kafka.clients.admin.*;
import org.apache.kafka.common.*;
import org.apache.kafka.common.errors.*;
import org.apache.kafka.common.utils.Exit;
import org.apache.kafka.tools.LeaderElectionCommand;
import org.mockito.MockedStatic;
import org.mockito.Mockito;

public class PublicCaller {
    private static final TopicPartition T = new TopicPartition("preferred-topic",0);
    private static final TopicPartition U = new TopicPartition("other",0);

    private static List<String> testSelector() throws IOException {
        String file = "/tools/src/test/java/org/apache/kafka/tools/LeaderElectionCommandTest.java";
        try (InputStream data = PublicCaller.class.getResourceAsStream(file)) {
            String source = new String(Objects.requireNonNull(data).readAllBytes(), StandardCharsets.UTF_8);
            int method = source.indexOf("void testPreferredReplicaElection(");
            int stop = source.indexOf("\n    }", method);
            String body = source.substring(method, stop);
            Matcher election = Pattern.compile("LeaderElectionCommand\\.mainNoExit\\((.*?)\\)\\);", Pattern.DOTALL).matcher(body);
            if (!election.find()) throw new AssertionError("upstream election call missing");
            String call = election.group(1);
            if (election.find()) throw new AssertionError("ambiguous upstream election");
            if (!call.contains("\"--election-type\", \"preferred\"")) throw new AssertionError("election type");
            if (call.contains("\"--all-topic-partitions\"")) {
                if (call.contains("\"--topic\"") || call.contains("\"--partition\"")) throw new AssertionError("conflicting selectors");
                return List.of("--all-topic-partitions");
            }
            if (!call.contains("\"--topic\", topic") || !call.contains("\"--partition\", Integer.toString(partition)")
                || !body.contains("String topic = \"preferred-topic\"") || !body.contains("int partition = 0"))
                throw new AssertionError("unexpected upstream selector");
            return List.of("--topic", T.topic(), "--partition", Integer.toString(T.partition()));
        }
    }

    public static String observe(String[] args) throws Exception {
        List<String> argv = new ArrayList<>(List.of("--bootstrap-server","localhost:9092","--election-type","preferred"));
        argv.addAll(args[0].equals("3") ? List.of("--topic",T.topic(),"--partition","0") : testSelector());
        List<String> requested = new ArrayList<>();
        Map<TopicPartition,Optional<Throwable>> source = new LinkedHashMap<>();
        for (TopicPartition p : args[0].equals("2") ? List.of(U,T) : List.of(T,U)) {
            source.put(p, p.equals(T) ? Optional.empty() : Optional.of(args[0].equals("4")
                ? new ElectionNotNeededException("already elected") : new PreferredLeaderNotAvailableException("unavailable")));
        }
        Admin recorder = Mockito.mock(Admin.class);
        Mockito.when(recorder.electLeaders(Mockito.any(), Mockito.nullable(Set.class))).thenAnswer(invocation -> {
            Collection<TopicPartition> selected = invocation.getArgument(1);
            requested.add(invocation.getArgument(0).toString() + ":" + (selected == null ? "all" : selected));
            Map<TopicPartition,Optional<Throwable>> response = new LinkedHashMap<>();
            source.forEach((p,error) -> { if (selected == null || selected.contains(p)) response.put(p,error); });
            ElectLeadersResult result = Mockito.mock(ElectLeadersResult.class);
            Mockito.when(result.partitions()).thenReturn(KafkaFuture.completedFuture(response));
            return result;
        });
        List<Integer> exit = new ArrayList<>();
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        PrintStream original = System.out, errors = System.err;
        try (MockedStatic<Admin> factory = Mockito.mockStatic(Admin.class);
             PrintStream capture = new PrintStream(bytes, true, StandardCharsets.UTF_8);
             PrintStream diagnostics = new PrintStream(OutputStream.nullOutputStream())) {
            factory.when(() -> Admin.create(Mockito.any(Properties.class))).thenReturn(recorder);
            Exit.setExitProcedure((status, message) -> exit.add(status));
            System.setOut(capture);
            System.setErr(diagnostics);
            try { LeaderElectionCommand.main(argv.toArray(String[]::new)); }
            finally { System.setOut(original); System.setErr(errors); Exit.resetExitProcedure(); }
        }
        List<String> messages = new ArrayList<>();
        for (String line : bytes.toString(StandardCharsets.UTF_8).lines().toList()) {
            if (line.startsWith("Successfully completed") && line.endsWith(" " + T)) messages.add("success:T");
            else if (line.startsWith("Error completing") && line.contains(" " + U + ":") && line.contains("PreferredLeaderNotAvailableException")) messages.add("error:U");
            else if (line.startsWith("Valid replica already elected") && line.endsWith(" " + U)) messages.add("noop:U");
            else messages.add("unexpected:" + line);
        }
        return requested + "|" + messages + "|" + exit;
    }
}
