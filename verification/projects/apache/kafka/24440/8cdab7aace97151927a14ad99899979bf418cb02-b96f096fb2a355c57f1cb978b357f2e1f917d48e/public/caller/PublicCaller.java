import java.lang.reflect.*;
import java.util.*;
import org.apache.kafka.clients.consumer.ConsumerPartitionAssignor;
import org.apache.kafka.clients.consumer.internals.ConsumerProtocol;
import org.apache.kafka.common.*;
import org.apache.kafka.common.message.JoinGroupRequestData.*;
import org.apache.kafka.common.metadata.PartitionRecord;
import org.apache.kafka.common.metadata.RegisterBrokerRecord;
import org.apache.kafka.common.metadata.TopicRecord;
import org.apache.kafka.image.MetadataDelta;
import org.apache.kafka.image.MetadataImage;
import org.apache.kafka.image.MetadataProvenance;
import org.apache.kafka.common.utils.Time;
import org.apache.kafka.common.utils.Utils;
import org.apache.kafka.common.utils.internals.LogContext;
import org.apache.kafka.coordinator.common.runtime.*;
import org.apache.kafka.coordinator.group.classic.ClassicGroup;
import org.apache.kafka.coordinator.group.classic.ClassicGroupMember;
import org.apache.kafka.coordinator.group.classic.ClassicGroupState;
import org.apache.kafka.coordinator.group.generated.*;
import org.apache.kafka.coordinator.group.modern.consumer.*;
import org.apache.kafka.timeline.SnapshotRegistry;

public class PublicCaller {
    private static final Uuid TOPIC = new Uuid(9,17);
    private static final String MEMBER = new Uuid(1,2).toString();
    private static CoordinatorMetadataImage image() {
        MetadataDelta delta = new MetadataDelta.Builder().setImage(MetadataImage.EMPTY).build();
        delta.replay(new TopicRecord().setTopicId(TOPIC).setName("T"));
        for (int p = 0; p < 2; ++p) {
            delta.replay(new PartitionRecord().setTopicId(TOPIC).setPartitionId(p).setReplicas(List.of(p, p + 1)));
        }
        for (int broker = 0; broker < 4; ++broker)
            delta.replay(new RegisterBrokerRecord().setBrokerId(broker).setRack("rack" + broker));
        return new KRaftCoordinatorMetadataImage(delta.apply(new MetadataProvenance(0L, 0, 0L, true)));
    }

    // Keep the first adapter as a separate observation of immutable rack-list inputs.
    private static final class ImmutableRacksImage implements CoordinatorMetadataImage {
        private final TopicMetadata topic = new TopicMetadata() {
            public String name() { return "T"; }
            public Uuid id() { return TOPIC; }
            public int partitionCount() { return 2; }
            public List<String> partitionRacks(int partition) { return List.of(); }
        };
        public Set<Uuid> topicIds() { return Set.of(TOPIC); }
        public Set<String> topicNames() { return Set.of("T"); }
        public Optional<TopicMetadata> topicMetadata(String name) { return "T".equals(name) ? Optional.of(topic) : Optional.empty(); }
        public Optional<TopicMetadata> topicMetadata(Uuid id) { return TOPIC.equals(id) ? Optional.of(topic) : Optional.empty(); }
        public Uuid topicId(String name) { return "T".equals(name) ? TOPIC : null; }
        public String topicName(Uuid id) { return TOPIC.equals(id) ? "T" : null; }
        public CoordinatorMetadataDelta emptyDelta() { return CoordinatorMetadataDelta.EMPTY; }
        public long version() { return 1L; }
        public boolean isEmpty() { return false; }
    }
    private static ClassicGroupMember member(String id, List<String> names, int... assigned) {
        byte[] subscription = Utils.toArray(ConsumerProtocol.serializeSubscription(
            new ConsumerPartitionAssignor.Subscription(List.of("T"))));
        List<JoinGroupRequestProtocol> protocols = new ArrayList<>();
        for (String name : names) protocols.add(new JoinGroupRequestProtocol().setName(name).setMetadata(subscription));
        List<TopicPartition> parts = new ArrayList<>();
        for (int p : assigned) parts.add(new TopicPartition("T",p));
        byte[] assignment = parts.isEmpty() ? new byte[0] :
            Utils.toArray(ConsumerProtocol.serializeAssignment(new ConsumerPartitionAssignor.Assignment(parts)));
        return new ClassicGroupMember(id, Optional.empty(), "client", "host", 5000, 500, ConsumerProtocol.PROTOCOL_TYPE,
            new JoinGroupRequestProtocolCollection(protocols.iterator()), assignment);
    }
    private static ConsumerGroup convert(ClassicGroup classic, LogContext log, CoordinatorMetadataImage image) throws Exception {
        SnapshotRegistry registry = new SnapshotRegistry(log);
        Map<String,Long> hashes = new HashMap<>();
        try {
            Class<?> type;
            try { type = Class.forName("org.apache.kafka.coordinator.group.modern.consumer.ClassicGroupConverter"); }
            catch (ClassNotFoundException olderApi) {
                return (ConsumerGroup) ConsumerGroup.class.getMethod("fromClassicGroup",LogContext.class,SnapshotRegistry.class,
                    ClassicGroup.class,Map.class,CoordinatorMetadataImage.class).invoke(null,log,registry,classic,hashes,image);
            }
            Object builder = type.getConstructor(LogContext.class,SnapshotRegistry.class).newInstance(log,registry);
            type.getMethod("withClassicGroup",ClassicGroup.class).invoke(builder,classic);
            type.getMethod("withTopicHashCache",Map.class).invoke(builder,hashes);
            type.getMethod("withMetadataImage",CoordinatorMetadataImage.class).invoke(builder,image);
            return (ConsumerGroup) type.getMethod("build").invoke(builder);
        } catch (InvocationTargetException failure) {
            if (failure.getCause() instanceof Exception cause) throw cause;
            throw failure;
        }
    }
    private static List<String> names(List<ConsumerGroupMemberMetadataValue.ClassicProtocol> protocols) {
        return protocols.stream().map(ConsumerGroupMemberMetadataValue.ClassicProtocol::name).toList();
    }
    private static String records(ConsumerGroup group) {
        List<CoordinatorRecord> records = new ArrayList<>();
        group.createConsumerGroupRecords(records);
        List<String> seen = new ArrayList<>();
        for (CoordinatorRecord record : records) {
            Object m = record.value().message();
            String payload;
            if (m instanceof ConsumerGroupMemberMetadataValue v) payload = names(v.classicMemberMetadata().supportedProtocols()).toString();
            else if (m instanceof ConsumerGroupMetadataValue v) payload = String.valueOf(v.epoch());
            else if (m instanceof ConsumerGroupTargetAssignmentMemberValue v)
                payload = v.topicPartitions().stream().map(p -> (TOPIC.equals(p.topicId()) ? "T" : p.topicId().toString()) + p.partitions()).toList().toString();
            else if (m instanceof ConsumerGroupTargetAssignmentMetadataValue v) payload = String.valueOf(v.assignmentEpoch());
            else if (m instanceof ConsumerGroupCurrentMemberAssignmentValue v)
                payload = v.memberEpoch() + "/" + v.assignedPartitions().stream().map(p -> (TOPIC.equals(p.topicId()) ? "T" : p.topicId().toString()) + p.partitions()).toList();
            else throw new AssertionError(m.getClass());
            seen.add(record.key().getClass().getSimpleName() + "=" + payload);
        }
        return String.join("|", seen);
    }
    public static String observe(String[] args) throws Exception {
        String q = args[0];
        LogContext log = new LogContext();
        List<String> protocols = q.equals("2") ? List.of("roundrobin","range") : List.of("range","roundrobin");
        ClassicGroup classic = new ClassicGroup(log,"G",ClassicGroupState.STABLE,Time.SYSTEM,10,
            Optional.of(ConsumerProtocol.PROTOCOL_TYPE),Optional.of("range"),Optional.empty(),Optional.of(0L));
        ClassicGroupMember original = member(MEMBER, protocols, q.equals("3") ? new int[0] : new int[]{0,2});
        classic.add(original);
        if (q.equals("5")) classic.add(member(new Uuid(3,4).toString(), protocols, 0));
        ConsumerGroup group;
        try { group = convert(classic, log, q.equals("7") ? new ImmutableRacksImage() : image()); }
        catch (UnsupportedOperationException error) {
            if (!q.equals("7")) throw error;
            List<StackTraceElement> frames = Arrays.asList(error.getStackTrace());
            boolean sort = frames.stream().anyMatch(f -> f.getClassName().equals("java.util.Collections") && f.getMethodName().equals("sort"));
            boolean hashing = frames.stream().anyMatch(f -> f.getClassName().equals("org.apache.kafka.coordinator.group.Utils") && f.getMethodName().equals("computeTopicHash"));
            return error.getClass().getSimpleName() + "|sort=" + sort + "|topicHash=" + hashing;
        }
        catch (IllegalStateException error) {
            if (!q.equals("5")) throw error;
            return error.getClass().getSimpleName() + "|" + error.getMessage().replace(TOPIC.toString(), "T");
        }
        if (q.equals("4")) return records(group);
        ConsumerGroupMember result = group.getOrMaybeCreateMember(MEMBER,false);
        if (q.equals("6")) {
            int start = result.classicProtocolSessionTimeout().orElseThrow();
            result.classicMemberMetadata().orElseThrow().setSessionTimeoutMs(777);
            return start + "|" + group.getOrMaybeCreateMember(MEMBER,false).classicProtocolSessionTimeout().orElseThrow() + "|" + original.sessionTimeoutMs();
        }
        List<Boolean> target = new ArrayList<>();
        List<Integer> current = new ArrayList<>(), memberEpochs = new ArrayList<>();
        for (int i = 0; i < 3; ++i) {
            target.add(group.targetAssignment(MEMBER).partitions().getOrDefault(TOPIC,Set.of()).contains(i));
            current.add(group.currentPartitionEpoch(TOPIC,i));
            memberEpochs.add(result.assignedPartitions().getOrDefault(TOPIC,Map.of()).getOrDefault(i,-1));
        }
        return List.of(group.groupEpoch(),group.assignmentEpoch(),result.memberEpoch()) + "|" + target + "|" + current + "|" + memberEpochs
            + "|" + names(result.supportedClassicProtocols().orElseThrow());
    }
}
