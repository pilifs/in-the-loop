import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.common.Uuid;
import org.apache.kafka.common.utils.internals.ImplicitLinkedHashCollection;
import org.apache.kafka.server.share.CachedSharePartition;
import org.apache.kafka.server.share.ShareGroupListener;
import org.apache.kafka.server.share.session.ShareSession;
import org.apache.kafka.server.share.session.ShareSessionCache;
import org.apache.kafka.server.share.session.ShareSessionKey;

public class PublicCaller {
    private static final String GROUP = "group";
    private static final String DEPARTING = new Uuid(1, 1).toString();
    private static final String PEER = new Uuid(1, 2).toString();
    private final ShareSessionCache cache = new ShareSessionCache(2);
    private final ShareSessionKey departingKey = new ShareSessionKey(GROUP, DEPARTING);
    private final ShareSessionKey peerKey = new ShareSessionKey(GROUP, PEER);
    private final List<String> events = new ArrayList<>();
    private final Thread caller = Thread.currentThread();
    private final ExecutorService reader = Executors.newSingleThreadExecutor(task -> {
        Thread t = new Thread(task, "cache-reader");
        t.setDaemon(true);
        return t;
    });
    private final ShareSession departing;
    private final ShareSession peer;

    private PublicCaller(boolean withPeer) {
        departing = add(DEPARTING, "departing", 0, 2);
        peer = withPeer ? add(PEER, "peer", 2, 3) : null;
    }

    private ShareSession add(String member, String connection, int offset, int count) {
        var partitions = new ImplicitLinkedHashCollection<CachedSharePartition>(count);
        for (int i = 0; i < count; i++) {
            partitions.add(new CachedSharePartition("topic", new Uuid(2, 1), offset + i, false));
        }
        ShareSessionKey key = cache.maybeCreateSession(GROUP, member, partitions, connection);
        if (key == null || cache.get(key) == null) throw new IllegalStateException("session setup");
        return cache.get(key);
    }

    private String owner(ShareSessionKey key, ShareSession original) {
        ShareSession now = cache.get(key);
        if (now == null) return "-";
        return (now == original ? "same:" : "different:") + now.connectionId();
    }

    private String snapshot() {
        return owner(departingKey, departing) + "/" + owner(peerKey, peer) + "/"
            + cache.size() + "/" + cache.numMembers(GROUP) + "/" + cache.totalPartitions();
    }

    private String independentRead() throws Exception {
        return reader.submit(() -> {
            if (Thread.currentThread() == caller) throw new IllegalStateException("reader thread");
            return snapshot();
        }).get(10, TimeUnit.SECONDS);
    }

    private String disconnect(String connection) throws Exception {
        ShareGroupListener listener = (ShareGroupListener) Proxy.newProxyInstance(
            ShareGroupListener.class.getClassLoader(), new Class<?>[]{ShareGroupListener.class},
            (self, method, values) -> {
                if (Thread.currentThread() != caller || !GROUP.equals(values[0])) {
                    throw new IllegalStateException("notification origin");
                }
                if (method.getName().equals("onMemberLeave") && DEPARTING.equals(values[1])) {
                    events.add("leave=" + (values.length == 2 ? "no-connection-argument" : values[2]));
                    events.add("reader=" + independentRead());
                    events.add("leave-return");
                } else if (method.getName().equals("onGroupEmpty")) {
                    events.add("empty=" + independentRead());
                } else {
                    throw new IllegalStateException(method.getName());
                }
                return null;
            });
        cache.registerShareGroupListener(listener);
        events.add("before=" + snapshot());
        cache.connectionDisconnectListener().onDisconnect(connection);
        events.add("after=" + independentRead());
        return String.join("|", events);
    }

    public static String observe(String[] args) throws Exception {
        if (args.length != 1 || !List.of("sole", "peer", "unknown").contains(args[0])) {
            throw new IllegalArgumentException("unknown history");
        }
        PublicCaller trial = new PublicCaller(!args[0].equals("sole"));
        try {
            return trial.disconnect(args[0].equals("unknown") ? "unknown" : "departing");
        } finally {
            trial.reader.shutdownNow();
        }
    }
}
